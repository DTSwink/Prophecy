// Port of StandaloneSim/sim_core/src/locomotion.cpp (the game's mover): StepLocomotion + PredictFutureRoots,
// with the optional balance spring (lab/robotics, root self balancing), without the yaw-impulse momentum (unused here).
// Mover frame: position {x, z} in training metres, yaw with forward = (sin yaw, cos yaw).

const PI = Math.PI, TAU = 2 * PI, D2R = PI / 180, R2D = 180 / PI;
export const Mode = { Walk: 0, Run: 1 };
export const Response = { Normal: 0, Stop: 1, YawOnly: 2, Side90: 3, Side135: 4, Side135Slow: 5, Pivot: 6, PivotSlow: 7,
  Turn45: 8, Turn90: 9, Turn135: 10, Turn180: 11 };
export const ResponseName = Object.fromEntries(Object.entries(Response).map(([k, v]) => [v, k]));

const WALK = [[-180, 1.5000033307073826], [-135, 1.5000536823014758], [-115, 1.7999555048733633], [-90, 1.8000192001086324],
  [-45, 2.000104827130553], [-20, 2.000018117805966], [0, 2.0000178813934326], [20, 2.000018117805966], [45, 2.00001463287474],
  [65, 1.800019051736406], [90, 1.8000192001086324], [135, 1.5000536823014758]].map(([a, s]) => [a * D2R, s]);
const RUN = [[-180, 2.9999999256877157], [-135, 3.000001029149122], [-110, 3.4999998734800637], [-90, 3.499999785087478],
  [-45, 4.999999998722342], [-20, 5.000000553840497], [0, 5.0], [20, 5.000000553840497], [45, 5.000001077681663],
  [70, 3.4999998734800637], [90, 3.499999785087478], [135, 2.999999190013914]].map(([a, s]) => [a * D2R, s]);

const K = {
  accel: 8.0, brake: 14.0, lateral: 12.0, reverse: 17.0,
  yaw_only_accel: 2.87405, yaw_only_brake: 0.14141, yaw_only_direction_deg: 13.13019, yaw_only_yaw_deg: 33.99723,
  yaw_only_target_speed_max: 3.1062, yaw_only_turn_speed_boost: 3.0, yaw_only_turn_speed_cap: 7.0,
  side90_accel: 13.52188, side90_brake: 25.3446, side90_lateral: 10.97483, side90_reverse: 27.03166,
  side90_front_cross_target_speed_min: 4.89515, side90_front_cross_forward_deg: 71.34982,
  side90_front_cross: [19.67657, 28.46706, 14.93534, 16.73861],
  side90_front_to_side_current_speed_min: 4.0, side90_front_to_side_target_speed_min: 3.2, side90_front_to_side_target_speed_max: 3.8,
  side90_front_to_side_current_deg: 35.0, side90_front_to_side_target_deg: 20.0,
  side90_front_to_side: [7.79785, 26.47702, 15.59431, 14.11128],
  side135_accel: 19.68464, side135_brake: 13.43519, side135_lateral: 3.52658, side135_reverse: 17.28826,
  side135_front_to_side_speed_min: 2.81293, side135_front_to_side_speed_max: 3.78281, side135_front_to_side_current_deg: 73.19556,
  side135_front_to_side_target_deg: 28.91449, side135_front_to_side: [28.82969, 16.61154, 5.99996, 18.27166],
  side135_back_to_front_speed_min: 3.07996, side135_back_to_front_speed_max: 5.36388, side135_back_to_front_current_deg: 118.96187,
  side135_back_to_front_target_deg: 57.20270, side135_back_to_front: [11.09099, 21.69045, 3.75640, 13.10702],
  side135_back_to_side_speed_min: 2.92332, side135_back_to_side_speed_max: 4.15660, side135_back_to_side_current_deg: 113.69210,
  side135_back_to_side_target_deg: 18.06715, side135_back_to_side: [33.31245, 22.19563, 2.35843, 11.54950],
  side135_front_to_back_current_speed_min: 4.63140, side135_front_to_back_speed_min: 2.2, side135_front_to_back_speed_max: 3.4,
  side135_front_to_back_current_deg: 55.0, side135_front_to_back_target_deg: 113.94009,
  side135_front_to_back: [26.91419, 26.15889, 18.81978, 25.55118],
  side135_slow: [17.49487, 2.66471, 6.56703, 22.85027], side135_slow_target_speed: 2.93906,
  pivot: [13.71576, 29.67206, 32.38897, 14.10811], pivot_slow: [6.27978, 32.77245, 7.71782, 19.74114], pivot_slow_target_speed: 3.21050,
  side_yaw_deg: 12.2463, side_direction_deg: 50.3356, side135_direction_deg: 113.1491, pivot_direction_deg: 160.8244,
  turn45: [8.91317, 19.45370, 34.48005, 5.01163], turn45_yaw_deg: 41.37735, turn45_direction_deg: 41.26830,
  turn45_target_speed_min: 4.29293, turn45_max_direction_deg: 51.62113, turn45_max_yaw_deg: 59.93355,
  turn45_yaw_rate_max_deg_s: 154.81691, turn45_yaw_coupling: -1.49791,
  stop: [18.3823, 18.0, 28.3411, 18.7495], stop_target_speed: 0.9819, stop_initial_speed: 2.0161,
  stop_forward_brake: 21.0, stop_diagonal_brake: 34.0, stop_other_brake: 18.0, stop_forward_deg: 30.0, stop_diagonal_deg: 80.0,
  turn: [18.79119, 14.66354, 13.56151, 15.65493], turn_yaw_deg: 69.84543, turn_direction_deg: 64.21185, turn_target_speed_min: 4.52071,
  turn135_direction_deg: 115.0, turn180_direction_deg: 150.0, turn_yaw_coupling: -0.25,
  fast_turn135_current_speed_min: 5.25, fast_turn135_target_speed_min: 4.6, fast_turn135: [31.26237, 62.89521, 62.27150, 5.05603],
  fast_turn180_current_speed_min: 4.75, fast_turn180_target_speed_min: 4.75, fast_turn180: [39.72145, 37.57581, 36.11129, 21.39129],
};
const WALK_ACCEL_BASE = 7.0, WALK_ACCEL_ERROR_GAIN = 0.5, WALK_STOP_BRAKE = 18.0;
const YAW_ACCEL = 1200.0, YAW_BRAKE = 900.0, YAW_MAX_RATE = 320.0;
export const YAW_LIMITS = { accel: YAW_ACCEL, brake: YAW_BRAKE, maxRate: YAW_MAX_RATE };  // deg/s², deg/s

function wrap(a) { let w = (a + PI) % TAU; if (w < 0) w += TAU; return w - PI; }  // std::fmod based
const hyp = (v) => Math.hypot(v.x, v.z);
function moveToward2(c, t, maxD) {
  const dx = t.x - c.x, dz = t.z - c.z, d = Math.hypot(dx, dz);
  if (d <= maxD || d < 1e-8) return { x: t.x, z: t.z };
  return { x: c.x + dx * maxD / d, z: c.z + dz * maxD / d };
}
function moveToward(c, t, maxD) { const d = t - c; return Math.abs(d) <= maxD ? t : c + Math.sign(d) * maxD; }
function rotate(v, a) { const c = Math.cos(a), s = Math.sin(a); return { x: c * v.x + s * v.z, z: -s * v.x + c * v.z }; }
const dirDeg = (v) => Math.atan2(v.x, v.z) * R2D;

export function signedAngleDelta(start, end, preferred = 0) {
  const d = wrap(end - start);
  if (Math.abs(Math.abs(d) - PI) < 1e-4 && Math.abs(preferred) > 1e-4) return Math.sign(preferred) * PI;
  return d;
}
export const directionFromAngle = (a) => ({ x: Math.sin(a), z: Math.cos(a) });

function circularSpeed(samples, direction) {
  let a = wrap(direction);
  if (a < samples[0][0]) a += TAU;
  for (let i = 0; i < samples.length; i++) {
    const f = samples[i], last = i + 1 >= samples.length, s = last ? samples[0] : samples[i + 1];
    const sa = last ? s[0] + TAU : s[0];
    if (a >= f[0] && a <= sa) { const span = sa - f[0], t = Math.abs(span) < 1e-8 ? 0 : (a - f[0]) / span; return f[1] * (1 - t) + s[1] * t; }
  }
  return samples[0][1];
}
export function directionalSpeedCap(mode, dir) { return circularSpeed(mode === Mode.Run ? RUN : WALK, dir); }

function moveYawMotor(previous, current, target, preferred, dt) {
  const error = signedAngleDelta(current, target, preferred);
  if (Math.abs(error) < 1e-10) return target;
  const rate = signedAngleDelta(previous, current) / Math.max(1e-8, dt);
  const sign = error >= 0 ? 1 : -1;
  const desiredAbsDeg = Math.min(YAW_MAX_RATE, Math.sqrt(Math.max(0, 2 * (YAW_BRAKE * D2R) * Math.abs(error))) * R2D);
  const desired = desiredAbsDeg * D2R * sign;
  const alongDeg = rate * R2D * sign;
  const limit = alongDeg > desiredAbsDeg ? YAW_BRAKE : YAW_ACCEL;
  const nr = moveToward(rate, desired, limit * D2R * dt);
  let step = nr * dt;
  if (Math.abs(step) > Math.abs(error)) step = error;
  return current + step;
}

const R = (a) => ({ accel: a[0], brake: a[1], lateral: a[2], reverse: a[3] });
function liveSectorRates(cur, tgt, resp, fallback) {
  const cs = hyp(cur), ts = hyp(tgt);
  if (resp === Response.Side135 && cs >= K.fast_turn135_current_speed_min && ts >= K.fast_turn135_target_speed_min) return R(K.fast_turn135);
  if ((resp === Response.Pivot || resp === Response.Turn180) && cs >= K.fast_turn180_current_speed_min && ts >= K.fast_turn180_target_speed_min) return R(K.fast_turn180);
  if (resp !== Response.Side90 && resp !== Response.Side135 && resp !== Response.Side135Slow) return fallback;
  if (cs < 1e-5 || ts < 1e-5) return fallback;
  const cd = Math.abs(dirDeg(cur)), td = Math.abs(dirDeg(tgt)), tsd = Math.abs(td - 90);
  if (resp === Response.Side90 && ts > K.side90_front_cross_target_speed_min && cd < K.side90_front_cross_forward_deg &&
    td < K.side90_front_cross_forward_deg && cur.x * tgt.x < 0) return R(K.side90_front_cross);
  if (resp === Response.Side90 && cs > K.side90_front_to_side_current_speed_min && ts > K.side90_front_to_side_target_speed_min &&
    ts < K.side90_front_to_side_target_speed_max && cd < K.side90_front_to_side_current_deg && tsd < K.side90_front_to_side_target_deg)
    return R(K.side90_front_to_side);
  if (resp === Response.Side135 || resp === Response.Side135Slow) {
    if (ts >= K.side135_front_to_side_speed_min && ts <= K.side135_front_to_side_speed_max && cd < K.side135_front_to_side_current_deg &&
      tsd < K.side135_front_to_side_target_deg) return R(K.side135_front_to_side);
    if (ts >= K.side135_back_to_front_speed_min && ts <= K.side135_back_to_front_speed_max && cd > K.side135_back_to_front_current_deg &&
      td < K.side135_back_to_front_target_deg) return R(K.side135_back_to_front);
    if (ts >= K.side135_back_to_side_speed_min && ts <= K.side135_back_to_side_speed_max && cd > K.side135_back_to_side_current_deg &&
      tsd < K.side135_back_to_side_target_deg && cur.x * tgt.x < 0) return R(K.side135_back_to_side);
    if (cs > K.side135_front_to_back_current_speed_min && ts >= K.side135_front_to_back_speed_min && ts <= K.side135_front_to_back_speed_max &&
      cd < K.side135_front_to_back_current_deg && td > K.side135_front_to_back_target_deg) return R(K.side135_front_to_back);
  }
  return fallback;
}
function responseRates(r) {
  switch (r) {
    case Response.YawOnly: return { accel: K.yaw_only_accel, brake: K.yaw_only_brake, lateral: K.lateral, reverse: K.reverse };
    case Response.Side90: return { accel: K.side90_accel, brake: K.side90_brake, lateral: K.side90_lateral, reverse: K.side90_reverse };
    case Response.Side135: return { accel: K.side135_accel, brake: K.side135_brake, lateral: K.side135_lateral, reverse: K.side135_reverse };
    case Response.Side135Slow: return R(K.side135_slow);
    case Response.Pivot: return R(K.pivot);
    case Response.PivotSlow: return R(K.pivot_slow);
    case Response.Stop: return R(K.stop);
    case Response.Turn45: return R(K.turn45);
    case Response.Turn90: case Response.Turn135: case Response.Turn180: return R(K.turn);
  }
  return { accel: K.accel, brake: K.brake, lateral: K.lateral, reverse: K.reverse };
}
function moveRunVelocity(cur, tgt, dt, resp) {
  const rates = liveSectorRates(cur, tgt, resp, responseRates(resp));
  const ts = hyp(tgt), cs = hyp(cur);
  if (resp === Response.Stop && ts < 1e-8 && cs > 1e-6) {
    const d = Math.abs(dirDeg(cur));
    rates.brake = d < K.stop_forward_deg ? K.stop_forward_brake : d < K.stop_diagonal_deg ? K.stop_diagonal_brake : K.stop_other_brake;
  }
  if (ts < 1e-8) return moveToward2(cur, { x: 0, z: 0 }, rates.brake * dt);
  const td = { x: tgt.x / ts, z: tgt.z / ts };
  let par = cur.x * td.x + cur.z * td.z;
  let lat = { x: cur.x - td.x * par, z: cur.z - td.z * par };
  const pr = par < 0 ? rates.reverse : ts < par ? rates.brake : rates.accel;
  par = moveToward(par, ts, pr * dt);
  lat = moveToward2(lat, { x: 0, z: 0 }, rates.lateral * dt);
  return { x: td.x * par + lat.x, z: td.z * par + lat.z };
}
function classifyRun(state, tv, yawError, dt) {
  const ts = hyp(tv), ss = hyp(state.velocity);
  let r = Response.Normal;
  if (ts > 1e-6 && ss > 1e-6) {
    const de = wrap(Math.atan2(tv.x, tv.z) - Math.atan2(state.velocity.x, state.velocity.z));
    const dd = Math.abs(de * R2D), yd = Math.abs(yawError * R2D);
    const yawRate = Math.abs(signedAngleDelta(state.previous_yaw, state.yaw) * R2D) / Math.max(1e-8, dt);
    if (dd < K.yaw_only_direction_deg && yd > K.yaw_only_yaw_deg && ts < K.yaw_only_target_speed_max) r = Response.YawOnly;
    else if (yd < K.side_yaw_deg && dd > K.side_direction_deg) {
      if (dd > K.pivot_direction_deg) r = ts < K.pivot_slow_target_speed ? Response.PivotSlow : Response.Pivot;
      else if (dd > K.side135_direction_deg) r = ts < K.side135_slow_target_speed ? Response.Side135Slow : Response.Side135;
      else r = Response.Side90;
    } else if (de * yawError > 0 && yd > K.turn45_yaw_deg && dd > K.turn45_direction_deg && ts > K.turn45_target_speed_min &&
      dd < K.turn45_max_direction_deg && yd < K.turn45_max_yaw_deg && yawRate < K.turn45_yaw_rate_max_deg_s) r = Response.Turn45;
    else if (de * yawError > 0 && yd > K.turn_yaw_deg && dd > K.turn_direction_deg && ts > K.turn_target_speed_min)
      r = dd > K.turn180_direction_deg ? Response.Turn180 : dd > K.turn135_direction_deg ? Response.Turn135 : Response.Turn90;
  }
  if (r === Response.Normal && ts < K.stop_target_speed && ss > K.stop_initial_speed) r = Response.Stop;
  return r;
}

export function newMoverState(x = 0, z = 0, yaw = 0) {
  return { position: { x, z }, velocity: { x: 0, z: 0 }, previous_yaw: yaw, yaw, distance: 0, response: Response.Normal };
}
export function cloneMover(s) {
  return { position: { ...s.position }, velocity: { ...s.velocity }, previous_yaw: s.previous_yaw, yaw: s.yaw, distance: s.distance, response: s.response };
}
// lab/robotics: the game's root self balancing (StandaloneSim locomotion.cpp RootBalanceSpring / IsRootBalanceActive):
// balance = { target: {x, z}, speedThreshold, inputThreshold, frequencyHz, dampingRatio, maximumSpeed, tolerance } (m, m/s)
export function isRootBalanceActive(state, intent, b) {
  return Math.min(1, Math.max(0, intent.speed_amplitude)) <= b.inputThreshold
    && state.velocity.x * state.velocity.x + state.velocity.z * state.velocity.z <= b.speedThreshold * b.speedThreshold;
}
// intent: {mode, speed_direction, speed_amplitude, orientation_yaw, speed_scale, turn_scale}
// balance (optional, prepared once per policy step): while active it replaces the planar motor with an implicit
// spring toward its target; yaw steering is unchanged
export function stepLocomotion(state, intent, dt, balance = null) {
  if (dt <= 0) return;
  const amp = Math.min(1, Math.max(0, intent.speed_amplitude));
  const ss = Math.min(1, Math.max(0, intent.speed_scale)), turn = Math.min(1, Math.max(0, intent.turn_scale));
  const targetSpeed = amp * ss * directionalSpeedCap(intent.mode, intent.speed_direction);
  const d = directionFromAngle(state.yaw + intent.speed_direction);
  let tv = { x: d.x * targetSpeed, z: d.z * targetSpeed };
  const preferred = signedAngleDelta(state.yaw, intent.orientation_yaw);
  const yawError = signedAngleDelta(state.yaw, intent.orientation_yaw, preferred);
  const fullYaw = moveYawMotor(state.previous_yaw, state.yaw, intent.orientation_yaw, preferred, dt);
  const newYaw = state.yaw + turn * signedAngleDelta(state.yaw, fullYaw, preferred);
  let resp = Response.Normal;
  if (balance && isRootBalanceActive(state, intent, balance)) {
    let ex = balance.target.x - state.position.x, ez = balance.target.z - state.position.z;
    const dist = Math.hypot(ex, ez), tol = balance.tolerance;
    if (tol === 0 || dist > tol) {  // inside a positive tolerance: no spring, damping or cap
      if (tol > 0) { const s = (dist - tol) / dist; ex *= s; ez *= s; }
      const w = 2 * Math.PI * balance.frequencyHz, kdt = w * w * dt, den = 1 + 2 * balance.dampingRatio * w * dt + kdt * dt;
      state.velocity = { x: (state.velocity.x + ex * kdt) / den, z: (state.velocity.z + ez * kdt) / den };
      const cap = Math.min(balance.maximumSpeed, balance.speedThreshold * (1 - 1e-9)), sp = hyp(state.velocity);
      if (sp > cap && sp > 0) state.velocity = { x: state.velocity.x * cap / sp, z: state.velocity.z * cap / sp };
    }
  } else if (intent.mode === Mode.Run) {
    resp = classifyRun(state, tv, yawError, dt);
    if (resp === Response.Turn45 || resp === Response.Turn90 || resp === Response.Turn135 || resp === Response.Turn180) {
      const coupling = resp === Response.Turn45 ? K.turn45_yaw_coupling : K.turn_yaw_coupling;
      if (Math.abs(coupling) > 1e-8) state.velocity = rotate(state.velocity, (newYaw - state.yaw) * coupling);
    }
    if (resp === Response.YawOnly && targetSpeed > 1e-6) {
      const f = Math.min(1, Math.abs(yawError * R2D) / 180);
      const boosted = Math.min(K.yaw_only_turn_speed_cap, targetSpeed + K.yaw_only_turn_speed_boost * f);
      if (boosted > targetSpeed) tv = { x: tv.x * boosted / targetSpeed, z: tv.z * boosted / targetSpeed };
    }
    state.velocity = moveRunVelocity(state.velocity, tv, dt, resp);
  } else if (targetSpeed < 1e-8 && hyp(state.velocity) > 1e-6) {
    resp = Response.Stop;
    state.velocity = moveToward2(state.velocity, { x: 0, z: 0 }, WALK_STOP_BRAKE * dt);
  } else {
    const maxAccel = WALK_ACCEL_BASE + WALK_ACCEL_ERROR_GAIN * Math.hypot(tv.x - state.velocity.x, tv.z - state.velocity.z);
    state.velocity = moveToward2(state.velocity, tv, maxAccel * dt);
  }
  const dx = state.velocity.x * dt, dz = state.velocity.z * dt;
  state.position.x += dx; state.position.z += dz;
  state.distance += Math.hypot(dx, dz);
  state.previous_yaw = state.yaw;
  state.yaw = newYaw;
  state.response = resp;
}
export function predictFutureRoots(state, intent, dt, n = 8, balance = null) {
  const out = [], p = cloneMover(state), pi = { ...intent };
  const worldDir = state.yaw + intent.speed_direction;
  for (let i = 0; i < n; i++) {
    stepLocomotion(p, pi, dt, balance);
    out.push({ x: p.position.x, z: p.position.z, yaw: p.yaw });
    pi.speed_direction = signedAngleDelta(p.yaw, worldDir);
  }
  return out;
}
