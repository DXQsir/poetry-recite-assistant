const app = getApp();
const rail = require("../../utils/rail");
const fx = require("../../utils/fx");
const api = require("../../utils/api");

Page({
  data: {
    fxTaps: [],
    fxTrail: [],
    railOn: false,
    railPct: 0,
    railEnd: false,
    messages: [],
    input: "",
    sending: false,
    waitText: "",
    llmLabel: "本地规则模式",
    scrollTo: "",
    pool: [],
    starters: [],
    asked: [],
    lastAsked: "",
    seen: []
  },

  onReady() {
    rail.init(this);
  },

  onPageScroll(e) {
    rail.onScroll(this, e);
  },

  onLoad() {
    app
      .ensure()
      .then((boot) => {
        const llm = boot.llm || {};
        this.setData({
          llmLabel: llm.enabled ? "大模型兜底 · " + (llm.model || "") : "本地规则模式",
          pool: boot.qa_suggestions || []
        }, () => this.rollStarters());
      })
      .catch(() => {});
    this.push({
      role: "bot",
      text: "我是诗诵小检的问答助手。可以问某首诗的情感、翻译、创作背景、赏析、作者，也可以问怎么背、推荐同主题的诗。下面推荐问句点一下就能直接问，每次都会换一批不重复的。",
      engineLabel: "诗库"
    });
  },

  onUnload() {
    this.stopWaitHints();
  },

  startWaitHints() {
    const hints = [
      "正在组织回答，大模型可能需要几秒，请稍候…",
      "正在翻检诗囊，马上就好，请稍候…",
      "正在向诗仙请教，再等一小会儿…",
      "正在斟酌字句，请稍候…"
    ];
    let i = 0;
    this.stopWaitHints();
    this.setData({ waitText: hints[0] });
    this._waitTimer = setInterval(() => {
      if (!this.data.sending) return;
      i = (i + 1) % hints.length;
      this.setData({ waitText: hints[i] });
    }, 2400);
  },

  stopWaitHints() {
    if (this._waitTimer) {
      clearInterval(this._waitTimer);
      this._waitTimer = null;
    }
  },

  shuffle(arr) {
    const a = arr.slice();
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      const t = a[i]; a[i] = a[j]; a[j] = t;
    }
    return a;
  },

  rollStarters(explicit) {
    if (explicit && explicit.length) {
      const fresh = explicit.filter((q) => this.data.asked.indexOf(q) < 0);
      if (fresh.length) {
        this.setData({ starters: fresh.slice(0, 8), seen: this.data.seen.concat(fresh.slice(0, 8)) });
        return;
      }
    }
    const pool = this.data.pool || [];
    if (!pool.length) return;
    let avail = pool.filter((q) => this.data.asked.indexOf(q) < 0 && this.data.seen.indexOf(q) < 0);
    let seen = this.data.seen;
    if (avail.length < 8) {
      seen = [];
      avail = pool.filter((q) => this.data.asked.indexOf(q) < 0);
    }
    if (avail.length < 8) avail = pool.slice();
    const picked = this.shuffle(avail).slice(0, 8);
    this.setData({ starters: picked, seen: seen.concat(picked) });
  },

  shuffleStarters() {
    this.rollStarters();
  },

  push(msg) {
    const messages = this.data.messages.concat([msg]);
    this.setData({ messages: messages, scrollTo: "m" + (messages.length - 1) });
  },

  onInput(e) {
    this.setData({ input: e.detail.value });
  },

  sendStarter(e) {
    this.ask(e.currentTarget.dataset.q);
  },

  send() {
    this.ask(this.data.input);
  },

  ask(question) {
    const q = String(question || "").trim();
    if (!q || this.data.sending) return;
    const asked = this.data.asked.indexOf(q) >= 0 ? this.data.asked : this.data.asked.concat([q]);
    // 保留当前这组推荐问句，只把刚点的问题标记为“已问”，方便继续挑其他预设问题
    this.setData({ input: "", sending: true, asked: asked, lastAsked: q });
    this.startWaitHints();
    this.push({ role: "me", text: q });
    this.setData({ scrollTo: "thinking" });
    api
      .post("/api/ask", { question: q, exclude: asked.concat(this.data.seen).slice(-60) }, 45000)
      .then((res) => {
        const ref = res.ref || {};
        this.push({
          role: "bot",
          text: res.answer || "这个我暂时答不上来。",
          engineLabel: res.engine === "ernie" ? "大模型兜底" : "诗库检索",
          source: res.source || "",
          note: res.note || (res.engine_error ? "大模型调用失败：" + res.engine_error : ""),
          refTitle: ref.title || "",
          refAuthor: ref.author || "",
          refPoemId: ref.poem_id || 0,
          refAuthorOnly: !ref.poem_id && !!ref.author,
          low: res.confidence === "low"
        });
        if (res.suggestions && res.suggestions.length) {
          const pool = (this.data.pool || []).slice();
          res.suggestions.forEach((q) => {
            if (q && pool.indexOf(q) < 0) pool.push(q);
          });
          this.setData({ pool: pool });
        }
      })
      .catch((err) => {
        this.push({ role: "bot", text: err.message, engineLabel: "系统" });
      })
      .then(() => {
        this.stopWaitHints();
        this.setData({ sending: false, waitText: "" });
      });
  },

  openRef(e) {
    const { id, author } = e.currentTarget.dataset;
    if (id) wx.navigateTo({ url: "/pages/detail/detail?id=" + id });
    else if (author) wx.navigateTo({ url: "/pages/author/author?name=" + encodeURIComponent(author) });
  },

  copyAnswer(e) {
    wx.setClipboardData({ data: e.currentTarget.dataset.text || "" });
  }

,
  onPageTap(e) {
    fx.tap(this, e);
  },

  onPageMove(e) {
    fx.move(this, e);
  },
});