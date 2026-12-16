//! Immediate blocking opportunities on the actual boards, own turns 4–7.
//! Reads the concatenated control move logs. Writes one row per eligible placement.
use blokee::{game::GameState, placements::placements, position::new_move_buffer};
use std::{
    env, fs,
    io::{BufWriter, Write},
};

fn main() {
    let data = fs::read_to_string(env::args().nth(1).unwrap()).unwrap();
    let mut out = BufWriter::new(std::io::stdout());
    writeln!(
        out,
        "seed,lone,mover,turn,pro,before,removed,maximum,same_size,preserve_own"
    )
    .unwrap();
    let t = placements();
    let cells = |m: usize| &t.cell_list[t.cell_start[m] as usize..t.cell_start[m + 1] as usize];
    let (mut own, mut target, mut scratch) =
        (new_move_buffer(), new_move_buffer(), new_move_buffer());
    let mut cover = vec![Vec::<usize>::new(); 400];
    let mut marks = vec![0usize; target.len()];
    let mut tick = 0;
    for line in data.lines() {
        let g: serde_json::Value = serde_json::from_str(line).unwrap();
        let h = g["engines"]
            .as_array()
            .unwrap()
            .iter()
            .position(|a| a == "blokee")
            .unwrap();
        let seed = g["seed"].as_u64().unwrap();
        let mut s = GameState::new(false);
        for (ply, m) in g["moves"].as_array().unwrap().iter().take(28).enumerate() {
            let mv = m.as_i64().unwrap() as i32;
            let who = s.turn;
            let next = (who + 1) % 4;
            assert!(mv >= 0);
            if ply >= 12 && next != h {
                let p = &mut s.board;
                p.force_turn(who);
                let count = p.generate_moves(next, &mut target, usize::MAX);
                let n = p.generate_moves(who, &mut own, usize::MAX);
                assert!(count > 0 && own[..n].contains(&mv));
                for v in &mut cover {
                    v.clear();
                }
                for (j, &x) in target[..count].iter().enumerate() {
                    for &c in cells(x as usize) {
                        cover[c as usize].push(j);
                    }
                }
                let u = p.apply_unhashed(mv);
                let actual = count - p.generate_moves(next, &mut scratch, usize::MAX);
                let after = p.generate_moves(who, &mut scratch, usize::MAX);
                p.undo(&u);
                let (mut best, mut same, mut preserve) = (actual, actual, actual);
                for &x in &own[..n] {
                    tick += 1;
                    let mut hit = 0;
                    for &c in cells(x as usize) {
                        for &j in &cover[c as usize] {
                            if marks[j] != tick {
                                marks[j] = tick;
                                hit += 1;
                            }
                        }
                    }
                    if x == mv {
                        assert_eq!(actual, hit);
                    }
                    best = best.max(hit);
                    if t.size[x as usize] != t.size[mv as usize] {
                        continue;
                    }
                    same = same.max(hit);
                    if hit > preserve {
                        let u = p.apply_unhashed(x);
                        let enough = p.generate_moves(who, &mut scratch, after) >= after;
                        p.undo(&u);
                        if enough {
                            preserve = hit;
                        }
                    }
                }
                writeln!(
                    out,
                    "{seed},{h},{who},{},{},{count},{actual},{best},{same},{preserve}",
                    1 + ply / 4,
                    (who == h) as u8
                )
                .unwrap();
            }
            s.apply(mv);
        }
    }
}
