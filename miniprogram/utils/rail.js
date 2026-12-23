// 通用右侧滑动进度轨迹（与网页端滚动轨一致）
const fx = require("./fx");

function clamp01(x) { return Math.max(0, Math.min(1, x)); }

function update(page, top) {
  const enabled = fx.railOn();
  if (!enabled) {
    if (page.data.railOn || page.data.railShow !== false) {
      page.setData({ railOn: false, railEnd: false, railShow: false });
    }
    return;
  }
  const total = Math.max(1, page._railTotal || 1);
  const ratio = clamp01((Number(top) || 0) / total);
  const pct = Math.round((top > 0 ? Math.max(1, ratio * 100) : 0));
  const on = (Number(top) || 0) > 12;
  const end = pct >= 99;
  if (page.data.railPct === pct && page.data.railOn === on && page.data.railEnd === end && page.data.railShow !== false) return;
  page.setData({ railPct: pct, railOn: on, railEnd: end, railShow: true });
}

function measure(page) {
  try {
    const info = wx.getWindowInfo ? wx.getWindowInfo() : wx.getSystemInfoSync();
    const q = wx.createSelectorQuery().in(page);
    q.select(".page").boundingClientRect();
    q.selectViewport().scrollOffset();
    q.exec((res) => {
      const rect = res && res[0];
      const sc = (res && res[1]) || {};
      const vh = (info && info.windowHeight) || 700;
      const h = rect && rect.height ? rect.height : 0;
      page._railTotal = Math.max(1, h - vh);
      page._railReady = true;
      if (!fx.railOn()) {
        page.setData({ railOn: false, railEnd: false, railShow: false });
        return;
      }
      // 始终显示右侧轨迹，避免首屏内容异步加载时高度还没撑开导致轨迹被误隐藏
      page.setData({ railShow: true });
      update(page, typeof sc.scrollTop === "number" ? sc.scrollTop : 0);
    });
  } catch (e) { /* ignore */ }
}

function init(page) {
  page._railReady = false;
  let vh = 700;
  try {
    const info = wx.getWindowInfo ? wx.getWindowInfo() : wx.getSystemInfoSync();
    vh = (info && info.windowHeight) || 700;
  } catch (e) {}
  page._railTotal = Math.max(1, Math.round(vh * 1.4));
  const on = fx.railOn();
  page.setData({ railShow: on, railOn: false, railPct: 0, railEnd: false });
  setTimeout(() => measure(page), 380);
}

function refresh(page) {
  if (!fx.railOn()) {
    page.setData({ railOn: false, railEnd: false, railShow: false });
    return;
  }
  page.setData({ railShow: true });
  measure(page);
}

function onScroll(page, e) {
  const top = (e && e.scrollTop) || 0;
  update(page, top);
}

module.exports = { init, onScroll, measure, refresh };
