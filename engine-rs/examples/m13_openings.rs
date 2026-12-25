//! M13 opening search. `m13_openings <config> <pentobi> <book> <level> <threads> <jobs.jsonl> <out.jsonl> [<stop unix s>]`
//! One line of jobs = {"id","seed","seat","line":[placements]}: the config plays `seat` with that opening line against three
//! Pentobi seats (one process each, seeded per seat as in `blokee-pentobi`). Resumable; no new game starts after the stop time.
use blokee::{config::BitboardParams, engine::Engine, game::GameOptions, gtp::*, rollout_policy::RolloutPolicy};
use serde_json::{Value, json};
use std::{collections::HashSet, io::Write, sync::{Arc, Mutex, atomic::{AtomicUsize, Ordering}}, time::{Instant, SystemTime, UNIX_EPOCH}};

fn per_seat_seed(seed: u32, seat: usize) -> u32 {
    seed ^ 0x9E37_79B9u32.wrapping_mul(seat as u32 + 1)
}

fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect();
    let (level, threads): (u32, usize) = (a[3].parse().unwrap(), a[4].parse().unwrap());
    let stop: u64 = a.get(7).map_or(u64::MAX, |v| v.parse().unwrap());
    let params: BitboardParams = serde_json::from_str(&std::fs::read_to_string(&a[0]).unwrap()).unwrap();
    let table = Arc::new(RolloutPolicy::from_file(params.search.playout_table_path.as_ref().unwrap()).unwrap());
    let key = |v: &Value| (v["id"].as_str().unwrap().to_string(), v["seed"].as_u64().unwrap());
    let done: HashSet<_> = std::fs::read_to_string(&a[6]).unwrap_or_default().lines().map(|l| key(&serde_json::from_str(l).unwrap())).collect();
    let jobs: Vec<Value> = std::fs::read_to_string(&a[5]).unwrap().lines().map(|l| serde_json::from_str(l).unwrap()).filter(|v| !done.contains(&key(v))).collect();
    let out = Mutex::new(std::fs::OpenOptions::new().create(true).append(true).open(&a[6]).unwrap());
    let (next, played, failed) = (AtomicUsize::new(0), AtomicUsize::new(0), AtomicUsize::new(0));
    let map = {
        let mut g = Gtp::spawn(&a[1], &args(&a[2], level, 1)).unwrap();
        Mapping::discover(&mut g).unwrap().0
    };
    let started = Instant::now();
    eprintln!("{} jobs ({} already done), level {level}, {threads} threads", jobs.len(), done.len());
    std::thread::scope(|scope| {
        for _ in 0..threads {
            scope.spawn(|| {
                let mut pool = vec![Engine::new(params.clone(), Some(Arc::clone(&table))).unwrap()];
                loop {
                    let i = next.fetch_add(1, Ordering::Relaxed);
                    if i >= jobs.len() || SystemTime::now().duration_since(UNIX_EPOCH).unwrap().as_secs() >= stop {
                        break;
                    }
                    let job = &jobs[i];
                    let (seed, seat) = (job["seed"].as_u64().unwrap() as u32, job["seat"].as_u64().unwrap() as usize);
                    pool[0].set_opening_line(Some(serde_json::from_value(job["line"].clone()).unwrap()));
                    let mut players = [Player::Gtp; 4];
                    players[seat] = Player::Blokee(0);
                    let mut seat_process = [0usize; 4];
                    let mut gtps = Vec::new();
                    for s in (0..4).filter(|&s| s != seat) {
                        seat_process[s] = gtps.len();
                        gtps.push(Gtp::spawn(&a[1], &args(&a[2], level, per_seat_seed(seed, s))).unwrap());
                    }
                    let options = GameOptions { seed, iteration_budget: Some(300), opening_random_plies: 0, opening_anywhere: false, max_plies: usize::MAX, opening_top_k: 1, opening_fixed_seat: None };
                    match play_bridge_game_multi(&mut pool, players, &options, &mut gtps, seat_process, &map, false) {
                        Ok(r) => {
                            let others = (r.scores.iter().sum::<f64>() - r.scores[seat]) / 3.0;
                            let line = json!({"id": job["id"], "seed": seed, "seat": seat, "points": r.scores[seat] - others, "scores": r.scores,
                                "opening": (0..3).map(|k| r.moves[4 * k + seat]).collect::<Vec<_>>(), "ms": r.move_ms[seat].iter().sum::<f64>().round(), "moves": r.moves});
                            writeln!(out.lock().unwrap(), "{line}").unwrap();
                            let n = played.fetch_add(1, Ordering::Relaxed) + 1;
                            if n % 200 == 0 {
                                let h = started.elapsed().as_secs_f64() / 3600.0;
                                eprintln!("{n} games, {:.0} an hour", n as f64 / h);
                            }
                        }
                        Err(e) => {
                            eprintln!("FAILED {} seed {seed}: {e}", job["id"]);
                            failed.fetch_add(1, Ordering::Relaxed);
                        }
                    }
                }
            });
        }
    });
    eprintln!("played {}, failed {}, {:.0} an hour", played.load(Ordering::Relaxed), failed.load(Ordering::Relaxed), played.load(Ordering::Relaxed) as f64 / started.elapsed().as_secs_f64() * 3600.0);
    if failed.load(Ordering::Relaxed) > 0 {
        std::process::exit(1);
    }
}

fn args(book: &str, level: u32, seed: u32) -> Vec<String> {
    ["--game", "classic", "--level", &level.to_string(), "--seed", &seed.to_string(), "--threads", "1", "--noresign", "--quiet", "--book", book].map(String::from).to_vec()
}
