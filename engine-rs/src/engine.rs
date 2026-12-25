//! Move selection for one seat (`bitboard/index.ts`): opening shortcut, sealed-region packer,
//! MCTS, and the tree-free greedy ranker. Iteration-budgeted only — the clock path is never
//! deterministic and no measurement in this repo uses it.

use crate::config::{BitboardParams, Phase};
use crate::features::{EvalContext, detect_phase, evaluate, refresh_context};
use crate::jsmath;
use crate::ordering::{MoveOrderer, sort_by_score};
use crate::packer::solve_sealed_region;
use crate::placements::*;
use crate::position::{Position, new_move_buffer};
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
    /// v5.7 opening search: the first own placements to play in the next games, over `search.openingLines`.
    opening_line: Option<Vec<i32>>,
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
            opening_line: None,
            params,
        })
    }

    /// v5.7 opening search: play these placements on the first own moves (any seat) until changed.
    pub fn set_opening_line(&mut self, line: Option<Vec<i32>>) {
        self.opening_line = line;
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

    /// Diagnostic (v5.6 teacher pilot): set the tree up for `seat` at `position` and return the root's
    /// candidate moves and priors, with no iteration. With `native.net` and `rootBlend` 1.0 the priors are
    /// the network's softmax over the root moves. Reads the recent placements set by `set_recent`.
    pub fn root_prior(&mut self, position: &mut Position, seat: usize) -> (Vec<i32>, Vec<f64>) {
        let recent = std::mem::take(&mut self.recent);
        self.search.set_recent(&recent);
        self.last_tree = None;
        if position.turn != seat {
            position.force_turn(seat);
        }
        if self.search.prepare(position, seat) == 0 {
            return (Vec::new(), Vec::new());
        }
        let (moves, priors) = self.search.root_candidates();
        (moves.to_vec(), priors.to_vec())
    }

    /// `searchBestMoveV12` with an iteration budget. Returns the ranked root moves, best first.
    pub fn search(&mut self, position: &mut Position, seat: usize, budget: u32, rng: &mut Rng, stats: &mut MoveStats) -> Vec<Ranked> {
        self.search_observed(position, seat, budget, rng, stats, &[], &mut |_, _, _| {})
    }

    /// v5.6 M9 diagnostics: `search`, except that a tree search runs to each `targets[j]` × the scaled budget in turn
    /// (ascending; may exceed 1) and calls `observe(j, iterations, &result)` there. No iteration depends on the budget
    /// (it only bounds the loop and the early exit), so each snapshot is the search that would have stopped there. With
    /// targets, the run ends at the last target; set `time.earlyExit` false for a full trace. Empty targets = `search`.
    #[allow(clippy::too_many_arguments)]
    pub fn search_observed(
        &mut self,
        position: &mut Position,
        seat: usize,
        budget: u32,
        rng: &mut Rng,
        stats: &mut MoveStats,
        targets: &[f64],
        observe: &mut dyn FnMut(usize, u32, &crate::search::SearchResult),
    ) -> Vec<Ranked> {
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

        // v5.7 fixed opening: exact placements for the first own moves.
        if let Some(&mv) = self.opening_line.as_ref().or(s.opening_lines.as_ref().map(|l| &l[seat])).and_then(|l| l.get(own_moves as usize)) {
            if position.is_legal(seat, mv) {
                stats.source = Source::Heuristic;
                return vec![Ranked { mv, visits: 1, value: 0.0 }];
            }
            eprintln!("openingLines FALLBACK: seat {seat}, own move {}, placement {mv} is not legal", own_moves + 1);
        }

        let heuristic_max = s.opening_heuristic_max_own_move.unwrap_or(0.0);
        if heuristic_max > 0.0 && (own_moves as f64) < heuristic_max {
            let mut selected = self.heuristic_opening_moves(position, seat, phase, 3);
            if !selected.is_empty() {
                // v5.6 fixed opening: the table's rank moves to the front, the others keep their order.
                if let Some(row) = s.opening_rank_table.as_ref().and_then(|t| t.get(own_moves as usize)) {
                    let rank = row[seat] as usize;
                    if rank <= selected.len() {
                        let picked = selected.remove(rank - 1);
                        selected.insert(0, picked);
                    } else {
                        eprintln!("openingRankTable FALLBACK: seat {seat}, own move {}, rank {rank} of {} moves", own_moves + 1, selected.len());
                    }
                }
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

        // v6: the network leads the seat's early turns ("glance", "look"), or advises after the search ("advise").
        let early = params.native.as_ref().and_then(|n| n.net.as_ref()).and_then(|n| n.early.as_ref()).filter(|e| (e.from..=e.to).contains(&(own_moves as u32 + 1)));
        if let Some(e) = early.filter(|e| e.mode != "advise") {
            let (ranked, calls) = self.search.early_move(position, seat, e, None);
            stats.source = Source::Network;
            stats.net_evaluations += calls;
            let n = ranked.len() as i32;
            return ranked.into_iter().enumerate().map(|(i, (mv, score))| Ranked { mv, visits: n - i as i32, value: score }).collect();
        }

        let candidates = self.search.prepare(position, seat);
        if candidates == 0 {
            return Vec::new();
        }
        let adaptive = params.time.adaptive_stop.as_ref().filter(|_| params.time.early_exit && s.root_policy == "puct");
        if let (true, Some(a)) = (targets.is_empty(), adaptive) {
            // v5.6 M9 adaptive stop: early exit against the cap; lead test at 1/checks steps from minFraction.
            let cap = f64::max(1.0, jsmath::round(scaled as f64 * a.cap)) as u32;
            let mut j = f64::max(1.0, (a.min_fraction * a.checks - 1e-9).ceil());
            'search: loop {
                let target = u32::min(cap, f64::max(1.0, jsmath::round(scaled as f64 * j / a.checks)) as u32);
                while self.search.iteration_count() < target {
                    let chunk = u32::min(64, target - self.search.iteration_count());
                    if !self.search.advance(position, chunk, cap, rng) {
                        break 'search;
                    }
                }
                let it = self.search.iteration_count();
                let (b, s2) = self.search.root_top_two();
                if it >= cap || (b - s2) as f64 / (it as f64).sqrt() >= a.z {
                    break;
                }
                j += 1.0;
            }
        } else if targets.is_empty() {
            while self.search.advance(position, 64, scaled, rng) {}
        } else {
            let mut stuck = false;
            for (j, &f) in targets.iter().enumerate() {
                let target = f64::max(1.0, jsmath::round(scaled as f64 * f)) as u32;
                while !stuck && self.search.iteration_count() < target {
                    let before = self.search.iteration_count();
                    let chunk = u32::min(64, target - before);
                    self.search.advance(position, chunk, target, rng);
                    stuck = self.search.iteration_count() == before;
                }
                observe(j, self.search.iteration_count(), &self.search.result());
            }
        }
        let outcome = self.search.result();
        self.last_tree = Some(outcome.iterations);
        stats.iterations += outcome.iterations;
        stats.net_evaluations += self.search.net_evaluations();
        stats.searched = true;
        stats.source = Source::Search;
        let mut ranked = outcome.ranked;
        if let Some(e) = early {
            let list: Vec<(i32, f64)> = ranked.iter().map(|r| (r.mv, r.visits as f64)).collect();
            let (looked, calls) = self.search.early_move(position, seat, e, Some(&list));
            stats.net_evaluations += calls;
            if let Some(at) = looked.first().and_then(|(mv, _)| ranked.iter().position(|r| r.mv == *mv)) {
                let chosen = ranked.remove(at);
                ranked.insert(0, chosen);
            }
        }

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
