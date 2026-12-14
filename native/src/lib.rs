//! Optional native speed-ups for lenslate. Each function here gives exactly the results of the Python function of
//! the same name in textflow.py (tests/test_native.py runs both on many pictures); the Python stays the reference
//! and is used whenever this module is not installed.

use numpy::ndarray::Array2;
use numpy::{IntoPyArray, PyArray2, PyReadonlyArray1, PyReadonlyArray2, PyUntypedArrayMethods};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

/// 25th / 50th / 75th percentiles of some grey levels, as numpy.percentile(..., method="linear") gives them
/// (sorted values, the virtual index n*q + (1 - q) - 1, then numpy's _lerp). Grey levels are small integers, so
/// every step is exact in f64 and the results are the same to the last bit.
struct Quartiles {
    buf: Vec<u8>,
    hist: [u32; 256],
}

impl Quartiles {
    fn new() -> Self {
        Quartiles {
            buf: Vec::new(),
            hist: [0; 256],
        }
    }

    /// (q25, q50, q75) of values; values must not be empty. A few values are sorted, more are counted (256
    /// grey levels: faster than sorting from about ten values on, measured).
    fn of(&mut self, values: impl Iterator<Item = u8>) -> (f64, f64, f64) {
        self.buf.clear();
        self.buf.extend(values);
        let n = self.buf.len();
        let ks = [index(n, 0.25), index(n, 0.5), index(n, 0.75)];
        let mut at = [0f64; 6];
        if n <= 8 {
            self.buf.sort_unstable();
            for (m, &(pi, ni, _)) in ks.iter().enumerate() {
                at[2 * m] = self.buf[pi] as f64;
                at[2 * m + 1] = self.buf[ni] as f64;
            }
        } else {
            self.hist = [0; 256];
            for &v in &self.buf {
                self.hist[v as usize] += 1;
            }
            // the six order statistics in one pass over the counts (they are in increasing order)
            let want = [ks[0].0, ks[0].1, ks[1].0, ks[1].1, ks[2].0, ks[2].1];
            let (mut seen, mut w) = (0usize, 0usize);
            for (v, &c) in self.hist.iter().enumerate() {
                seen += c as usize;
                while w < 6 && seen > want[w] {
                    at[w] = v as f64;
                    w += 1;
                }
                if w == 6 {
                    break;
                }
            }
        }
        (
            lerp(at[0], at[1], ks[0].2),
            lerp(at[2], at[3], ks[1].2),
            lerp(at[4], at[5], ks[2].2),
        )
    }
}

/// numpy's indexes for quantile q of n sorted values: _compute_virtual_index(n, q, alpha=1, beta=1)
/// = n * q + (1 + q * (1 - 1 - 1)) - 1, then (previous, next, gamma).
fn index(n: usize, q: f64) -> (usize, usize, f64) {
    let (alpha, beta) = (1.0, 1.0);
    let virt = n as f64 * q + (alpha + q * (1.0 - alpha - beta)) - 1.0;
    let prev = virt.floor();
    let pi = (prev.max(0.0) as usize).min(n - 1);
    (pi, (pi + 1).min(n - 1), virt - prev)
}

/// numpy's _lerp: a + (b - a) * t, or b - (b - a) * (1 - t) where t >= 0.5.
fn lerp(a: f64, b: f64, t: f64) -> f64 {
    let d = b - a;
    if t >= 0.5 {
        b - d * (1.0 - t)
    } else {
        a + d * t
    }
}

/// Median / 25th / 75th percentile of each row (rows lo..hi, columns a0..a1) of a picture w wide, ordered
/// outwards (flip: from hi - 1 down to lo). Worked out only where it is asked for: walk() usually stops at the
/// box's edge a few rows out, long before the end of its reach. (Columns: the same on the picture turned.)
struct Profile<'a> {
    px: &'a [u8],
    w: usize,
    lo: usize,
    hi: usize,
    a0: usize,
    a1: usize,
    flip: bool,
    q: Quartiles,
    done: Vec<Option<[f64; 3]>>,
}

impl<'a> Profile<'a> {
    #[allow(clippy::too_many_arguments)]
    fn new(px: &'a [u8], w: usize, lo: usize, hi: usize, a0: usize, a1: usize, flip: bool) -> Self {
        // numpy: an empty slice gives empty profiles (find_panel's "a.size == 0")
        let n = if a1 > a0 { hi.saturating_sub(lo) } else { 0 };
        Profile {
            px,
            w,
            lo,
            hi,
            a0,
            a1,
            flip,
            q: Quartiles::new(),
            done: vec![None; n],
        }
    }

    fn len(&self) -> usize {
        self.done.len()
    }

    /// [median, 25th, 75th] of the k-th row or column out from the line.
    fn at(&mut self, k: usize) -> [f64; 3] {
        if let Some(v) = self.done[k] {
            return v;
        }
        let (px, w, a0, a1) = (self.px, self.w, self.a0, self.a1);
        let i = if self.flip { self.hi - 1 - k } else { self.lo + k };
        let (q25, q50, q75) = self.q.of(px[i * w + a0..i * w + a1].iter().copied());
        let v = [q50, q25, q75];
        self.done[k] = Some(v);
        v
    }
}

/// find_panel's walk(): where the background stops in a profile ordered outwards from the line, or its length.
#[allow(clippy::needless_range_loop)] // the same loops as the Python, to compare them line by line
fn walk(p: &mut Profile, ignore: &[bool], lh: usize, jump: f64) -> usize {
    let n = p.len();
    let mut seen: Vec<f64> = Vec::new();
    for i in 0..n {
        if ignore[i] {
            continue;
        }
        let [v, low, high] = p.at(i);
        if seen.is_empty() {
            seen.push(v);
            continue;
        }
        let base = if seen.len() >= 3 { seen[seen.len() - 3] } else { seen[0] };
        if (v - base).abs() > jump {
            let solid = (low - base).abs() > jump && (high - base).abs() > jump;
            if solid {
                return i;
            }
            let (mut hits, mut total) = (0usize, 0usize);
            for j in i..n.min(i + lh) {
                if !ignore[j] {
                    total += 1;
                    if (p.at(j)[0] - base).abs() > jump {
                        hits += 1;
                    }
                }
            }
            if hits as f64 >= 0.6 * total as f64 {
                return i;
            }
            continue; // a mark or a stroke: it does not move the background either
        }
        seen.push(v);
    }
    n
}

/// find_panel's text_at(): which positions in lo..hi (rows: axis 0, columns: axis 1) belong to another text box.
fn text_at(
    others: &[(i64, i64, i64, i64)],
    lo: i64,
    hi: i64,
    rows: bool,
    b: (i64, i64, i64, i64),
    flip: bool,
) -> Vec<bool> {
    let (x1, y1, x2, y2) = b;
    let n = (hi - lo).max(0) as usize;
    let mut out = vec![false; n];
    for &(ox1, oy1, ox2, oy2) in others {
        let (a, e) = if rows && ox1 < x2 && ox2 > x1 {
            (lo.max(oy1), hi.min(oy2))
        } else if !rows && oy1 < y2 && oy2 > y1 {
            (lo.max(ox1), hi.min(ox2))
        } else {
            continue;
        };
        for k in a..e.max(a) {
            out[(k - lo) as usize] = true;
        }
    }
    if flip {
        out.reverse();
    }
    out
}

#[allow(clippy::too_many_arguments)]
fn panel(
    px: &[u8],
    h: usize,
    w: usize,
    b: (i64, i64, i64, i64),
    lh: i64,
    others: &[(i64, i64, i64, i64)],
    reach: i64,
    jump: f64,
) -> Option<(i64, i64, i64, i64)> {
    let (hh, ww) = (h as i64, w as i64);
    let (x1, y1, x2, y2) = b;
    let up_lo = 0.max(y1 - reach * lh);
    let down_hi = hh.min(y2 + reach * lh);
    let u = |v: i64| v as usize;
    let lhu = u(lh);
    let mut up = Profile::new(px, w, u(up_lo), u(y1), u(x1), u(x2), true);
    let mut down = Profile::new(px, w, u(y2), u(down_hi), u(x1), u(x2), false);
    // the line's rows turned (one column after the other), so the profiles sideways read memory in order
    let n = u(y2 - y1);
    let mut turned = vec![0u8; w * n];
    for r in 0..n {
        let row = &px[(u(y1) + r) * w..(u(y1) + r + 1) * w];
        for (c, &v) in row.iter().enumerate() {
            turned[c * n + r] = v;
        }
    }
    let mut left = Profile::new(&turned, n, 0, u(x1), 0, n, true);
    let mut right = Profile::new(&turned, n, u(x2), w, 0, n, false);
    let mut p = (
        x1 - walk(&mut left, &text_at(others, 0, x1, false, b, true), lhu, jump) as i64,
        y1 - walk(&mut up, &text_at(others, up_lo, y1, true, b, true), lhu, jump) as i64,
        x2 + walk(&mut right, &text_at(others, x2, ww, false, b, false), lhu, jump) as i64,
        y2 + walk(&mut down, &text_at(others, y2, down_hi, true, b, false), lhu, jump) as i64,
    );
    // the reader's box can begin a few pixels past the text box's edge: an edge inside the box's outer third
    let inner = (y2 - y1) / 3;
    if inner > 1 {
        let mut rows = Profile::new(px, w, u(y1), u(y2), u(x1), u(x2), false);
        let all: Vec<[f64; 3]> = (0..n).map(|k| rows.at(k)).collect();
        let q0: Vec<f64> = all.iter().map(|v| v[1]).collect();
        let q1: Vec<f64> = all.iter().map(|v| v[2]).collect();
        let solid = |i: usize, j: usize| (q0[i] - q0[j]).abs() > jump && (q1[i] - q1[j]).abs() > jump;
        let inner = u(inner);
        let top_in = (1..inner)
            .find(|&i| solid(i - 1, i) && solid(0, i))
            .map(|i| y1 + i as i64);
        let bot_in = (1..inner)
            .find(|&i| solid(n - i, n - i - 1) && solid(n - 1, n - i - 1))
            .map(|i| y2 - i as i64);
        p = (p.0, top_in.unwrap_or(p.1), p.2, bot_in.unwrap_or(p.3));
    }
    if p.2 - p.0 < (x2 - x1) + 2 * lh && p.3 - p.1 < (y2 - y1) + 2 * lh {
        return None; // edges all round the letters: a busy picture behind the line, not a text box
    }
    Some(p)
}

/// textflow.find_panel after its arguments are made whole numbers and clipped (textflow does that, then calls this
/// only when the box starts inside the picture and gray is a C-contiguous 2-D uint8 array).
#[pyfunction]
#[pyo3(signature = (gray, x1, y1, x2, y2, lh, others, reach, jump))]
#[allow(clippy::too_many_arguments)]
fn find_panel(
    py: Python<'_>,
    gray: PyReadonlyArray2<'_, u8>,
    x1: i64,
    y1: i64,
    x2: i64,
    y2: i64,
    lh: i64,
    others: Vec<(i64, i64, i64, i64)>,
    reach: i64,
    jump: f64,
) -> PyResult<Option<(i64, i64, i64, i64)>> {
    let shape = gray.shape();
    let (h, w) = (shape[0], shape[1]);
    let (hh, ww) = (h as i64, w as i64);
    if !(0 <= x1 && x1 < x2 && x2 <= ww && 0 <= y1 && y1 < y2 && y2 <= hh && lh >= 1 && reach >= 0) {
        return Err(pyo3::exceptions::PyValueError::new_err("box outside the picture"));
    }
    let px = gray.as_slice()?;
    // the picture is only read here: let the overlay's thread run meanwhile
    Ok(py.detach(|| panel(px, h, w, (x1, y1, x2, y2), lh, &others, reach, jump)))
}

/// Walk the cells that are on, group by connected group (8 neighbours), groups in the order of their first cell
/// (row by row). seed: where a group may start; each group is given to `each` as cell indices.
fn groups(on: &[bool], seed: &[bool], rows: usize, cols: usize, mut each: impl FnMut(&[usize])) {
    let mut seen = vec![false; on.len()];
    let mut group: Vec<usize> = Vec::new();
    for start in 0..on.len() {
        if !seed[start] || seen[start] {
            continue;
        }
        seen[start] = true;
        group.clear();
        group.push(start);
        let mut next = 0;
        while next < group.len() {
            let (r, c) = (group[next] / cols, group[next] % cols);
            next += 1;
            for rr in r.saturating_sub(1)..(r + 2).min(rows) {
                for cc in c.saturating_sub(1)..(c + 2).min(cols) {
                    let i = rr * cols + cc;
                    if on[i] && !seen[i] {
                        seen[i] = true;
                        group.push(i);
                    }
                }
            }
        }
        each(&group);
    }
}

/// textflow.mask_rects: connected groups of changed cells (after a 1-cell dilation) as pixel rects.
#[pyfunction]
fn mask_rects(
    mask: PyReadonlyArray2<'_, bool>,
    width: i64,
    height: i64,
    cell: i64,
) -> PyResult<Vec<[i64; 4]>> {
    let (rows, cols) = (mask.shape()[0], mask.shape()[1]);
    let m = mask.as_slice()?;
    let mut tall = m.to_vec();
    for i in 0..m.len() {
        if m[i] {
            if i >= cols {
                tall[i - cols] = true;
            }
            if i + cols < m.len() {
                tall[i + cols] = true;
            }
        }
    }
    let mut wide = tall.clone();
    for i in 0..tall.len() {
        if tall[i] {
            if i % cols > 0 {
                wide[i - 1] = true;
            }
            if i % cols + 1 < cols {
                wide[i + 1] = true;
            }
        }
    }
    let mut rects = Vec::new();
    groups(&wide, &wide, rows, cols, |g| {
        let (mut r1, mut r2, mut c1, mut c2) = (rows, 0, cols, 0);
        for &i in g {
            let (r, c) = (i / cols, i % cols);
            (r1, r2, c1, c2) = (r1.min(r), r2.max(r), c1.min(c), c2.max(c));
        }
        let (r1, r2, c1, c2) = (r1 as i64, r2 as i64, c1 as i64, c2 as i64);
        rects.push([
            ((c1 - 1) * cell).max(0),
            ((r1 - 1) * cell).max(0),
            ((c2 + 2) * cell).min(width),
            ((r2 + 2) * cell).min(height),
        ]);
    });
    Ok(rects)
}

/// The inner part of textflow.blinking: the cells of mask that belong to a small spot (at most max_cells connected
/// hot cells) that keeps changing.
#[pyfunction]
fn small_spots<'py>(
    py: Python<'py>,
    hot: PyReadonlyArray2<'_, bool>,
    mask: PyReadonlyArray2<'_, bool>,
    max_cells: i64,
) -> PyResult<Bound<'py, PyArray2<bool>>> {
    let (rows, cols) = (hot.shape()[0], hot.shape()[1]);
    let (h, m) = (hot.as_slice()?, mask.as_slice()?);
    let seed: Vec<bool> = h.iter().zip(m).map(|(&a, &b)| a && b).collect();
    let mut out = Array2::from_elem((rows, cols), false);
    let flat = out.as_slice_mut().expect("a new array is one block");
    groups(h, &seed, rows, cols, |g| {
        if g.len() as i64 <= max_cells {
            for &i in g {
                flat[i] = m[i];
            }
        }
    });
    Ok(out.into_pyarray(py))
}

/// The grey level of every pixel of an RGB32 picture, looked up in a table of all 2^24 colours. The table comes
/// from Qt's own conversion (lenslate.py), so the result is Qt's, only faster: Qt does colour-space maths on every
/// pixel. The rows are padded to 4 bytes, as a QImage wants them.
#[pyfunction]
fn to_grey<'py>(
    py: Python<'py>,
    pixels: PyReadonlyArray2<'_, u32>,
    table: PyReadonlyArray1<'_, u8>,
) -> PyResult<Bound<'py, PyArray2<u8>>> {
    let (h, w) = (pixels.shape()[0], pixels.shape()[1]);
    let (px, lut) = (pixels.as_slice()?, table.as_slice()?);
    let lut: &[u8; 1 << 24] = lut
        .try_into()
        .map_err(|_| PyValueError::new_err("the table must have 2^24 entries"))?;
    let stride = (w + 3) & !3;
    let mut out = Array2::<u8>::zeros((h, stride));
    let flat = out.as_slice_mut().expect("a new array is one block");
    if w > 0 {
        for (row, to) in px.chunks_exact(w).zip(flat.chunks_exact_mut(stride)) {
            for (&p, g) in row.iter().zip(to) {
                *g = lut[(p & 0xff_ffff) as usize];
            }
        }
    }
    Ok(out.into_pyarray(py))
}

#[pymodule]
fn lenslate_native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(find_panel, m)?)?;
    m.add_function(wrap_pyfunction!(mask_rects, m)?)?;
    m.add_function(wrap_pyfunction!(small_spots, m)?)?;
    m.add_function(wrap_pyfunction!(to_grey, m)?)?;
    Ok(())
}
