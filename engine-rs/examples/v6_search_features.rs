//! v6 protocol 9 stage A2: what a short v5 search thinks of each candidate, for every decision of a
//! Pentobi seat in ladder games, row-aligned with `n11_features` (same games, decisions and candidate
//! order: `generate_moves`).
//!
//!   cargo run --release --example v6_search_features -- <threads> <config.json> <base-budget> <out-prefix> <moves.jsonl>...
//!
//! Run from the repository root. Files:
//!   <out-prefix>.search.f32  rows × 6 little-endian f32: listed, visited, ln(1 + visits), visits / max visits,
//!                            (value − best visited value) / sigmoidScale (0 if unvisited), top
//!   <out-prefix>.search.csv  one line per decision: file, seed, lone, seat, ply, legal, source, iterations, top_played
//! Rng per decision: stream(seed, 9, ply + 100·lone + 1000·file).

use blokee::config::BitboardParams;
use blokee::engine::{Engine, MoveStats, Source};
use blokee::game::GameState;
use blokee::position::{SEAT_COLORS, SEAT_COUNT, new_move_buffer};
use blokee::rng::Rng;
use blokee::rollout_policy::RolloutPolicy;
use std::collections::HashMap;
use std::io::Write;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};

const NF: usize = 6;

fn stream(seed: u32, purpose: u32, index: u32) -> u32 {
    let mut x = seed ^ purpose.wrapping_mul(0x9e3779b9) ^ index.wrapping_mul(0x85ebca6b);
    x = (x ^ (x >> 16)).wrapping_mul(0x7feb352d);
    x = (x ^ (x >> 15)).wrapping_mul(0x846ca68b);
    x ^ (x >> 16)
}

struct Game {
    file: usize,
    seed: u64,
    lone: String,
    engines: [String; SEAT_COUNT],
    moves: Vec<i32>,
}

fn main() {
    let argv: Vec<String> = std::env::args().collect();
    if argv.len() < 6 {
        panic!("usage: v6_search_features <threads> <config.json> <base-budget> <out-prefix> <moves.jsonl>...");
    }
    let threads: usize = argv[1].parse().unwrap();
    let params: BitboardParams = serde_json::from_str(&std::fs::read_to_string(&argv[2]).unwrap()).unwrap();
    let budget: u32 = argv[3].parse().unwrap();
    let prefix = &argv[4];
    let table = Arc::new(RolloutPolicy::from_file(params.search.playout_table_path.as_ref().unwrap()).unwrap());
    let scale = params.search.sigmoid_scale;
    let mut games = Vec::new();
    for (fi, path) in argv[5..].iter().enumerate() {
        for l in std::fs::read_to_string(path).unwrap().lines().filter(|l| !l.trim().is_empty()) {
            let v: serde_json::Value = serde_json::from_str(l).unwrap();
            let order: Vec<&str> = v["seatOrder"].as_array().unwrap().iter().map(|s| s.as_str().unwrap()).collect();
            assert_eq!(order, SEAT_COLORS.to_vec(), "seat order");
            games.push(Game {
                file: fi,
                seed: v["seed"].as_u64().unwrap(),
                lone: v["seat"].as_str().unwrap().to_string(),
                engines: std::array::from_fn(|s| v["engines"][s].as_str().unwrap().to_string()),
                moves: v["moves"].as_array().unwrap().iter().map(|m| m.as_i64().unwrap() as i32).collect(),
            });
        }
    }
    eprintln!("v6_search_features: {} games, budget {budget} base iterations", games.len());
    let next = AtomicUsize::new(0);
    let results: Mutex<Vec<(usize, Vec<u8>, Vec<String>)>> = Mutex::new(Vec::new());
    std::thread::scope(|scope| {
        for _ in 0..threads {
            scope.spawn(|| {
                let mut engine = Engine::new(params.clone(), Some(Arc::clone(&table))).unwrap();
                let mut buf = new_move_buffer();
                loop {
                    let gi = next.fetch_add(1, Ordering::Relaxed);
                    if gi >= games.len() {
                        break;
                    }
                    let g = &games[gi];
                    let lone = SEAT_COLORS.iter().position(|&c| c == g.lone).unwrap() as u32;
                    let mut rows: Vec<u8> = Vec::new();
                    let mut lines: Vec<String> = Vec::new();
                    let mut state = GameState::new(false);
                    let mut history: Vec<(usize, i32)> = Vec::new();
                    for (ply, &mv) in g.moves.iter().enumerate() {
                        let seat = state.turn;
                        if mv < 0 {
                            state.pass();
                            continue;
                        }
                        if g.engines[seat] == "pentobi" {
                            let mut p = state.to_position();
                            p.force_turn(seat);
                            let n = p.generate_moves(seat, &mut buf, usize::MAX);
                            assert!(buf[..n].contains(&mv), "played move not legal: seed {} ply {ply}", g.seed);
                            let mut stats = MoveStats::default();
                            engine.set_recent(&history);
                            let index = ply as u32 + 100 * lone + 1000 * g.file as u32;
                            let mut rng = Rng::new(stream(g.seed as u32, 9, index));
                            let ranked = engine.search(&mut state.to_position(), seat, budget, &mut rng, &mut stats);
                            let max_visits = ranked.iter().map(|r| r.visits).max().unwrap_or(0).max(1) as f32;
                            let best = ranked.iter().filter(|r| r.visits > 0).map(|r| r.value).fold(f64::NEG_INFINITY, f64::max);
                            let info: HashMap<i32, (usize, i32, f64)> =
                                ranked.iter().enumerate().map(|(i, r)| (r.mv, (i, r.visits, r.value))).collect();
                            for &m in &buf[..n] {
                                let f: [f32; NF] = match info.get(&m) {
                                    Some(&(rank, visits, value)) => {
                                        let visited = visits > 0;
                                        [
                                            1.0,
                                            visited as u8 as f32,
                                            (visits.max(0) as f32).ln_1p(),
                                            visits.max(0) as f32 / max_visits,
                                            if visited { ((value - best) / scale) as f32 } else { 0.0 },
                                            (rank == 0) as u8 as f32,
                                        ]
                                    }
                                    None => [0.0; NF],
                                };
                                for x in f {
                                    rows.extend_from_slice(&x.to_le_bytes());
                                }
                            }
                            let source = match stats.source {
                                Source::Search => "search",
                                Source::Heuristic => "heuristic",
                                Source::Packer => "packer",
                                _ => "other",
                            };
                            let top = ranked.first().map(|r| r.mv == mv).unwrap_or(false);
                            lines.push(format!(
                                "{},{},{},{seat},{ply},{n},{source},{},{}",
                                g.file, g.seed, g.lone, stats.iterations, top as u8
                            ));
                        }
                        state.apply(mv);
                        history.push((seat, mv));
                    }
                    let mut r = results.lock().unwrap();
                    r.push((gi, rows, lines));
                    if r.len() % 100 == 0 {
                        eprintln!("v6_search_features: {}/{} games", r.len(), games.len());
                    }
                }
            });
        }
    });
    let mut results = results.into_inner().unwrap();
    results.sort_by_key(|r| r.0);
    let mut bw = std::io::BufWriter::new(std::fs::File::create(format!("{prefix}.search.f32")).unwrap());
    let mut cw = std::io::BufWriter::new(std::fs::File::create(format!("{prefix}.search.csv")).unwrap());
    writeln!(cw, "file,seed,lone,seat,ply,legal,source,iterations,top_played").unwrap();
    let mut decisions = 0usize;
    for (_, rows, lines) in results {
        for line in lines {
            writeln!(cw, "{line}").unwrap();
            decisions += 1;
        }
        bw.write_all(&rows).unwrap();
    }
    eprintln!("v6_search_features: {decisions} decisions; wrote {prefix}.search.f32/.csv");
}
