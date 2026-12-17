//! v6 protocol 10 stage B: planning at an archived decision of a mixed L1/L4/L7 game (docs/V6_OPPONENT_REPLAY.md).
//!
//!   v6_stage_b_plan <threads> <models.json> <games.moves.jsonl> <games.txt> <own-move> <history-moves>
//!                   <candidates> <draws> <budget> <out.jsonl>
//!
//! `<games.txt>`: one "seed seat" line per archived game (seat = the moves log's display seat). For each game the
//! decision is the Blokee seat's own move `<own-move>` (0-based; 5 = its sixth move), at the archived position.
//!
//! - **Evidence:** for each opponent seat (turn order) and level model (L1, L4, L7 of that seat's colour, from
//!   `ml/v6_stage_b_models.py`), the summed log probability of its first `<history-moves>` placements.
//! - **Candidates:** the top `<candidates>` moves of a `configs/v5.2.json` search at `<budget>` (the archived
//!   Blokee's own config and budget), rng `stream(seed, 21, blokee seat)`.
//! - **Simulations:** every candidate under each of the six assignments of the three level models to the three
//!   opponent seats (`PERMS`, opponent seats in turn order), `<draws>` continuations each, the Blokee seat playing
//!   v5.2's own prior model. Draw r uses the uniform stream `stream(seed, 22, r + 1000 · blokee seat)` for every
//!   candidate and assignment (common random numbers). Margin = own score − mean of the other three.
//!
//! Writes one JSON line per game: the mean margin `[candidate][assignment]` over all draws and over the even and
//! odd draws (planning stability), the evidence, the true assignment and timings. Planners are applied by the
//! Python driver (`ml/v6_stage_b.py`).
use blokee::config::BitboardParams;
use blokee::engine::{Engine, MoveStats};
use blokee::feature_prior::{PriorContext, PriorModel};
use blokee::game::{GameState, recent_placements};
use blokee::ordering::softmax_priors;
use blokee::position::new_move_buffer;
use blokee::rng::Rng;
use serde_json::{Value, json};
use std::io::Write;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};
use std::time::Instant;

const LEVELS: [u64; 3] = [1, 4, 7];
const PERMS: [[usize; 3]; 6] = [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]];
const CONFIG: &str = "engine-rs/configs/v5.2.json";
const DISPLAY: [&str; 4] = ["blue", "yellow", "purple", "green"];

fn stream(seed: u32, purpose: u32, index: u32) -> u32 {
    let mut x = seed ^ purpose.wrapping_mul(0x9e3779b9) ^ index.wrapping_mul(0x85ebca6b);
    x = (x ^ (x >> 16)).wrapping_mul(0x7feb352d);
    x = (x ^ (x >> 15)).wrapping_mul(0x846ca68b);
    x ^ (x >> 16)
}

struct Scorer {
    moves: Vec<i32>,
    scores: Vec<f64>,
    probs: Vec<f64>,
}

impl Scorer {
    fn new() -> Self {
        let moves = new_move_buffer();
        Scorer { scores: vec![0.0; moves.len()], probs: vec![0.0; moves.len()], moves }
    }

    /// Softmax over the legal moves of the seat to move; returns the legal count (0 = pass).
    fn probabilities(&mut self, state: &GameState, history: &[i32], model: &PriorModel) -> usize {
        let seat = state.turn;
        let n = state.board.generate_moves(seat, &mut self.moves, usize::MAX);
        if n == 0 {
            return 0;
        }
        let ctx = PriorContext::new(&state.board, seat, &recent_placements(history));
        model.score(&ctx, &self.moves[..n], &mut self.scores[..n]);
        softmax_priors(&self.scores[..n], 1.0, &mut self.probs[..n]);
        n
    }

    fn sample(&mut self, state: &GameState, history: &[i32], model: &PriorModel, uniform: f64) -> i32 {
        let n = self.probabilities(state, history, model);
        if n == 0 {
            return -1;
        }
        let mut remaining = uniform;
        for k in 0..n {
            remaining -= self.probs[k];
            if remaining <= 0.0 {
                return self.moves[k];
            }
        }
        self.moves[n - 1]
    }
}

fn play(state: &mut GameState, history: &mut Vec<i32>, mv: i32) {
    if mv < 0 { state.pass() } else { state.apply(mv) }
    history.push(mv);
}

/// One continuation after the forced candidate; a uniform is consumed on every ply, passes included.
fn finish(scorer: &mut Scorer, root: &GameState, prefix: &[i32], mv: i32, seat_models: &[&PriorModel; 4], seed: u32) -> f64 {
    let mut rng = Rng::new(seed);
    let mut state = root.clone();
    let mut history = prefix.to_vec();
    play(&mut state, &mut history, mv);
    while !state.finished {
        let u = rng.next_f64();
        let mv = scorer.sample(&state, &history, seat_models[state.turn], u);
        play(&mut state, &mut history, mv);
    }
    let s = state.scores();
    (4.0 * s[root.turn] - s.iter().sum::<f64>()) / 3.0
}

struct Game {
    seed: u32,
    seat: String,
    engines: Vec<String>,
    levels: Vec<u64>,
    moves: Vec<i32>,
}

fn plan(game: &Game, models: &[PriorModel], own_prior: &PriorModel, engine: &mut Engine, scorer: &mut Scorer, a: &Args) -> Value {
    let started = Instant::now();
    let hero = game.engines.iter().position(|e| e == "blokee").expect("one Blokee seat");
    let opps: Vec<usize> = (0..4).filter(|&s| s != hero).collect();
    // Walk to the decision, collecting the evidence on the way.
    let mut state = GameState::new(false);
    let mut own = 0usize;
    let mut seen = [0usize; 4];
    let mut evidence = [[0.0f64; 3]; 3];
    let mut ply = None;
    for (t, &mv) in game.moves.iter().enumerate() {
        let seat = state.turn;
        if seat == hero && mv >= 0 {
            if own == a.own_move {
                ply = Some(t);
                break;
            }
            own += 1;
        }
        if seat != hero && mv >= 0 && seen[seat] < a.history {
            let k = opps.iter().position(|&s| s == seat).unwrap();
            for li in 0..3 {
                let n = scorer.probabilities(&state, &game.moves[..t], &models[li * 4 + seat]);
                let i = scorer.moves[..n].iter().position(|&m| m == mv).expect("archived move is legal");
                evidence[k][li] += scorer.probs[i].ln();
            }
            seen[seat] += 1;
        }
        if mv < 0 { state.pass() } else { state.apply(mv) }
    }
    let Some(ply) = ply else {
        return json!({"seed": game.seed, "seat": game.seat, "skipped": "decision not reached"});
    };
    let prefix = &game.moves[..ply];
    let short: Vec<usize> = opps.iter().copied().filter(|&s| seen[s] < a.history).collect();
    // True assignment: the permutation index with LEVELS[perm[k]] = level of opponent k.
    let truth: Vec<usize> = opps.iter().map(|&s| LEVELS.iter().position(|&l| l == game.levels[s]).unwrap()).collect();
    let true_perm = PERMS.iter().position(|p| p.iter().zip(&truth).all(|(x, y)| x == y)).unwrap();
    // Candidates.
    engine.set_recent(&recent_placements(prefix));
    let ranked = engine.search(&mut state.to_position(), hero, a.budget, &mut Rng::new(stream(game.seed, 21, hero as u32)), &mut MoveStats::default());
    let candidates: Vec<i32> = ranked.iter().take(a.candidates).map(|r| r.mv).collect();
    let visits: Vec<i32> = ranked.iter().take(a.candidates).map(|r| r.visits).collect();
    let search_ms = started.elapsed().as_secs_f64() * 1000.0;
    // Simulations.
    let kc = candidates.len();
    let mut sum = vec![[0.0f64; 6]; kc];
    let mut half = [vec![[0.0f64; 6]; kc], vec![[0.0f64; 6]; kc]];
    if kc > 1 {
        for r in 0..a.draws {
            let seed = stream(game.seed, 22, r + 1000 * hero as u32);
            for (j, perm) in PERMS.iter().enumerate() {
                let mut seat_models: [&PriorModel; 4] = [own_prior; 4];
                for (k, &s) in opps.iter().enumerate() {
                    seat_models[s] = &models[perm[k] * 4 + s];
                }
                for (c, &mv) in candidates.iter().enumerate() {
                    let m = finish(scorer, &state, prefix, mv, &seat_models, seed);
                    sum[c][j] += m;
                    half[(r % 2) as usize][c][j] += m;
                }
            }
        }
    }
    let scale = |v: &Vec<[f64; 6]>, n: f64| -> Vec<Vec<f64>> { v.iter().map(|row| row.iter().map(|x| x / n).collect()).collect() };
    let d = a.draws as f64;
    let archived = game.moves[ply];
    json!({
        "seed": game.seed, "seat": game.seat, "hero": hero, "ply": ply, "own_move": a.own_move,
        "opponents": opps, "levels": game.levels, "true_perm": true_perm,
        "evidence": evidence, "history_moves": a.history, "short_history": short,
        "candidates": candidates, "visits": visits, "archived_move": archived,
        "archived_in_candidates": candidates.contains(&archived),
        "draws": a.draws, "margin": scale(&sum, d),
        "margin_even": scale(&half[0], (a.draws as f64 / 2.0).ceil()), "margin_odd": scale(&half[1], (a.draws as f64 / 2.0).floor().max(1.0)),
        "search_ms": search_ms, "seconds": started.elapsed().as_secs_f64(),
    })
}

struct Args {
    own_move: usize,
    history: usize,
    candidates: usize,
    draws: u32,
    budget: u32,
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let argv: Vec<String> = std::env::args().collect();
    if argv.len() != 11 {
        return Err("usage: v6_stage_b_plan <threads> <models.json> <games.moves.jsonl> <games.txt> <own-move> <history-moves> <candidates> <draws> <budget> <out.jsonl>".into());
    }
    let threads: usize = argv[1].parse()?;
    let models: Vec<PriorModel> = serde_json::from_str(&std::fs::read_to_string(&argv[2])?)?;
    assert_eq!(models.len(), 12, "12 level models (3 levels x 4 colours)");
    for m in &models {
        m.check()?;
    }
    let wanted: Vec<(u32, String)> = std::fs::read_to_string(&argv[4])?
        .lines()
        .filter(|l| !l.trim().is_empty())
        .map(|l| {
            let mut it = l.split_whitespace();
            (it.next().unwrap().parse().unwrap(), it.next().unwrap().to_string())
        })
        .collect();
    let mut by_key = std::collections::HashMap::new();
    for line in std::fs::read_to_string(&argv[3])?.lines().filter(|l| !l.trim().is_empty()) {
        let v: Value = serde_json::from_str(line)?;
        let g = Game {
            seed: v["seed"].as_u64().unwrap() as u32,
            seat: v["seat"].as_str().unwrap().to_string(),
            engines: v["engines"].as_array().unwrap().iter().map(|e| e.as_str().unwrap().to_string()).collect(),
            levels: v["levels"].as_array().unwrap().iter().map(|e| e.as_u64().unwrap()).collect(),
            moves: v["moves"].as_array().unwrap().iter().map(|m| m.as_i64().unwrap() as i32).collect(),
        };
        assert!(DISPLAY.contains(&g.seat.as_str()));
        by_key.insert((g.seed, g.seat.clone()), g);
    }
    let games: Vec<&Game> = wanted.iter().map(|k| by_key.get(k).unwrap_or_else(|| panic!("game {k:?} not in the moves log"))).collect();
    let a = Args {
        own_move: argv[5].parse()?,
        history: argv[6].parse()?,
        candidates: argv[7].parse()?,
        draws: argv[8].parse()?,
        budget: argv[9].parse()?,
    };
    let params: BitboardParams = serde_json::from_str(&std::fs::read_to_string(CONFIG)?)?;
    let table = match (&params.search.playout_policy[..], &params.search.playout_table_path) {
        ("table", Some(p)) => Some(Arc::new(blokee::rollout_policy::RolloutPolicy::from_file(p)?)),
        _ => None,
    };
    let own_prior = params.native.as_ref().unwrap().candidates.as_ref().unwrap().model.clone().expect("v5.2 has a prior model");
    own_prior.check()?;
    let out = Arc::new(Mutex::new(std::fs::File::create(&argv[10])?));
    let next = AtomicUsize::new(0);
    let started = Instant::now();
    std::thread::scope(|scope| {
        for _ in 0..threads {
            scope.spawn(|| {
                let mut engine = Engine::new(params.clone(), table.clone()).unwrap();
                let mut scorer = Scorer::new();
                loop {
                    let i = next.fetch_add(1, Ordering::Relaxed);
                    if i >= games.len() {
                        break;
                    }
                    let row = plan(games[i], &models, &own_prior, &mut engine, &mut scorer, &a);
                    writeln!(out.lock().unwrap(), "{row}").unwrap();
                    eprintln!("plan {}/{}: seed {} seat {} {:.1}s (elapsed {:.1} min)", i + 1, games.len(), games[i].seed, games[i].seat,
                        row["seconds"].as_f64().unwrap_or(0.0), started.elapsed().as_secs_f64() / 60.0);
                }
            });
        }
    });
    Ok(())
}
