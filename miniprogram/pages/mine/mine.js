const app = getApp();
const api = require("../../utils/api");
const rail = require("../../utils/rail");
const fx = require("../../utils/fx");

function isoAfter(days) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  const m = ("0" + (d.getMonth() + 1)).slice(-2);
  const day = ("0" + d.getDate()).slice(-2);
  return d.getFullYear() + "-" + m + "-" + day;
}

function pad2(n) {
  return ("0" + n).slice(-2);
}

function timeAgo(createdAt) {
  const t = String(createdAt || "").replace(/-/g, "/");
  const d = new Date(t);
  if (!t || isNaN(d.getTime())) return "";
  const now = new Date();
  const diff = now.getTime() - d.getTime();
  if (diff < 60 * 1000) return "刚刚";
  if (diff < 3600 * 1000) return Math.floor(diff / 60000) + " 分钟前";
  if (diff < 86400 * 1000) return Math.floor(diff / 3600000) + " 小时前";
  if (diff < 7 * 86400 * 1000) return Math.floor(diff / 86400000) + " 天前";
  if (d.getFullYear() === now.getFullYear()) return pad2(d.getMonth() + 1) + "-" + pad2(d.getDate());
  return d.getFullYear() + "-" + pad2(d.getMonth() + 1) + "-" + pad2(d.getDate());
}

function decoratePlan(p) {
  const done = !!p.done;
  const percent = Math.max(0, Math.min(100, Number(p.percent || 0)));
  let deadlineText = "长期计划";
  if (done) deadlineText = "已完成";
  else if (p.deadline) {
    const left = p.days_left;
    if (left === 0) deadlineText = "今天截止";
    else if (left < 0) deadlineText = "已逾期 " + Math.abs(left) + " 天";
    else deadlineText = "还剩 " + left + " 天";
  }
  return Object.assign({}, p, {
    done: done,
    percent: percent,
    deadlineText: deadlineText,
    metaText: "已背 " + (p.progress || 0) + " / " + (p.target_count || 1) + " 篇 · 练习 " + (p.attempts || 0) + " 次",
    expireCls: p.expired ? "expired" : ""
  });
}

function fmtDuration(sec) {
  sec = Math.max(0, Math.round(Number(sec) || 0));
  if (sec < 60) return sec + " 秒";
  const m = Math.floor(sec / 60), s = sec % 60;
  if (m < 60) return m + " 分" + (s ? " " + s + " 秒" : "");
  return Math.floor(m / 60) + " 小时 " + (m % 60) + " 分";
}

function decorateAch(ach, group) {
  const items = (ach && ach.items) || [];
  const cur = group || "全部";
  return items
    .filter((x) => cur === "全部" || x.group === cur)
    .map((x) => {
      const pr = x.progress || { cur: 0, goal: 1, percent: 0 };
      return Object.assign({}, x, {
        text: x.earned ? x.desc : (x.hint || x.desc),
        curText: (pr.cur || 0) + " / " + (pr.goal || 1),
        percent: Math.max(0, Math.min(100, pr.percent || 0))
      });
    });
}

/* 可批量管理的列表：键 -> 数据字段名 + 主键字段 */
const SECTION_LISTS = {
  poem: { prop: "favorites", idKey: "id" },
  line: { prop: "lineFavorites", idKey: "key" },
  custom: { prop: "customPoems", idKey: "id" },
  quote: { prop: "quoteFavorites", idKey: "key" },
  myquote: { prop: "myQuotes", idKey: "id" },
  post: { prop: "myPosts", idKey: "id" },
  records: { prop: "records", idKey: "id" }
};

Page({
  data: {
    fxTaps: [],
    fxTrail: [],
    loading: true,
    error: "",
    nick: "诗友",
    initial: "诗",
    stats: {
      count: 0, avg: 0, best: 0, minutes: 0, favorites: 0, quote_favorites: 0, line_favorites: 0,
      quotes: 0, total_attempts: 0, voice_count: 0, text_count: 0, blank_count: 0, avg_all: 0,
      study_days: 0, streak_days: 0, plan_count: 0, active_plan_count: 0, today_count: 0,
      voice_seconds: 0, text_seconds: 0, custom_count: 0, my_posts_count: 0
    },
    voiceTimeText: "0 秒",
    textTimeText: "0 秒",
    achievements: { items: [], groups: [], earned_count: 0, total: 0 },
    achGroups: ["全部"],
    achGroup: "全部",
    achItems: [],
    achEarned: 0,
    achTotal: 0,
    metrics: {},
    plans: [],
    favorites: [],
    lineFavorites: [],
    customPoems: [],
    quoteFavorites: [],
    myQuotes: [],
    myPosts: [],
    records: [],
    activity: [],
    // 批量自选：selKey 为当前正在自选的区；selCount / selAll 对应当前区
    selKey: "",
    selCount: 0,
    selAll: false,
    fold: {
      queue: false, plan: false, ach: false, poem: false, line: false, custom: false,
      quote: false, myquote: false, post: false, records: false, fx: false, metrics: false
    },
    showNick: false,
    nickDraft: "",
    showPlan: false,
    planForm: { id: 0, title: "", target: "10", deadline: "", note: "" },
    planSaving: false,
    railOn: false,
    railShow: true,
    railPct: 0,
    railEnd: false,
    fxRail: true,
    fxTap: true,
    poemQueue: [],
    poemQueueTotal: 0
  },

  onShow() {
    rail.refresh(this);
    this.syncFx();
    this.loadQueue();
    this.load();
  },

  syncFx() {
    this.setData({ fxRail: fx.railOn(), fxTap: fx.tapOn() });
  },

  onFxRailChange(e) {
    const on = !!(e.detail && e.detail.value);
    fx.setRail(on);
    if (!on) fx.clear(this);
    this.setData({ fxRail: on, fxTrail: [] });
    rail.refresh(this);
    app.toast(on ? "已开启滑动轨迹" : "已关闭滑动轨迹");
  },

  onFxTapChange(e) {
    const on = !!(e.detail && e.detail.value);
    fx.setTap(on);
    this.setData({ fxTap: on });
    app.toast(on ? "已开启点击特效" : "已关闭点击特效");
  },

  loadQueue() {
    let saved = null;
    try { saved = wx.getStorageSync("poemQueueV1"); } catch (e) {}
    const list = (saved && Array.isArray(saved.list)) ? saved.list : [];
    this.setData({ poemQueue: list, poemQueueTotal: list.length });
  },

  openQueuePoem(e) {
    const id = Number((e.currentTarget.dataset || {}).id || 0);
    if (!id) return;
    app.globalData.pendingPoemId = id;
    wx.switchTab({ url: "/pages/recite/recite" });
  },

  openQueueManage() {
    app.globalData.openQueueOnShow = true;
    wx.switchTab({ url: "/pages/recite/recite" });
  },

  onReady() {
    rail.init(this);
  },

  onPageScroll(e) {
    rail.onScroll(this, e);
  },

  onPullDownRefresh() {
    this.load().then(() => wx.stopPullDownRefresh());
  },

  load() {
    return app
      .ensure()
      .then(() => app.refreshProfile())
      .then((p) => {
        const metrics = p.metrics || {};
        const activityRaw = p.activity || [];
        let maxCount = 1;
        activityRaw.forEach((d) => { if ((d.count || 0) > maxCount) maxCount = d.count || 0; });
        const activity = activityRaw.map((d) => ({
          ...d,
          h: d.count ? Math.max(10, Math.round((d.count / maxCount) * 116)) : 4
        }));
        const modeMap = { voice: "语音背诵", text: "默写", blank: "挖空填空" };
        const st = p.stats || {};
        const ach = p.achievements || { items: [], groups: [], earned_count: 0, total: 0 };
        const group = this.data.achGroup || "全部";
        const groups = ["全部"].concat(ach.groups || []);
        const records = (p.records || []).map((r) => {
          const sec = r.seconds || 0;
          const dur = sec >= 60 ? Math.floor(sec / 60) + " 分 " + (sec % 60) + " 秒" : sec + " 秒";
          return {
            ...r,
            key: "r" + r.id,
            checked: false,
            modeName: r.mode_name || modeMap[r.mode] || "背诵",
            reciteTimeText: "",
            metaText: (r.mode_name || modeMap[r.mode] || "背诵") + " · " + (r.created_at || "") + ((r.mode === "voice" || r.mode === "text") && sec ? " · " + dur : ""),
            scoreText: (r.score != null ? r.score + " 分" : "")
          };
        });
        const myPosts = (p.my_posts || []).map((x) => ({
          ...x,
          key: "post" + x.id,
          checked: false,
          timeText: timeAgo(x.created_at),
          excerpt: String(x.text || "").slice(0, 80),
          likeText: "♡ " + (x.likes || 0),
          replyText: "💬 " + (x.reply_count || 0)
        }));
        const selKey = this.data.selKey || "";
        this.setData({
          loading: false,
          error: "",
          nick: p.nick || "诗友",
          initial: String(p.nick || "诗").slice(0, 1),
          stats: st,
          voiceTimeText: fmtDuration(st.voice_seconds || 0),
          textTimeText: fmtDuration(st.text_seconds || 0),
          achievements: ach,
          achGroups: groups,
          achItems: decorateAch(ach, groups.indexOf(group) >= 0 ? group : "全部"),
          achEarned: ach.earned_count || 0,
          achTotal: ach.total || 0,
          metrics: {
            f1: metrics.macro_f1 != null ? metrics.macro_f1 : "-",
            qa: metrics.qa_accuracy != null ? metrics.qa_accuracy : "-",
            voice: ((metrics.voice || {}).pass_rate) != null ? (metrics.voice || {}).pass_rate : "-"
          },
          plans: (p.plans || []).map(decoratePlan),
          favorites: (p.favorite_items || []).map((f) => Object.assign({}, f, { key: "p" + f.id, checked: false })),
          lineFavorites: (p.line_favorite_items || []).map((x) =>
            Object.assign({}, x, { key: "l" + x.poem_id + "_" + x.line_index, checked: false })
          ),
          customPoems: (p.custom_poems || []).map((x) =>
            Object.assign({}, x, {
              key: "c" + x.id,
              checked: false,
              subText: (x.author || "自选") + " · " + (x.chars || 0) + " 字 · " + (x.sentence_count || 0) + " 句"
            })
          ),
          quoteFavorites: (p.quote_favorite_items || []).map((x, i) =>
            Object.assign({}, x, { key: "qf" + i, checked: false })
          ),
          myQuotes: (p.my_quotes || []).map((q) =>
            Object.assign({}, q, {
              key: "q" + q.id,
              checked: false,
              meta: [q.author, q.source ? "《" + q.source + "》" : ""].filter(Boolean).join(" · ") || "我添加的名言"
            })
          ),
          myPosts: myPosts,
          activity: activity,
          records: records,
          selKey: selKey,
          selCount: 0,
          selAll: false
        }, () => {
          if (this.data.selKey) this._syncSelMeta();
          rail.measure(this);
        });
      })
      .catch((err) => this.setData({ loading: false, error: err.message }));
  },

  /* ---------------- 成就勋章 / 玩法入口 ---------------- */
  toggleAchGroup(e) {
    const group = e.currentTarget.dataset.group || "全部";
    this.setData({
      achGroup: group,
      achItems: decorateAch(this.data.achievements || {}, group)
    });
  },

  openGames() {
    wx.navigateTo({ url: "/pages/games/games" });
  },

  openCustom() {
    wx.navigateTo({ url: "/pages/custom/custom" });
  },

  openCustomAdd() {
    wx.navigateTo({ url: "/pages/custom/custom?add=1" });
  },

  goRecite() {
    wx.switchTab({ url: "/pages/recite/recite" });
  },

  goCircle() {
    wx.switchTab({ url: "/pages/circle/circle" });
  },

  openPost(e) {
    const id = e.currentTarget.dataset.id;
    if (!id) return;
    wx.navigateTo({ url: "/pages/post/post?id=" + encodeURIComponent(id) });
  },

  /* ---------------- 折叠 ---------------- */
  toggleFold(e) {
    const key = e.currentTarget.dataset.key;
    if (!key) return;
    const fold = Object.assign({}, this.data.fold || {});
    fold[key] = !fold[key];
    this.setData({ fold: fold });
    setTimeout(() => rail.measure(this), 60);
  },

  /* ---------------- 批量自选（收藏 / 自定义诗文 / 名言 / 动态 / 记录） ---------------- */
  toggleSectionSel(e) {
    const key = e.currentTarget.dataset.key;
    if (!key || !SECTION_LISTS[key]) return;
    if (this.data.selKey === key) {
      this.exitSelect();
      return;
    }
    const patch = { selKey: key, selCount: 0, selAll: false };
    // 清掉其他列表的勾选
    Object.keys(SECTION_LISTS).forEach((k) => {
      const prop = SECTION_LISTS[k].prop;
      const list = this.data[prop] || [];
      if (list.some((x) => x.checked)) {
        patch[prop] = list.map((x) => Object.assign({}, x, { checked: false }));
      }
    });
    this.setData(patch, () => {
      if (key === "post" || key === "custom" || key === "records" || key === "myquote") {
        const fold = Object.assign({}, this.data.fold || {});
        if (fold[key === "records" ? "records" : key]) {
          fold[key === "records" ? "records" : key] = false;
          this.setData({ fold: fold });
        }
      }
    });
    try { wx.vibrateShort({ type: "light" }); } catch (err) { /* ignore */ }
  },

  exitSelect() {
    const key = this.data.selKey;
    const patch = { selKey: "", selCount: 0, selAll: false };
    if (key && SECTION_LISTS[key]) {
      const prop = SECTION_LISTS[key].prop;
      const list = this.data[prop] || [];
      if (list.some((x) => x.checked)) {
        patch[prop] = list.map((x) => Object.assign({}, x, { checked: false }));
      }
    }
    this.setData(patch);
  },

  _syncSelMeta() {
    const key = this.data.selKey;
    if (!key || !SECTION_LISTS[key]) return;
    const list = this.data[SECTION_LISTS[key].prop] || [];
    const count = list.filter((x) => x.checked).length;
    this.setData({ selCount: count, selAll: list.length > 0 && count === list.length });
  },

  onSelectTap(e) {
    const key = this.data.selKey;
    if (!key || !SECTION_LISTS[key]) return;
    const index = Number(e.currentTarget.dataset.index);
    const prop = SECTION_LISTS[key].prop;
    const item = (this.data[prop] || [])[index];
    if (!item) return;
    const on = !item.checked;
    const patch = {};
    patch[prop + "." + index + ".checked"] = on;
    this.setData(patch, () => this._syncSelMeta());
  },

  selectAllInSection() {
    const key = this.data.selKey;
    if (!key || !SECTION_LISTS[key]) return;
    const prop = SECTION_LISTS[key].prop;
    const list = this.data[prop] || [];
    if (!list.length) return;
    const next = !this.data.selAll;
    const newList = list.map((x) => Object.assign({}, x, { checked: next }));
    this.setData({ [prop]: newList, selCount: next ? newList.length : 0, selAll: next });
  },

  batchRemoveSelected() {
    const key = this.data.selKey;
    if (!key || !SECTION_LISTS[key]) return;
    const cfg = SECTION_LISTS[key];
    const list = this.data[cfg.prop] || [];
    const chosen = list.filter((x) => x.checked);
    if (!chosen.length) {
      app.toast("请先勾选要操作的项目");
      return;
    }
    const n = chosen.length;
    if (key === "poem") {
      api.post("/api/favorites/batch", { poem_ids: chosen.map((x) => x.id), action: "remove" })
        .then(() => { app.toast("已取消收藏所选 " + n + " 篇"); this.afterBatch(); })
        .catch((err) => app.toast(err.message));
      return;
    }
    if (key === "line") {
      Promise.all(chosen.map((x) => api.post("/api/favorites/line", { poem_id: x.poem_id, line_index: x.line_index, action: "remove" })))
        .then(() => { app.toast("已取消收藏所选 " + n + " 句"); this.afterBatch(); })
        .catch((err) => app.toast(err.message));
      return;
    }
    if (key === "custom") {
      api.post("/api/custom/save", { action: "batch_delete", ids: chosen.map((x) => x.id) })
        .then(() => { app.toast("已删除所选 " + n + " 篇自背篇目"); this.afterBatch(); })
        .catch((err) => app.toast(err.message));
      return;
    }
    if (key === "quote") {
      Promise.all(chosen.map((x) => api.post("/api/favorites/quote", { q: x.q, action: "remove" })))
        .then(() => { app.toast("已取消收藏所选 " + n + " 句名言"); this.afterBatch(); })
        .catch((err) => app.toast(err.message));
      return;
    }
    if (key === "myquote") {
      api.post("/api/quotes/batch_delete", { ids: chosen.map((x) => x.id) })
        .then(() => { app.toast("已删除所选 " + n + " 条名言"); this.afterBatch(); })
        .catch((err) => app.toast(err.message));
      return;
    }
    if (key === "post") {
      api.post("/api/friends/batch_delete", { ids: chosen.map((x) => x.id) })
        .then(() => { app.toast("已删除所选 " + n + " 条动态"); this.afterBatch(); })
        .catch((err) => app.toast(err.message));
      return;
    }
    if (key === "records") {
      api.post("/api/records/batch_delete", { ids: chosen.map((x) => x.id) })
        .then(() => { app.toast("已删除所选 " + n + " 条记录"); this.afterBatch(); })
        .catch((err) => app.toast(err.message));
    }
  },

  afterBatch() {
    this.setData({ selKey: "" });
    try { wx.vibrateShort({ type: "light" }); } catch (e) { /* ignore */ }
    this.load();
  },

  removePoemFav(e) {
    const idx = Number(e.currentTarget.dataset.index);
    const item = this.data.favorites[idx];
    if (!item) return;
    api
      .post("/api/favorites", { poem_id: item.id, action: "remove" })
      .then(() => {
        app.toast("已取消收藏");
        this.load();
      })
      .catch((err) => app.toast(err.message));
  },

  removeLineFav(e) {
    const idx = Number(e.currentTarget.dataset.index);
    const item = this.data.lineFavorites[idx];
    if (!item) return;
    api
      .post("/api/favorites/line", {
        poem_id: item.poem_id,
        line_index: item.line_index,
        action: "remove"
      })
      .then(() => {
        app.toast("已取消收藏这句");
        this.load();
      })
      .catch((err) => app.toast(err.message));
  },

  openLinePoem(e) {
    const id = Number(e.currentTarget.dataset.id || 0);
    if (id) wx.navigateTo({ url: "/pages/detail/detail?id=" + id });
  },

  removeQuoteFav(e) {
    const idx = Number(e.currentTarget.dataset.index);
    const item = this.data.quoteFavorites[idx];
    if (!item) return;
    api
      .post("/api/favorites/quote", { q: item.q, action: "remove" })
      .then(() => {
        app.toast("已取消收藏");
        this.load();
      })
      .catch((err) => app.toast(err.message));
  },

  openMyQuotePoem(e) {
    const pid = Number(e.currentTarget.dataset.pid || 0);
    if (pid > 0) wx.navigateTo({ url: "/pages/detail/detail?id=" + pid });
  },

  removeMyQuote(e) {
    const id = Number(e.currentTarget.dataset.id || 0);
    if (!id) return;
    api
      .post("/api/quotes/delete", { id: id })
      .then(() => {
        app.toast("已删除");
        this.load();
      })
      .catch((err) => app.toast(err.message));
  },

  openCustomPoem(e) {
    const poemId = Number(e.currentTarget.dataset.pid || 0);
    if (poemId) wx.navigateTo({ url: "/pages/detail/detail?id=" + poemId });
  },

  removeCustomPoem(e) {
    const id = Number(e.currentTarget.dataset.id || 0);
    if (!id) return;
    wx.showModal({
      title: "删除自背篇目",
      content: "确定删除这篇自己添加的诗文？",
      success: (r) => {
        if (!r.confirm) return;
        api
          .post("/api/custom/save", { action: "delete", id: id })
          .then(() => {
            app.toast("已删除");
            this.load();
          })
          .catch((err) => app.toast(err.message));
      }
    });
  },

  removePost(e) {
    const id = e.currentTarget.dataset.id;
    if (!id) return;
    wx.showModal({
      title: "删除动态",
      content: "确定删除这条动态？",
      success: (r) => {
        if (!r.confirm) return;
        api
          .post("/api/friends/delete", { id: id })
          .then(() => {
            app.toast("已删除");
            this.load();
          })
          .catch((err) => app.toast(err.message));
      }
    });
  },

  /* ---------------- 自建背诵计划 ---------------- */
  openPlan(e) {
    const id = Number((e && e.currentTarget && e.currentTarget.dataset && e.currentTarget.dataset.id) || 0);
    if (id) {
      const plan = (this.data.plans || []).find((p) => p.id === id);
      if (!plan) return;
      this.setData({
        showPlan: true,
        planForm: {
          id: plan.id,
          title: plan.title || "",
          target: String(plan.target_count || 10),
          deadline: plan.deadline || "",
          note: plan.note || ""
        }
      });
      return;
    }
    this.setData({
      showPlan: true,
      planForm: { id: 0, title: "", target: "10", deadline: isoAfter(7), note: "" }
    });
  },

  closePlan() {
    this.setData({ showPlan: false, planSaving: false });
  },

  onPlanTitle(e) {
    this.setData({ "planForm.title": e.detail.value });
  },

  onPlanTarget(e) {
    this.setData({ "planForm.target": e.detail.value });
  },

  onPlanNote(e) {
    this.setData({ "planForm.note": e.detail.value });
  },

  onPlanDate(e) {
    this.setData({ "planForm.deadline": e.detail.value });
  },

  clearPlanDate() {
    this.setData({ "planForm.deadline": "" });
  },

  savePlan() {
    if (this.data.planSaving) return;
    const form = this.data.planForm || {};
    const title = String(form.title || "").trim();
    if (!title) {
      app.toast("先给计划起个名字");
      return;
    }
    const target = Math.max(1, Math.min(200, parseInt(form.target, 10) || 10));
    const payload = {
      action: form.id ? "update" : "create",
      id: form.id || 0,
      title: title,
      target_count: target,
      deadline: form.deadline || "",
      note: String(form.note || "").trim()
    };
    this.setData({ planSaving: true });
    api
      .post("/api/plans", payload)
      .then(() => {
        this.setData({ showPlan: false, planSaving: false });
        app.toast(form.id ? "计划已更新" : "计划已创建");
        this.load();
      })
      .catch((err) => {
        this.setData({ planSaving: false });
        app.toast(err.message);
      });
  },

  togglePlanDone(e) {
    const id = Number(e.currentTarget.dataset.id || 0);
    const plan = (this.data.plans || []).find((p) => p.id === id);
    if (!plan) return;
    api
      .post("/api/plans", { action: plan.done ? "undo" : "done", id: id })
      .then(() => {
        app.toast(plan.done ? "已恢复进行中" : "太棒了，计划完成");
        this.load();
      })
      .catch((err) => app.toast(err.message));
  },

  deletePlan(e) {
    const id = Number(e.currentTarget.dataset.id || 0);
    if (!id) return;
    wx.showModal({
      title: "删除计划",
      content: "确定删除这个背诵计划？",
      success: (r) => {
        if (!r.confirm) return;
        api
          .post("/api/plans", { action: "delete", id: id })
          .then(() => {
            app.toast("已删除");
            this.load();
          })
          .catch((err) => app.toast(err.message));
      }
    });
  },

  openNick() {
    this.setData({ showNick: true, nickDraft: this.data.nick });
  },

  closeNick() {
    this.setData({ showNick: false });
  },

  onNickInput(e) {
    this.setData({ nickDraft: e.detail.value });
  },

  saveNick(e) {
    let raw = this.data.nickDraft;
    const dv = e && e.detail ? e.detail.value : undefined;
    if (typeof dv === "string") raw = dv;
    else if (dv && typeof dv === "object" && typeof dv.nick === "string") raw = dv.nick;
    const nick = (raw || "").trim();
    if (!nick) {
      app.toast("昵称不能为空");
      return;
    }
    api
      .post("/api/profile", { nick: nick })
      .then(() => {
        this.setData({ showNick: false, nick: nick });
        app.refreshProfile()
          .then((p) => {
            if (app.globalData) app.globalData.nickVersion = Date.now();
            if (p) this.setData({ profile: p, initial: String(p.nick || "诗").slice(0, 1) });
          })
          .catch(() => {});
        try { wx.vibrateShort({ type: "light" }); } catch (e) { /* ignore */ }
        app.toast("昵称已更新，发过的动态同步换新署名");
        this.load();
      })
      .catch((err) => app.toast(err.message));
  },

  openPoem(e) {
    wx.navigateTo({ url: "/pages/detail/detail?id=" + e.currentTarget.dataset.id });
  },

  recite(e) {
    app.globalData.pendingPoemId = Number(e.currentTarget.dataset.id);
    wx.switchTab({ url: "/pages/recite/recite" });
  },

  /* ---------------- 背诵记录 ---------------- */
  onRecordTap(e) {
    if (this.data.selKey === "records") {
      this.onSelectTap(e);
      return;
    }
    this.openPoem(e);
  },

  clearRecords() {
    wx.showModal({
      title: "清空背诵记录",
      content: "只清除本机的背诵记录，不影响收藏和背诵计划。",
      success: (r) => {
        if (!r.confirm) return;
        api
          .post("/api/records/clear", {})
          .then(() => {
            app.toast("已清空");
            this.load();
          })
          .catch((err) => app.toast(err.message));
      }
    });
  },

  onFavTap(e) {
    if (this.data.selKey === "poem") { this.onSelectTap(e); return; }
    this.openPoem(e);
  },

  onLineFavTap(e) {
    if (this.data.selKey === "line") { this.onSelectTap(e); return; }
    this.openLinePoem(e);
  },

  onQuoteFavTap(e) {
    if (this.data.selKey === "quote") { this.onSelectTap(e); return; }
  },

  onMyQuoteTap(e) {
    if (this.data.selKey === "myquote") { this.onSelectTap(e); return; }
  },

  onCustomTap(e) {
    if (this.data.selKey === "custom") { this.onSelectTap(e); return; }
    this.openCustomPoem(e);
  },

  onPostTap(e) {
    if (this.data.selKey === "post") { this.onSelectTap(e); return; }
    this.openPost(e);
  },

  noop() {}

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