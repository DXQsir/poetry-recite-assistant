const rail = require("../../utils/rail");
const fx = require("../../utils/fx");
const api = require("../../utils/api");

function pad2(n) { return n < 10 ? "0" + n : "" + n; }

function timeAgo(createdAt) {
  const t = new Date(String(createdAt || "").replace(/-/g, "/").slice(0, 19)).getTime();
  if (!t || isNaN(t)) return "刚刚";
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

function formatPost(p) {
  const replies = (p.replies || []).map((r) => ({
    who: r.who || "诗友",
    text: r.text || "",
    mine: !!r.mine,
    isAuthor: r.who === p.author
  }));
  return {
    id: p.id,
    author: p.author || "诗友",
    authorType: p.author_type || "ancient",
    modern: p.author_type === "modern",
    initial: String(p.author || "诗").slice(0, 1),
    era: p.era || p.dynasty || "",
    days: p.created_at ? timeAgo(p.created_at) : (p.days_ago === 0 ? "今天" : (p.days_ago ? p.days_ago + " 天前" : "刚刚")),
    kind: p.kind || "",
    poemId: p.poem_id || 0,
    poemTitle: p.poem_title || "",
    text: p.text || "",
    quote: p.quote || "",
    likes: p.likes || 0,
    baseLikes: p.likes || 0,
    liked: !!p.liked,
    replies: replies,
    replyCount: replies.length,
    isUser: p.kind === "user" && !!p.self,
    self: !!p.self
  };
}

Page({
  data: {
    fxTaps: [],
    fxTrail: [],
    railOn: false,
    railPct: 0,
    railEnd: false,
    loading: true,
    error: "",
    post: null,
    showReply: false,
    replyText: "",
    sending: false,
    showEdit: false,
    editText: "",
    editSaving: false,
    nick: "我"
  },

  onReady() {
    rail.init(this);
  },

  onPageScroll(e) {
    rail.onScroll(this, e);
  },

  onLoad(options) {
    this.postId = decodeURIComponent((options && options.id) || "");
    if (!this.postId) {
      this.setData({ loading: false, error: "缺少动态编号" });
      return;
    }
    wx.setNavigationBarTitle({ title: "动态详情" });
    const app = getApp();
    if (app && app.refreshProfile) {
      app.refreshProfile().then((p) => this.setData({ nick: (p && p.nick) || "我" })).catch(() => {});
    }
    this.load();
  },

  load() {
    api
      .get("/api/friends/post?id=" + encodeURIComponent(this.postId))
      .then((res) => {
        this.setData({ loading: false, error: "", post: formatPost(res.post) });
      })
      .catch((err) => {
        this.setData({ loading: false, error: err.message });
      });
  },

  toggleLike() {
    const p = this.data.post;
    if (!p) return;
    api
      .post("/api/friends/like", { id: p.id })
      .then((res) => {
        const delta = (res.liked ? 1 : 0) - (p.liked ? 1 : 0);
        const next = Object.assign({}, p, { liked: res.liked, likes: Math.max(0, (p.likes || 0) + delta) });
        this.setData({ post: next });
      })
      .catch((err) => {
        const app = getApp();
        if (app && app.toast) app.toast(err.message);
      });
  },

  openReply() {
    this.setData({ showReply: !this.data.showReply, replyText: "" });
  },

  closeReply() {
    this.setData({ showReply: false, replyText: "" });
  },

  onReplyInput(e) {
    this.setData({ replyText: e.detail.value });
  },

  sendReply() {
    const text = (this.data.replyText || "").trim();
    if (!text) {
      const app = getApp();
      if (app && app.toast) app.toast("写一句再发");
      return;
    }
    const p = this.data.post;
    if (!p || this.data.sending) return;
    this.setData({ sending: true });
    api
      .post("/api/friends/reply", { id: p.id, text: text })
      .then((res) => {
        const reply = res.reply || { who: "我", text: text, mine: true };
        const replies = p.replies.concat([{
          who: reply.who || "我",
          text: reply.text || text,
          mine: true,
          isAuthor: false
        }]);
        const next = Object.assign({}, p, { replies: replies, replyCount: replies.length });
        this.setData({
          post: next,
          sending: false,
          showReply: false,
          replyText: ""
        });
        const app = getApp();
        if (app && app.toast) app.toast("已回复");
      })
      .catch((err) => {
        this.setData({ sending: false });
        const app = getApp();
        if (app && app.toast) app.toast(err.message);
      });
  },

  openPoem() {
    const id = this.data.post && this.data.post.poemId;
    if (id) wx.navigateTo({ url: "/pages/detail/detail?id=" + id });
  },

  openEdit() {
    const p = this.data.post;
    if (!p || !p.isUser) return;
    this.setData({ showEdit: true, editText: p.text || "", editSaving: false });
  },

  closeEdit() {
    this.setData({ showEdit: false, editText: "", editSaving: false });
  },

  onEditInput(e) {
    this.setData({ editText: e.detail.value });
  },

  saveEdit() {
    const p = this.data.post;
    const text = (this.data.editText || "").trim();
    if (!p || !p.isUser) return;
    if (!text) {
      const app = getApp();
      if (app && app.toast) app.toast("内容不能为空");
      return;
    }
    if (this.data.editSaving) return;
    this.setData({ editSaving: true });
    api
      .post("/api/friends/update", { id: p.id, text: text })
      .then((res) => {
        this.setData({
          post: Object.assign({}, p, { text: (res && res.text) || text }),
          showEdit: false,
          editText: "",
          editSaving: false
        });
        const app = getApp();
        if (app && app.toast) app.toast("已修改");
      })
      .catch((err) => {
        this.setData({ editSaving: false });
        const app = getApp();
        if (app && app.toast) app.toast(err.message);
      });
  },

  deletePost() {
    const p = this.data.post;
    if (!p || !p.isUser) return;
    wx.showModal({
      title: "删除动态",
      content: "确定删除这条动态？删除后无法恢复。",
      success: (r) => {
        if (!r.confirm) return;
        api
          .post("/api/friends/delete", { id: p.id })
          .then(() => {
            const app = getApp();
            if (app && app.toast) app.toast("已删除");
            wx.navigateBack();
          })
          .catch((err) => {
            const app = getApp();
            if (app && app.toast) app.toast(err.message);
          });
      }
    });
  },

  openAuthor() {
    const p = this.data.post;
    if (!p || p.modern || p.self || p.author === "我") return;
    wx.navigateTo({ url: "/pages/author/author?name=" + encodeURIComponent(p.author) });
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