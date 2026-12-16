//! Move selection for one seat (`bitboard/index.ts`): opening shortcut, sealed-region packer,
//! MCTS, and the tree-free greedy ranker. Iteration-budgeted only — the clock path is never
//! deterministic and no measurement in this repo uses it.

use crate::config::{BitboardParams, Phase};
use crate::features::{EvalContext, detect_phase, evaluate, refresh_context};
use crate::jsmath;
use crate::ordering::{MoveOrderer, sort_by_score};
use crate::packer::solve_sealed_region;
use crate::placements::*;
use crate::position::{Position, SEAT_COUNT, new_move_buffer};
use crate::rng::Rng;
use crate::rollout_policy::RolloutPolicy;
use crate::search::V12Search;
use crate::territory::is_sealed;
use std::sync::Arc;

#[derive(Clone, Debug)]
pub struct Ranked {
    pub mv: i32,
    pub visits: i32,
    pub value: f64,
}

/// Where a move decision came from — matters to anyone training on the decisions.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Source {
    #[default]
    Search,
    /// The opening shortcut: tier-1 ordering, no tree. `visits` are synthetic ranks.
    Heuristic,
    /// The exact packer on a sealed region. `visits` are synthetic ranks.
    Packer,
    Greedy,
    /// Hybrid H2b (`native.net.networkOnly`): the network's top legal move, no tree. `visits` are synthetic ranks.
    Network,
}

#[derive(Clone, Debug, Default)]
pub struct MoveStats {
    pub iterations: u32,
    /// Positions sent to the network (`native.net`) for this decision.
    pub net_evaluations: u32,
    pub searched: bool,
    pub source: Source,
}

/// A configured engine: resolved params plus any artifacts they name, with a reusable search.
pub struct Engine {
    pub params: Arc<BitboardParams>,
    search: V12Search,
    context: EvalContext,
    orderer: MoveOrderer,
    /// The game's last placements, set by the harness before each search (P4/P5 local features).
    recent: Vec<(usize, i32)>,
    /// Iterations of the last decision if it was a tree search (its tree is still in `search`);
    /// None after an opening, packer or empty decision. Read only by diagnostics.
    last_tree: Option<u32>,
}

/// M4B: what the next-seat blocking rule saw and chose for one ranked root list (best first).
#[derive(Clone, Debug, Default)]
pub struct BlockDecision {
    /// Index into the ranked list to promote; None keeps the leader.
    pub switch_to: Option<usize>,
    /// Next seat's legal placements before the move.
    pub next_before: usize,
    /// Per examined move (rank 0..4): (move, visits, piece size, own legal after, next legal after, block pp, eligible).
    pub examined: Vec<(i32, i32, i32, usize, usize, f64, bool)>,
}

/// M4B rule (preregistered): among ranks 2-4 with visits >= ratio x the leader's, same piece size and at least
/// the leader's own legal placements afterwards, take the one removing the largest share of the next seat's
/// legal placements (ties: more visits, then better rank); switch if it beats the leader by >= minGainPp.
/// Pure: works on a copy of the board and uses no random numbers.
pub fn next_seat_block_pick(position: &Position, seat: usize, ranked: &[(i32, i32)], rule: &crate::config::NextSeatBlock) -> BlockDecision {
    let mut decision = BlockDecision::default();
    if ranked.len() < 2 {
        return decision;
    }
    let table = placements();
    let next = (seat + 1) % SEAT_COUNT;
    let mut buf = new_move_buffer();
    let next_before = position.generate_moves(next, &mut buf, usize::MAX);
    decision.next_before = next_before;
    if next_before == 0 {
        return decision;
    }
    let (leader_mv, leader_visits) = ranked[0];
    let measure = |mv: i32, buf: &mut Vec<i32>| {
        let mut after = position.clone();
        after.apply(mv);
        let own = after.generate_moves(seat, buf, usize::MAX);
        let nxt = after.generate_moves(next, buf, usize::MAX);
        (own, nxt, 100.0 * (next_before - nxt) as f64 / next_before as f64)
    };
    let (leader_own, leader_next, leader_block) = measure(leader_mv, &mut buf);
    let leader_size = table.size[leader_mv as usize] as i32;
    decision.examined.push((leader_mv, leader_visits, leader_size, leader_own, leader_next, leader_block, false));
    let mut best: Option<(usize, f64, i32)> = None;
    for (i, &(mv, visits)) in ranked.iter().enumerate().take(4).skip(1) {
        let size = table.size[mv as usize] as i32;
        let (own, nxt, block) = measure(mv, &mut buf);
        let eligible = f64::from(visits) >= rule.visit_ratio * f64::from(leader_visits) && size == leader_size && own >= leader_own;
        decision.examined.push((mv, visits, size, own, nxt, block, eligible));
        if eligible && best.is_none_or(|(_, b, v)| block > b || (block == b && visits > v)) {
            best = Some((i, block, visits));
        }
    }
    if let Some((i, block, _)) = best {
        if block - leader_block >= rule.min_gain_pp {
            decision.switch_to = Some(i);
        }
    }
    decision
}

impl Engine {
    pub fn new(params: BitboardParams, table: Option<Arc<RolloutPolicy>>) -> Result<Engine, String> {
        let problems = params.unsupported();
        if !problems.is_empty() {
            return Err(format!("unsupported by the native engine: {}", problems.join(", ")));
        }
        if params.search.playout_policy == "table" && table.is_none() {
            return Err("playout asked for the table policy but no artifact was loaded".into());
        }
        let params = Arc::new(params);
        let mut search = V12Search::new(Arc::clone(&params), table);
        search.connect_prior()?;
        Ok(Engine {
            search,
            context: EvalContext::new(params.fractional_territory_ties),
            orderer: MoveOrderer::new(),
            recent: Vec::new(),
            last_tree: None,
            params,
        })
    }

    fn own_moves_played(position: &Position, seat: usize) -> i32 {
        PIECE_COUNT as i32 - position.hand[seat].count_ones() as i32
    }

    /// The game's placements so far as (seat, placement), oldest first, for the next `search` only.
    /// Read only by the fitted prior's local-response features (`native.candidates`); a harness
    /// that never calls it gets those features as zero.
    pub fn set_recent(&mut self, recent: &[(usize, i32)]) {
        self.recent.clear();
        self.recent.extend_from_slice(&recent[recent.len().saturating_sub(3)..]);
    }

    /// Squeeze benchmark: the seat this engine plays against when its config has `native.reward`
    /// kind "squeeze" (set by the match driver before each game). Ignored by every other config.
    pub fn set_squeeze_target(&mut self, target: Option<usize>) {
        self.search.set_squeeze_target(target);
    }

    /// `searchBestMoveV12` with an iteration budget. Returns the ranked root moves, best first.
    pub fn search(&mut self, position: &mut Position, seat: usize, budget: u32, rng: &mut Rng, stats: &mut MoveStats) -> Vec<Ranked> {
        let recent = std::mem::take(&mut self.recent);
        self.search.set_recent(&recent);
        self.last_tree = None;
        if position.turn != seat {
            position.force_turn(seat);
        }
        let params = Arc::clone(&self.params);
        let s = &params.search;
        refresh_context(&mut self.context, position, false);
        let phase = detect_phase(position, &self.context, &params, seat);
        let own_moves = Self::own_moves_played(position, seat);
        let shape = shape_at(s.iteration_shape.as_deref(), own_moves);
        let scaled = f64::max(1.0, jsmath::round(budget as f64 * s.iteration_scale * shape)) as u32;

        // Mac M4 (P-OPEN): the network's top move on the first own moves, before the opening shortcut.
        let net_opening = params.native.as_ref().and_then(|n| n.net.as_ref()).map_or(0.0, |n| n.network_opening_max_own_move);
        if net_opening > 0.0 && (own_moves as f64) < net_opening {
            let (ranked, calls) = self.search.network_move(position, seat);
            if !ranked.is_empty() {
                stats.source = Source::Network;
                stats.net_evaluations += calls;
                let n = ranked.len() as i32;
                return ranked.into_iter().enumerate().map(|(i, (mv, logit))| Ranked { mv, visits: n - i as i32, value: logit as f64 }).collect();
            }
        }

        let heuristic_max = s.opening_heuristic_max_own_move.unwrap_or(0.0);
        if heuristic_max > 0.0 && (own_moves as f64) < heuristic_max {
            let selected = self.heuristic_opening_moves(position, seat, phase, 3);
            if !selected.is_empty() {
                stats.source = Source::Heuristic;
                let n = selected.len() as i32;
                return selected
                    .into_iter()
                    .enumerate()
                    .map(|(i, (mv, score))| Ranked { mv, visits: n - i as i32, value: score })
                    .collect();
            }
        }

        if is_sealed(&self.context.territory, seat) {
            if let Some(plan) = solve_sealed_region(position, seat, &self.context.territory, &params.endgame) {
                if !plan.moves.is_empty() {
                    stats.source = Source::Packer;
                    let n = plan.moves.len() as i32;
                    return plan
                        .moves
                        .iter()
                        .enumerate()
                        .map(|(i, &mv)| Ranked {
                            mv,
                            visits: n - i as i32,
                            value: if i == 0 { plan.score as f64 } else { (plan.score - i as i32) as f64 },
                        })
                        .collect();
                }
            }
        }

        // Hybrid H2b: a network-only move replaces the tree search (the opening shortcut and the packer above
        // are kept as configured): one network call over every legal move, the moves ranked by logit.
        if params.native.as_ref().and_then(|n| n.net.as_ref()).is_some_and(|n| n.network_only) {
            let (ranked, calls) = self.search.network_move(position, seat);
            stats.source = Source::Network;
            stats.net_evaluations += calls;
            let n = ranked.len() as i32;
            return ranked.into_iter().enumerate().map(|(i, (mv, logit))| Ranked { mv, visits: n - i as i32, value: logit as f64 }).collect();
        }

        let candidates = self.search.prepare(position, seat);
        if candidates == 0 {
            return Vec::new();
        }
        while self.search.advance(position, 64, scaled, rng) {}
        let outcome = self.search.result();
        self.last_tree = Some(outcome.iterations);
        stats.iterations += outcome.iterations;
        stats.net_evaluations += self.search.net_evaluations();
        stats.searched = true;
        stats.source = Source::Search;
        let mut ranked = outcome.ranked;

        let offset = s.opening_rank_offset.unwrap_or(0.0) as usize;
        let offset_max = s.opening_rank_offset_max_own_move.unwrap_or(0.0);
        let offset_min = s.opening_rank_offset_min_own_move.unwrap_or(0.0);
        if offset > 0
            && offset_max > 0.0
            && own_moves as f64 >= offset_min
            && (own_moves as f64) < offset_max
            && ranked.len() > offset
        {
            let promoted = ranked.remove(offset);
            ranked.insert(0, promoted);
        }

        if let Some(rule) = s.next_seat_block {
            if (own_moves + 1) as f64 == rule.own_move {
                let moves: Vec<(i32, i32)> = ranked.iter().map(|r| (r.mv, r.visits)).collect();
                if let Some(pick) = next_seat_block_pick(position, seat, &moves, &rule).switch_to {
                    let promoted = ranked.remove(pick);
                    ranked.insert(0, promoted);
                }
            }
        }

        let scale = s.sigmoid_scale;
        ranked
            .into_iter()
            .map(|entry| Ranked {
                mv: entry.mv,
                visits: entry.visits,
                value: if entry.visits > 0 { logit(entry.value) * scale } else { -scale },
            })
            .collect()
    }

    /// P8 diagnostic (read only; call before the next `search`): if the last decision was a tree
    /// search, (visits of the node for `position` in that tree, 0 if it has none; that search's
    /// iterations). This is what reusing the subtree at `position` would carry over.
    pub fn reuse_probe(&self, position: &Position) -> Option<(f64, u32)> {
        let iterations = self.last_tree?;
        Some((self.search.node_visits(position).unwrap_or(0.0), iterations))
    }

    /// Diagnostics from the last tree search: per root edge (real visits, AMAF weight), and the
    /// last-good-reply table's (asked, supplied) counts.
    pub fn root_edge_stats(&self) -> Option<Vec<(i32, f64)>> {
        self.last_tree.map(|_| self.search.root_edge_stats())
    }

    /// Hybrid H1 (record format v3): the last tree search's root (None after a non-search decision).
    pub fn root_snapshot(&self) -> Option<crate::search::RootSnapshot> {
        self.last_tree.map(|_| self.search.root_snapshot())
    }

    /// Diagnostics: the shape of the last tree search's tree (None after a non-search decision).
    pub fn tree_shape(&self) -> Option<crate::search::TreeShape> {
        self.last_tree.map(|_| self.search.tree_shape())
    }

    /// Diagnostics (round 8): the last search's mean and largest simulation depth in the tree.
    pub fn depth_stats(&self) -> Option<(f64, u32)> {
        self.last_tree.map(|_| self.search.depth_stats())
    }

    /// Diagnostics (round 8): the last search tree's (nodes, initialised, edges, heap bytes).
    pub fn tree_memory(&self) -> Option<(usize, usize, usize, usize)> {
        self.last_tree.map(|_| self.search.tree_memory())
    }

    /// Diagnostics (high-budget §3): the last search tree's lazy-layout counters (see `V12Search::lazy_stats`).
    pub fn lazy_stats(&self) -> Option<(usize, usize, usize, u64)> {
        self.last_tree.map(|_| self.search.lazy_stats())
    }

    pub fn reply_stats(&mut self) -> Option<(u64, u64)> {
        self.search.reply_stats()
    }

    /// `heuristicOpeningMoves`: the tier-1 ordering's top moves, no tree.
    fn heuristic_opening_moves(&mut self, position: &Position, seat: usize, phase: Phase, top_k: usize) -> Vec<(i32, f64)> {
        let t = placements();
        let mut buffer = new_move_buffer();
        let legal = position.generate_moves(seat, &mut buffer, usize::MAX);
        if legal == 0 {
            return Vec::new();
        }
        let ordering = self.params.ordering.get(phase);
        let key = |m: i32| t.size[m as usize] as f64 * ordering.piece_size - t.centre_distance[m as usize] as f64 * ordering.centre_pull;
        let mut ids: Vec<i32> = buffer[..legal].to_vec();
        // Stable, like V8's TimSort: ties keep generation order.
        ids.sort_by(|&a, &b| key(b).partial_cmp(&key(a)).unwrap_or(std::cmp::Ordering::Equal));
        let kept = (f64::max(self.params.search.root_shortlist * 2.0, 96.0) as usize).min(ids.len());
        let mut moves = ids[..kept].to_vec();
        let mut scores = vec![0.0; kept];
        let split_budget = if self.params.search.interior_split_budget > 0.0 { self.params.search.interior_split_budget as i32 } else { 24 };
        let params = Arc::clone(&self.params);
        self.orderer.score_moves(&params, position, &self.context, seat, &moves, &mut scores, phase, true, split_budget);
        sort_by_score(&mut moves, &mut scores);
        (0..top_k.min(kept)).map(|i| (moves[i], scores[i])).collect()
    }

    /// `rankMovesGreedyV12`: every shortlisted move applied and scored with E_i.
    pub fn rank_greedy(&mut self, position: &mut Position, seat: usize, limit: usize) -> Vec<Ranked> {
        if position.turn != seat {
            position.force_turn(seat);
        }
        let t = placements();
        let mut moves = new_move_buffer();
        let count = position.generate_moves(seat, &mut moves, usize::MAX);
        if count == 0 {
            return Vec::new();
        }
        let params = Arc::clone(&self.params);
        refresh_context(&mut self.context, position, false);
        let phase = detect_phase(position, &self.context, &params, seat);
        let ordering = params.ordering.get(phase);
        let mut scores: Vec<f64> = moves[..count]
            .iter()
            .map(|&m| t.size[m as usize] as f64 * ordering.piece_size - t.centre_distance[m as usize] as f64 * ordering.centre_pull)
            .collect();
        sort_by_score(&mut moves[..count], &mut scores);
        let shortlist = count.min(limit);
        let mut scratch = EvalContext::new(params.fractional_territory_ties);
        let before = evaluate(&mut self.context, position, &params, phase)[seat];
        let mut ranked: Vec<Ranked> = (0..shortlist)
            .map(|i| {
                let value = self.orderer.deep_score(&params, position, &mut scratch, seat, moves[i], phase, before);
                Ranked { mv: moves[i], visits: 1, value }
            })
            .collect();
        ranked.sort_by(|a, b| b.value.partial_cmp(&a.value).unwrap_or(std::cmp::Ordering::Equal));
        ranked
    }
}

fn logit(p: f64) -> f64 {
    let clamped = f64::min(1.0 - 1e-6, f64::max(1e-6, p));
    jsmath::log(clamped / (1.0 - clamped))
}

pub fn shape_at(shape: Option<&[f64]>, own_moves: i32) -> f64 {
    match shape {
        Some(shape) if !shape.is_empty() => {
            let index = (own_moves.max(0) as usize).min(shape.len() - 1);
            let value = shape[index];
            if value.is_finite() && value > 0.0 { value } else { 1.0 }
        }
        _ => 1.0,
    }
}
