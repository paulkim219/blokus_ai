//! v6 learned-family feasibility (descriptive, not preregistered): play whole games of the held-out
//! league so its three policies can be fitted from earlier games.
//!
//!   v6_league_games <seed-base> <games> <out-dir>
//!
//! Each game: a hero seat (seed % 4) plays the base v5 prior; every other seat draws one of the three
//! held-out policies (as `add_transfer_profiles` in v6_opponent_replay.rs builds them) uniformly; every
//! move is a softmax draw at temperature 1. Writes, per policy k in 0..3:
//!   <out>/policy-k.moves.jsonl  n11_features records whose "pentobi" seats are the seats policy k played
//!   <out>/policy-k.true.json    the policy's exact weights (for scoring the truth with the fitter)
//! and <out>/truth.json: per policy, the true mean log-probability of the chosen move over its decisions,
//! split train/test as the fitter splits (seeds ending in 4 or 9 are test), to cross-check the features.
use blokee::config::BitboardParams;
use blokee::feature_prior::{PriorContext, PriorModel};
use blokee::game::{GameState, color, recent_placements};
use blokee::ordering::softmax_priors;
use blokee::position::{SEAT_COLORS, new_move_buffer};
use blokee::rng::Rng;
use serde_json::json;
use std::io::Write;

const CONFIG: &str = "engine-rs/configs/v5.2-pro.json";

fn stream(seed: u32, purpose: u32, index: u32) -> u32 {
    let mut x = seed ^ purpose.wrapping_mul(0x9e3779b9) ^ index.wrapping_mul(0x85ebca6b);
    x = (x ^ (x >> 16)).wrapping_mul(0x7feb352d);
    x = (x ^ (x >> 15)).wrapping_mul(0x846ca68b);
    x ^ (x >> 16)
}

/// The held-out family exactly as `League::add_transfer_profiles` builds it.
fn transfer_models() -> Vec<PriorModel> {
    let specs: [(&str, &[(&str, f64)]); 3] = [
        (include_str!("../../ml/n11-prior-weights-L7.json"), &[]),
        (include_str!("../../ml/n11-prior-weights-pooled-fine.json"), &[("opp_cover_next", 1.5), ("local_attach", 1.0)]),
        (include_str!("../../ml/n11-prior-weights-pooled.json"), &[("border", 0.8), ("own_lost", -1.0)]),
    ];
    specs
        .iter()
        .map(|(fit, adjustments)| {
            let mut model: PriorModel = serde_json::from_str(fit).unwrap();
            model.check().unwrap();
            for &(feature, delta) in *adjustments {
                let index = model.features.iter().position(|f| f == feature).unwrap();
                for band in &mut model.bands {
                    band.weights[index] += delta;
                }
            }
            model
        })
        .collect()
}

fn main() {
    let argv: Vec<String> = std::env::args().collect();
    let (base, games, out): (u32, u32, &str) = (argv[1].parse().unwrap(), argv[2].parse().unwrap(), &argv[3]);
    std::fs::create_dir_all(out).unwrap();
    let params: BitboardParams = serde_json::from_str(&std::fs::read_to_string(CONFIG).unwrap()).unwrap();
    let hero_model = params.native.as_ref().unwrap().candidates.as_ref().unwrap().model.clone().unwrap();
    let family = transfer_models();
    for (k, m) in family.iter().enumerate() {
        std::fs::write(format!("{out}/policy-{k}.true.json"), serde_json::to_string(m).unwrap()).unwrap();
    }
    let mut files: Vec<_> = (0..3).map(|k| std::fs::File::create(format!("{out}/policy-{k}.moves.jsonl")).unwrap()).collect();
    let mut truth = [[(0.0f64, 0usize); 2]; 3];
    let mut buf = new_move_buffer();
    let mut scores = vec![0.0; buf.len()];
    let mut probs = vec![0.0; buf.len()];
    for g in 0..games {
        let seed = base + g;
        let hero = (seed % 4) as usize;
        let mut pick = Rng::new(stream(seed, 1, 0));
        let seats: [Option<usize>; 4] = std::array::from_fn(|s| if s == hero { None } else { Some(pick.next_int(3)) });
        let mut rng = Rng::new(stream(seed, 2, 0));
        let mut state = GameState::new(false);
        let mut history: Vec<i32> = Vec::new();
        let test = matches!(seed % 10, 4 | 9) as usize;
        while !state.finished {
            let seat = state.turn;
            let n = state.board.generate_moves(seat, &mut buf, usize::MAX);
            let u = rng.next_f64();
            if n == 0 {
                state.pass();
                history.push(-1);
                continue;
            }
            let ctx = PriorContext::new(&state.board, seat, &recent_placements(&history));
            let model = seats[seat].map_or(&hero_model, |k| &family[k]);
            model.score(&ctx, &buf[..n], &mut scores[..n]);
            softmax_priors(&scores[..n], 1.0, &mut probs[..n]);
            let mut chosen = n - 1;
            let mut remaining = u;
            for i in 0..n {
                remaining -= probs[i];
                if remaining <= 0.0 {
                    chosen = i;
                    break;
                }
            }
            if let Some(k) = seats[seat] {
                truth[k][test].0 += probs[chosen].ln();
                truth[k][test].1 += 1;
            }
            let mv = buf[chosen];
            state.apply(mv);
            history.push(mv);
        }
        for k in 0..3 {
            if seats.iter().any(|s| *s == Some(k)) {
                let engines: Vec<&str> = (0..4).map(|s| if seats[s] == Some(k) { "pentobi" } else { "other" }).collect();
                let rec = json!({"seed": seed, "seat": color(hero), "seatOrder": SEAT_COLORS, "engines": engines, "moves": history});
                writeln!(files[k], "{rec}").unwrap();
            }
        }
    }
    let t: Vec<_> = truth
        .iter()
        .map(|p| json!({"train": {"decisions": p[0].1, "loglik": p[0].0 / p[0].1 as f64}, "test": {"decisions": p[1].1, "loglik": p[1].0 / p[1].1 as f64}}))
        .collect();
    std::fs::write(format!("{out}/truth.json"), serde_json::to_string_pretty(&t).unwrap()).unwrap();
    eprintln!("{games} games written to {out}");
}
