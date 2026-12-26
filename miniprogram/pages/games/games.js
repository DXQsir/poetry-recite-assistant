const app = getApp();
const rail = require("../../utils/rail");
const fx = require("../../utils/fx");
const api = require("../../utils/api");

// 首页卡片规则文案精简为一到两行，避免两列卡片被长说明撑高
const RULE_SHORT = {
  chain: "每局 5 题 · 选下一句",
  feihua: "每局 5 题 · 默写诗句，可看提示",
  guess_poem: "每局 5 题 · 选篇名",
  guess_author: "每局 5 题 · 选作者"
};
const FALLBACK = [
  { kind: "chain", name: "上下句接龙", icon: "🔗", desc: "给出一句，接出下一句", rule: RULE_SHORT.chain },
  { kind: "feihua", name: "飞花令", icon: "🌸", desc: "看令字默写含令字的诗句", rule: RULE_SHORT.feihua },
  { kind: "guess_poem", name: "猜古诗文", icon: "🔍", desc: "读译文线索，猜出篇名", rule: RULE_SHORT.guess_poem },
  { kind: "guess_author", name: "猜作者", icon: "🧠", desc: "读名句，猜出自哪位诗人", rule: RULE_SHORT.guess_author }
];
const LETTERS = ["A", "B", "C", "D"];

function decorateQuestion(q, answered, selected, text, hintLevel) {
  const isText = q.type === "text";
  const options = (q.options || []).map((text, i) => {
    let cls = "";
    if (answered) {
      if (i === answered.answer) cls = "correct";
      else if (i === selected) cls = "wrong";
    }
    return { text: text, letter: LETTERS[i] || "", cls: cls };
  });
  const hints = [];
  if (isText && !answered) {
    if ((hintLevel || 0) >= 1 && q.hint1) hints.push(q.hint1);
    if ((hintLevel || 0) >= 2 && q.hint2) hints.push(q.hint2);
  }
  let feedback = null;
  if (answered) {
    feedback = {
      ok: !!answered.correct,
      title: answered.correct ? "✅ 答对了！" : (isText ? "❌ 这次没接上，看看参考答案" : "❌ 正确答案是 " + (LETTERS[answered.answer] || "")),
      explain: answered.explain || "",
      reference: isText ? (answered.reference || "") : "",
      referenceSource: isText ? (answered.reference_source || "") : "",
      nextText: answered.finished ? "查看本局成绩" : "下一题 →"
    };
  }
  return {
    prompt: q.prompt || "", ask: q.ask || "", options: options, feedback: feedback,
    isText: isText, char: q.char || "", inputValue: answered ? (answered.submitted || text || "") : (text || ""),
    hints: hints, hintLevel: hintLevel || 0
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
    kinds: FALLBACK,
    stats: {},
    recent: [],
    totalPlays: 0,
    achText: "",
    stage: "home", // home / loading / play / result
    meta: {},
    questions: [],
    qIndex: 0,
    total: 5,
    score: 0,
    viewQuestion: null,
    answered: null,
    selected: -1,
    gameText: "",
    hintLevel: 0,
    final: null,
    dots: [],
    newAch: [],
    grade: "", // 玩法难度学段："" 全部 / 小学 / 初中 / 高中
    grades: [
      { label: "不限学段", value: "" },
      { label: "小学", value: "小学" },
      { label: "初中", value: "初中" },
      { label: "高中", value: "高中" }
    ]
  },

  onReady() {
    rail.init(this);
  },

  onPageScroll(e) {
    rail.onScroll(this, e);
  },

  onLoad() {
    this.session = null;
    this._submitting = false;
    this.loadStats();
  },

  onShow() {
    rail.refresh(this);
    if (!this.session) this.loadStats();
  },

  onPullDownRefresh() {
    this.loadStats().then(() => wx.stopPullDownRefresh());
  },

  loadStats() {
    return Promise.all([
      api.get("/api/games/stats").catch(() => null),
      api.get("/api/achievements").catch(() => null)
    ]).then((arr) => {
      const gs = arr[0], ach = arr[1];
      const patch = { loading: false };
      if (gs && gs.ok !== false) {
        patch.kinds = (gs.kinds || FALLBACK).map((k) => {
          const s = (gs.stats || {})[k.kind] || { plays: 0, best: 0 };
          return Object.assign({}, k, {
            rule: RULE_SHORT[k.kind] || k.rule,
            plays: s.plays || 0,
            best: s.best || 0,
            statText: s.plays ? "最佳 " + s.best + "/5 · " + s.plays + " 局" : "尚未挑战"
          });
        });
        patch.stats = gs.stats || {};
        patch.recent = gs.recent || [];
        patch.totalPlays = gs.total_plays || 0;
      } else {
        patch.kinds = this.data.kinds.length ? this.data.kinds : FALLBACK;
      }
      if (ach && ach.items) {
        patch.achText = "已解锁 " + (ach.earned_count || 0) + " / " + (ach.total || 23) + " 枚勋章，玩一局也可能解锁新勋章";
      }
      this.setData(patch);
    });
  },

  pickGrade(e) {
    const grade = e.currentTarget.dataset.grade || "";
    if (grade === this.data.grade) return;
    this.setData({ grade: grade });
    app.toast(grade ? "难度已切换为" + grade : "已切换为不限学段");
  },

  startGame(e) {
    const kind = e.currentTarget.dataset.kind;
    if (!kind) return;
    const grade = this.data.grade || "";
    const meta = (this.data.kinds || FALLBACK).find((k) => k.kind === kind) || { kind: kind, name: "小玩法", icon: "🎲" };
    this.setData({ stage: "loading", meta: Object.assign({}, meta, { stage: grade, stage_name: grade || "全部学段" }) });
    api.post("/api/game/start", { kind: kind, stage: grade })
      .then((res) => {
        this.session = {
          session_id: res.session_id,
          kind: res.kind,
          total: res.total || 5,
          questions: res.questions || [],
          meta: res.meta || meta
        };
        this._submitting = false;
        this.setData({
          stage: "play",
          meta: this.session.meta,
          questions: this.session.questions,
          qIndex: 0,
          total: this.session.total,
          score: 0,
          answered: null,
          selected: -1,
          gameText: "",
          hintLevel: 0,
          final: null,
          newAch: []
        }, () => this.paintQuestion());
        wx.pageScrollTo({ scrollTop: 0, duration: 200 });
      })
      .catch((err) => {
        this.session = null;
        this.setData({ stage: "home" });
        app.toast(err.message || "出题失败");
      });
  },

  paintQuestion() {
    const s = this.session;
    if (!s) return;
    const idx = this.data.qIndex;
    const q = s.questions[idx];
    if (!q) return;
    const view = decorateQuestion(q, this.data.answered, this.data.selected, this.data.gameText, this.data.hintLevel);
    const dots = [];
    for (let i = 0; i < s.total; i++) {
      dots.push({ cls: i < idx ? "done" : (i === idx ? "now" : "") });
    }
    this.setData({ viewQuestion: view, dots: dots });
  },

  onGameInput(e) {
    const val = (e.detail && e.detail.value) || "";
    this.setData({ gameText: val });
    if (this.data.viewQuestion) this.data.viewQuestion.inputValue = val;
  },

  showHint() {
    const q = (this.session && this.session.questions[this.data.qIndex]) || {};
    if (this.data.answered) return;
    const lv = this.data.hintLevel || 0;
    if (lv >= 2) return app.toast("两次提示都已经用过啦");
    this.setData({ hintLevel: lv + 1 }, () => this.paintQuestion());
    app.toast(lv === 0 ? "已给出处提示" : "已给首字/字数提示");
  },

  submitText() {
    const val = (this.data.gameText || "").trim();
    if (!val) return app.toast("请先写出诗句");
    this.sendAnswer({ text: val });
  },

  chooseOption(e) {
    const idx = Number(e.currentTarget.dataset.idx);
    this.sendAnswer({ choice: idx }, idx);
  },

  sendAnswer(payload, selected) {
    if (this._submitting || this.data.answered || !this.session) return;
    this._submitting = true;
    if (typeof selected === "number") this.setData({ selected: selected });
    payload.session_id = this.session.session_id;
    api.post("/api/game/answer", payload)
      .then((res) => {
        this._submitting = false;
        this.setData({ answered: res, score: res.score, final: res.finished ? res : null });
        this.paintQuestion();
        if (res.finished && (res.new_achievements || []).length) {
          app.toast("解锁成就：" + res.new_achievements.map((a) => a.name).join("、"));
        }
      })
      .catch((err) => {
        this._submitting = false;
        if (typeof selected === "number") this.setData({ selected: -1 });
        app.toast(err.message || "提交失败");
      });
  },

  nextQuestion() {
    const ans = this.data.answered;
    if (!ans) return;
    if (ans.finished) {
      const fin = this.data.final || ans;
      this.setData({
        stage: "result",
        final: fin,
        newAch: fin.new_achievements || [],
        dots: []
      });
      wx.pageScrollTo({ scrollTop: 0, duration: 200 });
      return;
    }
    this.setData({ qIndex: ans.index, answered: null, selected: -1, gameText: "", hintLevel: 0, viewQuestion: null }, () => this.paintQuestion());
    wx.pageScrollTo({ scrollTop: 0, duration: 150 });
  },

  again() {
    const kind = this.data.meta && this.data.meta.kind;
    if (!kind) return this.backHome();
    const grade = (this.data.meta && typeof this.data.meta.stage === "string") ? this.data.meta.stage : (this.data.grade || "");
    this.setData({ grade: grade }, () => {
      this.startGame({ currentTarget: { dataset: { kind: kind } } });
    });
  },

  backHome() {
    this.session = null;
    this._submitting = false;
    this.setData({ stage: "home", answered: null, selected: -1, final: null, newAch: [], dots: [] });
    this.loadStats();
  },

  goMine() {
    wx.switchTab({ url: "/pages/mine/mine" });
  },

  goRecite() {
    wx.switchTab({ url: "/pages/recite/recite" });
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