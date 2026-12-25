//! v5.6 compact layout check. `v56_probe <config> [<config-b>] < positions.jsonl`: searches every position (one process,
//! resident engines) and prints ranking, visits, value bits, iterations, network calls, time and tree memory. With a
//! second config both engines search each position back to back in this process and `same` compares them: the
//! network runtime's last digits differ between processes on a busy Mac, so layouts must be compared inside one.
use blokee::{
    config::BitboardParams,
    engine::{Engine, MoveStats},
    game::{GameState, recent_placements},
    rng::Rng,
    rollout_policy::RolloutPolicy,
};
use serde_json::{Value, json};
use std::{io::BufRead, sync::Arc, time::Instant};

fn engine(path: &str) -> Engine {
    let params: BitboardParams = serde_json::from_str(&std::fs::read_to_string(path).unwrap()).unwrap();
    let table = RolloutPolicy::from_file(params.search.playout_table_path.as_ref().unwrap()).unwrap();
    Engine::new(params, Some(Arc::new(table))).unwrap()
}

fn main() {
    let mut engines: Vec<Engine> = std::env::args().skip(1).map(|p| engine(&p)).collect();
    for line in std::io::stdin().lock().lines() {
        let row: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let prefix: Vec<i32> = serde_json::from_value(row["movesPrefix"].clone()).unwrap();
        let seat = row["targetSeat"].as_u64().unwrap() as usize;
        let mut state = GameState::new(false);
        for &m in &prefix {
            if m < 0 { state.pass() } else { state.apply(m) }
        }
        assert_eq!(state.turn, seat);
        let answers: Vec<Value> = engines
            .iter_mut()
            .map(|engine| {
                let mut pos = state.to_position();
                let mut rng = Rng::new(row["seed"].as_u64().unwrap() as u32);
                engine.set_recent(&recent_placements(&prefix));
                let mut stats = MoveStats::default();
                let start = Instant::now();
                let answer = engine.search(&mut pos, seat, 300, &mut rng, &mut stats);
                let us = start.elapsed().as_micros() as u64;
                let ranking: Vec<_> = answer.iter().map(|r| (r.mv, r.visits, r.value.to_bits())).collect();
                assert!(!ranking.is_empty());
                json!({"id": row["id"], "ranking": ranking, "iterations": stats.iterations, "calls": stats.net_evaluations,
                    "source": format!("{:?}", stats.source), "us": us, "tree": engine.tree_memory(), "lazy": engine.lazy_stats()})
            })
            .collect();
        if let [a, b] = &answers[..] {
            let same = ["ranking", "iterations", "calls", "source"].iter().all(|k| a[*k] == b[*k]);
            println!("{}", json!({"id": row["id"], "same": same, "calls": a["calls"], "iterations": a["iterations"], "us": [a["us"], b["us"]], "tree": [a["tree"], b["tree"]], "lazy": b["lazy"]}));
        } else {
            println!("{}", answers[0]);
        }
    }
}
