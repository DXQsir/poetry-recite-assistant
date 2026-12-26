const app = getApp();
const api = require("../../utils/api");
const queue = require("../../utils/queue");
const rail = require("../../utils/rail");
const fx = require("../../utils/fx");

const PAGE_SIZE = 30;

function newSeed() {
  return String(Date.now()) + Math.floor(Math.random() * 100000);
}

Page({
  data: {
    fxTaps: [],
    fxTrail: [],
    loading: true,
    error: "",
    keyword: "",
    filters: { stages: [], dynasties: [], authors: [], emotions: [], genres: [] },
    pickerRange: { stages: [], dynasties: [], authors: [], emotions: [], genres: [] },
    sel: { stage: 0, dynasty: 0, author: 0, emotion: 0, genre: 0 },
    selLabel: { stage: "学段", dynasty: "朝代", author: "作者", emotion: "情绪", genre: "体裁" },
    total: 0,
    list: [],
    offset: 0,
    hasMore: true,
    listLoading: false,
    activeCount: 0,
    featured: false,
    seed: "",
    favIds: [],
    stats: {},
    // 列表排序：随机 / 正序 / 倒序
    orderMode: "random",
    // 批量管理
    batch: false,
    selCount: 0,
    showPlanSheet: false,
    planAct: "add",
    plans: [],
    // 按筛选条件加入 / 移出诗单
    queueCount: 0,
    queueBusy: false,
    // 滑动轨迹
    railOn: false,
    railPct: 0,
    railEnd: false
  },

  onLoad() {
    this._loadedOnce = false;
    this._selMap = {};
    this.setData({ seed: newSeed() });
    this.syncQueueCount();
    this.syncFavs();
    this.loadFilters();
  },

  onReady() {
    rail.init(this);
  },

  onPageScroll(e) {
    rail.onScroll(this, e);
  },

  onShow() {
    rail.refresh(this);
    this.syncQueueCount();
    if (this._loadedOnce) {
      this.syncFavs();
      if (this._needReload) {
        this._needReload = false;
        this.reload();
      }
    }
  },

  onReachBottom() {
    if (this.data.hasMore && !this.data.listLoading) this.loadList(false);
  },

  syncFavs() {
    api
      .get("/api/favorites")
      .then((res) => {
        const ids = (res.ids || (res.favorites || []).map((x) => x.id) || []).map(Number).filter(Boolean);
        const map = {};
        ids.forEach((id) => (map[id] = true));
        const list = (this.data.list || []).map((p) => Object.assign({}, p, { fav: !!map[p.id] }));
        this.setData({ favIds: ids, list: list });
      })
      .catch(() => {});
  },

  loadFilters() {
    app
      .ensure()
      .then((boot) => {
        const f = boot.filters || {};
        const prepend = (arr, label) => [label].concat((arr || []).slice(0, 300));
        const range = {
          stages: prepend(f.stages, "全部学段"),
          dynasties: prepend(f.dynasties, "全部朝代"),
          authors: prepend(f.authors, "全部作者"),
          emotions: prepend(f.emotions, "全部情绪"),
          genres: prepend(f.genres, "全部体裁")
        };
        this.setData({
          filters: f,
          pickerRange: range,
          loading: false,
          stats: boot.stats || {}
        });
        this.reload(false);
        this._loadedOnce = true;
        rail.measure(this);
      })
      .catch((err) => this.setData({ loading: false, error: err.message }));
  },

  onKeyword(e) {
    this.setData({ keyword: e.detail.value });
  },

  retry() {
    this.setData({ loading: true, error: "" });
    try {
      app.resetBoot();
    } catch (e) {
      /* ignore */
    }
    this.loadFilters();
  },

  onSearch() {
    this.exitBatch();
    this.reload();
  },

  clearKeyword() {
    this.setData({ keyword: "" });
    this.reload();
  },

  onPick(e) {
    const key = e.currentTarget.dataset.key;
    const idx = Number(e.detail.value);
    const sel = this.data.sel;
    sel[key] = idx;
    const rangeKey = {
      stage: "stages",
      dynasty: "dynasties",
      author: "authors",
      emotion: "emotions",
      genre: "genres"
    };
    const defaults = {
      stage: "学段",
      dynasty: "朝代",
      author: "作者",
      emotion: "情绪",
      genre: "体裁"
    };
    const label = this.data.selLabel;
    label[key] = idx > 0 ? this.data.pickerRange[rangeKey[key]][idx] : defaults[key];
    this.exitBatch();
    this.setData({ sel: sel, selLabel: label }, () => this.reload());
  },

  reset() {
    this.exitBatch();
    this.setData(
      {
        keyword: "",
        featured: false,
        seed: newSeed(),
        sel: { stage: 0, dynasty: 0, author: 0, emotion: 0, genre: 0 },
        selLabel: { stage: "学段", dynasty: "朝代", author: "作者", emotion: "情绪", genre: "体裁" }
      },
      () => this.reload(false)
    );
  },

  toggleFeatured() {
    this.exitBatch();
    this.setData({ featured: !this.data.featured, seed: newSeed() }, () => this.reload(false));
  },

  /* ---------------- 列表排序：随机 / 正序 / 倒序 ---------------- */
  setOrder(e) {
    const mode = e.currentTarget.dataset.mode;
    if (!mode || mode === this.data.orderMode) {
      if (mode === "random") this.shuffle();
      return;
    }
    this.exitBatch();
    const patch = { orderMode: mode, seed: mode === "random" ? newSeed() : "" };
    this.setData(patch, () => {
      this.reload(false);
      wx.pageScrollTo({ scrollTop: 0, duration: 160 });
      app.toast(mode === "random" ? "已切换：随机换一批" : mode === "asc" ? "已切换：按顺序浏览" : "已切换：按逆序浏览");
    });
  },

  shuffle() {
    if (this.data.orderMode !== "random") {
      this.setData({ orderMode: "random", seed: newSeed() }, () => this.reload(false));
      return;
    }
    this.setData({ seed: newSeed() }, () => {
      this.reload(false);
      wx.pageScrollTo({ scrollTop: 0, duration: 160 });
    });
  },

  /* ---------------- 批量自选：收藏 / 取消收藏 / 加入计划 ---------------- */
  toggleBatch() {
    if (this.data.batch) {
      this.exitBatch();
      return;
    }
    this._selMap = {};
    this.setData({ batch: true, selCount: 0 }, () => {
      const list = (this.data.list || []).map((p) => Object.assign({}, p, { checked: false }));
      this.setData({ list: list });
      try { wx.vibrateShort({ type: "light" }); } catch (e) { /* ignore */ }
    });
  },

  exitBatch() {
    if (!this.data.batch && !this.data.selCount) return;
    this._selMap = {};
    const patch = { batch: false, selCount: 0, showPlanSheet: false };
    if ((this.data.list || []).some((p) => p.checked)) {
      patch.list = (this.data.list || []).map((p) => Object.assign({}, p, { checked: false }));
    }
    this.setData(patch);
  },

  onRowTap(e) {
    if (!this.data.batch) {
      this.openPoem(e);
      return;
    }
    this.toggleSelect(e);
  },

  toggleSelect(e) {
    const id = Number(e.currentTarget.dataset.id);
    const index = Number(e.currentTarget.dataset.index);
    if (!id) return;
    const on = !this._selMap[id];
    if (on) this._selMap[id] = true;
    else delete this._selMap[id];
    const patch = { selCount: Object.keys(this._selMap).length };
    if (!isNaN(index) && index >= 0) patch["list." + index + ".checked"] = on;
    this.setData(patch);
  },

  selectedIds() {
    return Object.keys(this._selMap || {}).map(Number).filter(Boolean);
  },

  selectPage() {
    const list = this.data.list || [];
    const patch = {};
    list.forEach((p, i) => {
      if (p.id > 0) {
        this._selMap[p.id] = true;
        patch["list." + i + ".checked"] = true;
      }
    });
    patch.selCount = Object.keys(this._selMap).length;
    this.setData(patch);
  },

  selectAllResults() {
    const url = "/api/poems?" + this.buildQuery(0, true);
    app.toast("正在选中全部筛选结果…");
    api
      .get(url)
      .then((res) => {
        const ids = (res.ids || []).map(Number).filter(Boolean);
        ids.forEach((id) => (this._selMap[id] = true));
        const patch = { selCount: Object.keys(this._selMap).length };
        (this.data.list || []).forEach((p, i) => {
          if (this._selMap[p.id]) patch["list." + i + ".checked"] = true;
        });
        this.setData(patch);
        app.toast("已选中全部 " + ids.length + " 篇");
      })
      .catch((err) => app.toast(err.message));
  },

  clearSel() {
    this._selMap = {};
    const patch = { selCount: 0 };
    (this.data.list || []).forEach((p, i) => {
      if (p.checked) patch["list." + i + ".checked"] = false;
    });
    this.setData(patch);
  },

  batchFav(e) {
    const act = e.currentTarget.dataset.act === "remove" ? "remove" : "add";
    const ids = this.selectedIds();
    if (!ids.length) {
      app.toast("请先点选篇目");
      return;
    }
    api
      .post("/api/favorites/batch", { poem_ids: ids, action: act })
      .then((res) => {
        const favIds = (res.ids || []).map(Number);
        const map = {};
        favIds.forEach((id) => (map[id] = true));
        const list = (this.data.list || []).map((p) => Object.assign({}, p, { fav: !!map[p.id] }));
        this._selMap = {};
        const patch = { favIds: favIds, list: list.map((p) => Object.assign({}, p, { checked: false })), selCount: 0 };
        this.setData(patch);
        try { wx.vibrateShort({ type: "light" }); } catch (e2) { /* ignore */ }
        app.toast(act === "add" ? "已收藏所选 " + ids.length + " 篇" : "已取消收藏所选 " + ids.length + " 篇");
        app.refreshProfile().catch(() => {});
      })
      .catch((err) => app.toast(err.message));
  },

  openPlanPick(e) {
    const act = e.currentTarget.dataset.act === "remove" ? "remove" : "add";
    const ids = this.selectedIds();
    if (!ids.length) {
      app.toast("请先点选篇目");
      return;
    }
    this.setData({ showPlanSheet: true, planAct: act, plans: [] });
    app
      .refreshProfile()
      .then((p) => this.setData({ plans: (p && p.plans) || [] }))
      .catch(() => api.get("/api/profile").then((p) => this.setData({ plans: (p && p.plans) || [] })).catch(() => {}));
  },

  closePlanPick() {
    this.setData({ showPlanSheet: false });
  },

  noop() {},

  doPlanOp(e) {
    const planId = Number(e.currentTarget.dataset.id);
    const ids = this.selectedIds();
    if (!planId || !ids.length) return;
    const act = this.data.planAct;
    api
      .post("/api/plans/poems", { plan_id: planId, action: act, poem_ids: ids })
      .then(() => {
        const name = ((this.data.plans || []).find((p) => p.id === planId) || {}).title || "计划";
        this.setData({ showPlanSheet: false });
        app.toast((act === "add" ? "已加入「" : "已从「") + name + (act === "add" ? "」" : "」移出"));
        try { wx.vibrateShort({ type: "light" }); } catch (e2) { /* ignore */ }
        app.refreshProfile().catch(() => {});
      })
      .catch((err) => app.toast(err.message));
  },

  syncQueueCount() {
    this.setData({ queueCount: queue.count() });
  },

  openQueue() {
    if (app.globalData) app.globalData.openQueueOnShow = true;
    wx.switchTab({ url: "/pages/recite/recite" });
  },

  /* ---------------- 按当前筛选条件加入 / 移出诗单 ---------------- */
  buildFilterParts() {
    const { sel, pickerRange, keyword, featured } = this.data;
    const rangeKey = {
      stage: "stages",
      dynasty: "dynasties",
      author: "authors",
      emotion: "emotions",
      genre: "genres"
    };
    const parts = [];
    ["stage", "dynasty", "author", "emotion", "genre"].forEach((k) => {
      const i = sel[k];
      if (i > 0) {
        const val = pickerRange[rangeKey[k]][i];
        if (val) parts.push(k + "=" + encodeURIComponent(val));
      }
    });
    if (keyword.trim()) parts.push("q=" + encodeURIComponent(keyword.trim()));
    if (featured) parts.push("featured=1");
    return parts;
  },

  fetchFilteredCompact() {
    const parts = this.buildFilterParts();
    parts.push("compact=1");
    return api.get("/api/poems?" + parts.join("&")).then((res) => res.items || []);
  },

  addFilteredToQueue() {
    if (this.data.queueBusy) return Promise.resolve({ busy: true });
    this.setData({ queueBusy: true });
    wx.showLoading({ title: "正在加入诗单…", mask: true });
    return this.fetchFilteredCompact()
      .then((items) => {
        try { wx.hideLoading(); } catch (e) { /* ignore */ }
        if (!items.length) {
          app.toast("当前筛选没有匹配的诗文");
          return { added: 0, skipped: 0, total: queue.count() };
        }
        const r = queue.addPoems(items);
        this.setData({ queueCount: r.total });
        if (!r.added) {
          app.toast("这 " + r.skipped + " 篇已经全部在诗单里了");
        } else {
          app.toast("已按筛选加入 " + r.added + " 篇，诗单共 " + r.total + " 篇");
          try { wx.vibrateShort({ type: "light" }); } catch (e) { /* ignore */ }
        }
        return r;
      })
      .catch((err) => {
        try { wx.hideLoading(); } catch (e) { /* ignore */ }
        app.toast((err && err.message) || "加入诗单失败");
        return { added: 0, skipped: 0, total: queue.count() };
      })
      .then((r) => {
        this.setData({ queueBusy: false });
        return r;
      });
  },

  removeFilteredFromQueue() {
    if (this.data.queueBusy) return Promise.resolve({ removed: 0, busy: true });
    this.setData({ queueBusy: true });
    wx.showLoading({ title: "正在核对诗单…", mask: true });
    return this.fetchFilteredCompact()
      .then((items) => {
        try { wx.hideLoading(); } catch (e) { /* ignore */ }
        const ids = items.map((p) => Number(p.id)).filter(Boolean);
        if (!ids.length) {
          app.toast("当前筛选没有匹配的诗文");
          this.setData({ queueBusy: false });
          return { removed: 0, total: queue.count() };
        }
        const hit = queue.countMatches(ids);
        if (!hit) {
          app.toast("当前筛选的诗文都不在诗单里");
          this.setData({ queueBusy: false });
          return { removed: 0, total: queue.count() };
        }
        return new Promise((resolve) => {
          wx.showModal({
            title: "按筛选移出诗单",
            content: "当前筛选匹配的诗文中有 " + hit + " 篇在诗单里，确定全部移出吗？",
            confirmText: "移出",
            confirmColor: "#c2410c",
            success: (r) => {
              if (!r.confirm) {
                this.setData({ queueBusy: false });
                resolve({ removed: 0, total: queue.count(), cancelled: true });
                return;
              }
              const rr = queue.removeIds(ids);
              this.setData({ queueCount: rr.total, queueBusy: false });
              app.toast("已移出 " + rr.removed + " 篇，诗单剩余 " + rr.total + " 篇");
              try { wx.vibrateShort({ type: "light" }); } catch (e) { /* ignore */ }
              resolve(rr);
            },
            fail: () => {
              this.setData({ queueBusy: false });
              resolve({ removed: 0, total: queue.count() });
            }
          });
        });
      })
      .catch((err) => {
        try { wx.hideLoading(); } catch (e) { /* ignore */ }
        this.setData({ queueBusy: false });
        app.toast((err && err.message) || "移出诗单失败");
        return { removed: 0, total: queue.count() };
      });
  },

  batchQueue(e) {
    const act = (e.currentTarget.dataset || {}).act === "remove" ? "remove" : "add";
    const ids = this.selectedIds();
    if (!ids.length) {
      app.toast("请先点选篇目");
      return;
    }
    const map = {};
    ids.forEach((id) => (map[Number(id)] = true));
    wx.showLoading({ title: "正在核对…", mask: true });
    this.fetchFilteredCompact()
      .then((items) => {
        try { wx.hideLoading(); } catch (e) { /* ignore */ }
        const chosen = (items || []).filter((p) => map[Number(p.id)]);
        if (!chosen.length) {
          app.toast("选中的篇目不在当前筛选结果里，请重新选择");
          return;
        }
        if (act === "add") {
          const r = queue.addPoems(chosen);
          this.setData({ queueCount: r.total });
          this._finishBatchQueue("已选 " + r.added + " 篇加入诗单" + (r.skipped ? "（" + r.skipped + " 篇已存在）" : ""));
          return;
        }
        const hit = queue.countMatches(chosen.map((p) => Number(p.id)));
        if (!hit) {
          this._finishBatchQueue("所选篇目都不在诗单里");
          return;
        }
        wx.showModal({
          title: "移出诗单",
          content: "将从诗单移出所选篇目里已在诗单中的 " + hit + " 篇，是否继续？",
          confirmText: "移出",
          confirmColor: "#c2410c",
          success: (r) => {
            if (!r.confirm) return;
            const rr = queue.removeIds(ids);
            this.setData({ queueCount: rr.total });
            this._finishBatchQueue("已从诗单移出 " + rr.removed + " 篇");
          }
        });
      })
      .catch((err) => {
        try { wx.hideLoading(); } catch (e) { /* ignore */ }
        app.toast((err && err.message) || "操作失败");
      });
  },

  _finishBatchQueue(msg) {
    this._selMap = {};
    const patch = { selCount: 0 };
    (this.data.list || []).forEach((p, i) => {
      if (p.checked) patch["list." + i + ".checked"] = false;
    });
    this.setData(patch);
    app.toast(msg);
    try { wx.vibrateShort({ type: "light" }); } catch (e) { /* ignore */ }
  },

  buildQuery(offset, idsOnly) {
    const { seed, orderMode } = this.data;
    const parts = idsOnly
      ? ["limit=1", "offset=0", "ids_only=1"]
      : ["limit=" + PAGE_SIZE, "offset=" + offset];
    this.buildFilterParts().forEach((p) => parts.push(p));
    const mode = idsOnly ? orderMode : orderMode || "random";
    if (!idsOnly) {
      if (mode === "random") parts.push("seed=" + encodeURIComponent(seed || newSeed()));
      else if (mode === "desc") parts.push("order=desc");
    }
    return parts.join("&");
  },

  reload(reseed) {
    const patch = { list: [], offset: 0, hasMore: true };
    if (reseed !== false && (this.data.orderMode || "random") === "random") patch.seed = newSeed();
    this.setData(patch, () => this.loadList(true));
  },

  loadList(reset) {
    if (this.data.listLoading) return;
    this.setData({ listLoading: true });
    const offset = reset ? 0 : this.data.offset;
    const favMap = {};
    (this.data.favIds || []).forEach((id) => (favMap[id] = true));
    api
      .get("/api/poems?" + this.buildQuery(offset))
      .then((res) => {
        const list = (res.items || []).map((p) => ({
          id: p.id,
          title: p.title,
          sub: (p.dynasty || "") + " · " + (p.author || ""),
          genre: p.genre || "",
          famous: p.famous,
          featured: !!p.featured,
          fav: !!favMap[p.id],
          checked: !!this._selMap[p.id]
        }));
        const merged = reset ? list : this.data.list.concat(list);
        const activeCount =
          Object.keys(this.data.sel).filter((k) => this.data.sel[k] > 0).length +
          (this.data.featured ? 1 : 0);
        this.setData({
          list: merged,
          total: res.total || merged.length,
          offset: merged.length,
          hasMore: merged.length < (res.total || 0),
          listLoading: false,
          activeCount: activeCount
        });
      })
      .catch((err) => {
        this.setData({ listLoading: false, hasMore: false });
        app.toast(err.message);
      });
  },

  toggleFav(e) {
    const id = Number(e.currentTarget.dataset.id);
    if (!id) return;
    api
      .post("/api/favorites", { poem_id: id, action: "toggle" })
      .then((res) => {
        const fav = !!res.favorite;
        const ids = (this.data.favIds || []).slice();
        const at = ids.indexOf(id);
        if (fav && at < 0) ids.push(id);
        if (!fav && at >= 0) ids.splice(at, 1);
        const list = (this.data.list || []).map((p) => (p.id === id ? Object.assign({}, p, { fav: fav }) : p));
        this.setData({ favIds: ids, list: list });
        app.refreshProfile().catch(() => {});
        app.toast(fav ? "已收藏，可在「我的」查看" : "已取消收藏");
      })
      .catch((err) => app.toast(err.message));
  },

  openPoem(e) {
    this._needReload = true;
    wx.navigateTo({ url: "/pages/detail/detail?id=" + e.currentTarget.dataset.id });
  },

  recite(e) {
    app.globalData.pendingPoemId = Number(e.currentTarget.dataset.id);
    wx.switchTab({ url: "/pages/recite/recite" });
  },

  openCustom() {
    wx.navigateTo({ url: "/pages/custom/custom" });
  },

  openGames() {
    wx.navigateTo({ url: "/pages/games/games" });
  }

,
  onPageTap(e) {
    fx.tap(this, e);
  },

  onPageMove(e) {
    fx.move(this, e);
  },

  onPageMoveEnd() {
    fx.end(this);
  },
});