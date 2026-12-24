// 「我的诗单」本地存储（与背诵页 / 我的页共用 poemQueueV1）
const KEY = "poemQueueV1";
const MAX_SIZE = 3340;

function _readRaw() {
  let saved = null;
  try {
    saved = wx.getStorageSync(KEY);
  } catch (e) {
    saved = null;
  }
  if (!saved || typeof saved !== "object" || !Array.isArray(saved.list)) return null;
  return saved;
}

function read() {
  const saved = _readRaw();
  if (!saved) return { list: [], mode: "random", index: 0, exists: false };
  const mode = ["random", "asc", "desc"].indexOf(saved.mode) >= 0 ? saved.mode : "random";
  const index = Math.max(0, Math.min(Math.max(0, saved.list.length - 1), Number(saved.index) || 0));
  return { list: saved.list, mode: mode, index: index, exists: true };
}

function write(list, mode, index, extra) {
  const arr = Array.isArray(list) ? list : [];
  const safeMode = ["random", "asc", "desc"].indexOf(mode) >= 0 ? mode : "random";
  const safeIndex = arr.length ? Math.max(0, Math.min(arr.length - 1, Number(index) || 0)) : 0;
  const payload = Object.assign({}, extra || {}, { list: arr, mode: safeMode, index: safeIndex });
  try {
    wx.setStorageSync(KEY, payload);
  } catch (e) {
    /* ignore */
  }
  return payload;
}

function normalize(p) {
  if (!p) return null;
  const id = Number(p.id) || 0;
  if (!id) return null;
  return {
    id: id,
    title: p.title || "",
    author: p.author || "佚名",
    dynasty: p.dynasty || ""
  };
}

function count() {
  return read().list.length;
}

function has(id) {
  const n = Number(id) || 0;
  if (!n) return false;
  return read().list.some(function (x) { return Number(x.id) === n; });
}

function countMatches(ids) {
  const map = {};
  (ids || []).forEach(function (id) { map[Number(id)] = true; });
  return read().list.filter(function (x) { return !!map[Number(x.id)]; }).length;
}

/**
 * 批量加入诗单：自动去重，超出上限的忽略。
 * 返回 { added, skipped, total, full }，其中 skipped 只统计原本已在诗单里的篇数。
 */
function addPoems(poems) {
  const st = read();
  const list = st.list.slice();
  const seen = {};
  list.forEach(function (x) { seen[Number(x.id)] = true; });
  let added = 0;
  let skipped = 0;
  let full = false;
  (poems || []).forEach(function (raw) {
    const p = normalize(raw);
    if (!p || seen[p.id]) {
      if (p && seen[p.id]) skipped += 1;
      return;
    }
    if (list.length >= MAX_SIZE) {
      full = true;
      return;
    }
    seen[p.id] = true;
    list.push(p);
    added += 1;
  });
  if (added) write(list, st.mode, st.index, { inited: true });
  return { added: added, skipped: skipped, total: read().list.length, full: full };
}

/**
 * 按 id 批量移出诗单（允许清空；清空后背诵页不会自动回填精选）。
 * 返回 { removed, remaining, total }。
 */
function removeIds(ids) {
  const drop = {};
  (ids || []).forEach(function (id) {
    const n = Number(id) || 0;
    if (n) drop[n] = true;
  });
  const st = read();
  const before = st.list.length;
  const keep = st.list.filter(function (x) { return !drop[Number(x.id)]; });
  const removed = before - keep.length;
  if (!removed) return { removed: 0, remaining: before, total: before };
  let idx = st.index;
  const cur = st.list[idx];
  if (cur && drop[Number(cur.id)]) {
    const curId = Number(cur.id);
    idx = keep.findIndex(function (x) { return Number(x.id) > curId; });
    if (idx < 0) idx = 0;
  }
  write(keep, st.mode, idx, { inited: true });
  return { removed: removed, remaining: keep.length, total: keep.length };
}

module.exports = {
  KEY: KEY,
  MAX_SIZE: MAX_SIZE,
  read: read,
  write: write,
  count: count,
  has: has,
  countMatches: countMatches,
  addPoems: addPoems,
  removeIds: removeIds
};