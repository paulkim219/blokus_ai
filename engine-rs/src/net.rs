//! The network as a second evaluator inside the rollout search (experiment E6), wire protocol 2.
//!
//! `native.net` replaces `native.prior` when a config wants more than the root prior. Per searched
//! move the search makes one batched call: record 0 is the root (exactly the record the prior client
//! sends), then, when a depth-1 or value channel is on, one record per non-terminal root child.
//!
//! Protocol 2 (`ml/torch/serve.py --protocol 2`): requests are the same 512-byte records as
//! protocol 1 and may be pipelined; responses come back in request order, each 76 little-endian
//! f32 — 64 policy logits by candidate slot, then 12 utilities laid out as relative seat
//! r = 0..3 × [margin, rank, first], each a probability. Relative seat r is absolute seat
//! (mover + r) % 4.

use crate::prior::{MAX_CANDIDATES, REQUEST_BYTES};
use serde::{Deserialize, Serialize};
#[cfg(not(target_arch = "wasm32"))]
use std::io::{Read, Write};
#[cfg(not(target_arch = "wasm32"))]
use std::os::unix::net::UnixStream;

pub const UTILITIES: usize = 12;
pub const RESPONSE_FLOATS: usize = MAX_CANDIDATES + UTILITIES;
pub const RESPONSE_BYTES: usize = 4 * RESPONSE_FLOATS;

/// `native.net`. With `depth1Blend` 0 and `valueVisits` 0 it is the `native.prior` root prior
/// (phase "all", no pseudo-visits) and sends one record per searched move.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct NetOptions {
    /// Unix socket of a running `ml/torch/serve.py --protocol 2`. Unused (and may be omitted) when
    /// `evaluator` is set.
    #[serde(default)]
    pub socket: String,
    /// Hybrid H0: run the network in-process instead of over the socket (`evaluator.rs`). Absent
    /// leaves the socket path exactly as before.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub evaluator: Option<crate::evaluator::EvaluatorOptions>,
    /// Root prior: probability-space blend, 0 the hand prior, 1 the network's.
    #[serde(default = "half")]
    pub root_blend: f64,
    /// Root prior: softmax temperature over the network's logits.
    #[serde(default = "one")]
    pub temperature: f64,
    /// Depth-1 policy: blend into each root child's own prior, after which its moves are re-sorted.
    #[serde(default)]
    pub depth1_blend: f64,
    #[serde(default = "one")]
    pub depth1_temperature: f64,
    /// Root-child value: virtual visits `n_v` of the re-centred network utility in root selection.
    #[serde(default)]
    pub value_visits: f64,
    /// Hybrid H1 (network v3 only): an interior node whose visits reach this gets one synchronous network
    /// call; the policy's softmax at `interiorTemperature` is blended into its prior at `interiorBlend`
    /// and its moves are stably re-sorted by the blended prior (with their statistics), so the interior
    /// cap's window holds the best of them by that prior. 0 (default): off.
    #[serde(default)]
    pub interior_visits: f64,
    #[serde(default = "half")]
    pub interior_blend: f64,
    #[serde(default = "one")]
    pub interior_temperature: f64,
    /// Hybrid H2b (network v3 only): no tree search; each searched decision is one network call over every
    /// legal move, and the move with the highest logit is played (`V12Search::network_move`).
    #[serde(default)]
    pub network_only: bool,
    /// Mac M4 arm P-OPEN (network v3 only): on the seat's own moves below this (0, 1 and 2 for 3), play the
    /// network's top legal move (one call, as `networkOnly`) in place of the opening shortcut; later moves
    /// search as configured. 0 (default): off.
    #[serde(default)]
    pub network_opening_max_own_move: f64,
    /// v5.6 M7: on the root seat's own moves from this one on (0, the default: off), `lateRootBlend` and
    /// `lateInteriorBlend` (when given) replace `rootBlend` and `interiorBlend`. A late blend of 0 skips that
    /// network call altogether (root: only without depth-1 or value channels).
    #[serde(default)]
    pub late_own_move: f64,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub late_root_blend: Option<f64>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub late_interior_blend: Option<f64>,
    /// Hybrid H3a (network v3, with `interiorVisits`): at each interior network call, also evaluate the node's
    /// first `interiorValueChildren` children (in the node's order before the call) in the same batch; each
    /// child's utility for the node's mover, re-centred on the evaluated siblings, enters that edge's Q in
    /// selection as `interiorValueVisits` virtual visits (`V12Search::select`). 0 (default): off.
    #[serde(default)]
    pub interior_value_visits: f64,
    #[serde(default = "eight")]
    pub interior_value_children: usize,
    /// v6: the network chooses (or advises on) the seat's early turns; see [`EarlyOptions`]. Absent: off.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub early: Option<EarlyOptions>,
}

/// v6 (`native.net.early`, network v3 only): on the seat's own turns `from..=to` (1-based) the network picks the move.
///
/// - `glance`: its first choice, no search.
/// - `look`: its `list` best moves are each played on the board and read once; the first choice and the best of the
///   others up to `keep` then get `lines` sampled rounds of the three rivals' replies (drawn from the network's own
///   policy, the same luck for every candidate) and are read again at the seat's next turn. No search.
/// - `advise`: the usual search runs, then its `keep` most visited moves get the same second look.
///
/// Score = (margin after the move + mean margin a round later) / 2 + `priorWeight` × preference, where the preference
/// is the network's log-probability (`look`) or the log of the visits over the most visited move's (`advise`).
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct EarlyOptions {
    pub from: u32,
    pub to: u32,
    pub mode: String,
    #[serde(default = "sixteen")]
    pub list: usize,
    #[serde(default = "six")]
    pub keep: usize,
    #[serde(default = "three")]
    pub lines: usize,
    #[serde(default = "one")]
    pub prior_weight: f64,
    /// Scale of the Gumbel noise that samples the replies (1: the policy itself; 0: its first choice, for checks).
    #[serde(default = "one")]
    pub noise: f64,
    /// Boards per network call (speed only).
    #[serde(default = "single")]
    pub batch: usize,
    /// The network used on these turns; absent: `native.net.evaluator`'s. It always gets a session of its own.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub evaluator: Option<crate::evaluator::EvaluatorOptions>,
}

impl EarlyOptions {
    pub fn problem(&self) -> Option<&'static str> {
        if !matches!(self.mode.as_str(), "glance" | "look" | "advise") {
            return Some("native.net.early.mode must be glance, look or advise");
        }
        if self.from == 0 || self.from > self.to || self.list == 0 || self.keep == 0 || self.lines == 0 || self.batch == 0 {
            return Some("native.net.early needs 1 <= from <= to and list, keep, lines >= 1");
        }
        if !(self.prior_weight.is_finite() && self.noise.is_finite() && self.noise >= 0.0) {
            return Some("native.net.early.priorWeight and noise must be finite, noise >= 0");
        }
        self.evaluator.as_ref().filter(|e| !e.v3()).map(|_| "native.net.early.evaluator needs a v3 network")
    }
}

fn single() -> usize {
    1
}

fn sixteen() -> usize {
    16
}

fn six() -> usize {
    6
}

fn three() -> usize {
    3
}

fn eight() -> usize {
    8
}

fn half() -> f64 {
    0.5
}

fn one() -> f64 {
    1.0
}

impl NetOptions {
    /// Whether the call needs a record per root child (any channel beyond the root prior).
    pub fn wants_children(&self) -> bool {
        self.depth1_blend > 0.0 || self.value_visits > 0.0
    }

    /// Hybrid H1: the in-process evaluator runs a network-v3 model (policy over every move).
    pub fn v3(&self) -> bool {
        self.evaluator.as_ref().is_some_and(|e| e.v3())
    }
}

/// One position's network output.
#[derive(Clone, Debug)]
pub struct NetOutput {
    /// Logits by candidate slot, truncated to the candidates sent.
    pub logits: Vec<f32>,
    /// Relative seat r × [margin, rank, first].
    pub utility: [f32; UTILITIES],
    /// Network v3 only (0 otherwise): expected score minus the mean of the others, in squares, per relative seat.
    pub margins: [f32; 4],
}

impl NetOutput {
    /// `[margin, rank]` for absolute `seat` when `mover` is to move in the evaluated position.
    pub fn margin_rank(&self, mover: usize, seat: usize) -> (f64, f64) {
        let r = (seat + 4 - mover) % 4;
        (self.utility[3 * r] as f64, self.utility[3 * r + 1] as f64)
    }
}

#[cfg(not(target_arch = "wasm32"))]
pub struct NetClient {
    stream: UnixStream,
    writer: UnixStream,
}

/// The WASM build has no sockets: connecting fails, so `Engine::new` refuses a `native.net` config.
#[cfg(target_arch = "wasm32")]
pub struct NetClient {
    _none: (),
}

#[cfg(target_arch = "wasm32")]
impl NetClient {
    pub fn connect(_path: &str) -> Result<NetClient, String> {
        Err(format!("native.net {}", crate::prior::WASM_NO_SOCKETS))
    }

    pub fn evaluate(&mut self, _records: &[[u8; REQUEST_BYTES]], _candidates: &[usize]) -> Result<Vec<NetOutput>, String> {
        Err(format!("native.net {}", crate::prior::WASM_NO_SOCKETS))
    }
}

#[cfg(not(target_arch = "wasm32"))]
impl NetClient {
    pub fn connect(path: &str) -> Result<NetClient, String> {
        let stream = UnixStream::connect(path).map_err(|e| format!("net server at {path}: {e}"))?;
        let writer = stream.try_clone().map_err(|e| format!("net server at {path}: {e}"))?;
        Ok(NetClient { stream, writer })
    }

    /// Evaluates `records` (each with `candidates[i]` moves sent) in one pipelined exchange.
    ///
    /// More than one record is written from a scoped thread while this one reads, so neither side
    /// can stall on a full socket buffer whatever the server's read/write interleaving is.
    pub fn evaluate(&mut self, records: &[[u8; REQUEST_BYTES]], candidates: &[usize]) -> Result<Vec<NetOutput>, String> {
        let k = records.len();
        let mut response = vec![0u8; k * RESPONSE_BYTES];
        if k == 1 {
            self.writer.write_all(&records[0]).map_err(|e| format!("net request: {e}"))?;
            self.stream.read_exact(&mut response).map_err(|e| format!("net response: {e}"))?;
        } else if k > 1 {
            let payload: Vec<u8> = records.iter().flat_map(|r| r.iter().copied()).collect();
            let writer = &mut self.writer;
            let stream = &mut self.stream;
            std::thread::scope(|scope| -> Result<(), String> {
                let sent = scope.spawn(move || writer.write_all(&payload).map_err(|e| format!("net request: {e}")));
                let read = stream.read_exact(&mut response).map_err(|e| format!("net response: {e}"));
                sent.join().map_err(|_| "net writer panicked".to_string())??;
                read
            })?;
        }
        Ok((0..k)
            .map(|i| {
                let at = i * RESPONSE_BYTES;
                let f = |j: usize| f32::from_le_bytes(response[at + 4 * j..at + 4 * j + 4].try_into().unwrap());
                let n = candidates[i].min(MAX_CANDIDATES);
                NetOutput { logits: (0..n).map(f).collect(), utility: std::array::from_fn(|u| f(MAX_CANDIDATES + u)), margins: [0.0; 4] }
            })
            .collect())
    }
}
