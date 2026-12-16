//! Sample 64 fourth-turn Pro prefixes per color with distinct seeds.
//! Ask a fresh one-thread Pentobi L7 process for one move on each identical board.
use blokee::{
    game::GameState,
    gtp::{Gtp, Mapping},
    position::new_move_buffer,
    rng::Rng,
};
use std::{
    env, fs,
    sync::atomic::{AtomicUsize, Ordering},
};

fn main() {
    let dir = env::var("HOME").unwrap();
    let program = format!("{dir}/src/pentobi-build/pentobi_gtp/pentobi-gtp");
    let book = format!("{dir}/src/pentobi/opening_books/book_classic.blksgf");
    let spawn = |seed: u32| {
        let args: Vec<String> = [
            "--game",
            "classic",
            "--level",
            "7",
            "--seed",
            &seed.to_string(),
            "--threads",
            "1",
            "--noresign",
            "--quiet",
            "--book",
            &book,
        ]
        .iter()
        .map(|v| v.to_string())
        .collect();
        Gtp::spawn(&program, &args).unwrap()
    };
    let map = Mapping::discover(&mut spawn(0)).unwrap().0;
    let mut games = std::collections::BTreeMap::new();
    for l in fs::read_to_string(env::args().nth(1).unwrap())
        .unwrap()
        .lines()
    {
        let g: serde_json::Value = serde_json::from_str(l).unwrap();
        let seat = g["engines"]
            .as_array()
            .unwrap()
            .iter()
            .position(|a| a == "blokee")
            .unwrap();
        let seed = g["seed"].as_u64().unwrap() as u32;
        let moves: Vec<i32> = serde_json::from_value(g["moves"].clone()).unwrap();
        games.insert((seed, seat), moves);
    }
    let mut seeds: Vec<u32> = games
        .keys()
        .filter(|(_, s)| *s == 0)
        .map(|(k, _)| *k)
        .collect();
    let mut rng = Rng::new(20261215);
    for i in 0..256 {
        let j = i + rng.next_int(seeds.len() - i);
        seeds.swap(i, j);
    }
    let next = AtomicUsize::new(0);
    println!("id,seed,seat,pro_move,l7_move,before,pro_after,l7_after,pro_mobility,l7_mobility");
    std::thread::scope(|scope| {
        for _ in 0..3 {
            scope.spawn(|| {
                let mut buf = new_move_buffer();
                loop {
                    let i = next.fetch_add(1, Ordering::Relaxed);
                    if i >= 256 {
                        break;
                    }
                    let seed = seeds[i];
                    let hero = i % 4;
                    let ply = 12 + hero;
                    let moves = &games[&(seed, hero)];
                    let mut gtp = spawn(seed ^ 0x9E37_79B9u32.wrapping_mul(hero as u32 + 1));
                    gtp.command("clear_board").unwrap();
                    let mut state = GameState::new(false);
                    for &mv in &moves[..ply] {
                        assert!(mv >= 0);
                        gtp.command(&format!(
                            "play {} {}",
                            map.colour[state.turn],
                            map.to_gtp(mv)
                        ))
                        .unwrap();
                        state.apply(mv);
                    }
                    assert_eq!(hero, state.turn);
                    let reply = gtp
                        .command(&format!("reg_genmove {}", map.colour[hero]))
                        .unwrap();
                    let alt = map.from_gtp(reply.trim()).unwrap();
                    let played = moves[ply];
                    let target = (hero + 1) % 4;
                    let before = state.board.generate_moves(target, &mut buf, usize::MAX);
                    let mut eval = |mv| {
                        let mut s = state.clone();
                        assert!(s.board.is_legal(hero, mv));
                        s.apply(mv);
                        (
                            s.board.generate_moves(target, &mut buf, usize::MAX),
                            s.board.generate_moves(hero, &mut buf, usize::MAX),
                        )
                    };
                    let (a, am) = eval(played);
                    let (b, bm) = eval(alt);
                    println!("{i},{seed},{hero},{played},{alt},{before},{a},{b},{am},{bm}");
                }
            });
        }
    });
}
