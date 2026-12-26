// 互动特效开关（滑动轨迹 / 点击波纹），保存在本地存储，设置页可开关
const KEY_RAIL = "ss_fx_rail";
const KEY_TAP = "ss_fx_tap";
const LIFE = 720;
const SPARK_LIFE = 620;
const MAX_POINTS = 32;
const MAX_SPARKS = 28;
const DPR_CAP = 1.5; // 拖尾是柔光效果，1.5 倍分辨率足够清晰，能明显降低手机端 Canvas 填充压力
const DRAG_DIST2 = 64; // 手指移动超过 8px 才启动流光，轻触按钮不再初始化/播放 Canvas 动画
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
  ctx.beginPath();
  ctx.fillStyle = g;
  ctx.arc(st.glowX, st.glowY, r, 0, Math.PI * 2);
  ctx.fill();
  // 用一圈半透明柔光替代 shadowBlur：视觉接近，真机绘制快很多
  ctx.beginPath();
  ctx.fillStyle = "rgba(255,214,240," + (0.32 * a).toFixed(3) + ")";
  ctx.arc(st.glowX, st.glowY, 13, 0, Math.PI * 2);
  ctx.fill();
  ctx.beginPath();
  ctx.fillStyle = "rgba(255,255,255," + (0.92 * a).toFixed(3) + ")";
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
  st.lastDraw = 0;
  try { st.ctx.clearRect(0, 0, st.w, st.h); } catch (e) { /* ignore */ }
}

function loop(st) {
  if (!railOn()) { clearState(st); return; }
  const now = Date.now();
  // 高刷屏限到约 60fps，避免 120Hz 下双倍空耗
  if (st.lastDraw && now - st.lastDraw < 15) { schedule(st); return; }
  st.lastDraw = now;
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
        ctx.lineWidth = 12 + lf0 * 18;
        ctx.stroke();
      }
      // 主拖尾流光（用宽底层模拟柔光，不逐段开 shadowBlur，真机帧率更稳）
      for (let i2 = 1; i2 < alive.length; i2++) {
        const a = alive[i2 - 1], b = alive[i2];
        const life = Math.max(0, 1 - (now - b.t) / LIFE);
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
        ctx.strokeStyle = "rgba(" + mixColor(life) + "," + (0.18 + life * 0.74).toFixed(3) + ")";
        ctx.lineWidth = 1.4 + life * 5.2;
        ctx.stroke();
      }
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
      ctx.fillStyle = "rgba(236,72,153," + (sa * 0.22).toFixed(3) + ")";
      ctx.arc(sx, sy, sr * 2.1, 0, Math.PI * 2);
      ctx.fill();
      ctx.beginPath();
      ctx.fillStyle = "rgba(255," + Math.round(190 + 55 * sa) + ",246," + (sa * 0.9).toFixed(3) + ")";
      ctx.arc(sx, sy, sr, 0, Math.PI * 2);
      ctx.fill();
    }
  } catch (e) {
    st.running = false;
    st.raf = 0;
    st.rafIsCanvas = false;
    return;
  }

  schedule(st);
}

function schedule(st) {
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
  const dpr = Math.min(DPR_CAP, Number(sys.pixelRatio) || DPR_CAP);
  canvas.width = Math.max(1, Math.floor(w * dpr));
  canvas.height = Math.max(1, Math.floor(h * dpr));
  try { ctx.setTransform(dpr, 0, 0, dpr, 0, 0); } catch (e) {
    try { ctx.scale(dpr, dpr); } catch (e2) { /* ignore */ }
  }
  return {
    canvas: canvas, ctx: ctx, w: w, h: h, dpr: dpr,
    pts: [], sparks: [], running: false, raf: 0, rafIsCanvas: false,
    lastPush: 0, lastDraw: 0, touchActive: false,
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
      const ended = !!page._fxTouchEnded;
      page._fxTouchEnded = false;
      let last = null;
      for (let i = 0; i < pending.length; i++) {
        const p = pending[i];
        if (!st.lastPush || p.immediate || p.t - st.lastPush >= 14) {
          st.lastPush = p.t;
          pushState(st, p.x, p.y, p.t);
        }
        last = p;
      }
      if (last) {
        const now = Date.now();
        st.glowX = last.x;
        st.glowY = last.y;
        st.lastTouchAt = last.t || now;
        st.touchActive = !ended;
        st.glowOn = !ended;
        st.glowEndAt = ended ? now : 0;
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
  const type = e && e.type;
  // touchstart 只记起点，不初始化画布、不启动动画：轻触按钮/打开弹层/系统选择器不再卡顿
  if (type === "touchstart" || !page._fxStart) {
    page._fxStart = { x: p.x, y: p.y, t: now };
    page._fxDragging = false;
    page._fxTouchEnded = false;
    return;
  }
  const startPos = page._fxStart;
  if (!page._fxDragging) {
    const dx = p.x - startPos.x;
    const dy = p.y - startPos.y;
    if (dx * dx + dy * dy < DRAG_DIST2) return;
    page._fxDragging = true;
    page._fxTouchEnded = false;
    if (page._fxTrail) {
      const old = page._fxTrail;
      old.pts = [];
      old.sparks = [];
      old.lastPush = 0;
    } else {
      page._fxPending = [{ x: startPos.x, y: startPos.y, t: startPos.t, immediate: true }];
    }
  }
  if (!page._fxTrail) {
    if (page._fxTrailFailed) return;
    const list = page._fxPending || (page._fxPending = []);
    list.push({ x: p.x, y: p.y, t: now, immediate: false });
    if (list.length > 36) list.shift();
    if (now >= (page._fxTrailRetryAt || 0)) initTrail(page);
    return;
  }
  const st = page._fxTrail;
  st.glowOn = true;
  st.glowEndAt = 0;
  st.glowX = p.x;
  st.glowY = p.y;
  st.lastTouchAt = now;
  st.touchActive = true;
  if (st.lastPush && now - st.lastPush < 14) {
    start(st);
    return;
  }
  st.lastPush = now;
  pushState(st, p.x, p.y, now);
  start(st);
}

function end(page) {
  if (!page) return;
  page._fxStart = null;
  page._fxDragging = false;
  page._fxTouchEnded = true;
  if (page._fxTrailPending) return; // 极快甩动时等画布初始化完成，再补画一次并淡出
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
  page._fxStart = null;
  page._fxDragging = false;
  page._fxTouchEnded = false;
  page._fxPending = [];
  if (page._fxTrail) clearState(page._fxTrail);
}

module.exports = { railOn, tapOn, setRail, setTap, tap, move, end, clear };