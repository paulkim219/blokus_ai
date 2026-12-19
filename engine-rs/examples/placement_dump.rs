//! Writes one line per placement id: piece, size, then its cells (for offline analysis scripts).
fn main() {
    let t = blokee::placements::placements();
    for p in 0..t.count {
        let cells = &t.cell_list[t.cell_start[p] as usize..t.cell_start[p + 1] as usize];
        let cs: Vec<String> = cells.iter().map(|c| c.to_string()).collect();
        println!("{} {} {}", t.piece_id[p], t.size[p], cs.join(" "));
    }
}
