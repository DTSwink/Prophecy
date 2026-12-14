// The game's policy graphs: Gemm -> LayerNorm -> GELU(erf) -> Gemm -> LayerNorm -> GELU -> Gemm.
// Weights are exported by tools/export_nn.py from the same ONNX files the game loads.

// erf, fdlibm s_erf.c (double precision)
const erx = 8.45062911510467529297e-01, efx8 = 1.02703333676410069053e+00;
const pp = [1.28379167095512558561e-01, -3.25042107247001499370e-01, -2.84817495755985104766e-02, -5.77027029648944159157e-03, -2.37630166566501626084e-05];
const qq = [3.97917223959155352819e-01, 6.50222499887672944485e-02, 5.08130628187576562776e-03, 1.32494738004321644526e-04, -3.96022827877536812320e-06];
const pa = [-2.36211856075265944077e-03, 4.14856118683748331666e-01, -3.72207876035701323847e-01, 3.18346619901161753674e-01, -1.10894694282396677476e-01, 3.54783043256182359371e-02, -2.16637559486879084300e-03];
const qa = [1.06420880400844228286e-01, 5.40397917702171048937e-01, 7.18286544141962662868e-02, 1.26171219808761642112e-01, 1.36370839120290507362e-02, 1.19844998467991074170e-02];
const ra = [-9.86494403484714822705e-03, -6.93858572707181764372e-01, -1.05586262253232909814e+01, -6.23753324503260060396e+01, -1.62396669462573470355e+02, -1.84605092906711035994e+02, -8.12874355063065934246e+01, -9.81432934416914548592e+00];
const sa = [1.96512716674392571292e+01, 1.37657754143519042600e+02, 4.34565877475229228821e+02, 6.45387271733267880336e+02, 4.29008140027567833386e+02, 1.08635005541779435134e+02, 6.57024977031928170135e+00, -6.04244152148580987438e-02];
const rb = [-9.86494292470009928597e-03, -7.99283237680523006574e-01, -1.77579549177547519889e+01, -1.60636384855821916062e+02, -6.37566443368389627722e+02, -1.02509513161107724954e+03, -4.83519191608651397019e+02];
const sb = [3.03380607434824582924e+01, 3.25792512996573918826e+02, 1.53672958608443695994e+03, 3.19985821950859553908e+03, 2.55305040643316442583e+03, 4.74528541206955367215e+02, -2.24409524465858183362e+01];
export function erf(x) {
  const ax = Math.abs(x), sign = x < 0 ? -1 : 1;
  if (ax < 0.84375) {
    if (ax < 3.7252902984e-09) return x + efx8 * x * 0.125;
    const z = x * x, r = pp[0] + z * (pp[1] + z * (pp[2] + z * (pp[3] + z * pp[4]))), s = 1 + z * (qq[0] + z * (qq[1] + z * (qq[2] + z * (qq[3] + z * qq[4]))));
    return x + x * (r / s);
  }
  if (ax < 1.25) {
    const s = ax - 1;
    const P = pa[0] + s * (pa[1] + s * (pa[2] + s * (pa[3] + s * (pa[4] + s * (pa[5] + s * pa[6])))));
    const Q = 1 + s * (qa[0] + s * (qa[1] + s * (qa[2] + s * (qa[3] + s * (qa[4] + s * qa[5])))));
    return sign * (erx + P / Q);
  }
  if (ax >= 6) return sign * (1 - 1e-300);
  const s = 1 / (ax * ax);
  let Rr, Ss;
  if (ax < 1 / 0.35) {
    Rr = ra[0] + s * (ra[1] + s * (ra[2] + s * (ra[3] + s * (ra[4] + s * (ra[5] + s * (ra[6] + s * ra[7]))))));
    Ss = 1 + s * (sa[0] + s * (sa[1] + s * (sa[2] + s * (sa[3] + s * (sa[4] + s * (sa[5] + s * (sa[6] + s * sa[7])))))));
  } else {
    Rr = rb[0] + s * (rb[1] + s * (rb[2] + s * (rb[3] + s * (rb[4] + s * (rb[5] + s * rb[6])))));
    Ss = 1 + s * (sb[0] + s * (sb[1] + s * (sb[2] + s * (sb[3] + s * (sb[4] + s * (sb[5] + s * sb[6]))))));
  }
  // z = ax with the low 32 bits cleared, as fdlibm does
  const buf = new Float64Array([ax]), u = new Uint32Array(buf.buffer); u[0] = 0; const z = buf[0];
  const r = Math.exp(-z * z - 0.5625) * Math.exp((z - ax) * (z + ax) + Rr / Ss);
  return sign * (1 - r / ax);
}

export class MLP {
  constructor(buffer, meta) {
    const f = new Float32Array(buffer), I = meta.in, H = meta.hidden, O = meta.out;
    let o = 0; const take = (n) => { const a = f.subarray(o, o + n); o += n; return a; };
    this.W0 = take(H * I); this.b0 = take(H); this.g1 = take(H); this.e1 = take(H);
    this.W3 = take(H * H); this.b3 = take(H); this.g4 = take(H); this.e4 = take(H);
    this.W6 = take(O * H); this.b6 = take(O);
    if (o !== f.length) throw new Error('weight size mismatch');
    Object.assign(this, { I, H, O });
    this.h = new Float64Array(H); this.h2 = new Float64Array(H); this.out = new Float64Array(O);
  }
  static gemm(W, b, x, n, m, y) {  // y[n] = W[n,m] x + b
    const m4 = m & ~3;
    for (let i = 0; i < n; i++) {
      const r = i * m; let s0 = 0, s1 = 0, s2 = 0, s3 = 0, j = 0;
      for (; j < m4; j += 4) { s0 += W[r + j] * x[j]; s1 += W[r + j + 1] * x[j + 1]; s2 += W[r + j + 2] * x[j + 2]; s3 += W[r + j + 3] * x[j + 3]; }
      for (; j < m; j++) s0 += W[r + j] * x[j];
      y[i] = b[i] + ((s0 + s1) + (s2 + s3));
    }
  }
  static lnGelu(h, g, e) {
    const n = h.length; let mean = 0;
    for (let i = 0; i < n; i++) mean += h[i];
    mean /= n; let v = 0;
    for (let i = 0; i < n; i++) { const d = h[i] - mean; v += d * d; }
    const inv = 1 / Math.sqrt(v / n + 9.999999747378752e-06);
    for (let i = 0; i < n; i++) {
      const x = (h[i] - mean) * inv * g[i] + e[i];
      h[i] = x * (erf(x / 1.4142135381698608) + 1) * 0.5;
    }
  }
  run(x) {
    MLP.gemm(this.W0, this.b0, x, this.H, this.I, this.h); MLP.lnGelu(this.h, this.g1, this.e1);
    MLP.gemm(this.W3, this.b3, this.h, this.H, this.H, this.h2); MLP.lnGelu(this.h2, this.g4, this.e4);
    MLP.gemm(this.W6, this.b6, this.h2, this.O, this.H, this.out);
    return this.out;
  }
}
