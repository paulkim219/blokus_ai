//! M13 branched games for v6's second training. `m13_branches <turbo config> <glance config> <pentobi> <book> <level> <threads> <positions.jsonl> <out.jsonl> <stop unix s>`
//! One line of positions = {"id","moves":[prefix],"seat","seed"}. From each position six different moves are tried: the network's first choice, turbo's choice and
//! four others drawn from the network's first sixteen. After each, one Pentobi process answers for the three rivals (same seed for all six) and turbo plays the
//! seat, up to ply 40 (every seat's tenth turn). The labels are read from the boards later, by the network. Resumable; no new position after the stop time.
use blokee::{config::BitboardParams, engine::{Engine, MoveStats}, game::{GameState, recent_placements}, gtp::*, rng::Rng, rollout_policy::RolloutPolicy};
use serde_json::{Value, json};
use std::{collections::HashSet, io::Write, sync::{Arc, Mutex, atomic::{AtomicUsize, Ordering}}, time::{Instant, SystemTime, UNIX_EPOCH}};

const END: usize = 40;

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let (threads, stop): (usize, u64) = (a[5].parse().unwrap(), a[8].parse().unwrap());
    let load = |p: &str| -> BitboardParams { serde_json::from_str(&std::fs::read_to_string(p).unwrap()).unwrap() };
    let (turbo, glance) = (load(&a[0]), load(&a[1]));
    let table = Arc::new(RolloutPolicy::from_file(turbo.search.playout_table_path.as_ref().unwrap()).unwrap());
    let done: HashSet<String> = std::fs::read_to_string(&a[7]).unwrap_or_default().lines().map(|l| serde_json::from_str::<Value>(l).unwrap()["id"].as_str().unwrap().to_string()).collect();
    let jobs: Vec<Value> = std::fs::read_to_string(&a[6]).unwrap().lines().map(|l| serde_json::from_str(l).unwrap()).filter(|v: &Value| !done.contains(v["id"].as_str().unwrap())).collect();
    let args = |seed: u32| -> Vec<String> { ["--game", "classic", "--level", &a[4], "--seed", &seed.to_string(), "--threads", "1", "--noresign", "--quiet", "--book", &a[3]].map(String::from).to_vec() };
    let map = Mapping::discover(&mut Gtp::spawn(&a[2], &args(1)).unwrap()).unwrap().0;
    let out = Mutex::new(std::fs::OpenOptions::new().create(true).append(true).open(&a[7]).unwrap());
    let (next, count) = (AtomicUsize::new(0), AtomicUsize::new(0));
    let started = Instant::now();
    eprintln!("{} positions ({} already done), level {}, {threads} threads", jobs.len(), done.len(), a[4]);
    std::thread::scope(|scope| {
        for _ in 0..threads {
            scope.spawn(|| {
                let mut us = Engine::new(turbo.clone(), Some(Arc::clone(&table))).unwrap();
                let mut net = Engine::new(glance.clone(), Some(Arc::clone(&table))).unwrap();
                loop {
                    let i = next.fetch_add(1, Ordering::Relaxed);
                    if i >= jobs.len() || SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs() >= stop {
                        break;
                    }
                    let job = &jobs[i];
                    let (prefix, seat): (Vec<i32>, usize) = (serde_json::from_value(job["moves"].clone()).unwrap(), job["seat"].as_u64().unwrap() as usize);
                    let seed = job["seed"].as_u64().unwrap() as u32;
                    let state_of = |moves: &[i32]| {
                        let mut s = GameState::new(false);
                        for &m in moves {
                            if m < 0 { s.pass() } else { s.apply(m) }
                        }
                        s
                    };
                    let start = state_of(&prefix);
                    assert_eq!(start.turn, seat);
                    let ask = |e: &mut Engine, s: &GameState, moves: &[i32], rng: &mut Rng| {
                        let mut p = s.to_position();
                        e.set_recent(&recent_placements(moves));
                        e.search(&mut p, seat, 300, rng, &mut MoveStats::default())
                    };
                    let mut rng = Rng::new(seed);
                    let list: Vec<i32> = ask(&mut net, &start, &prefix, &mut rng).iter().take(16).map(|r| r.mv).collect();
                    let own = ask(&mut us, &start, &prefix, &mut rng)[0].mv;
                    let mut tried = vec![list[0]];
                    if own != list[0] {
                        tried.push(own);
                    }
                    let mut rest: Vec<i32> = list.iter().copied().filter(|m| !tried.contains(m)).collect();
                    while tried.len() < 6 && !rest.is_empty() {
                        tried.push(rest.remove(rng.next_int(rest.len())));
                    }
                    let mut lines = Vec::new();
                    for &mv in &tried {
                        let mut gtp = Gtp::spawn(&a[2], &args(seed)).unwrap();
                        let mut moves = prefix.clone();
                        for (ply, &m) in prefix.iter().enumerate().filter(|(_, m)| **m >= 0) {
                            gtp.command(&format!("play {} {}", map.colour[ply % 4], map.to_gtp(m))).unwrap();
                        }
                        let mut s = start.clone();
                        let mut rng = Rng::new(seed ^ 0x5bd1_e995);
                        let mut first = Some(mv);
                        while moves.len() < END && !s.finished {
                            let turn = s.turn;
                            if !s.has_move(turn) {
                                s.pass();
                                moves.push(-1);
                                continue;
                            }
                            let m = if turn == seat {
                                let m = first.take().unwrap_or_else(|| ask(&mut us, &s, &moves, &mut rng)[0].mv);
                                gtp.command(&format!("play {} {}", map.colour[turn], map.to_gtp(m))).unwrap();
                                m
                            } else {
                                map.from_gtp(gtp.command(&format!("genmove {}", map.colour[turn])).unwrap().trim()).unwrap()
                            };
                            assert!(s.board.is_legal(turn, m));
                            s.apply(m);
                            moves.push(m);
                        }
                        lines.push(json!({"id": job["id"], "seat": seat, "ply": prefix.len(), "rank": list.iter().position(|&m| m == mv), "own": mv == own, "moves": moves}).to_string());
                    }
                    writeln!(out.lock().unwrap(), "{}", lines.join("\n")).unwrap();
                    let n = count.fetch_add(tried.len(), Ordering::Relaxed) + tried.len();
                    if (n / 6) % 200 == 0 {
                        eprintln!("{n} branches, {:.0} an hour", n as f64 / started.elapsed().as_secs_f64() * 3600.0);
                    }
                }
            });
        }
    });
    let n = count.load(Ordering::Relaxed);
    eprintln!("DONE {n} branches, {:.0} an hour", n as f64 / started.elapsed().as_secs_f64() * 3600.0);
}
