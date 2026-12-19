//! v5.6 M11: Pentobi's choice at Blokee's archived decisions, as a reference independent of v5.5e-pro.
//!
//! Usage: m11_pentobi <pentobi-gtp> <book|-> <level> <processes> <moves.jsonl> <trace.jsonl> <seed-lo> <seed-hi> <out.jsonl>
//!
//! For every game with seed in [seed-lo, seed-hi), replays the archived moves into one `pentobi-gtp` process
//! (`--level`, `--threads 1`, `--seed` = game seed + 100·lone, book if given) and, at each Blokee decision that the
//! M9 trace searched (non-empty snaps), asks `reg_genmove` for Pentobi's move without playing it, then plays the
//! archived move. One JSON line per labelled decision: seed, lone, ply, own, pentobi (Blokee placement id), ms.
//! Games already in out.jsonl (complete: all their keys present) are skipped, so a stopped run can resume.

use blokee::game::GameState;
use blokee::gtp::{Gtp, Mapping};
use blokee::placements::PIECE_COUNT;
use blokee::position::{SEAT_COLORS, SEAT_COUNT};
use std::collections::{HashMap, HashSet};
use std::io::Write;
use std::sync::Mutex;
use std::sync::atomic::{AtomicUsize, Ordering};

type Key = (u64, String, usize);

fn main() {
    let argv: Vec<String> = std::env::args().collect();
    if argv.len() != 10 {
        panic!("usage: m11_pentobi <pentobi-gtp> <book|-> <level> <processes> <moves.jsonl> <trace.jsonl> <seed-lo> <seed-hi> <out.jsonl>");
    }
    let (program, book, level) = (argv[1].clone(), argv[2].clone(), argv[3].clone());
    let processes: usize = argv[4].parse().unwrap();
    // Env M11_PENTOBI_SEED_OFFSET (default 0) shifts Pentobi's seed, for a second label of the same positions.
    let seed_offset: u64 = std::env::var("M11_PENTOBI_SEED_OFFSET").ok().map_or(0, |v| v.parse().unwrap());
    let (lo, hi): (u64, u64) = (argv[7].parse().unwrap(), argv[8].parse().unwrap());

    let mut wanted: HashSet<Key> = HashSet::new();
    for l in std::fs::read_to_string(&argv[6]).unwrap().lines().filter(|l| !l.trim().is_empty()) {
        let v: serde_json::Value = serde_json::from_str(l).unwrap();
        if v["snaps"].as_array().is_some_and(|s| !s.is_empty()) {
            wanted.insert((v["seed"].as_u64().unwrap(), v["lone"].as_str().unwrap().to_string(), v["ply"].as_u64().unwrap() as usize));
        }
    }
    let mut have: HashSet<Key> = HashSet::new();
    if let Ok(text) = std::fs::read_to_string(&argv[9]) {
        for l in text.lines().filter(|l| !l.trim().is_empty()) {
            if let Ok(v) = serde_json::from_str::<serde_json::Value>(l) {
                have.insert((v["seed"].as_u64().unwrap(), v["lone"].as_str().unwrap().to_string(), v["ply"].as_u64().unwrap() as usize));
            }
        }
    }

    let mut games = Vec::new();
    for l in std::fs::read_to_string(&argv[5]).unwrap().lines().filter(|l| !l.trim().is_empty()) {
        let v: serde_json::Value = serde_json::from_str(l).unwrap();
        let seed = v["seed"].as_u64().unwrap();
        if seed < lo || seed >= hi {
            continue;
        }
        let lone = v["seat"].as_str().unwrap().to_string();
        let keys: Vec<&Key> = wanted.iter().filter(|k| k.0 == seed && k.1 == lone).collect();
        if !keys.is_empty() && keys.iter().all(|k| have.contains(*k)) {
            continue;
        }
        let engines: [String; SEAT_COUNT] = std::array::from_fn(|s| v["engines"][s].as_str().unwrap().to_string());
        let moves: Vec<i32> = v["moves"].as_array().unwrap().iter().map(|m| m.as_i64().unwrap() as i32).collect();
        games.push((seed, lone, engines, moves));
    }
    games.sort_by(|a, b| (a.0, &a.1).cmp(&(b.0, &b.1)));
    let total = games.len();
    eprintln!("m11_pentobi: {total} games to label (level {level}, {processes} processes)");
    let next = AtomicUsize::new(0);
    let done = AtomicUsize::new(0);
    let out = Mutex::new(std::fs::OpenOptions::new().create(true).append(true).open(&argv[9]).unwrap());
    let t0 = std::time::Instant::now();
    let wanted = &wanted;
    std::thread::scope(|scope| {
        for _ in 0..processes {
            scope.spawn(|| loop {
                let gi = next.fetch_add(1, Ordering::Relaxed);
                if gi >= games.len() {
                    break;
                }
                let (seed, lone_name, engines, moves) = &games[gi];
                let lone = SEAT_COLORS.iter().position(|c| c == lone_name).unwrap();
                let mut args = vec!["--game".into(), "classic".into(), "--level".into(), level.clone(), "--threads".into(), "1".into(),
                    "--seed".into(), (seed + 100 * lone as u64 + seed_offset).to_string(), "--quiet".into(), "--noresign".into()];
                if book == "-" { args.push("--nobook".into()) } else { args.push("--book".into()); args.push(book.clone()) }
                let mut gtp = Gtp::spawn(&program, &args).unwrap();
                let (map, _) = Mapping::discover(&mut gtp).unwrap();
                gtp.command("clear_board").unwrap();
                let mut state = GameState::new(false);
                let mut lines: HashMap<usize, String> = HashMap::new();
                for (ply, &mv) in moves.iter().enumerate() {
                    let seat = state.turn;
                    if mv < 0 {
                        state.pass();
                        continue;
                    }
                    let colour = map.colour[seat].clone();
                    if engines[seat] == "blokee" && wanted.contains(&(*seed, lone_name.clone(), ply)) {
                        let own = PIECE_COUNT as u32 - state.to_position().hand[seat].count_ones();
                        let t = std::time::Instant::now();
                        let reply = gtp.command(&format!("reg_genmove {colour}")).unwrap();
                        let ms = t.elapsed().as_secs_f64() * 1e3;
                        let pid = map.from_gtp(&reply).unwrap_or(-1);
                        lines.insert(ply, serde_json::json!({"seed": seed, "lone": lone_name, "ply": ply, "own": own,
                            "pentobi": pid, "ms": (ms * 10.0).round() / 10.0}).to_string());
                    }
                    gtp.command(&format!("play {colour} {}", map.to_gtp(mv))).unwrap();
                    state.apply(mv);
                }
                let _ = gtp.command("quit");
                let mut plies: Vec<_> = lines.into_iter().collect();
                plies.sort();
                {
                    let mut o = out.lock().unwrap();
                    for (_, l) in plies {
                        writeln!(o, "{l}").unwrap();
                    }
                    o.flush().unwrap();
                }
                let d = done.fetch_add(1, Ordering::Relaxed) + 1;
                if d % 10 == 0 || d == total {
                    eprintln!("m11_pentobi: {d}/{total} games, {:.0} s", t0.elapsed().as_secs_f64());
                }
            });
        }
    });
}
