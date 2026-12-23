// 互动特效开关（滑动轨迹 / 点击波纹），保存在本地存储，设置页可开关
const KEY_RAIL = "ss_fx_rail";
const KEY_TAP = "ss_fx_tap";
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

module.exports = { railOn, tapOn, setRail, setTap, tap };
