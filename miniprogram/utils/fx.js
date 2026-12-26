// 互动特效开关（滑动轨迹 / 点击波纹），保存在本地存储，设置页可开关
const KEY_RAIL = "ss_fx_rail";
const KEY_TAP = "ss_fx_tap";
const LIFE = 720;
const SPARK_LIFE = 620;
const MAX_POINTS = 40;
const MAX_SPARKS = 44;
let seq = 0;

function readBool(key, def) {
  try {
    const v = wx.getStorageSync(key);
    if (v === "" || v === undefined || v === null) return def;
    return !!v;
  } catch (e) { return def; }
}

function railOn() { return readBool(KEY_RAIL, true); }
function tapOn() { return readBool(KEY_TAP, true); }
function setRail(on) { try { wx.setStorageSync(KEY_RAIL, !!on); } catch (e) {} }
function setTap(on) { try { wx.setStorageSync(KEY_TAP, !!on); } catch (e) {} }

function point(e) {
  if (!e) return { x: 0, y: 0 };
  const t = (e.touches && e.touches[0]) || (e.changedTouches && e.changedTouches[0]);
  if (t) return { x: t.clientX || 0, y: t.clientY || 0 };
  if (e.detail && (e.detail.x !== undefined || e.detail.y !== undefined)) {
    return { x: e.detail.x || 0, y: e.detail.y || 0 };
  }
  return { x: 0, y: 0 };
}

function tap(page, e) {
  if (!page || !tapOn()) return;
  const p = point(e);
  const id = ++seq;
  const list = (page.data.fxTaps || []).slice(-5);
  list.push({ id: id, x: Math.round(p.x), y: Math.round(p.y) });
  page.setData({ fxTaps: list });
  setTimeout(() => {
    try {
      if (!page || !page.data) return;
      const next = (page.data.fxTaps || []).filter((it) => it.id !== id);
      if (next.length !== (page.data.fxTaps || []).length) page.setData({ fxTaps: next });
    } catch (err) { /* ignore */ }
  }, 620);
}

/* ---------------- 滑动轨迹：Canvas 2D 流光拖尾（与网页端同一套参数与算法） ---------------- */

function windowInfo() {
  try {
    if (wx.getWindowInfo) return wx.getWindowInfo() || {};
    if (wx.getSystemInfoSync) return wx.getSystemInfoSync() || {};
  } catch (e) { /* ignore */ }
  return {};
}

function mixColor(life) {
  // 头部偏桃粉、尾部偏紫，随生命平滑过渡（与网页端一致）
  const t = Math.max(0, Math.min(1, life));
  const r = Math.round(124 + (236 - 124) * t);
  const g = Math.round(92 + (72 - 92) * t);
  const bl = Math.round(255 + (153 - 255) * t);
  return r + "," + g + "," + bl;
}

function pushState(st, x, y, now) {
  st.pts.push({ x: x, y: y, t: now });
  if (st.pts.length > MAX_POINTS) st.pts.shift();
  spawnSparks(st, x, y, now);
}

function spawnSparks(st, x, y, now) {
  for (let k = 0; k < 2; k++) {
    const ang = Math.random() * Math.PI * 2;
    const sp = 16 + Math.random() * (st.touchActive ? 54 : 42);
    st.sparks.push({
      x: x, y: y, t: now,
      vx: Math.cos(ang) * sp + (Math.random() - 0.5) * 18,
      vy: Math.sin(ang) * sp + 10 + Math.random() * 20,
      rad: 1.4 + Math.random() * 2.6,
      life: SPARK_LIFE * (0.55 + Math.random() * 0.45)
    });
  }
  if (st.sparks.length > MAX_SPARKS) st.sparks.splice(0, st.sparks.length - MAX_SPARKS);
}

function drawHead(ctx, x, y, alpha, scale) {
  scale = scale || 1;
  const hr = (8 + alpha * 12) * scale;
  const hg = ctx.createRadialGradient(x, y, 0, x, y, hr);
  hg.addColorStop(0, "rgba(255,255,255," + (alpha * 0.96).toFixed(3) + ")");
  hg.addColorStop(0.26, "rgba(255,214,240," + (alpha * 0.78).toFixed(3) + ")");
  hg.addColorStop(0.60, "rgba(236,72,153," + (alpha * 0.46).toFixed(3) + ")");
  hg.addColorStop(1, "rgba(124,92,255,0)");
  ctx.save();
  ctx.shadowBlur = 0;
  ctx.beginPath();
  ctx.fillStyle = hg;
  ctx.arc(x, y, hr, 0, Math.PI * 2);
  ctx.fill();
  ctx.beginPath();
  ctx.fillStyle = "rgba(255,255,255," + (alpha * 0.86).toFixed(3) + ")";
  ctx.arc(x, y, Math.max(2.2, 3.4 * scale), 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
}

function drawGlow(ctx, st, now) {
  // 对应网页端 .fx-hover-glow.touch：98px 径向光晕 + 12px 白色光芯 + 1.8s 呼吸脉冲
  if (!st.glowOn && !st.glowEndAt) return 0;
  let alpha = 1;
  if (!st.glowOn) {
    alpha = Math.max(0, 1 - (now - st.glowEndAt) / 220);
    if (alpha <= 0) { st.glowEndAt = 0; return 0; }
  }
  const pulse = 0.5 - 0.5 * Math.cos(((now % 1800) / 1800) * Math.PI * 2);
  const a = alpha * (0.78 + 0.22 * pulse);
  const r = 49;
  const g = ctx.createRadialGradient(st.glowX, st.glowY, 0, st.glowX, st.glowY, r);
  g.addColorStop(0, "rgba(255,255,255," + (0.95 * a).toFixed(3) + ")");
  g.addColorStop(0.22, "rgba(255,214,240," + (0.78 * a).toFixed(3) + ")");
  g.addColorStop(0.48, "rgba(236,72,153," + (0.40 * a).toFixed(3) + ")");
  g.addColorStop(0.72, "rgba(124,92,255,0)");
  ctx.save();
  ctx.shadowBlur = 0;
  ctx.beginPath();
  ctx.fillStyle = g;
  ctx.arc(st.glowX, st.glowY, r, 0, Math.PI * 2);
  ctx.fill();
  ctx.beginPath();
  ctx.fillStyle = "rgba(255,255,255," + (0.92 * a).toFixed(3) + ")";
  ctx.shadowBlur = 12 * a;
  ctx.shadowColor = "rgba(255,255,255," + (0.9 * a).toFixed(3) + ")";
  ctx.arc(st.glowX, st.glowY, 6, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();
  return a;
}

function cancelFrame(st) {
  if (!st || !st.raf) return;
  try {
    if (st.rafIsCanvas && st.canvas && st.canvas.cancelAnimationFrame) {
      st.canvas.cancelAnimationFrame(st.raf);
    } else {
      clearTimeout(st.raf);
    }
  } catch (e) { /* ignore */ }
  st.raf = 0;
  st.rafIsCanvas = false;
}

function clearState(st) {
  if (!st) return;
  cancelFrame(st);
  st.pts = [];
  st.sparks = [];
  st.running = false;
  st.glowOn = false;
  st.glowEndAt = 0;
  st.touchActive = false;
  st.lastPush = 0;
  try { st.ctx.clearRect(0, 0, st.w, st.h); } catch (e) { /* ignore */ }
}

function loop(st) {
  if (!railOn()) { clearState(st); return; }
  const now = Date.now();
  const ctx = st.ctx;
  const w = st.w, h = st.h;
  ctx.clearRect(0, 0, w, h);

  // 没有收到 touchend（例如被弹层拦截）时的兜底：手指停住后自动淡出光晕
  if (st.glowOn && st.lastTouchAt && now - st.lastTouchAt > 700) {
    st.glowOn = false;
    st.glowEndAt = now;
  }
  const glowAlpha = drawGlow(ctx, st, now);

  const alive = st.pts.filter((p) => now - p.t < LIFE);
  st.pts = alive;
  st.sparks = st.sparks.filter((s) => now - s.t < s.life);
  if (!alive.length && !st.sparks.length && !glowAlpha) {
    st.running = false;
    st.raf = 0;
    st.rafIsCanvas = false;
    return;
  }

  ctx.lineCap = "round";
  ctx.lineJoin = "round";
  try {
    if (alive.length > 1) {
      // 外发光底层
      for (let i = 1; i < alive.length; i++) {
        const a0 = alive[i - 1], b0 = alive[i];
        const lf0 = Math.max(0, 1 - (now - b0.t) / LIFE);
        ctx.beginPath();
        ctx.moveTo(a0.x, a0.y);
        ctx.lineTo(b0.x, b0.y);
        ctx.strokeStyle = "rgba(" + mixColor(lf0) + "," + (lf0 * 0.22).toFixed(3) + ")";
        ctx.lineWidth = 10 + lf0 * 16;
        ctx.shadowBlur = 24 * lf0;
        ctx.shadowColor = "rgba(236,72,153," + (lf0 * 0.55).toFixed(3) + ")";
        ctx.stroke();
      }
      // 主拖尾流光
      ctx.shadowBlur = 0;
      for (let i2 = 1; i2 < alive.length; i2++) {
        const a = alive[i2 - 1], b = alive[i2];
        const life = Math.max(0, 1 - (now - b.t) / LIFE);
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
        ctx.strokeStyle = "rgba(" + mixColor(life) + "," + (0.18 + life * 0.74).toFixed(3) + ")";
        ctx.lineWidth = 1.2 + life * 4.8;
        ctx.shadowBlur = 14 * life;
        ctx.shadowColor = "rgba(236,72,153," + (life * 0.62).toFixed(3) + ")";
        ctx.stroke();
      }
      ctx.shadowBlur = 0;
    }
    if (alive.length) {
      const head = alive[alive.length - 1];
      const hlf = Math.max(0.2, 1 - (now - head.t) / LIFE);
      drawHead(ctx, head.x, head.y, hlf, st.touchActive ? 1.18 : 1);
    }
    // 星屑粒子
    for (let j = 0; j < st.sparks.length; j++) {
      const s = st.sparks[j];
      const age = (now - s.t) / s.life;
      const sa = Math.max(0, 1 - age);
      const sx = s.x + s.vx * (now - s.t) / 1000;
      const sy = s.y + s.vy * (now - s.t) / 1000 + 28 * age * age;
      const sr = s.rad * (0.5 + sa * 0.8);
      ctx.beginPath();
      ctx.fillStyle = "rgba(255," + Math.round(190 + 55 * sa) + ",246," + (sa * 0.9).toFixed(3) + ")";
      ctx.shadowBlur = 12 * sa;
      ctx.shadowColor = "rgba(236,72,153," + (sa * 0.6).toFixed(3) + ")";
      ctx.arc(sx, sy, sr, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.shadowBlur = 0;
  } catch (e) {
    st.running = false;
    st.raf = 0;
    st.rafIsCanvas = false;
    return;
  }

  const tick = () => loop(st);
  try {
    if (st.canvas && typeof st.canvas.requestAnimationFrame === "function") {
      st.raf = st.canvas.requestAnimationFrame(tick);
      st.rafIsCanvas = true;
    } else {
      st.raf = setTimeout(tick, 16);
      st.rafIsCanvas = false;
    }
  } catch (e) {
    st.running = false;
    st.raf = 0;
    st.rafIsCanvas = false;
  }
}

function start(st) {
  if (!st || st.running) return;
  st.running = true;
  loop(st);
}

function makeState(info) {
  const canvas = info && info.node;
  if (!canvas || typeof canvas.getContext !== "function") return null;
  let ctx = null;
  try { ctx = canvas.getContext("2d"); } catch (e) { return null; }
  if (!ctx) return null;
  const sys = windowInfo();
  const w = info.width || sys.windowWidth || 375;
  const h = info.height || sys.windowHeight || 667;
  const dpr = Math.min(2, Number(sys.pixelRatio) || 2);
  canvas.width = Math.max(1, Math.floor(w * dpr));
  canvas.height = Math.max(1, Math.floor(h * dpr));
  try { ctx.setTransform(dpr, 0, 0, dpr, 0, 0); } catch (e) {
    try { ctx.scale(dpr, dpr); } catch (e2) { /* ignore */ }
  }
  return {
    canvas: canvas, ctx: ctx, w: w, h: h, dpr: dpr,
    pts: [], sparks: [], running: false, raf: 0, rafIsCanvas: false,
    lastPush: 0, touchActive: false,
    glowOn: false, glowX: 0, glowY: 0, glowEndAt: 0, lastTouchAt: 0
  };
}

function initTrail(page) {
  if (!page || page._fxTrail || page._fxTrailPending) return;
  if (typeof wx.createSelectorQuery !== "function") {
    page._fxTrailFailed = true;
    return;
  }
  page._fxTrailPending = true;
  try {
    const q = wx.createSelectorQuery().in(page);
    q.select("#fxTrail").fields({ node: true, size: true }).exec((res) => {
      page._fxTrailPending = false;
      const st = makeState(res && res[0]);
      if (!st) {
        page._fxTrailRetryAt = Date.now() + 500;
        return;
      }
      page._fxTrail = st;
      page._fxTrailFailed = false;
      const pending = page._fxPending || [];
      page._fxPending = [];
      let last = null;
      for (let i = 0; i < pending.length; i++) {
        const p = pending[i];
        if (!st.lastPush || p.immediate || p.t - st.lastPush >= 14) {
          st.lastPush = p.t;
          st.touchActive = true;
          pushState(st, p.x, p.y, p.t);
        }
        last = p;
      }
      if (last) {
        st.glowOn = true;
        st.glowEndAt = 0;
        st.glowX = last.x;
        st.glowY = last.y;
        st.lastTouchAt = last.t || Date.now();
        st.touchActive = true;
        start(st);
      }
    });
  } catch (e) {
    page._fxTrailPending = false;
    page._fxTrailFailed = true;
  }
}

function move(page, e) {
  if (!page || !railOn()) return;
  const p = point(e);
  const now = Date.now();
  const immediate = !!(e && e.type === "touchstart");
  if (!page._fxTrail) {
    if (page._fxTrailFailed) return;
    const list = page._fxPending || (page._fxPending = []);
    list.push({ x: p.x, y: p.y, t: now, immediate: immediate });
    if (list.length > 32) list.shift();
    if (Date.now() >= (page._fxTrailRetryAt || 0)) initTrail(page);
    return;
  }
  const st = page._fxTrail;
  st.glowOn = true;
  st.glowEndAt = 0;
  st.glowX = p.x;
  st.glowY = p.y;
  st.lastTouchAt = now;
  st.touchActive = true;
  if (!immediate && st.lastPush && now - st.lastPush < 14) {
    start(st);
    return;
  }
  st.lastPush = now;
  pushState(st, p.x, p.y, now);
  start(st);
}

function end(page) {
  if (!page) return;
  page._fxPending = [];
  const st = page._fxTrail;
  if (!st) return;
  st.touchActive = false;
  if (st.glowOn) {
    st.glowOn = false;
    st.glowEndAt = Date.now();
    start(st);
  }
}

function clear(page) {
  if (!page) return;
  page._fxPending = [];
  if (page._fxTrail) clearState(page._fxTrail);
}

module.exports = { railOn, tapOn, setRail, setTap, tap, move, end, clear };