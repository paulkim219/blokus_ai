//! v5.6 M9 stage A: search-budget traces at Blokee's archived positions.
//!
//! Usage: m9_trace <threads> <config.json> <moves.jsonl> <seed-lo> <seed-hi> <identity-every> <out.jsonl>
//!
//! For every Blokee decision in the games with seed in [seed-lo, seed-hi), replays the position and runs the config's
//! search once with `time.earlyExit` off, recording the root at TARGETS × the config's scaled budget (1/32 steps to 2×,
//! then 3×, 4×, 6×, 8×). Iterations do not depend on the budget, so each snapshot equals a search stopped there.
//! Every `identity-every`-th searched decision (0 = never) is also searched normally (early exit as configured) with the
//! same rng; its move is written as `normal`, to compare with the 1× snapshot.
//! Rng per decision: stream(seed, 31, ply + 100·lone); env M9_PURPOSE replaces 31.
//!
//! One JSON line per Blokee decision: seed, lone, ply, own (pieces the seat had placed), legal, source, played (the
//! archived move), normal, scaled (iterations at 1×), snaps: [[iterations, leader, leader visits, leader value,
//! leader prior, second, second visits, second value, top raw visits, second raw visits, opened children], ...]
//! (leader/second in the search's decision order; values = root seat's mean value in [0, 1]).

use blokee::config::BitboardParams;
use blokee::engine::{Engine, MoveStats, Source};
use blokee::game::GameState;
use blokee::placements::PIECE_COUNT;
use blokee::position::{SEAT_COLORS, SEAT_COUNT, new_move_buffer};
use blokee::rng::Rng;
use blokee::rollout_policy::RolloutPolicy;
use std::io::Write;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};

fn stream(seed: u32, purpose: u32, index: u32) -> u32 {
    let mut x = seed ^ purpose.wrapping_mul(0x9e3779b9) ^ index.wrapping_mul(0x85ebca6b);
    x = (x ^ (x >> 16)).wrapping_mul(0x7feb352d);
    x = (x ^ (x >> 15)).wrapping_mul(0x846ca68b);
    x ^ (x >> 16)
}

struct Game {
    seed: u64,
    lone: String,
    engines: [String; SEAT_COUNT],
    moves: Vec<i32>,
}

fn main() {
    let argv: Vec<String> = std::env::args().collect();
    if argv.len() != 8 {
        panic!("usage: m9_trace <threads> <config.json> <moves.jsonl> <seed-lo> <seed-hi> <identity-every> <out.jsonl>");
    }
    let threads: usize = argv[1].parse().unwrap();
    // M11: M9_PURPOSE picks another rng stream (default 31), for a reference independent of the 31-stream searches.
    let purpose: u32 = std::env::var("M9_PURPOSE").ok().map_or(31, |v| v.parse().unwrap());
    let params: BitboardParams = serde_json::from_str(&std::fs::read_to_string(&argv[2]).unwrap()).unwrap();
    let (lo, hi): (u64, u64) = (argv[4].parse().unwrap(), argv[5].parse().unwrap());
    let identity_every: usize = argv[6].parse().unwrap();
    let mut traced = params.clone();
    traced.time.early_exit = false;
    let table = params.search.playout_table_path.as_ref().map(|p| Arc::new(RolloutPolicy::from_file(p).unwrap()));
    let mut targets: Vec<f64> = (1..=64).map(|j| j as f64 / 32.0).collect();
    targets.extend([3.0, 4.0, 6.0, 8.0]);

    let mut games = Vec::new();
    for l in std::fs::read_to_string(&argv[3]).unwrap().lines().filter(|l| !l.trim().is_empty()) {
        let v: serde_json::Value = serde_json::from_str(l).unwrap();
        let seed = v["seed"].as_u64().unwrap();
        if seed < lo || seed >= hi {
            continue;
        }
        let order: Vec<&str> = v["seatOrder"].as_array().unwrap().iter().map(|s| s.as_str().unwrap()).collect();
        assert_eq!(order, SEAT_COLORS.to_vec(), "seat order");
        games.push(Game {
            seed,
            lone: v["seat"].as_str().unwrap().to_string(),
            engines: std::array::from_fn(|s| v["engines"][s].as_str().unwrap().to_string()),
            moves: v["moves"].as_array().unwrap().iter().map(|m| m.as_i64().unwrap() as i32).collect(),
        });
    }
    games.sort_by(|a, b| (a.seed, &a.lone).cmp(&(b.seed, &b.lone)));
    eprintln!("m9_trace: {} games, {} targets up to {}x", games.len(), targets.len(), targets.last().unwrap());
    let next = AtomicUsize::new(0);
    let searched = AtomicUsize::new(0);
    let out = Mutex::new(std::io::BufWriter::new(std::fs::File::create(&argv[7]).unwrap()));
    let done = AtomicUsize::new(0);
    let t0 = std::time::Instant::now();
    std::thread::scope(|scope| {
        for _ in 0..threads {
            scope.spawn(|| {
                let mut engine = Engine::new(traced.clone(), table.clone()).unwrap();
                let mut normal_engine = Engine::new(params.clone(), table.clone()).unwrap();
                let mut buf = new_move_buffer();
                loop {
                    let gi = next.fetch_add(1, Ordering::Relaxed);
                    if gi >= games.len() {
                        break;
                    }
                    let g = &games[gi];
                    let lone = SEAT_COLORS.iter().position(|&c| c == g.lone).unwrap();
                    let mut lines = Vec::new();
                    let mut state = GameState::new(false);
                    let mut history: Vec<(usize, i32)> = Vec::new();
                    for (ply, &mv) in g.moves.iter().enumerate() {
                        let seat = state.turn;
                        if mv < 0 {
                            state.pass();
                            continue;
                        }
                        if g.engines[seat] == "blokee" {
                            assert_eq!(seat, lone);
                            let mut p = state.to_position();
                            p.force_turn(seat);
                            let legal = p.generate_moves(seat, &mut buf, usize::MAX);
                            assert!(buf[..legal].contains(&mv), "played move not legal: seed {} ply {ply}", g.seed);
                            let own = PIECE_COUNT as u32 - p.hand[seat].count_ones();
                            let rng_seed = stream(g.seed as u32, purpose, ply as u32 + 100 * lone as u32);
                            let mut snaps: Vec<serde_json::Value> = Vec::with_capacity(targets.len());
                            let mut stats = MoveStats::default();
                            engine.set_recent(&history);
                            let mut rng = Rng::new(rng_seed);
                            let mut observe = |_j: usize, iterations: u32, r: &blokee::search::SearchResult| {
                                let rk = &r.ranked;
                                let mut raw: Vec<i32> = rk.iter().map(|x| x.visits).collect();
                                raw.sort_unstable_by(|a, b| b.cmp(a));
                                let opened = rk.iter().filter(|x| x.visits > 0).count();
                                let (l, s) = (rk.first(), rk.get(1));
                                snaps.push(serde_json::json!([
                                    iterations,
                                    l.map_or(-1, |x| x.mv),
                                    l.map_or(0, |x| x.visits),
                                    l.map_or(0.0, |x| (x.value * 1e5).round() / 1e5),
                                    l.map_or(0.0, |x| (x.prior * 1e5).round() / 1e5),
                                    s.map_or(-1, |x| x.mv),
                                    s.map_or(0, |x| x.visits),
                                    s.map_or(0.0, |x| (x.value * 1e5).round() / 1e5),
                                    raw.first().copied().unwrap_or(0),
                                    raw.get(1).copied().unwrap_or(0),
                                    opened
                                ]));
                            };
                            let ranked = engine.search_observed(&mut state.to_position(), seat, 300, &mut rng, &mut stats, &targets, &mut observe);
                            let source = match stats.source {
                                Source::Search => "search",
                                Source::Heuristic => "heuristic",
                                Source::Packer => "packer",
                                _ => "other",
                            };
                            let mut normal = serde_json::Value::Null;
                            let mut scaled = serde_json::Value::Null;
                            if stats.searched {
                                let k = searched.fetch_add(1, Ordering::Relaxed);
                                scaled = serde_json::json!(snaps.get(31).map(|s| s[0].clone()));
                                if identity_every > 0 && k % identity_every == 0 {
                                    let mut st = MoveStats::default();
                                    normal_engine.set_recent(&history);
                                    let mut rng2 = Rng::new(rng_seed);
                                    let r2 = normal_engine.search(&mut state.to_position(), seat, 300, &mut rng2, &mut st);
                                    normal = serde_json::json!([r2.first().map_or(-1, |x| x.mv), st.iterations]);
                                }
                            } else {
                                snaps.clear();
                            }
                            lines.push(serde_json::json!({
                                "seed": g.seed, "lone": g.lone, "ply": ply, "own": own, "legal": legal, "source": source,
                                "played": mv, "first": ranked.first().map_or(-1, |x| x.mv), "normal": normal,
                                "scaled": scaled, "snaps": snaps
                            }));
                        }
                        state.apply(mv);
                        history.push((seat, mv));
                    }
                    let mut w = out.lock().unwrap();
                    for l in lines {
                        writeln!(w, "{l}").unwrap();
                    }
                    w.flush().unwrap();
                    let d = done.fetch_add(1, Ordering::Relaxed) + 1;
                    if d % 20 == 0 || d == games.len() {
                        eprintln!("m9_trace: {d}/{} games, {:.0} s", games.len(), t0.elapsed().as_secs_f64());
                    }
                }
            });
        }
    });
}
