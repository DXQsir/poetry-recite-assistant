/**
 * 小程序页面冒烟（开发用）：在 Node 里用假 wx 跑各页 onLoad/onShow，
 * 直连本地后端，检查是否抛错、关键数据与交互是否到位。
 *
 * 用法：node scripts/mp_harness.js [port]
 */
const http = require("http");
const path = require("path");

const PORT = Number(process.argv[2] || 8124);
const ROOT = path.resolve(__dirname, "..", "miniprogram");
const MY_ID = "smoke_mp_harness";
const OTHER_ID = "smoke_other_harness";
const storage = { ss_openid: MY_ID };
let appConfig = null;
let pageConfig = null;
let asrQueue = [];
let asrLastText = "";
let recOnStart = null;
let recOnStop = null;
let recOnError = null;
let recOnFrame = null;
let recStopCalls = 0;
let recLastOpts = null;
let audioMock = null;
let transcribeQueue = [];
let ocrQueue = [];
let clipboardText = "";
let clipQueue = [];
let msgFileQueue = [];
let photoQueue = [];
global.__modalConfirm = false;

function request(opts) {
  const url = new URL(opts.url);
  // 本轮新接口：OCR / 音频转写测试时直接返回模拟文本，避免真跑识别
  if (url.pathname === "/api/transcribe" || url.pathname === "/api/ocr") {
    const isTr = url.pathname === "/api/transcribe";
    const q = isTr ? transcribeQueue : ocrQueue;
    q.push(isTr ? { text: "床前明月光，疑是地上霜。举头望明月，低头思故乡。", duration: 4.2 } : { text: "测试识别诗句，一行。" });
    const out = q.shift();
    setTimeout(() => opts.success && opts.success({ statusCode: 200, data: Object.assign({ ok: true, chars: (out.text || "").length }, out) }), 30);
    return;
  }
  // 测试环境不真的调用本地语音识别，按队列返回模拟识别文本
  if (url.pathname === "/api/asr") {
    const text = asrQueue.length ? asrQueue.shift() : asrLastText;
    asrLastText = text;
    setTimeout(() => opts.success && opts.success({ statusCode: 200, data: { ok: true, text: text } }), 30);
    return;
  }
  const method = opts.method || (opts.data ? "POST" : "GET");
  const body = method === "POST" ? JSON.stringify(opts.data || {}) : null;
  const headers = Object.assign({ "Content-Type": "application/json" }, opts.header || {});
  const r = http.request(
    {
      hostname: url.hostname,
      port: url.port || PORT,
      path: url.pathname + url.search,
      method: method,
      headers: headers
    },
    (res) => {
      let buf = "";
      res.on("data", (d) => (buf += d));
      res.on("end", () => {
        let data = {};
        try {
          data = JSON.parse(buf);
        } catch (e) {
          data = { raw: buf.slice(0, 200) };
        }
        if (opts.success) opts.success({ statusCode: res.statusCode, data: data });
      });
    }
  );
  r.on("error", (e) => opts.fail && opts.fail({ errMsg: e.message }));
  r.end(body || undefined);
}

// 滑动轨迹 Canvas 2D 测试桩：记录实际绘制调用
let fxDrawStats = { clears: 0, strokes: 0, fills: 0 };
let fxCanvasNode = null;
function mockFxContext(stats) {
  return {
    shadowBlur: 0, shadowColor: "", fillStyle: "", strokeStyle: "", lineWidth: 1, lineCap: "", lineJoin: "",
    clearRect() { stats.clears += 1; }, save() {}, restore() {},
    beginPath() {}, moveTo() {}, lineTo() {}, arc() {},
    stroke() { stats.strokes += 1; }, fill() { stats.fills += 1; },
    createRadialGradient() { return { addColorStop() {} }; },
    setTransform() {}, scale() {}
  };
}
function makeFxCanvas() {
  let ctx = null;
  let rafSeq = 0;
  const timers = {};
  return {
    width: 0, height: 0,
    getContext() { if (!ctx) ctx = mockFxContext(fxDrawStats); return ctx; },
    requestAnimationFrame(fn) {
      const id = ++rafSeq;
      timers[id] = setTimeout(() => { delete timers[id]; fn(Date.now()); }, 16);
      return id;
    },
    cancelAnimationFrame(id) { if (timers[id]) { clearTimeout(timers[id]); delete timers[id]; } }
  };
}
function makeSelectorQuery() {
  const tasks = [];
  const q = {
    in() { return q; },
    select(sel) {
      const t = { sel };
      tasks.push(t);
      return {
        fields(opts) { t.mode = "fields"; t.opts = opts; return q; },
        boundingClientRect() { t.mode = "rect"; return q; }
      };
    },
    selectViewport() {
      const t = { sel: "__viewport" };
      tasks.push(t);
      return { scrollOffset() { t.mode = "scroll"; return q; } };
    },
    exec(cb) {
      const res = tasks.map((t) => {
        if (t.sel === "#fxTrail") {
          fxCanvasNode = makeFxCanvas();
          return { node: fxCanvasNode, width: 375, height: 667 };
        }
        if (t.sel === "__viewport") return { scrollTop: 0 };
        return { width: 375, height: 1200, top: 0, left: 0 };
      });
      setTimeout(() => cb && cb(res), 0);
    }
  };
  return q;
}

global.wx = {
  request,
  createSelectorQuery: makeSelectorQuery,
  getStorageSync: (k) => storage[k] || "",
  setStorageSync: (k, v) => (storage[k] = v),
  removeStorageSync: (k) => { delete storage[k]; },
  showToast: (o) => { global.__lastToast = (o && o.title) || ""; },
  showLoading: () => {},
  hideLoading: () => {},
  showModal: (o) => { if (global.__modalConfirm && o && o.success) o.success({ confirm: true }); },
  getClipboardData: (o) => {
    const t = clipQueue.length ? clipQueue.shift() : clipboardText;
    if (o && o.success) o.success({ data: t });
  },
  chooseMessageFile: (o) => {
    const f = msgFileQueue.length ? msgFileQueue.shift() : { path: "mock://audio.wav", name: "audio.wav", size: 2048 };
    if (o && o.success) o.success({ tempFiles: [f] });
  },
  chooseMedia: (o) => {
    const f = photoQueue.length ? photoQueue.shift() : { tempFilePath: "mock://photo.jpg", size: 2048 };
    if (o && o.success) o.success({ tempFiles: [f] });
  },
  navigateTo: (o) => { global.__lastNav = (o && o.url) || ""; },
  switchTab: (o) => { global.__lastNav = (o && o.url) || ""; },
  pageScrollTo: () => {},
  stopPullDownRefresh: () => {},
  setClipboardData: () => {},
  setNavigationBarTitle: () => {},
  getSetting: (opts) => { if (opts && opts.success) opts.success({ authSetting: { "scope.record": true } }); },
  authorize: (opts) => { if (opts && opts.success) opts.success({}); },
  openSetting: (opts) => { if (opts && opts.success) opts.success({ authSetting: { "scope.record": true } }); },
  createInnerAudioContext: () => {
    audioMock = {
      src: "", autoplay: false, playCalls: 0, stopCalls: 0, destroyed: false,
      onEnded(cb) { this._onEnded = cb; },
      onError(cb) { this._onError = cb; },
      play() { this.playCalls += 1; if (this._onPlay) this._onPlay(); },
      pause() {},
      stop() { this.stopCalls += 1; },
      destroy() { this.destroyed = true; }
    };
    return audioMock;
  },
  getFileSystemManager: () => ({
    readFile: (opts) => {
      if (opts && opts.success) opts.success({ data: Buffer.from("RIFFmock-wav").toString("base64") });
    }
  }),
  getRecorderManager: () => ({
    onStart: (cb) => { recOnStart = cb; },
    onStop: (cb) => { recOnStop = cb; },
    onError: (cb) => { recOnError = cb; },
    onFrameRecorded: (cb) => { recOnFrame = cb; },
    start: (opts) => {
      recLastOpts = opts || {};
      if (recOnStart) recOnStart();
    },
    stop: () => {
      recStopCalls += 1;
      setTimeout(() => { if (recOnStop) recOnStop({ tempFilePath: "mock://voice.wav" }); }, 20);
    }
  })
};
global.App = (o) => (appConfig = o);
global.getApp = () => appConfig;
global.Page = (o) => (pageConfig = o);

// 模拟微信「同声传译」插件：start 后用 onRecognize 返回一次识别文本；
// stop 同步触发 onStop（和真机回调形态一致，供暂停/提交逻辑判断）
let siMgr = null;
global.requirePlugin = () => ({
  getRecordRecognitionManager: () => {
    siMgr = {
      onStart: null, onStop: null, onRecognize: null, onError: null,
      _result: "", _emitted: false, _started: false,
      start() {
        this._started = true;
        setTimeout(() => {
          if (!this._started || this._emitted || !this._result) return;
          this._emitted = true;
          if (this.onRecognize) this.onRecognize({ result: this._result });
        }, 120);
      },
      stop() {
        this._started = false;
        if (this.onStop) this.onStop({ result: this._emitted ? "" : this._result });
      }
    };
    return siMgr;
  }
});

// 测试时把小程序的后端地址指向本次端口，避免改 config.js
const cfgPath = require.resolve(path.join(ROOT, "config.js"));
require.cache[cfgPath] = {
  id: cfgPath,
  filename: cfgPath,
  loaded: true,
  exports: { BASE_URL: "http://127.0.0.1:" + PORT, USE_WECHAT_SI: true }
};

require(path.join(ROOT, "app.js"));
appConfig.onLaunch();

const wait = (ms) => new Promise((r) => setTimeout(r, ms));

function page(rel, query) {
  pageConfig = null;
  const file = path.join(ROOT, rel);
  delete require.cache[require.resolve(file)];
  require(file);
  const p = Object.assign({}, pageConfig);
  p.data = JSON.parse(JSON.stringify(pageConfig.data || {}));
  p.setData = function (patch, cb) {
    Object.keys(patch || {}).forEach((k) => {
      const norm = k.replace(/\[(\d+)\]/g, ".$1");
      if (norm.indexOf(".") < 0) { this.data[norm] = patch[k]; return; }
      const parts = norm.split(".");
      let cur = this.data;
      for (let i = 0; i < parts.length - 1; i++) {
        if (!cur[parts[i]] || typeof cur[parts[i]] !== "object") cur[parts[i]] = {};
        cur = cur[parts[i]];
      }
      cur[parts[parts.length - 1]] = patch[k];
    });
    if (cb) cb();
  };
  if (p.onLoad) p.onLoad(query || {});
  if (p.onShow) p.onShow();
  return p;
}

(async () => {
  await wait(1200);
  const results = [];

  const recite = page("pages/recite/recite.js");
  await wait(1300);
  results.push(["recite", !recite.data.error && recite.data.poem && recite.data.viewLines.length,
    recite.data.error || (recite.data.poem && recite.data.poem.title)]);

  // 注音默认关闭；常用字（静夜思）打开也不注音
  recite.loadPoem(1);
  await wait(900);
  const pyDefaultOff = recite.data.pinyin === false;
  recite.togglePinyin();
  await wait(150);
  const showPy = recite.data.viewLines.some((l) => (l.chars || []).some((c) => c.py));
  results.push(["常用字不注音", pyDefaultOff && !showPy, showPy]);
  recite.togglePinyin();

  // 难字才注音：江雪只有“蓑、笠”需要注音
  recite.loadPoem(6);
  await wait(900);
  recite.togglePinyin();
  await wait(150);
  const pyCount = recite.data.viewLines.reduce((n, l) => n + (l.chars || []).filter((c) => c.py).length, 0);
  results.push(["难字才注音（江雪 2 字）", pyCount === 2, pyCount]);
  recite.togglePinyin();
  recite.loadPoem(1);
  await wait(900);

  // 默认与换一首：在「我的诗单」里随机切换
  const curId = recite.data.poem.id;
  recite.nextPoem();
  await wait(900);
  const nextId1 = recite.data.poem.id;
  recite.nextPoem();
  await wait(900);
  const nextId2 = recite.data.poem.id;
  results.push(["换一首在诗单内随机切换", nextId1 !== curId && nextId2 !== nextId1, [curId, nextId1, nextId2].join("→")]);
  recite.loadPoem(1);
  await wait(900);

  // 句子结构
  const sents0 = recite.data.viewLines.reduce((n, l) => n + (l.sentences || []).length, 0);
  results.push(["正文按句拆分（静夜思 4 句）", sents0 === 4, sents0]);

  // 隐藏模式：整首 / 按段 / 按句 + 自选显示（隐藏切换只 patch 变化字段，不重建整篇）
  let hidePatchKeys = [];
  const origReciteSetData = recite.setData.bind(recite);
  recite.setData = function (patch, cb) {
    hidePatchKeys = hidePatchKeys.concat(Object.keys(patch || {}));
    return origReciteSetData(patch, cb);
  };
  recite.toggleHide();
  const hidePatchOk = hidePatchKeys.indexOf("viewLines") < 0 && hidePatchKeys.some((k) => k.indexOf("viewLines[") === 0);
  let hideOk = recite.data.hideMode === true && recite.data.hidePick === "sent";
  recite.onHideAct({ currentTarget: { dataset: { act: "all" } } });
  await wait(80);
  const allHidden = recite.data.viewLines.filter((l) => !l.empty).every((l) => l.sentences.every((s) => s.hidden));
  const firstSent = recite.data.viewLines.find((l) => !l.empty).sentences[0];
  recite.onSentenceTap({ currentTarget: { dataset: { sidx: firstSent.index } } });
  await wait(80);
  const oneShown = recite.data.viewLines.find((l) => !l.empty).sentences[0].hidden === false;
  recite.onHideAct({ currentTarget: { dataset: { act: "revealAll" } } });
  await wait(80);
  const allShown = recite.data.viewLines.filter((l) => !l.empty).every((l) => l.sentences.every((s) => !s.hidden));
  recite.onHideAct({ currentTarget: { dataset: { act: "para" } } });
  await wait(80);
  const p0 = recite.data.viewLines.find((l) => !l.empty).no;
  recite.onParaTap({ currentTarget: { dataset: { para: p0 } } });
  await wait(80);
  const paraHidden = recite.data.viewLines.find((l) => !l.empty).hidden === true;
  recite.onParaTap({ currentTarget: { dataset: { para: p0 } } });
  await wait(80);
  const paraShown = recite.data.viewLines.find((l) => !l.empty).hidden === false;
  recite.toggleHide();
  recite.setData = origReciteSetData;
  hideOk = hideOk && allHidden && oneShown && allShown && paraHidden && paraShown && !recite.data.hideMode;
  results.push(["隐藏：整首 / 按段 / 按句 / 点按显示", hideOk, [allHidden, oneShown, allShown, paraHidden, paraShown].join("/")]);
  results.push(["隐藏切换只更新隐藏字段（不整篇重建）", hidePatchOk, hidePatchKeys.slice(0, 6).join(",")]);

  // 提示：三级循环 + 自动/手动收起
  recite.nextHint();
  const hint1 = recite.data.hintLevel === 1 && (recite.data.hintText || "").indexOf("每句") >= 0 && recite.data.hintShown === true && !!recite._hintTimer;
  recite.closeHint();
  const hintClosed = recite.data.hintShown === false;
  recite.nextHint();
  const hint2 = recite.data.hintLevel === 2 && (recite.data.hintText || "").indexOf("……") >= 0;
  recite.nextHint();
  const hint3 = recite.data.hintLevel === 3 && (recite.data.hintText || "").indexOf("……") >= 0;
  recite.nextHint();
  const hintLoop = recite.data.hintLevel === 1;
  recite.clearHintTimer();
  recite.setData({ hintLevel: 0, hintText: "", hintShown: false });
  recite.clearHintTimer();
  results.push(["提示三级循环 + 自动/手动收起", hint1 && hintClosed && hint2 && hint3 && hintLoop,
    [hint1, hintClosed, hint2, hint3, hintLoop].join("/")]);

  // 语音朗读：整首 / 某句 / 某字词
  recite.toggleRead();
  await wait(80);
  const ttsOn = recite.data.ttsPlaying === true && !!audioMock && audioMock.src.indexOf("/api/tts?poem_id=1") >= 0;
  recite.toggleRead();
  const ttsStop = recite.data.ttsPlaying === false && audioMock.stopCalls >= 1;
  recite.openTtsPicker();
  const pickerLen = recite.data.showTtsModal === true && (recite.data.ttsSents || []).length === 4;
  recite.ttsReadSent({ currentTarget: { dataset: { sent: recite.data.ttsSents[0].index } } });
  await wait(50);
  const sentTts = audioMock && audioMock.src.indexOf("/api/tts?text=") >= 0;
  recite.ttsReadWord({ currentTarget: { dataset: { word: "明月" } } });
  await wait(50);
  const wordTts = audioMock && decodeURIComponent(audioMock.src).indexOf("明月") >= 0;
  recite.stopTts();
  recite.closeTtsPicker();
  results.push(["自选朗读整首 / 句 / 字词", ttsOn && ttsStop && pickerLen && sentTts && wordTts,
    [ttsOn, ttsStop, pickerLen, sentTts, wordTts].join("/")]);

  // 语音背诵：点击开始计时；暂停冻结；续背接着计；最多暂停 3 次
  siMgr._result = recite.data.poem.plain;
  siMgr._emitted = false;
  recite.toggleRecord();
  await wait(1250);
  const t1 = recite.data.seconds;
  results.push(["点击背诵开始计时", recite.data.voiceState === "running" && t1 >= 1, recite.data.timeText]);
  recite.onPauseTap();
  const pausedAt = recite.data.timeText;
  await wait(1100);
  results.push(["暂停后计时冻结", recite.data.voiceState === "paused" && recite.data.timeText === pausedAt, recite.data.timeText]);
  recite.onPauseTap(); // 续背
  await wait(1150);
  const resumed = recite.data.timeText;
  results.push(["续背接着上次计时", recite.data.voiceState === "running" && resumed !== pausedAt, pausedAt + " → " + resumed]);
  recite.onPauseTap(); await wait(200); recite.onPauseTap(); await wait(250);
  recite.onPauseTap(); await wait(200); recite.onPauseTap(); await wait(250);
  results.push(["累计暂停 3 次", recite.data.pauses === 3, recite.data.pauses]);
  recite.pauseVoice();
  await wait(150);
  results.push(["最多只可暂停 3 次", recite.data.voiceState === "running" && recite.data.pauses === 3, recite.data.voiceState]);
  recite.submitVoice();
  await wait(1300);
  const rv = recite.data.resultView;
  results.push(["语音加权评分与评语", !!rv && rv.score === 100 && !!rv.comment && !!rv.weightGroups,
    rv && (rv.score + " / " + rv.timeText)]);
  results.push(["结果不再出现艾宾浩斯复习提示", !!rv && !("reviewText" in rv), rv && rv.reviewText]);

  // 挖空：随机 / 整首 / 按段自选 / 按句自选 / 按字自选（已去掉按词）+ 下方作答 + 隐藏原文计时 + 框外暂停 3 次
  recite.switchMode({ currentTarget: { dataset: { mode: "blank" } } });
  await wait(900);
  results.push(["挖空默认随机 8 空（配置态）", recite.data.blankScopeIndex === 0 && recite.data.blanks.length === 8 &&
    recite.data.blankRunState === "idle" && recite.data.blankSheetRows.length > 0,
    recite.data.blanks.length + " / rows " + recite.data.blankSheetRows.length]);
  results.push(["挖空题在下方独立答题区（不在原文 inline 挖空）", recite.data.blankSheetMode === "char" &&
    recite.data.blankSheetRows.some((r) => (r.parts || []).some((x) => x.t === "in")), recite.data.blankSheetMode]);
  recite.startBlankRun();
  await wait(350);
  results.push(["开始挖空自动隐藏原文并计时", recite.data.stealth === true && recite.data.blankRunState === "running" && !!recite.blankTimer,
    [recite.data.stealth, recite.data.blankRunState, !!recite.blankTimer].join("/")]);
  // 框外自动暂停最多 3 次，第 4 次继续计时
  for (let i = 0; i < 3; i++) {
    recite.onBlankBlur();
    await wait(230);
    recite.onBlankFocus();
    await wait(80);
  }
  results.push(["挖空框外暂停 3 次", recite.data.blankPauses === 3, recite.data.blankPauses]);
  recite.onBlankBlur();
  await wait(260);
  results.push(["第 4 次框外点击不再暂停", recite.data.blankRunState === "running", recite.data.blankRunState]);
  const answers = {};
  recite.data.blanks.forEach((pos) => (answers[pos] = recite.data.poem.plain[pos]));
  recite.setData({ answers: answers });
  recite.submitBlank();
  await wait(1200);
  results.push(["随机挖字提交满分并带用时", !!recite.data.resultView && recite.data.resultView.score === 100 &&
    !!recite.data.resultView.showTime && recite.data.blankRunState === "done",
    recite.data.resultView && (recite.data.resultView.score + " / " + recite.data.resultView.timeText)]);

  // 整首挖空（逐句）
  recite.onBlankScopeChange({ detail: { value: 1 } });
  await wait(350);
  const allSent = recite.data.poem.sentences || [];
  results.push(["整首挖空选中全部句子", recite.data.blankScopeIndex === 1 && recite.data.sentenceBlanks.length === allSent.length &&
    recite.data.blankSheetMode === "sentence", recite.data.sentenceBlanks.length + "/" + allSent.length]);
  recite.startBlankRun();
  await wait(150);
  const sAns = {};
  allSent.forEach((s) => (sAns["s" + s.index] = s.text));
  recite.setData({ answers: sAns });
  recite.submitBlank();
  await wait(1200);
  const rvS = recite.data.resultView;
  results.push(["整首挖句提交判分", !!rvS && rvS.score === 100 && rvS.unit === "sentence" && recite.data.stealth === false,
    rvS && (rvS.score + " / " + rvS.unit + " / " + rvS.correct + "/" + rvS.total)]);

  // 按句自选：点选两句
  recite.onBlankScopeChange({ detail: { value: 3 } });
  await wait(350);
  const pickOpened = recite.data.pickOpen && recite.data.pickOptions.length === allSent.length;
  recite.togglePick({ currentTarget: { dataset: { key: "0" } } });
  recite.togglePick({ currentTarget: { dataset: { key: "1" } } });
  const pickCountOk = recite.data.pickSelCount === 2;
  recite.confirmBlankPick();
  await wait(300);
  results.push(["按句自选挖空与已选计数", pickOpened && pickCountOk && recite.data.sentenceBlanks.join(",") === "0,1" && !recite.data.pickOpen,
    recite.data.sentenceBlanks.join(",")]);

  // 挖空范围里不应再有「按词自选」
  results.push(["挖空范围去掉按词自选", (recite.data.blankScopes || []).length === 5 &&
    recite.data.blankScopes.indexOf("按词自选") < 0 && (recite.data.blankScopeValues || []).indexOf("pick_word") < 0,
    (recite.data.blankScopes || []).join("/")]);

  // 按字自选：点选一个字，下方逐字输入
  recite.onBlankScopeChange({ detail: { value: 4 } });
  await wait(350);
  const charOpts = recite.data.pickOptions || [];
  if (charOpts.length) recite.togglePick({ currentTarget: { dataset: { key: charOpts[0].key } } });
  recite.confirmBlankPick();
  await wait(300);
  const cbOk = (recite.data.blanks || []).length === 1 &&
    recite.data.blankSheetRows.some((r) => (r.parts || []).some((x) => x.t === "in"));
  results.push(["按字自选挖空", charOpts.length > 0 && cbOk, (recite.data.blanks || []).join(",")]);

  // 切回随机挖字
  recite.onBlankScopeChange({ detail: { value: 0 } });
  await wait(800);
  results.push(["切回随机挖字", recite.data.blankScopeIndex === 0 && recite.data.blanks.length === 8 && recite.data.blankRunState === "idle",
    recite.data.blanks.length]);
  recite.clearBlankTimer();

  // 语音提示文案与界面文本检查
  const wxml = require("fs").readFileSync(path.join(ROOT, "pages/recite/recite.wxml"), "utf8");
  const css = require("fs").readFileSync(path.join(ROOT, "pages/recite/recite.wxss"), "utf8");
  results.push(["删除旧提示文案与只留标题", !/点一下开始|实时语音识别|只留标题|focusMode/.test(wxml) && !/点一下开始|实时语音识别/.test(JSON.stringify(recite.data)), ""]);
  results.push(["收藏 / 换一首 / 今日诗签同一排", /poem-acts[\s\S]*fav-btn[\s\S]*换一首[\s\S]*openLucky[\s\S]*openQueue[\s\S]*<\/view>/.test(wxml), ""]);
  results.push(["提示自动收起与收起按钮", /hint-box \{\{hintShown/.test(wxml) && /catchtap="closeHint"/.test(wxml) && /\.hint-box\.on/.test(css) && /transition:[^;]*max-height/.test(css), ""]);
  results.push(["挖空 UI：范围选择 / 下方答题区 / 计时 / 下拉朗读隐藏", /onBlankScopeChange/.test(wxml) && /blank-sheet/.test(wxml) &&
    /startBlankRun/.test(wxml) && /onTtsScopeChange/.test(wxml) && /onHideScopeChange/.test(wxml) &&
    /🙈 隐藏/.test(wxml) &&
    !/\u0041I \u968f\u673a\u6316\u7a7a/.test(wxml) && !/语音背诵/.test(wxml) && /\.blank-pick-card/.test(css) && /\.sheet-input/.test(css), ""]);
  results.push(["名言栏：上一首/下一首/换一批/查看原文", /prevQuote/.test(wxml) && /shuffleQuotes/.test(wxml) &&
    /nextQuote/.test(wxml) && /viewQuoteOrigin/.test(wxml), ""]);
  results.push(["背诵提交按钮更醒目", /voice-submit-slot/.test(wxml) && /voice-submit/.test(wxml) &&
    /height:\s*88rpx/.test(css) && /\.recite-page\s+\.btn\.accent\[disabled\][\s\S]*?opacity:\s*1/.test(css), ""]);

  // 名言收藏 / 自添 / 编辑 / 删除
  let favQuoteIndex = (recite.data.quotes || []).findIndex((q) => !q.mine);
  let favQuoteText = favQuoteIndex >= 0 ? recite.data.quotes[favQuoteIndex].q : "";
  if (favQuoteIndex >= 0) {
    recite.setData({ quoteIndex: favQuoteIndex });
    recite.toggleQuoteFav();
    await wait(700);
    results.push(["小程序收藏名言警句", recite.data.quotes[favQuoteIndex].fav === true, favQuoteText]);
  } else {
    results.push(["小程序收藏名言警句", false, "无名言"]);
  }
  recite.openQuoteModal();
  recite.onQuoteInput({ detail: { value: "冒烟测试自添名言" } });
  recite.onQuoteAuthorInput({ detail: { value: "测试作者" } });
  recite.onQuoteSourceInput({ detail: { value: "冒烟集" } });
  recite.saveQuote();
  await wait(800);
  let myQ = recite.data.quotes.find((q) => q.mine && q.q === "冒烟测试自添名言");
  results.push(["小程序添加名言", !!myQ && myQ.author === "测试作者" && myQ.title === "冒烟集", myQ && myQ.id]);
  if (myQ) {
    const qi = recite.data.quotes.indexOf(myQ);
    recite.editQuote({ currentTarget: { dataset: { index: qi } } });
    const editOpened = recite.data.showQuoteModal && recite.data.quoteEditing && recite.data.quoteText === "冒烟测试自添名言";
    recite.onQuoteInput({ detail: { value: "冒烟测试修改名言" } });
    recite.onQuoteSourceInput({ detail: { value: "修改出处" } });
    recite.saveQuote();
    await wait(800);
    myQ = recite.data.quotes.find((q) => q.mine && q.q === "冒烟测试修改名言");
    results.push(["小程序编辑名言", editOpened && !!myQ && myQ.title === "修改出处", myQ && myQ.title]);
    if (myQ) {
      const origModal = wx.showModal;
      wx.showModal = (o) => { if (o && o.success) o.success({ confirm: true }); };
      recite.deleteQuote({ currentTarget: { dataset: { index: recite.data.quotes.indexOf(myQ) } } });
      await wait(700);
      wx.showModal = origModal;
      results.push(["小程序删除名言", !recite.data.quotes.some((q) => q.id === myQ.id), recite.data.quotes.length]);
    }
  }

  // 诗库：精选、换一批、一键收藏
  const library = page("pages/library/library.js");
  await wait(1200);
  results.push(["library", !library.data.error && library.data.list.length > 0,
    library.data.error || library.data.total]);
  results.push(["诗库动态篇数（去重后 3340）", library.data.stats && library.data.stats.poems === 3340, library.data.stats && library.data.stats.poems]);
  results.push(["诗库五项筛选", Object.keys(library.data.sel).length === 5, Object.keys(library.data.sel).join(",")]);
  const libWxml = require("fs").readFileSync(path.join(ROOT, "pages/library/library.wxml"), "utf8");
  results.push(["诗库精选与换一批界面", /toggleFeatured/.test(libWxml) && /shuffle/.test(libWxml) && /toggleFav/.test(libWxml), ""]);
  library.toggleFeatured();
  await wait(1000);
  const featOk = library.data.featured === true && library.data.list.length > 0 && library.data.list.every((p) => p.featured === true) && library.data.activeCount === 1;
  results.push(["精选古诗文筛选", featOk, library.data.total + " / " + (library.data.list[0] && library.data.list[0].title)]);
  const seedBefore = library.data.seed;
  const firstBefore = library.data.list[0] && library.data.list[0].id;
  library.shuffle();
  await wait(1000);
  results.push(["诗库换一批随机", library.data.seed !== seedBefore && library.data.list.length > 0 && library.data.list[0].id !== firstBefore,
    seedBefore + " → " + library.data.seed]);
  const favTarget = library.data.list[0];
  library.toggleFav({ currentTarget: { dataset: { id: favTarget.id } } });
  await wait(800);
  const favAfter = library.data.list.find((p) => p.id === favTarget.id);
  results.push(["诗库一键收藏", !!favAfter && favAfter.fav === true && library.data.favIds.indexOf(favTarget.id) >= 0, favTarget.title]);
  library.toggleFav({ currentTarget: { dataset: { id: favTarget.id } } });
  await wait(800);
  results.push(["诗库一键取消收藏", library.data.favIds.indexOf(favTarget.id) < 0, library.data.favIds.length]);
  library.setOrder({ currentTarget: { dataset: { mode: "asc" } } });
  await wait(1000);
  const ascIds = (library.data.list || []).map((p) => Number(p.id));
  const orderAscOk = ascIds.length > 3 && ascIds.every((v, i) => i === 0 || ascIds[i - 1] <= v);
  library.setOrder({ currentTarget: { dataset: { mode: "desc" } } });
  await wait(1000);
  const descIds = (library.data.list || []).map((p) => Number(p.id));
  const orderDescOk = descIds.length > 3 && descIds.every((v, i) => i === 0 || descIds[i - 1] >= v);
  results.push(["诗库列表支持正序/逆序切换", orderAscOk && orderDescOk, ascIds.slice(0, 3).join(",") + " / " + descIds.slice(0, 3).join(",")]);
  library.setOrder({ currentTarget: { dataset: { mode: "random" } } });
  await wait(900);
  const batchTarget = library.data.list[0];
  library.toggleBatch();
  await wait(60);
  library.toggleSelect({ currentTarget: { dataset: { id: batchTarget.id, index: 0 } } });
  await wait(60);
  const batchSelOk = library.data.batch === true && library.data.selCount === 1 && library.data.list[0].checked === true;
  library.batchFav({ currentTarget: { dataset: { act: "add" } } });
  await wait(900);
  const batchAddOk = library.data.favIds.indexOf(batchTarget.id) >= 0 && library.data.selCount === 0;
  library.toggleBatch();
  await wait(60);
  library.toggleSelect({ currentTarget: { dataset: { id: batchTarget.id, index: 0 } } });
  await wait(60);
  library.batchFav({ currentTarget: { dataset: { act: "remove" } } });
  await wait(900);
  const batchRemoveOk = library.data.favIds.indexOf(batchTarget.id) < 0;
  library.exitBatch();
  results.push(["小程序诗库批量自选收藏/取消收藏", batchSelOk && batchAddOk && batchRemoveOk,
    [batchSelOk, batchAddOk, batchRemoveOk].join("/")]);

  library.onPick({ currentTarget: { dataset: { key: "stage" } }, detail: { value: 1 } });
  await wait(900);
  const stageTotal = library.data.total;
  results.push(["按学段筛选", stageTotal > 0 && stageTotal < 3340, stageTotal]);

  // 按筛选条件批量加入 / 移出诗单
  const filterItems = await library.fetchFilteredCompact();
  const addRes = await library.addFilteredToQueue();
  await wait(80);
  const qAddList = (storage.poemQueueV1 && storage.poemQueueV1.list) || [];
  const addAllOk = filterItems.length > 0 && addRes.added > 0 && filterItems.every((it) => qAddList.some((x) => Number(x.id) === Number(it.id)));
  results.push(["诗库按筛选条件全部加入诗单", addAllOk && library.data.queueCount === qAddList.length,
    "筛选 " + filterItems.length + " 篇 / 新增 " + addRes.added + " / 诗单 " + qAddList.length]);
  const againRes = await library.addFilteredToQueue();
  results.push(["重复按筛选加入自动去重", againRes.added === 0 && againRes.skipped === filterItems.length, "skipped " + againRes.skipped]);
  global.__modalConfirm = true;
  const removeRes = await library.removeFilteredFromQueue();
  global.__modalConfirm = false;
  await wait(80);
  const qRemoveList = (storage.poemQueueV1 && storage.poemQueueV1.list) || [];
  const removeAllOk = removeRes.removed > 0 && filterItems.every((it) => !qRemoveList.some((x) => Number(x.id) === Number(it.id)));
  results.push(["诗库按筛选条件全部移出诗单", removeAllOk && library.data.queueCount === qRemoveList.length,
    "移出 " + removeRes.removed + " / 剩余 " + qRemoveList.length]);
  results.push(["诗库按筛选加入/移出诗单界面", /addFilteredToQueue/.test(libWxml) && /removeFilteredFromQueue/.test(libWxml) && /batchQueue/.test(libWxml), ""]);

  // 问答
  const qa = page("pages/qa/qa.js");
  await wait(700);
  const firstSug = (qa.data.starters || []).slice();
  results.push(["推荐问句 8 条", firstSug.length === 8, firstSug.length]);
  qa.shuffleStarters();
  await wait(100);
  const secondSug = (qa.data.starters || []).slice();
  results.push(["换一批不重复", secondSug.length === 8 && !secondSug.some((q) => firstSug.indexOf(q) >= 0), secondSug.length]);
  qa.ask("《静夜思》表达了什么情感");
  const qaWaiting = qa.data.sending === true && qa.data.scrollTo === "thinking";
  await wait(1300);
  const thirdSug = (qa.data.starters || []).slice();
  results.push(["qa 回答后保留当前预设问题", qa.data.messages.length >= 3 && thirdSug.length === 8 &&
    thirdSug.every((q, i) => q === secondSug[i]) && qa.data.lastAsked === "《静夜思》表达了什么情感",
    qa.data.messages.length]);
  qa.sendStarter({ currentTarget: { dataset: { q: thirdSug[0] } } });
  for (let i = 0; i < 20 && qa.data.sending; i++) await wait(200);
  await wait(300);
  const fourthSug = (qa.data.starters || []).slice();
  results.push(["qa 点预设后其他预设不消失", fourthSug.length === 8 && fourthSug.every((q, i) => q === thirdSug[i]) &&
    qa.data.lastAsked === thirdSug[0] && qa.data.asked.indexOf(thirdSug[0]) >= 0,
    fourthSug.length + " / " + qa.data.lastAsked]);
  const qaCss = require("fs").readFileSync(path.join(ROOT, "pages/qa/qa.wxss"), "utf8");
  const qaWxml = require("fs").readFileSync(path.join(ROOT, "pages/qa/qa.wxml"), "utf8");
  const qaJsText = require("fs").readFileSync(path.join(ROOT, "pages/qa/qa.js"), "utf8");
  const oldWords = new RegExp("\\u5927\\u6a21\\u578b|\\u0045\\u0052\\u004e\\u0049\\u0045|\\u6587\\u5fc3|\\u4eba\\u5de5\\u667a\\u80fd|\\u667a\\u80fd|\\bA\\x49\\b", "i");
  const oldQaWords = new RegExp("\\u5927\\u6a21\\u578b\\u515c\\u5e95|\\u5927\\u6a21\\u578b\\u53ef\\u80fd|\\u5927\\u6a21\\u578b\\u8c03\\u7528|\\u672c\\u5730\\u89c4\\u5219\\u6a21\\u5f0f");
  results.push(["问答页界面文案中性", !oldWords.test(qaWxml) && !oldQaWords.test(qaJsText), ""]);
  results.push(["问答输入框占比与等待提示", /\.chat-bar-inner\s+\.input\s*\{[\s\S]*?flex:\s*1\s+1\s+auto[\s\S]*?min-width:\s*0/.test(qaCss) &&
    /\.send-btn\s*\{[\s\S]*?width:\s*148rpx/.test(qaCss) && /正在组织回答/.test(qaWxml) && qaWaiting, ""]);
  results.push(["问答页保留预设区与已问标记", /suggest-wrap/.test(qaWxml) && /还想问点什么/.test(qaWxml) &&
    /sug-asked/.test(qaWxml) && /suggest-chip\.asked/.test(qaCss), ""]);
  results.push(["问答页无底部留白且提问贴近底部", /height:\s*100vh/.test(qaCss) &&
    /\.chat-list-inner(?:\.chatting)?\s*\{[\s\S]*?justify-content:\s*flex-end/.test(qaCss) &&
    /messages\.length <= 1/.test(qaWxml) && /chat-list-inner/.test(qaWxml), ""]);
  qa.ask("就只有一首王维的《送别》吗");
  const smartWaiting = qa.data.sending === true && qa.data.scrollTo === "thinking";
  for (let i = 0; i < 30 && qa.data.sending; i++) await wait(500);
  const lastBot = qa.data.messages[qa.data.messages.length - 1];
  results.push(["小程序追问走拓展回答且文案中性", smartWaiting && !!lastBot &&
    (lastBot.engineLabel === "拓展回答" || !!lastBot.note) &&
    !oldWords.test(lastBot.engineLabel + " " + (lastBot.source || "") + " " + (lastBot.note || "")) &&
    !String(lastBot.text || "").startsWith("《送别》· 王维"),
    lastBot && (lastBot.engineLabel + " / " + String(lastBot.text || "").slice(0, 30))]);

  // 诗友圈
  const circle = page("pages/circle/circle.js");
  await wait(1000);
  results.push(["circle", !circle.data.error && circle.data.posts.length > 0,
    circle.data.error || circle.data.posts.length]);
  const firstBatch = circle.data.posts.slice(0, 20).map((p) => p.id).join("|");
  circle.shuffle();
  await wait(800);
  const secondBatch = circle.data.posts.slice(0, 20).map((p) => p.id).join("|");
  results.push(["动态换一批（用户与静态动态一起随 seed 重排）", circle.data.posts.length > 0 && firstBatch !== secondBatch, circle.data.posts.length]);
  circle.switchScope({ currentTarget: { dataset: { scope: "user" } } });
  await wait(900);
  const demoUserPosts = circle.data.posts.filter((p) => p.authorType === "user");
  results.push(["动态含用户发布内容（诗友号仅后台识别）", demoUserPosts.length >= 1 && demoUserPosts.every((p) => !!p.authorId),
    demoUserPosts.slice(0, 2).map((p) => p.author + " " + p.authorId).join(" / ")]);
  const circleWxml2 = require("fs").readFileSync(path.join(ROOT, "pages/circle/circle.wxml"), "utf8");
  const circleCss2 = require("fs").readFileSync(path.join(ROOT, "pages/circle/circle.wxss"), "utf8");
  results.push(["动态列表不再显示诗友号徽章", !/id-badge/.test(circleWxml2) && !/\.id-badge/.test(circleCss2) && /scope-tabs/.test(circleWxml2), ""]);
  results.push(["动态时间按真实发布时间显示（非一律“刚刚”）",
    circle.data.posts.every((p) => typeof p.days === "string" && p.days.length > 0) &&
    circle.data.posts.filter((p) => p.createdAt || p.created_at).every((p) => p.days !== "刚刚" || (Date.now() - new Date(String(p.createdAt || p.created_at).replace(/-/g, "/")).getTime()) < 60000),
    circle.data.posts.slice(0, 3).map((p) => p.author + " " + p.days).join(" / ")]);
  results.push(["动态筛选“只看诗友发布”", circle.data.scope === "user" && circle.data.posts.length > 0 &&
    circle.data.posts.length === circle.data.userTotal && circle.data.total === circle.data.userTotal &&
    circle.data.posts.every((p) => p.authorType === "user"),
    circle.data.scope + " / " + circle.data.posts.length + " / " + circle.data.total]);
  circle.switchScope({ currentTarget: { dataset: { scope: "all" } } });
  await wait(900);
  results.push(["动态筛选切回全部", circle.data.scope === "all" && circle.data.total === circle.data.userTotal + 2026 &&
    circle.data.posts.some((p) => p.authorType !== "user"), circle.data.total + " / " + circle.data.userTotal]);
  const topBefore = circle.data.posts.slice(0, 3).map((p) => p.id).join("|");
  circle.shuffle();
  await wait(800);
  const topAfter = circle.data.posts.slice(0, 3).map((p) => p.id).join("|");
  results.push(["换一批后用户动态不再固定置顶", topBefore !== topAfter && !circle.data.posts.slice(0, 6).every((p) => p.authorType === "user"),
    topBefore + " → " + topAfter]);
  const demoName = demoUserPosts.length ? demoUserPosts[0].author : "";
  global.__lastNav = "";
  if (demoName) circle.openAuthor({ currentTarget: { dataset: { name: demoName, type: "user" } } });
  results.push(["诗友动态不误跳作者页", !!demoName && !global.__lastNav, demoName + " / " + global.__lastNav]);
  const post = circle.data.posts[0];
  circle.like({ currentTarget: { dataset: { id: post.id } } });
  await wait(700);
  const liked = circle.data.posts.find((p) => p.id === post.id);
  results.push(["点赞", !!liked && liked.likes === post.likes + 1, liked && liked.likes]);

  const friendsData = JSON.parse(require("fs").readFileSync(path.join(__dirname, "..", "data", "friends.json"), "utf8"));
  const modernCount = friendsData.posts.filter((p) => p.author_type === "modern").length;
  results.push(["动态总数 = 用户动态 + 2026 静态", friendsData.meta.count === 2026 && friendsData.posts.length === 2026 &&
    modernCount === 40 && circle.data.total === 2026 + circle.data.userTotal && circle.data.userTotal >= 8,
    friendsData.posts.length + " / 当代 " + modernCount + " / 用户 " + circle.data.userTotal + " / 展示 " + circle.data.total]);
  const withReplies = circle.data.posts.filter((p) => p.replyCount > 0);
  const replyShapeOk = withReplies.length > 0 && withReplies.every((p) => Array.isArray(p.replies) && p.replies.length > 0 &&
    typeof p.replies[0].isAuthor === "boolean");
  results.push(["动态评论含作者标记", replyShapeOk, withReplies[0] && withReplies[0].replyCount]);
  const modernRaw = friendsData.posts.find((p) => p.author_type === "modern");
  global.__lastNav = "";
  circle.openAuthor({ currentTarget: { dataset: { name: modernRaw.author, type: "modern" } } });
  const modernNoNav = !global.__lastNav;
  circle.openAuthor({ currentTarget: { dataset: { name: "李白", type: "ancient" } } });
  const ancientNav = global.__lastNav.indexOf("/pages/author/author?name=") === 0;
  results.push(["当代网友不跳作者主页", modernNoNav && ancientNav, global.__lastNav]);

  const postPage = page("pages/post/post.js", { id: "s" + modernRaw.id });
  await wait(900);
  const detailPost = postPage.data.post;
  results.push(["动态详情页（当代原创古诗）", !postPage.data.error && !!detailPost && detailPost.modern &&
    detailPost.poemTitle === modernRaw.poem_title && detailPost.replies.length >= 2 &&
    detailPost.replies.some((r) => r.isAuthor),
    postPage.data.error || (detailPost && (detailPost.author + " / " + detailPost.replyCount + " 评"))]);
  if (detailPost) {
    const pl = detailPost.liked;
    const pn = detailPost.likes;
    postPage.toggleLike();
    await wait(700);
    const afterLike = postPage.data.post;
    results.push(["详情页直接点赞", afterLike.liked !== pl && afterLike.likes === pn + (pl ? -1 : 1),
      afterLike.liked + " / " + afterLike.likes]);
    const rc = postPage.data.post.replyCount;
    postPage.openReply();
    postPage.onReplyInput({ detail: { value: "冒烟测试详情回复" } });
    postPage.sendReply();
    await wait(800);
    const afterReply = postPage.data.post;
    const lastReply = afterReply.replies[afterReply.replies.length - 1];
    results.push(["详情页直接回复", afterReply.replyCount === rc + 1 && !!lastReply && lastReply.mine,
      afterReply.replyCount]);
  }

  // 发布 / 编辑 / 删除，以及他人视角不标“我”
  circle.setData({ draft: "冒烟测试发布动态" });
  circle.publish();
  await wait(1200);
  const myPost = (circle.data.posts || []).find((p) => p.isUser && p.text === "冒烟测试发布动态");
  results.push(["小程序发布动态并显示当前昵称", !!myPost && myPost.self === true && !!myPost.author && myPost.author !== "我", myPost && (myPost.author + " / " + myPost.id)]);
  if (myPost) {
    circle.openEditPost({ currentTarget: { dataset: { id: myPost.id } } });
    const editOpened = circle.data.showEditPost && circle.data.editText === "冒烟测试发布动态";
    circle.onEditInput({ detail: { value: "冒烟测试修改后的动态" } });
    circle.saveEditPost();
    await wait(800);
    const editedPost = (circle.data.posts || []).find((p) => p.id === myPost.id);
    results.push(["小程序编辑自己的动态", editOpened && !!editedPost && editedPost.text === "冒烟测试修改后的动态",
      editedPost && editedPost.text]);

    // 模拟另一台设备（另一个 openid）打开，不应识别成自己的动态
    storage.ss_openid = OTHER_ID;
    const circleOther = page("pages/circle/circle.js");
    await wait(1000);
    const otherView = (circleOther.data.posts || []).find((p) => p.id === myPost.id);
    results.push(["他人设备不把别人的动态标成我", !!otherView && otherView.self === false && otherView.isUser === false && otherView.author !== "我",
      otherView && (otherView.author + " / self=" + otherView.self + " / isUser=" + otherView.isUser)]);
    storage.ss_openid = MY_ID;
    const circleMine = page("pages/circle/circle.js");
    await wait(1000);
    const mineView = (circleMine.data.posts || []).find((p) => p.id === myPost.id);
    results.push(["本人设备仍识别为自己的动态", !!mineView && mineView.self === true && mineView.isUser === true && !!mineView.author && mineView.author !== "我",
      mineView && (mineView.author + " / self=" + mineView.self)]);
    const origModal = wx.showModal;
    wx.showModal = (o) => { if (o && o.success) o.success({ confirm: true }); };
    circleMine.deletePost({ currentTarget: { dataset: { id: myPost.id } } });
    await wait(800);
    wx.showModal = origModal;
    (circle._replyTimers || []).forEach((t) => clearTimeout(t));
    (circleMine._replyTimers || []).forEach((t) => clearTimeout(t));
    results.push(["小程序删除自己的动态", !(circleMine.data.posts || []).some((p) => p.id === myPost.id),
      (circleMine.data.posts || []).length]);
  }
  const circleWxml = require("fs").readFileSync(path.join(ROOT, "pages/circle/circle.wxml"), "utf8");
  results.push(["动态发布不再写死昵称我", !/nick:\s*this\.data\.nick/.test(require("fs").readFileSync(path.join(ROOT, "pages/circle/circle.js"), "utf8")) && !/item\.self \? '我'/.test(circleWxml) && /\{\{item\.author\}\}/.test(circleWxml), ""]);

  // 我的：计划、收藏折叠、无监督/艾宾浩斯
  const mine = page("pages/mine/mine.js");
  await wait(900);
  results.push(["mine", !mine.data.error && !!mine.data.nick && mine.data.stats.total_attempts >= 1, mine.data.error || mine.data.nick]);
  const mineWxml = require("fs").readFileSync(path.join(ROOT, "pages/mine/mine.wxml"), "utf8");
  results.push(["改昵称保存读取表单输入值", /<form bindsubmit="saveNick">/.test(mineWxml) && /form-type="submit"/.test(mineWxml) && /name="nick"/.test(mineWxml), ""]);
  results.push(["已移除监督与艾宾浩斯", !/监督|艾宾浩斯|supervise|review/i.test(mineWxml) && !("superviseCode" in mine.data) && !("dueList" in mine.data), ""]);
  results.push(["我的页含自建计划入口与收藏折叠", /我创建的计划/.test(mineWxml) && /新建计划/.test(mineWxml) && /toggleFold/.test(mineWxml) && /fold-btn/.test(mineWxml) && mine.data.fold && typeof mine.data.fold.poem === "boolean" &&
      /近 7 天背诵/.test(mineWxml) && /我创建的诗单/.test(mineWxml) && /互动设置/.test(mineWxml) && /我获得的成就/.test(mineWxml) && /我添加的诗文/.test(mineWxml) && /我发布的动态/.test(mineWxml) &&
      mineWxml.indexOf("近 7 天背诵") < mineWxml.indexOf("我创建的诗单") && mineWxml.indexOf("我创建的诗单") < mineWxml.indexOf("我创建的计划") &&
      mineWxml.indexOf("我创建的计划") < mineWxml.indexOf("我获得的成就") &&
      mineWxml.indexOf("我获得的成就") < mineWxml.indexOf("我收藏的诗文") && mineWxml.indexOf("我收藏的诗文") < mineWxml.indexOf("我收藏的诗句") &&
      mineWxml.indexOf("我收藏的诗句") < mineWxml.indexOf("我添加的诗文") && mineWxml.indexOf("我添加的诗文") < mineWxml.indexOf("我收藏的名言") &&
      mineWxml.indexOf("我收藏的名言") < mineWxml.indexOf("我添加的名言") && mineWxml.indexOf("我添加的名言") < mineWxml.indexOf("我发布的动态") &&
      mineWxml.indexOf("我发布的动态") < mineWxml.indexOf("我背诵的记录") && mineWxml.indexOf("我背诵的记录") < mineWxml.indexOf("互动设置") &&
      mineWxml.indexOf("互动设置") < mineWxml.indexOf("系统评测"), ""]);
  results.push(["我的页概览紧凑统计 + 近 7 天活动", /mine-chips/.test(mineWxml) && /语音/.test(mineWxml) && /默写/.test(mineWxml) && /挖空/.test(mineWxml) && /平均/.test(mineWxml) && mine.data.activity.length === 7, mine.data.activity.length]);

  // 新建、完成、编辑、删除计划
  mine.openPlan();
  mine.onPlanTitle({ detail: { value: "冒烟测试计划" } });
  mine.onPlanTarget({ detail: { value: "3" } });
  mine.onPlanNote({ detail: { value: "每天一首" } });
  mine.savePlan();
  await wait(1000);
  let myPlan = (mine.data.plans || []).find((p) => p.title === "冒烟测试计划");
  results.push(["创建背诵计划", !!myPlan && myPlan.target_count === 3 && myPlan.note === "每天一首" && !!myPlan.deadlineText, myPlan && myPlan.id]);
  if (myPlan) {
    mine.openPlan({ currentTarget: { dataset: { id: myPlan.id } } });
    const editOpened = mine.data.showPlan && mine.data.planForm.id === myPlan.id && mine.data.planForm.title === "冒烟测试计划";
    mine.onPlanTitle({ detail: { value: "冒烟测试计划改" } });
    mine.clearPlanDate();
    mine.savePlan();
    await wait(1000);
    myPlan = (mine.data.plans || []).find((p) => p.title === "冒烟测试计划改");
    results.push(["编辑背诵计划", editOpened && !!myPlan && myPlan.deadline === "", myPlan && myPlan.id]);
    if (myPlan) {
      mine.togglePlanDone({ currentTarget: { dataset: { id: myPlan.id } } });
      await wait(900);
      const donePlan = (mine.data.plans || []).find((p) => p.id === myPlan.id);
      results.push(["标记计划完成", !!donePlan && donePlan.done === true && donePlan.deadlineText === "已完成", donePlan && donePlan.deadlineText]);
      const origModal = wx.showModal;
      wx.showModal = (o) => { if (o && o.success) o.success({ confirm: true }); };
      mine.deletePlan({ currentTarget: { dataset: { id: myPlan.id } } });
      await wait(900);
      wx.showModal = origModal;
      results.push(["删除背诵计划", !(mine.data.plans || []).some((p) => p.id === myPlan.id), mine.data.plans.length]);
    }
  }

  // 收藏折叠交互
  mine.toggleFold({ currentTarget: { dataset: { key: "poem" } } });
  const foldOn = mine.data.fold.poem === true;
  mine.toggleFold({ currentTarget: { dataset: { key: "poem" } } });
  results.push(["收藏区可收起 / 展开", foldOn && mine.data.fold.poem === false, mine.data.fold.poem]);

  // 我创建的诗单可收起 / 展开
  mine.toggleFold({ currentTarget: { dataset: { key: "queue" } } });
  const queueFoldOn = mine.data.fold.queue === true;
  mine.toggleFold({ currentTarget: { dataset: { key: "queue" } } });
  results.push(["我创建的诗单可收起 / 展开", queueFoldOn && mine.data.fold.queue === false && /data-key="queue"/.test(mineWxml) && /fold\.queue/.test(mineWxml), mine.data.fold.queue]);

  // 互动设置可收起 / 展开
  mine.toggleFold({ currentTarget: { dataset: { key: "fx" } } });
  const fxFoldOn = mine.data.fold.fx === true;
  mine.toggleFold({ currentTarget: { dataset: { key: "fx" } } });
  results.push(["互动设置可收起 / 展开", fxFoldOn && mine.data.fold.fx === false && /data-key="fx"/.test(mineWxml) && /fold\.fx/.test(mineWxml), mine.data.fold.fx]);

  // 滑动轨迹：Canvas 2D 流光拖尾（与网页端同一套参数与算法，全页面挂载）
  const fxWxml = require("fs").readFileSync(path.join(ROOT, "templates/fx.wxml"), "utf8");
  const fxCode = require("fs").readFileSync(path.join(ROOT, "utils/fx.js"), "utf8");
  fxDrawStats = { clears: 0, strokes: 0, fills: 0 };
  mine.onPageMove({ type: "touchstart", touches: [{ clientX: 130, clientY: 260 }] });
  await wait(45);
  mine.onPageMove({ type: "touchmove", touches: [{ clientX: 170, clientY: 290 }] });
  mine.onPageMove({ type: "touchmove", touches: [{ clientX: 215, clientY: 320 }] });
  await wait(70);
  const pageNames = ["author", "circle", "custom", "detail", "games", "library", "mine", "post", "qa", "recite"];
  const allMoveBound = pageNames.every((n) => {
    const w = require("fs").readFileSync(path.join(ROOT, "pages", n, n + ".wxml"), "utf8");
    const j = require("fs").readFileSync(path.join(ROOT, "pages", n, n + ".js"), "utf8");
    return /bindtouchstart="onPageMove"/.test(w) && /bindtouchmove="onPageMove"/.test(w) &&
      /bindtouchend="onPageMoveEnd"/.test(w) && /bindtouchcancel="onPageMoveEnd"/.test(w) &&
      /onPageMove\(e\)/.test(j) && /fx\.move\(this, e\)/.test(j) && /onPageMoveEnd\(\)/.test(j) && /fx\.end\(this\)/.test(j) &&
      /fxTrail: fxTrail/.test(w) && /fxTrail: \[\]/.test(j);
  });
  const trailState = mine._fxTrail;
  const canvasActive = !!(trailState && (trailState.pts.length > 0 || trailState.sparks.length > 0) &&
    fxDrawStats.strokes > 0 && fxDrawStats.fills > 0);
  const sameAsWeb = /LIFE = 720/.test(fxCode) && /SPARK_LIFE = 620/.test(fxCode) &&
    /drawHead/.test(fxCode) && /spawnSparks/.test(fxCode) && /drawGlow/.test(fxCode) &&
    /createRadialGradient/.test(fxCode) && /type="2d"/.test(fxWxml) && /id="fxTrail"/.test(fxWxml) &&
    !/trail-dot/.test(fxWxml);
  results.push(["滑动轨迹 Canvas 流光（与网页端一致）", allMoveBound && canvasActive && sameAsWeb,
    trailState ? ("pts=" + trailState.pts.length + ",sparks=" + trailState.sparks.length + ",strokes=" + fxDrawStats.strokes) : "no-state"]);

  mine.onPageMoveEnd();
  await wait(1100);
  const trailStopped = !!(trailState && trailState.running === false && trailState.pts.length === 0 && trailState.sparks.length === 0);
  results.push(["滑动轨迹松手后自动淡出并停止绘制", trailStopped,
    trailState ? ("running=" + trailState.running + ",pts=" + trailState.pts.length + ",sparks=" + trailState.sparks.length) : "no-state"]);
  mine.onFxRailChange({ detail: { value: false } });
  const railOffCleared = !!(trailState && trailState.pts.length === 0 && !trailState.running);
  mine.onFxRailChange({ detail: { value: true } });
  results.push(["滑动轨迹开关关闭时立即清空画布", railOffCleared, mine.data.fxRail]);

  // 性能回归：轻触按钮或指尖轻微抖动不初始化 Canvas、不播放流光动画；拖尾不使用开销很大的 shadowBlur
  const fxMod = require(path.join(ROOT, "utils/fx.js"));
  const tapPage = { data: {}, setData() {} };
  fxMod.move(tapPage, { type: "touchstart", touches: [{ clientX: 100, clientY: 200 }] });
  fxMod.move(tapPage, { type: "touchmove", touches: [{ clientX: 103, clientY: 202 }] });
  fxMod.end(tapPage);
  await wait(80);
  const tapNoTrail = !tapPage._fxTrail && !tapPage._fxTrailPending && !(tapPage._fxPending || []).length;
  const noHeavyShadow = !/shadowBlur\s*=/.test(fxCode) && /DPR_CAP = 1\.5/.test(fxCode) && /DRAG_DIST2 = 64/.test(fxCode);
  results.push(["轻触按钮不启动流光画布且拖尾无高开销阴影", tapNoTrail && noHeavyShadow,
    "tapTrail=" + (tapPage._fxTrail ? "on" : "off") + ",shadow=" + !noHeavyShadow]);

  const mqIdx = (mine.data.quoteFavorites || []).findIndex((x) => x.q === favQuoteText);
  results.push(["我的页显示名言摘抄", !!favQuoteText && mqIdx >= 0, (mine.data.quoteFavorites || []).length]);
  if (mqIdx >= 0) {
    mine.removeQuoteFav({ currentTarget: { dataset: { index: mqIdx } } });
    await wait(900);
    results.push(["我的页移除名言收藏", !(mine.data.quoteFavorites || []).some((x) => x.q === favQuoteText),
      (mine.data.quoteFavorites || []).length]);
  }

  // 详情页：字词解析默认展开 + 整首 / 单句 / 字词朗读
  const detail = page("pages/detail/detail.js", { id: 1 });
  await wait(900);
  results.push(["detail", !detail.data.error && detail.data.poem && detail.data.viewLines.length,
    detail.data.error || (detail.data.poem && detail.data.poem.title)]);
  results.push(["详情无作者背景", !!detail.data.poem && !detail.data.poem.author_bio, ""]);
  const dPy = detail.data.viewLines.some((l) => (l.chars || []).some((c) => c.py));
  results.push(["详情默认注音、字词解析默认展开", detail.data.pinyin === true && detail.data.notes === true && (detail.data.notesList || []).length > 0, ""]);
  const dwxml = require("fs").readFileSync(path.join(ROOT, "pages/detail/detail.wxml"), "utf8");
  detail.toggleNotes();
  results.push(["字词赏析默认一直展示（无收起展开、改名赏析）", detail.data.notes === true && /字词赏析/.test(dwxml) &&
    !/toggleNotes/.test(dwxml) && !/收起/.test(dwxml), detail.data.notes]);
  const detailWxml = dwxml;
  results.push(["详情去掉注音/朗读按钮，右上角收藏与去背诵",
    !/togglePinyin/.test(detailWxml) && !/toggleRead/.test(detailWxml) && !/readLine/.test(detailWxml) &&
    !/readWord/.test(detailWxml) && !/朗读全诗/.test(detailWxml) && !/note-play/.test(detailWxml) &&
    /detail-head-acts/.test(detailWxml) && /toggleFav/.test(detailWxml) && /bindtap="recite"/.test(detailWxml), ""]);

  const favBefore = detail.data.fav;
  detail.toggleFav();
  await wait(700);
  results.push(["收藏切换", detail.data.fav !== favBefore, detail.data.fav]);
  detail.toggleLineFav({ currentTarget: { dataset: { index: 0 } } });
  await wait(700);
  results.push(["详情单独收藏诗句", (detail.data.lineFavs || []).indexOf(0) >= 0 &&
    !!(detail.data.viewLines[0] && detail.data.viewLines[0].fav), detail.data.viewLines[0] && detail.data.viewLines[0].text]);
  const mine2 = page("pages/mine/mine.js");
  await wait(900);
  const lfIdx = (mine2.data.lineFavorites || []).findIndex((x) => x.poem_id === 1 && x.line_index === 0);
  results.push(["我的页显示收藏诗句", lfIdx >= 0 && (mine2.data.lineFavorites || []).length >= 1,
    (mine2.data.lineFavorites || []).length]);
  if (lfIdx >= 0) {
    mine2.removeLineFav({ currentTarget: { dataset: { index: lfIdx } } });
    await wait(900);
    results.push(["我的页移除收藏诗句", !(mine2.data.lineFavorites || []).some((x) => x.poem_id === 1 && x.line_index === 0),
      (mine2.data.lineFavorites || []).length]);
  }

  const author = page("pages/author/author.js", { name: "李白" });
  await wait(800);
  results.push(["author 背景与动态", !author.data.error && author.data.works.length > 0 && author.data.posts.length > 0 && !!author.data.author.bio,
    author.data.error || author.data.total]);
  results.push(["作者展示字号与真实风格", author.data.author.alias === "字太白，号青莲居士" && author.data.author.style_brief === "雄奇飘逸",
    author.data.author.style_brief]);
  if (author.data.posts.length) {
    const ap = author.data.posts[0];
    const al = ap.liked;
    const an = ap.likes;
    author.toggleLike({ currentTarget: { dataset: { id: ap.id } } });
    await wait(700);
    const ap2 = author.data.posts.find((p) => p.id === ap.id);
    results.push(["作者页直接点赞", !!ap2 && ap2.liked === !al && ap2.likes === an + (al ? -1 : 1),
      ap2 && (ap2.liked + " / " + ap2.likes)]);
    global.__lastNav = "";
    author.openDetail({ currentTarget: { dataset: { id: ap.id } } });
    results.push(["作者页动态可进详情", global.__lastNav.indexOf("/pages/post/post?id=") === 0, global.__lastNav]);
    const ac = ap2.replyCount;
    author.openReply({ currentTarget: { dataset: { id: ap.id } } });
    author.onReplyInput({ detail: { value: "冒烟测试作者页回复" } });
    author.sendReply();
    await wait(800);
    const ap3 = author.data.posts.find((p) => p.id === ap.id);
    const lastAuthorReply = ap3 && ap3.replies[ap3.replies.length - 1];
    results.push(["作者页直接回复", !!ap3 && ap3.replyCount === ac + 1 && !!lastAuthorReply && lastAuthorReply.mine,
      ap3 && ap3.replyCount]);
  }
  const authorSong = page("pages/author/author.js", { name: "宋之问" });
  await wait(700);
  results.push(["泛称不再被当成风格", !authorSong.data.author.style_brief && authorSong.data.author.alias === "字延清",
    authorSong.data.author.style_brief]);

  // 真机/模拟器默认路径：不依赖 WechatSI 插件，走后端本地语音识别（sherpa-onnx）+ 录音上传
  require.cache[cfgPath].exports = { BASE_URL: "http://127.0.0.1:" + PORT, USE_WECHAT_SI: false };
  asrQueue = ["床前明月光疑是地上霜", "举头望明月低头思故乡"];
  const recite2 = page("pages/recite/recite.js");
  await wait(1300);
  recite2.loadPoem(1);
  await wait(900);
  results.push(["后端语音引擎就绪（无需微信插件）",
    !recite2.data.error && recite2.data.asrReady && recite2.voiceEngine === "server" && recite2.data.mode === "voice",
    recite2.data.error || recite2.voiceEngine]);
  recite2.toggleRecord();
  await wait(1300);
  results.push(["后端语音开始计时并录音（PCM 实时帧）",
    recite2.data.voiceState === "running" && recite2.data.seconds >= 1 &&
      recLastOpts && recLastOpts.format === "PCM" && recLastOpts.sampleRate === 16000,
    recite2.data.timeText + " / " + (recLastOpts && recLastOpts.format)]);
  const pcmFrame = Buffer.alloc(640 * 2);
  for (let i = 0; i < 640; i++) pcmFrame.writeInt16LE(Math.round(9000 * Math.sin(2 * Math.PI * 440 * i / 16000)), i * 2);
  if (recOnFrame) recOnFrame({ frameBuffer: pcmFrame.buffer.slice(pcmFrame.byteOffset, pcmFrame.byteOffset + pcmFrame.byteLength) });
  await wait(120);
  const waveOk = Array.isArray(recite2.data.waveBars) && recite2.data.waveBars.length === 16 &&
    recite2.data.waveBars.some((v) => v > 0.15);
  recite2._lastVoiceProgressAt = Date.now() - 9000;
  recite2._autoHintShown = false;
  await wait(450);
  const autoHintOk = recite2.data.hintLevel >= 1 && !!recite2.data.hintText && recite2.data.hintShown === true;
  recite2.closeHint();
  results.push(["语音实时声波与 8 秒卡顿自动提示", waveOk && autoHintOk && recite2.data.hintShown === false,
    recite2.data.hintLevel + " / " + (recite2.data.hintText || "").slice(0, 16)]);
  recite2.onPauseTap();
  await wait(350);
  results.push(["后端语音暂停并转写前半段",
    recite2.data.voiceState === "paused" && recite2.data.voiceText.indexOf("床前明月光") >= 0,
    recite2.data.voiceText.slice(0, 12)]);
  recite2.onPauseTap();
  await wait(1100);
  recite2.submitVoice();
  await wait(1600);
  const rv2 = recite2.data.resultView;
  results.push(["后端语音续背提交判分",
    !!rv2 && rv2.score === 100 && !!rv2.comment && recStopCalls >= 2,
    rv2 && (rv2.score + " / " + rv2.timeText)]);
  results.push(["满分印章", !!rv2 && rv2.stamp === "出口成章", rv2 && rv2.stamp]);

  recite2.openLucky();
  await wait(700);
  results.push(["今日诗签", !!recite2.data.lucky && !!recite2.data.lucky.line && recite2.data.showLuckyModal,
    recite2.data.lucky && recite2.data.lucky.title]);
  recite2.closeLuckyModal();
  const qOrigId = recite2.data.poem && recite2.data.poem.id;
  recite2.openQueue();
  const qOpened = recite2.data.showQueue === true && (recite2.data.queue || []).length > 1;
  recite2.setQueueMode({ currentTarget: { dataset: { mode: "asc" } } });
  const qAsc = (recite2.data.queue || []).every((x, i, arr) => i === 0 || Number(arr[i - 1].id) <= Number(x.id));
  recite2.setQueueMode({ currentTarget: { dataset: { mode: "desc" } } });
  const qDesc = (recite2.data.queue || []).every((x, i, arr) => i === 0 || Number(arr[i - 1].id) >= Number(x.id));
  const beforeTitle = recite2.data.poem && recite2.data.poem.title;
  recite2.queueNext();
  await wait(900);
  const qNextOk = recite2.data.poem && recite2.data.poem.title !== beforeTitle && recite2.data.showQueue === false;
  results.push(["背诵页诗单支持随机/顺序/逆序与下一首", qOpened && qAsc && qDesc && qNextOk,
    [qOpened, qAsc, qDesc, qNextOk].join("/")]);
  if (qOrigId) { await recite2.loadPoem(qOrigId); await wait(300); }
  recite2.editServer();
  results.push(["设置服务地址使用页面内弹层", recite2.data.showServerModal === true && typeof recite2.data.serverInput === "string", ""]);
  recite2.closeServerModal();
  recite2.clearHintTimer();
  recite2.stopTts();
  recite.clearHintTimer();
  recite.stopTts();

  /* ================= 本轮新增：默写计时 / 自动隐藏 / 上传音频 ================= */
  recite2.switchMode({ currentTarget: { dataset: { mode: "text" } } });
  await wait(300);
  const idleStealth = recite2.data.stealth === false && recite2.data.writeState === "idle";
  recite2.startWrite();
  await wait(1450);
  const wRun = recite2.data.writeState === "running" && recite2.data.writeSeconds >= 1 && recite2.data.stealth === true;
  results.push(["默写开始计时并自动隐藏原文", idleStealth && wRun, [idleStealth, wRun, recite2.data.writeSeconds, recite2.data.stealth].join("/")]);
  recite2.onWriteBlur();
  const pausedSec = recite2.data.writeSeconds;
  await wait(900);
  const wPause = recite2.data.writeState === "paused" && recite2.data.writePauses === 1 && recite2.data.writeSeconds === pausedSec;
  recite2.onWriteFocus();
  await wait(400);
  recite2.onWriteBlur();
  recite2.onWriteFocus();
  await wait(200);
  recite2.onWriteBlur();
  recite2.onWriteFocus();
  await wait(200);
  recite2.onWriteBlur();
  await wait(60);
  const wLimit = recite2.data.writePauses === 3 && recite2.data.writeState === "running";
  recite2.setData({ textInput: recite2.data.poem.plain || recite2.data.poem.content });
  recite2.submitManual();
  await wait(1400);
  const wRes = recite2.data.resultView;
  results.push(["默写离开输入框自动暂停（最多 3 次）", wPause && wLimit, [wPause, wLimit, recite2.data.writePauses].join("/")]);
  results.push(["默写提交记录时长并恢复原文", !!wRes && wRes.score === 100 && !!wRes.timeText && wRes.showTime === true && recite2.data.stealth === false && recite2.data.seconds >= 1,
    wRes && (wRes.score + " / " + wRes.timeText + " / " + wRes.showTime + " / " + recite2.data.seconds + "秒")]);
  recite2.stopTts();

  // 上传音频背诵：识别后同样自动隐藏原文，提交记录音频时长
  recite2.switchMode({ currentTarget: { dataset: { mode: "voice" } } });
  await wait(250);
  recite2.chooseVoiceAudio();
  await wait(450);
  const upOk = recite2.data.voiceState === "uploaded" && recite2.data.voiceText.indexOf("床前明月光") >= 0 &&
    recite2.data.stealth === true && recite2.data.uploadedName === "audio.wav";
  recite2.submitVoice();
  await wait(1300);
  const upRes = recite2.data.resultView;
  results.push(["上传音频识别背诵并计时", upOk && !!upRes && upRes.score === 100 && recite2.data.stealth === false,
    [upOk, upRes && upRes.score, recite2.data.seconds].join("/")]);
  recite2.clearHintTimer();
  recite2.stopTts();

  /* ================= 本轮新增：自背篇目（粘贴 / 语音 / 拍照 / 上传文件） ================= */
  const custom = page("pages/custom/custom.js");
  await wait(900);
  custom.openAdd();
  clipboardText = "千山鸟飞绝，万径人踪灭。\n孤舟蓑笠翁，独钓寒江雪。";
  custom.pasteContent();
  await wait(80);
  const pasteOk = custom.data.content.indexOf("千山鸟飞绝") >= 0;
  custom.voiceInput();
  await wait(80);
  const recStarted = custom.data.recording === true;
  custom.voiceInput();
  await wait(350);
  const voiceOk = custom.data.content.indexOf("床前明月光") >= 0 && custom.data.recording === false;
  custom.choosePhoto();
  await wait(350);
  const photoOk = custom.data.content.indexOf("测试识别诗句") >= 0;
  msgFileQueue = [{ path: "mock://poem.txt", name: "poem.txt", size: 512 }];
  custom.chooseFile();
  await wait(350);
  const fileOk = custom.data.content.indexOf("测试识别诗句") >= 0;
  custom.onTitle({ detail: { value: "自背测试篇" } });
  custom.onAuthor({ detail: { value: "测试" } });
  custom.saveCustom();
  await wait(700);
  const saved = (custom.data.items || []).find((x) => x.title === "自背测试篇");
  results.push(["自背篇目：粘贴 / 语音输入 / 拍照 OCR / 上传文件 OCR",
    pasteOk && recStarted && voiceOk && photoOk && fileOk && !!saved, [pasteOk, recStarted, voiceOk, photoOk, fileOk, !!saved].join("/")]);
  const cid = saved ? saved.id : 0;
  custom.recite({ currentTarget: { dataset: { poemId: saved ? saved.poem_id : 0 } } });
  results.push(["自背篇目进入背诵并映射负数 id", global.__lastNav === "/pages/recite/recite" && appConfig.globalData.pendingPoemId === -cid && cid > 0,
    global.__lastNav + " / " + appConfig.globalData.pendingPoemId]);
  if (cid) {
    const recite3 = page("pages/recite/recite.js");
    await wait(1100);
    results.push(["背诵页加载自背篇目并隐藏收藏", !!recite3.data.poem && recite3.data.poem.title === "自背测试篇" && recite3.data.poem.custom === true,
      recite3.data.poem && recite3.data.poem.title]);
    recite3.clearHintTimer();
  }
  global.__modalConfirm = true;
  custom.deleteCustom({ currentTarget: { dataset: { id: cid } } });
  await wait(650);
  global.__modalConfirm = false;
  results.push(["自背篇目删除", !(custom.data.items || []).some((x) => x.id === cid), (custom.data.items || []).length]);

  /* ================= 本轮新增：小玩法 ================= */
  const games = page("pages/games/games.js");
  await wait(900);
  const kindNames = (games.data.kinds || []).map((k) => k.kind).join(",");
  results.push(["小玩法首页 4 种玩法", kindNames === "chain,feihua,guess_poem,guess_author", kindNames]);
  games.startGame({ currentTarget: { dataset: { kind: "chain" } } });
  await wait(1500);
  let gPlay = games.data.stage === "play" && (games.data.questions || []).length === 5 && !!games.data.viewQuestion;
  for (let i = 0; i < 5; i++) {
    games.chooseOption({ currentTarget: { dataset: { idx: 0 } } });
    await wait(380);
    games.nextQuestion();
    await wait(120);
  }
  const gFin = games.data.final;
  const gResult = games.data.stage === "result" && !!gFin && typeof gFin.score === "number" && gFin.total === 5;
  results.push(["接龙答完 5 题出成绩页", gPlay && gResult, [gPlay, games.data.stage, gFin && gFin.score].join("/")]);
  games.backHome();
  await wait(450);
  games.startGame({ currentTarget: { dataset: { kind: "feihua" } } });
  await wait(550);
  const fhPlay = games.data.stage === "play" && games.data.meta && games.data.meta.kind === "feihua" &&
    !!games.data.viewQuestion && games.data.viewQuestion.isText === true && (games.data.viewQuestion.options || []).length === 0;
  games.showHint();
  await wait(120);
  const h1ok = (games.data.viewQuestion.hints || []).length === 1 && /出自/.test(games.data.viewQuestion.hints[0]);
  games.showHint();
  await wait(120);
  const h2ok = (games.data.viewQuestion.hints || []).length === 2 && /首字/.test(games.data.viewQuestion.hints[1]);
  games.onGameInput({ detail: { value: "床前明月光" } });
  games.submitText();
  await wait(500);
  const fb = games.data.viewQuestion && games.data.viewQuestion.feedback;
  results.push(["飞花令改为文本输入题 + 两级提示 + 参考出处", fhPlay && h1ok && h2ok && !!fb && !!fb.title && !!fb.reference,
    fb && (fb.title + " / " + (fb.reference || "").slice(0, 12))]);
  games.nextQuestion();
  await wait(300);
  const resetText = games.data.viewQuestion && games.data.viewQuestion.inputValue === "" && (games.data.viewQuestion.hints || []).length === 0;
  results.push(["飞花令下一题清空输入与提示", !!resetText, resetText]);
  games.backHome();
  await wait(300);

  // 名言上一首 / 换一批反馈 / 查看原文
  const qcur = recite.data.quoteIndex || 0;
  const prevIdx = qcur > 0 ? qcur - 1 : (recite.data.quotes.length - 1);
  recite.prevQuote();
  results.push(["小程序名言上一首", recite.data.quoteIndex === prevIdx, recite.data.quoteIndex + " vs " + prevIdx]);
  let modalShown = null;
  const origModalQ = wx.showModal;
  wx.showModal = (o) => { modalShown = o; };
  const origShowLoadingQ = wx.showLoading;
  const origHideLoadingQ = wx.hideLoading;
  wx.showLoading = () => {};
  wx.hideLoading = () => {};
  recite.viewQuoteOrigin();
  for (let i = 0; i < 20 && !recite.data.showOriginModal; i++) await wait(150);
  await wait(250);
  wx.showModal = origModalQ;
  wx.showLoading = origShowLoadingQ;
  wx.hideLoading = origHideLoadingQ;
  const originLines = recite.data.originLines || [];
  const hasHit = originLines.some((ln) => (ln.segs || []).some((sg) => sg.hit));
  const originOk = recite.data.showOriginModal === true && !modalShown && !!recite.data.originPoem &&
    !!recite.data.originPoem.id && originLines.length > 0 && hasHit && !!recite.data.originQuote;
  recite.closeOriginModal();
  results.push(["小程序名言查看原文改为自定义美化弹层", originOk && recite.data.showOriginModal === false,
    (recite.data.originPoem && recite.data.originPoem.title) || ""]);
  recite.shuffleQuotes();
  await wait(900);
  results.push(["小程序名言换一批并反馈", (recite.data.quotes || []).length > 0 && /换一批/.test(global.__lastToast || ""), global.__lastToast]);

  /* ================= 本轮新增：我的页时长卡 / 勋章墙 / 入口 ================= */
  const mine3 = page("pages/mine/mine.js");
  await wait(1000);
  const achItems = mine3.data.achItems || [];
  const timeOk = typeof mine3.data.voiceTimeText === "string" && typeof mine3.data.textTimeText === "string" &&
    mine3.data.voiceTimeText !== "0 秒" && mine3.data.textTimeText !== "0 秒";
  const achOk = mine3.data.achTotal === 23 && achItems.length === 23;
  mine3.toggleAchGroup({ currentTarget: { dataset: { group: "坚持" } } });
  await wait(80);
  const groupOk = (mine3.data.achItems || []).length > 0 && mine3.data.achItems.every((x) => x.group === "坚持");
  mine3.openGames();
  const navG = global.__lastNav === "/pages/games/games";
  mine3.openCustom();
  const navC = global.__lastNav === "/pages/custom/custom";
  results.push(["我的页分别显示语音/默写时长", timeOk, mine3.data.voiceTimeText + " / " + mine3.data.textTimeText]);
  results.push(["我的页成就勋章墙（23 枚 + 分组）", achOk && groupOk && mine3.data.achEarned >= 2,
    [achOk, groupOk, mine3.data.achEarned + "/" + mine3.data.achTotal].join("/")]);
  results.push(["我的页玩法/自背入口", navG && navC, navG + "/" + navC]);

  // 我的页：成就勋章 / 系统评测 / 最近背诵 可收起展开；最近背诵可自选批量删除
  const mineFoldOk = ["ach", "metrics", "records"].every((k) => mine3.data.fold && typeof mine3.data.fold[k] === "boolean");
  mine3.toggleFold({ currentTarget: { dataset: { key: "ach" } } });
  const achCollapsed = mine3.data.fold.ach === true;
  mine3.toggleFold({ currentTarget: { dataset: { key: "ach" } } });
  mine3.toggleFold({ currentTarget: { dataset: { key: "metrics" } } });
  const metricsCollapsed = mine3.data.fold.metrics === true;
  mine3.toggleFold({ currentTarget: { dataset: { key: "metrics" } } });
  mine3.toggleFold({ currentTarget: { dataset: { key: "records" } } });
  const recCollapsed = mine3.data.fold.records === true;
  mine3.toggleFold({ currentTarget: { dataset: { key: "records" } } });
  results.push(["我的页评测/勋章/最近背诵可收起展开", mineFoldOk && achCollapsed && metricsCollapsed && recCollapsed &&
    mine3.data.fold.ach === false && mine3.data.fold.metrics === false && mine3.data.fold.records === false, ""]);

  const beforeRecs = (mine3.data.records || []).slice();
  mine3.load();
  await wait(700);
  const recList = (mine3.data.records || []).slice();
  let batchOk = false, delDetail = "";
  if (recList.length >= 2) {
    const target = recList[0];
    mine3.toggleSectionSel({ currentTarget: { dataset: { key: "records" } } });
    await wait(60);
    mine3.onRecordTap({ currentTarget: { dataset: { index: 0 } } });
    await wait(60);
    const picked = mine3.data.selKey === "records" && mine3.data.selCount === 1 &&
      mine3.data.records.find((r) => r.id === target.id).checked === true;
    const origModalR = wx.showModal;
    const origShowLoadingR = wx.showLoading;
    const origHideLoadingR = wx.hideLoading;
    const appObj = typeof getApp === "function" ? getApp() : null;
    const origToastFn = appObj && appObj.toast;
    wx.showModal = (o) => { if (o && o.success) o.success({ confirm: true }); };
    wx.showLoading = () => {};
    wx.hideLoading = () => {};
    let toastText = "";
    if (appObj && typeof appObj.toast === "function") appObj.toast = (m) => { toastText = String(m || ""); };
    mine3.batchRemoveSelected();
    await wait(1000);
    wx.showModal = origModalR;
    wx.showLoading = origShowLoadingR;
    wx.hideLoading = origHideLoadingR;
    if (appObj && origToastFn) appObj.toast = origToastFn;
    const afterList = mine3.data.records || [];
    const stillThere = afterList.some((r) => r.id === target.id);
    batchOk = picked && !stillThere && afterList.length === recList.length - 1 && mine3.data.selKey === "";
    delDetail = picked + "/" + stillThere + "/" + afterList.length + "/" + mine3.data.selKey;
  }
  results.push(["最近背诵自选并批量删除单条记录", batchOk, delDetail]);

  // 清理本脚本的测试痕迹
  try {
    const { DatabaseSync } = require("node:sqlite");
    const db = new DatabaseSync(path.join(__dirname, "..", "data", "app.db"));
    [MY_ID, OTHER_ID].forEach((oid) => {
      const ids = db.prepare("SELECT id FROM user_posts WHERE openid=?").all(oid) || [];
      ids.forEach((row) => {
        const pid = "u" + row.id;
        db.prepare("DELETE FROM auto_replies WHERE post_id=?").run(pid);
        db.prepare("DELETE FROM likes WHERE post_id=?").run(pid);
        db.prepare("DELETE FROM replies WHERE post_id=?").run(pid);
      });
      db.prepare("DELETE FROM user_posts WHERE openid=?").run(oid);
      ["replies", "likes", "favorites", "quote_favorites", "line_favorites", "records", "user_quotes", "profile", "study_plans", "custom_poems", "achievements", "game_sessions", "game_records"].forEach((t) => {
        try { db.prepare("DELETE FROM " + t + " WHERE openid=?").run(oid); } catch (e) { /* ignore */ }
      });
    });
    db.close();
  } catch (e) {
    console.log("  (清理冒烟数据跳过：" + e.message + ")");
  }

  let bad = 0;
  results.forEach(([name, ok, info]) => {
    if (!ok) bad += 1;
    console.log((ok ? "  ✓ " : "  ✗ ") + name + "  " + (info === undefined ? "" : info));
  });
  console.log("\n页面通过 " + (results.length - bad) + " / " + results.length);
  process.exit(bad ? 1 : 0);
})();