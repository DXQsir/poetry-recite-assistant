const rail = require("../../utils/rail");
const fx = require("../../utils/fx");
const api = require("../../utils/api");

function formatReply(r, author) {
  return {
    who: r.who || "诗友",
    text: r.text || "",
    mine: !!r.mine,
    isAuthor: r.who === author
  };
}

function formatPost(p) {
  const replies = (p.replies || []).map((r) => formatReply(r, p.author));
  return {
    id: p.id,
    text: p.text || "",
    quote: p.quote || "",
    days: p.days_ago === 0 ? "今天" : p.days_ago + " 天前",
    likes: p.likes || 0,
    baseLikes: p.likes || 0,
    liked: !!p.liked,
    replies: replies.slice(0, 2),
    replyCount: replies.length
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
    author: null,
    isUserProfile: false,
    works: [],
    posts: [],
    total: 0,
    nick: "我",
    replyTarget: "",
    replyText: "",
    sending: false
  },

  onReady() {
    rail.init(this);
  },

  onPageScroll(e) {
    rail.onScroll(this, e);
  },

  onLoad(options) {
    const name = decodeURIComponent((options && options.name) || "");
    if (!name) {
      this.setData({ loading: false, error: "缺少作者名" });
      return;
    }
    const app = getApp();
    if (app && app.refreshProfile) {
      app.refreshProfile().then((p) => this.setData({ nick: (p && p.nick) || "我" })).catch(() => {});
    }
    api
      .get("/api/author?name=" + encodeURIComponent(name))
      .then((res) => {
        this.setData({
          loading: false,
          author: res.author,
          isUserProfile: !!res.user_profile,
          works: (res.works || []).map((p) => ({
            id: p.id,
            title: p.title,
            dynasty: p.dynasty
          })),
          posts: (res.posts || []).map(formatPost),
          total: res.total || 0
        });
        if (res.author && res.author.name) wx.setNavigationBarTitle({ title: res.author.name + " · 诗诵小检" });
      })
      .catch((err) => this.setData({ loading: false, error: err.message }));
  },

  openPoem(e) {
    wx.navigateTo({ url: "/pages/detail/detail?id=" + e.currentTarget.dataset.id });
  },

  openDetail(e) {
    const id = e.currentTarget.dataset.id;
    if (!id) return;
    wx.navigateTo({ url: "/pages/post/post?id=" + encodeURIComponent(id) });
  },

  toggleLike(e) {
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
      .catch((err) => {
        const app = getApp();
        if (app && app.toast) app.toast(err.message);
      });
  },

  openReply(e) {
    const id = e.currentTarget.dataset.id;
    this.setData({ replyTarget: this.data.replyTarget === id ? "" : id, replyText: "" });
  },

  closeReply() {
    this.setData({ replyTarget: "", replyText: "" });
  },

  onReplyInput(e) {
    this.setData({ replyText: e.detail.value });
  },

  sendReply() {
    const id = this.data.replyTarget;
    const text = (this.data.replyText || "").trim();
    if (!text) {
      const app = getApp();
      if (app && app.toast) app.toast("写一句再发");
      return;
    }
    if (!id || this.data.sending) return;
    this.setData({ sending: true });
    api
      .post("/api/friends/reply", { id: id, text: text })
      .then((res) => {
        const reply = formatReply(res.reply || { who: "我", text: text, mine: true }, "");
        const posts = this.data.posts.map((p) => {
          if (p.id !== id) return p;
          return { ...p, replies: p.replies.concat([reply]), replyCount: p.replyCount + 1 };
        });
        this.setData({ posts: posts, replyTarget: "", replyText: "", sending: false });
        const app = getApp();
        if (app && app.toast) app.toast("已回复");
      })
      .catch((err) => {
        this.setData({ sending: false });
        const app = getApp();
        if (app && app.toast) app.toast(err.message);
      });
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