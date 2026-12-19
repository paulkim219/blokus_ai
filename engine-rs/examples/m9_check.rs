//! v5.6 M9: run two configs' normal searches at Blokee's archived positions (same rng as m9_trace) and record each
//! one's move, iterations and wall time, to check an engine rule against its offline simulation and to measure time.
//!
//! Usage: m9_check <threads> <config-a.json> <config-b.json> <moves.jsonl> <seed-lo> <seed-hi> <out.jsonl>
//! One JSON line per searched Blokee decision: seed, lone, ply, own, a: [move, iterations, ms], b: [...].
//! The two searches of a decision run back to back on the same thread, alternating which goes first.
//! Env M9_B_PURPOSE gives b its own rng stream (default 31, shared with a).

use blokee::config::BitboardParams;
use blokee::engine::{Engine, MoveStats};
use blokee::game::GameState;
use blokee::placements::PIECE_COUNT;
use blokee::position::{SEAT_COLORS, SEAT_COUNT};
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

fn main() {
    let argv: Vec<String> = std::env::args().collect();
    if argv.len() != 8 {
        panic!("usage: m9_check <threads> <config-a.json> <config-b.json> <moves.jsonl> <seed-lo> <seed-hi> <out.jsonl>");
    }
    let threads: usize = argv[1].parse().unwrap();
    // M11: M9_B_PURPOSE gives config b its own rng stream (default 31, the same as a and m9_trace).
    let b_purpose: u32 = std::env::var("M9_B_PURPOSE").ok().map_or(31, |v| v.parse().unwrap());
    let load = |p: &str| -> BitboardParams { serde_json::from_str(&std::fs::read_to_string(p).unwrap()).unwrap() };
    let (pa, pb) = (load(&argv[2]), load(&argv[3]));
    let (lo, hi): (u64, u64) = (argv[5].parse().unwrap(), argv[6].parse().unwrap());
    let table = pa.search.playout_table_path.as_ref().map(|p| Arc::new(RolloutPolicy::from_file(p).unwrap()));
    let mut games = Vec::new();
    for l in std::fs::read_to_string(&argv[4]).unwrap().lines().filter(|l| !l.trim().is_empty()) {
        let v: serde_json::Value = serde_json::from_str(l).unwrap();
        let seed = v["seed"].as_u64().unwrap();
        if seed < lo || seed >= hi {
            continue;
        }
        let engines: [String; SEAT_COUNT] = std::array::from_fn(|s| v["engines"][s].as_str().unwrap().to_string());
        let moves: Vec<i32> = v["moves"].as_array().unwrap().iter().map(|m| m.as_i64().unwrap() as i32).collect();
        games.push((seed, v["seat"].as_str().unwrap().to_string(), engines, moves));
    }
    games.sort_by(|a, b| (a.0, &a.1).cmp(&(b.0, &b.1)));
    eprintln!("m9_check: {} games", games.len());
    let next = AtomicUsize::new(0);
    let done = AtomicUsize::new(0);
    let out = Mutex::new(std::io::BufWriter::new(std::fs::File::create(&argv[7]).unwrap()));
    let t0 = std::time::Instant::now();
    std::thread::scope(|scope| {
        for _ in 0..threads {
            scope.spawn(|| {
                let mut ea = Engine::new(pa.clone(), table.clone()).unwrap();
                let mut eb = Engine::new(pb.clone(), table.clone()).unwrap();
                loop {
                    let gi = next.fetch_add(1, Ordering::Relaxed);
                    if gi >= games.len() {
                        break;
                    }
                    let (seed, lone_name, engines, moves) = &games[gi];
                    let lone = SEAT_COLORS.iter().position(|c| c == lone_name).unwrap();
                    let mut state = GameState::new(false);
                    let mut history: Vec<(usize, i32)> = Vec::new();
                    let mut lines = Vec::new();
                    for (ply, &mv) in moves.iter().enumerate() {
                        let seat = state.turn;
                        if mv < 0 {
                            state.pass();
                            continue;
                        }
                        if engines[seat] == "blokee" {
                            let p = state.to_position();
                            let own = PIECE_COUNT as u32 - p.hand[seat].count_ones();
                            let rng_a = stream(*seed as u32, 31, ply as u32 + 100 * lone as u32);
                            let rng_b = stream(*seed as u32, b_purpose, ply as u32 + 100 * lone as u32);
                            let run = |e: &mut Engine, rng_seed: u32| {
                                let mut st = MoveStats::default();
                                e.set_recent(&history);
                                let mut rng = Rng::new(rng_seed);
                                let t = std::time::Instant::now();
                                let r = e.search(&mut state.to_position(), seat, 300, &mut rng, &mut st);
                                let ms = t.elapsed().as_secs_f64() * 1e3;
                                (st.searched, serde_json::json!([r.first().map_or(-1, |x| x.mv), st.iterations, (ms * 100.0).round() / 100.0]))
                            };
                            let (sa, ra, rb) = if ply % 2 == 0 {
                                let (sa, ra) = run(&mut ea, rng_a);
                                let (_, rb) = run(&mut eb, rng_b);
                                (sa, ra, rb)
                            } else {
                                let (_, rb) = run(&mut eb, rng_b);
                                let (sa, ra) = run(&mut ea, rng_a);
                                (sa, ra, rb)
                            };
                            if sa {
                                lines.push(serde_json::json!({"seed": seed, "lone": lone_name, "ply": ply, "own": own, "a": ra, "b": rb}));
                            }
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
                        eprintln!("m9_check: {d}/{} games, {:.0} s", games.len(), t0.elapsed().as_secs_f64());
                    }
                }
            });
        }
    });
}
