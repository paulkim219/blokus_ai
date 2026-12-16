//! M4B probe (research_paper/v5_move4_block_preregistered.md): for each recorded game, replay to the Blokee
//! seat's fourth own move, re-run that search exactly as the harness did (fresh engine, the game seed's
//! search stream, the same recent placements, the board rebuilt from occupancy), check that the first-ranked
//! move equals the recorded one, and record what the next-seat blocking rule would do.
//!
//! usage: m4b_probe <control.json> <visitRatio> <minGainPp> <moves.jsonl> <out.jsonl> <threads> [limit]
use blokee::config::{BitboardParams, NextSeatBlock};
use blokee::engine::{Engine, MoveStats, Source, next_seat_block_pick};
use blokee::game::{GameState, recent_placements};
use blokee::rng::Rng;
use blokee::rollout_policy::RolloutPolicy;
use serde_json::{Value, json};
use std::io::Write;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};
use std::time::Instant;

fn load(path: &str) -> (BitboardParams, Option<Arc<RolloutPolicy>>) {
    let params: BitboardParams = serde_json::from_str(&std::fs::read_to_string(path).unwrap_or_else(|e| panic!("{path}: {e}"))).unwrap();
    let table = match (&params.search.playout_policy[..], &params.search.playout_table_path) {
        ("table", Some(p)) => {
            let found = [p.clone(), format!("../{p}")].into_iter().find(|c| std::path::Path::new(c).exists()).expect("rollout table not found");
            Some(Arc::new(RolloutPolicy::from_file(&found).unwrap()))
        }
        _ => None,
    };
    (params, table)
}

fn probe(game: &Value, params: &BitboardParams, table: &Option<Arc<RolloutPolicy>>, rule: &NextSeatBlock) -> Value {
    let seed = game["seed"].as_u64().unwrap() as u32;
    let engines: Vec<&str> = game["engines"].as_array().unwrap().iter().map(|e| e.as_str().unwrap()).collect();
    let seat = engines.iter().position(|e| *e == "blokee").unwrap();
    let moves: Vec<i32> = game["moves"].as_array().unwrap().iter().map(|m| m.as_i64().unwrap() as i32).collect();
    let mut state = GameState::new(false);
    let mut own = 0;
    let mut ply = 0;
    while ply < moves.len() {
        if state.turn == seat && moves[ply] >= 0 {
            if own == 3 {
                break;
            }
            own += 1;
        }
        if moves[ply] >= 0 { state.apply(moves[ply]) } else { state.pass() }
        ply += 1;
    }
    let base = json!({"seed": seed, "seat": game["seat"], "seatIndex": seat});
    if ply >= moves.len() || state.turn != seat {
        let mut v = base;
        v["status"] = json!("no-fourth-move");
        return v;
    }
    let mut engine = Engine::new(params.clone(), table.clone()).unwrap();
    let mut position = state.to_position();
    let mut rng = Rng::new(seed);
    let mut stats = MoveStats::default();
    engine.set_recent(&recent_placements(&moves[..ply]));
    let t0 = Instant::now();
    let ranked = engine.search(&mut position, seat, 300, &mut rng, &mut stats);
    let search_ms = t0.elapsed().as_secs_f64() * 1000.0;
    let pairs: Vec<(i32, i32)> = ranked.iter().map(|r| (r.mv, r.visits)).collect();
    let root = state.to_position();
    let t1 = Instant::now();
    let decision = next_seat_block_pick(&root, seat, &pairs, rule);
    let rule_us = t1.elapsed().as_secs_f64() * 1e6;
    let searched = matches!(stats.source, Source::Search);
    let switch = if searched { decision.switch_to.map(|i| pairs[i].0) } else { None };
    let mut v = base;
    v["status"] = json!("ok");
    v["ply"] = json!(ply);
    v["recorded"] = json!(moves[ply]);
    v["probeTop"] = json!(pairs.first().map(|p| p.0));
    v["match"] = json!(pairs.first().map(|p| p.0) == Some(moves[ply]));
    v["searched"] = json!(searched);
    v["switchTo"] = json!(switch);
    v["nextBefore"] = json!(decision.next_before);
    v["examined"] = json!(decision.examined.iter().map(|e| json!({"mv": e.0, "visits": e.1, "size": e.2, "ownAfter": e.3, "nextAfter": e.4, "blockPp": e.5, "eligible": e.6})).collect::<Vec<_>>());
    v["searchMs"] = json!(search_ms);
    v["ruleUs"] = json!(rule_us);
    v
}

fn main() {
    let argv: Vec<String> = std::env::args().collect();
    let (config, ratio, gain, input, out, threads) = (&argv[1], argv[2].parse().unwrap(), argv[3].parse().unwrap(), &argv[4], &argv[5], argv[6].parse::<usize>().unwrap());
    let limit: usize = argv.get(7).map_or(usize::MAX, |s| s.parse().unwrap());
    let rule = NextSeatBlock { own_move: 4.0, visit_ratio: ratio, min_gain_pp: gain };
    let (params, table) = load(config);
    assert!(params.search.next_seat_block.is_none(), "probe the control config (rule off)");
    let games: Vec<Value> = std::fs::read_to_string(input).unwrap().lines().filter(|l| !l.trim().is_empty()).take(limit).map(|l| serde_json::from_str(l).unwrap()).collect();
    let done: std::collections::HashSet<(u64, String)> = std::fs::read_to_string(out).unwrap_or_default().lines().filter_map(|l| serde_json::from_str::<Value>(l).ok()).map(|v| (v["seed"].as_u64().unwrap(), v["seat"].as_str().unwrap().to_string())).collect();
    let todo: Vec<Value> = games.into_iter().filter(|g| !done.contains(&(g["seed"].as_u64().unwrap(), g["seat"].as_str().unwrap().to_string()))).collect();
    eprintln!("{} games to probe ({} already in {out})", todo.len(), done.len());
    let file = Arc::new(Mutex::new(std::fs::OpenOptions::new().create(true).append(true).open(out).unwrap()));
    let next = Arc::new(AtomicUsize::new(0));
    let todo = Arc::new(todo);
    let started = Instant::now();
    let handles: Vec<_> = (0..threads).map(|_| {
        let (file, next, todo, params, table) = (Arc::clone(&file), Arc::clone(&next), Arc::clone(&todo), params.clone(), table.clone());
        std::thread::spawn(move || loop {
            let i = next.fetch_add(1, Ordering::Relaxed);
            if i >= todo.len() { break; }
            let v = probe(&todo[i], &params, &table, &rule);
            writeln!(file.lock().unwrap(), "{v}").unwrap();
            if (i + 1) % 200 == 0 { eprintln!("{} / {} ({:.1} min)", i + 1, todo.len(), started.elapsed().as_secs_f64() / 60.0); }
        })
    }).collect();
    for h in handles { h.join().unwrap(); }
}
