const app = getApp();
const api = require("../../utils/api");
const rail = require("../../utils/rail");
const fx = require("../../utils/fx");

const PAGE_SIZE = 20;

function pad2(n) {
  return n < 10 ? "0" + n : "" + n;
}

// 把后端 "YYYY-MM-DD HH:mm:ss" 转成相对时间，避免早上发的动态还显示“刚刚”
function timeAgo(createdAt) {
  if (!createdAt) return "";
  const t = new Date(String(createdAt).replace(/-/g, "/").slice(0, 19)).getTime();
  if (!t || isNaN(t)) return "";
  const now = Date.now();
  const diff = Math.max(0, Math.floor((now - t) / 1000));
  if (diff < 60) return "刚刚";
  if (diff < 3600) return Math.floor(diff / 60) + " 分钟前";
  if (diff < 86400) return Math.floor(diff / 3600) + " 小时前";
  if (diff < 86400 * 7) return Math.floor(diff / 86400) + " 天前";
  const d = new Date(t);
  const md = pad2(d.getMonth() + 1) + "-" + pad2(d.getDate());
  return d.getFullYear() === new Date(now).getFullYear() ? md : d.getFullYear() + "-" + md;
}

Page({
  data: {
    fxTaps: [],
    fxTrail: [],
    railOn: false,
    railPct: 0,
    railEnd: false,
    posts: [],
    total: 0,
    offset: 0,
    hasMore: true,
    loading: true,
    publishing: false,
    draft: "",
    nick: "我",
    replyTarget: null,
    replyText: "",
    showReply: false,
    showEditPost: false,
    editId: "",
    editText: "",
    editSaving: false,
    seed: "",
    scope: "all",
    userTotal: 0
  },

  newSeed() {
    return Math.random().toString(36).slice(2, 9) + Date.now().toString(36);
  },

  onLoad() {
    // 首次进入不洗牌：先看到最新（含用户自己发布）的动态；点「换一批」或下拉刷新再把用户动态一起换掉
    app
      .ensure()
      .then(() => {
        this.setData({ loading: false });
        this.reload();
        return app.refreshProfile();
      })
      .then((p) => this.setData({ nick: (p && p.nick) || "我" }))
      .catch((err) => this.setData({ loading: false, error: err.message }));
  },

  onReady() {
    rail.init(this);
  },

  onPageScroll(e) {
    rail.onScroll(this, e);
  },

  onShow() {
    rail.refresh(this);
    let dirty = !!this._needReload;
    this._needReload = false;
    const ver = (app.globalData && app.globalData.nickVersion) || 0;
    if (ver && ver !== this._nickVer) {
      this._nickVer = ver;
      dirty = true;
      app.refreshProfile().then((p) => this.setData({ nick: (p && p.nick) || this.data.nick })).catch(() => {});
    }
    if (dirty) this.reload();
  },

  onReachBottom() {
    if (this.data.hasMore) this.load(false);
  },

  onPullDownRefresh() {
    // 下拉刷新 = 重新随机换一批动态
    this.setData({ seed: this.newSeed() }, () => {
      this.reload();
      wx.stopPullDownRefresh();
    });
  },

  shuffle() {
    if (this.data.scope === "user") {
      this.reload();
      wx.pageScrollTo({ scrollTop: 0, duration: 200 });
      app.toast("已刷新诗友动态");
      return;
    }
    this.setData({ seed: this.newSeed() }, () => {
      this.reload();
      wx.pageScrollTo({ scrollTop: 0, duration: 200 });
      app.toast("已换一批新动态");
    });
  },

  switchScope(e) {
    const scope = e.currentTarget.dataset.scope === "user" ? "user" : "all";
    if (scope === this.data.scope) return;
    this.setData({ scope: scope }, () => {
      this.reload();
      wx.pageScrollTo({ scrollTop: 0, duration: 0 });
    });
  },

  reload() {
    this.setData({ posts: [], offset: 0, hasMore: true });
    this.load(true);
  },

  load(reset) {
    const offset = reset ? 0 : this.data.offset;
    const seed = encodeURIComponent(this.data.seed || "");
    const scope = this.data.scope === "user" ? "user" : "all";
    api
      .get("/api/friends?offset=" + offset + "&limit=" + PAGE_SIZE + "&seed=" + seed + "&scope=" + scope)
      .then((res) => {
        const items = (res.items || []).map((p) => {
          const allReplies = p.replies || [];
          const preview = allReplies.slice(0, 3);
          for (let i = 3; i < allReplies.length; i += 1) {
            if (allReplies[i] && allReplies[i].mine) preview.push(allReplies[i]);
          }
          return {
            id: p.id,
            author: p.author,
            authorType: p.author_type || "ancient",
            modern: p.author_type === "modern",
            userType: p.author_type === "user",
            authorId: p.author_id || "",
            initial: String(p.author || "诗").slice(0, 1),
            era: p.era || p.dynasty || "",
            days: p.created_at ? timeAgo(p.created_at) : (p.days_ago ? p.days_ago + " 天前" : "刚刚"),
            text: p.text || "",
            quote: p.quote || "",
            poemId: p.poem_id || 0,
            poemTitle: p.poem_title || "",
            kind: p.kind || "",
            likes: p.likes || 0,
            baseLikes: p.likes || 0,
            liked: !!p.liked,
            replies: preview.map((r) => ({
              who: r.who || "诗友",
              text: r.text || "",
              mine: !!r.mine,
              isAuthor: r.who === p.author
            })),
            replyCount: allReplies.length,
            persona: p.kind === "persona",
            isUser: p.kind === "user" && !!p.self,
            self: !!p.self
          };
        });
        const merged = reset ? items : this.data.posts.concat(items);
        const total = typeof res.total === "number" ? res.total : merged.length;
        this.setData({
          posts: merged,
          offset: merged.length,
          total: total,
          userTotal: typeof res.user_total === "number" ? res.user_total : this.data.userTotal,
          hasMore: !!res.has_more
        });
      })
      .catch((err) => app.toast(err.message));
  },

  onUnload() {
    (this._replyTimers || []).forEach((t) => clearTimeout(t));
  },

  onDraft(e) {
    this.setData({ draft: e.detail.value });
  },

  publish() {
    const text = (this.data.draft || "").trim();
    if (text.length < 2) {
      app.toast("说点什么再发");
      return;
    }
    this.setData({ publishing: true });
    api
      .post("/api/friends", { text: text })
      .then(() => {
        // 发布成功后回到无 seed 的列表，让刚发的动态排在最上面
        this.setData({ draft: "", publishing: false, seed: "" });
        this.load(true);
        app.toast("已发布");
        this._replyTimers = [7000, 14000, 22000].map((ms) =>
          setTimeout(() => this.load(true), ms)
        );
      })
      .catch((err) => {
        this.setData({ publishing: false });
        app.toast(err.message);
      });
  },

  like(e) {
    const id = e.currentTarget.dataset.id;
    const post = (this.data.posts || []).find((p) => p.id === id);
    if (!post) return;
    api
      .post("/api/friends/like", { id: id })
      .then((res) => {
        const posts = this.data.posts.map((p) => {
          if (p.id !== id) return p;
          const delta = (res.liked ? 1 : 0) - (post.liked ? 1 : 0);
          return { ...p, liked: res.liked, likes: Math.max(0, (p.likes || 0) + delta) };
        });
        this.setData({ posts: posts });
      })
      .catch((err) => app.toast(err.message));
  },

  openPost(e) {
    const id = e.currentTarget.dataset.id;
    if (!id) return;
    this._needReload = true;
    wx.navigateTo({ url: "/pages/post/post?id=" + encodeURIComponent(id) });
  },

  openReply(e) {
    const id = e.currentTarget.dataset.id;
    this.setData({ replyTarget: id, replyText: "", showReply: true });
  },

  closeReply() {
    this.setData({ showReply: false, replyTarget: null, replyText: "" });
  },

  onReplyInput(e) {
    this.setData({ replyText: e.detail.value });
  },

  sendReply() {
    const text = (this.data.replyText || "").trim();
    if (!text) {
      app.toast("写一句再发");
      return;
    }
    api
      .post("/api/friends/reply", { id: this.data.replyTarget, text: text })
      .then(() => {
        this.setData({ showReply: false, replyTarget: null, replyText: "" });
        this.reload();
      })
      .catch((err) => app.toast(err.message));
  },

  openEditPost(e) {
    const id = e.currentTarget.dataset.id;
    const post = (this.data.posts || []).find((p) => p.id === id);
    if (!post || !post.isUser) return;
    this.setData({ showEditPost: true, editId: id, editText: post.text || "", editSaving: false });
  },

  closeEditPost() {
    this.setData({ showEditPost: false, editId: "", editText: "", editSaving: false });
  },

  onEditInput(e) {
    this.setData({ editText: e.detail.value });
  },

  saveEditPost() {
    const text = (this.data.editText || "").trim();
    if (!text) {
      app.toast("内容不能为空");
      return;
    }
    if (this.data.editSaving) return;
    this.setData({ editSaving: true });
    api
      .post("/api/friends/update", { id: this.data.editId, text: text })
      .then((res) => {
        const id = this.data.editId;
        const posts = (this.data.posts || []).map((p) =>
          p.id === id ? { ...p, text: (res && res.text) || text } : p
        );
        this.setData({ posts: posts, showEditPost: false, editId: "", editText: "", editSaving: false });
        app.toast("已修改");
      })
      .catch((err) => {
        this.setData({ editSaving: false });
        app.toast(err.message);
      });
  },

  deletePost(e) {
    const id = e.currentTarget.dataset.id;
    const post = (this.data.posts || []).find((p) => p.id === id);
    if (!post || !post.isUser) return;
    wx.showModal({
      title: "删除动态",
      content: "确定删除这条动态？删除后无法恢复。",
      success: (r) => {
        if (!r.confirm) return;
        api
          .post("/api/friends/delete", { id: id })
          .then(() => {
            const posts = (this.data.posts || []).filter((p) => p.id !== id);
            this.setData({
              posts: posts,
              offset: posts.length,
              total: Math.max(0, (this.data.total || 1) - 1),
              userTotal: Math.max(0, (this.data.userTotal || 1) - 1)
            });
            app.toast("已删除");
          })
          .catch((err) => app.toast(err.message));
      }
    });
  },

  openPoem(e) {
    const id = e.currentTarget.dataset.id;
    if (id) wx.navigateTo({ url: "/pages/detail/detail?id=" + id });
  },

  openAuthor(e) {
    const name = e.currentTarget.dataset.name;
    const type = e.currentTarget.dataset.type || "";
    if (name && name !== "我" && type !== "modern" && type !== "user") {
      wx.navigateTo({ url: "/pages/author/author?name=" + encodeURIComponent(name) });
    }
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