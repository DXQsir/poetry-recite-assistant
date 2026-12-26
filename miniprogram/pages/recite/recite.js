const app = getApp();
const api = require("../../utils/api");
const cfg = require("../../config");
const { buildLines, fmtTime, modeName, star } = require("../../utils/poem");
const rail = require("../../utils/rail");
const fx = require("../../utils/fx");
const LUCKY_CACHE_KEY = "ss_lucky_daily";

function todayKey() {
  const d = new Date();
  const p = (n) => ("0" + n).slice(-2);
  return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate());
}

Page({
  data: {
    fxTaps: [],
    fxTrail: [],
    loading: true,
    error: "",
    serverUrl: "",
    serverBlocked: false,
    showServerModal: false,
    serverInput: "",
    debugBusy: false,
    netType: "",
    netLabel: "",
    localIp: "",
    subnetMismatch: false,
    netSameSubnet: false,
    serverHost: "",
    showLuckyModal: false,
    lucky: null,
    showQueue: false,
    queue: [],
    queueMode: "random",
    queueHas: false,
    railOn: false,
    railPct: 0,
    railEnd: false,
    quotes: [],
    quoteIndex: 0,
    showOriginModal: false,
    originPoem: null,
    originQuote: "",
    originLines: [],
    showQuoteModal: false,
    quoteText: "",
    quoteAuthor: "",
    quoteSource: "",
    quoteEditing: false,
    quoteEditingId: 0,
    poem: null,
    viewLines: [],
    pinyin: false,
    trans: false,
    mode: "voice",
    asrReady: false,
    listening: false,
    seconds: 0,
    timeText: "00:00",
    voiceText: "",
    textInput: "",
    blanks: [],
    sentenceBlanks: [],
    answers: {},
    blankCount: 8,
    blankUnit: "char",
    blankCounts: ["5 空", "8 空", "12 空", "16 空"],
    blankCountValues: [5, 8, 12, 16],
    blankCountIndex: 1,
    blankScopes: ["随机挖空", "整首挖空", "按段自选", "按句自选", "按字自选"],
    blankScopeValues: ["random", "whole", "pick_para", "pick_sent", "pick_char"],
    blankScopeIndex: 0,
    pickOpen: false,
    pickSelCount: 0,
    pickTitle: "",
    pickKind: "list",
    pickOptions: [],
    pickSel: {},
    blankRunState: "idle", // idle / running / paused / done
    blankSeconds: 0,
    blankTimeText: "00:00",
    blankPauses: 0,
    blankRemainText: "剩余暂停 3 次",
    blankTip: "选好挖空范围后点「开始挖空」，原文与翻译会自动隐藏并开始计时",
    blankSheetRows: [],
    blankSheetMode: "char",
    blankInputs: [],
    blankInputValues: {},
    blankFocus: false,
    ttsScopes: ["🔊 整首朗读", "按句自选朗读", "按字自选朗读"],
    hideScopes: ["整首隐藏", "按段隐藏（点段落）", "按句隐藏（点句子）", "全部显示", "退出隐藏"],
    sentenceCounts: ["2 句", "3 句", "4 句", "5 句"],
    sentenceCountValues: [2, 3, 4, 5],
    manualSents: [],
    voiceState: "idle", // idle / running / paused / done
    pauses: 0,
    canPause: false,
    pauseText: "暂停计时",
    remainText: "剩余暂停 3 次",
    fav: false,
    submitting: false,
    transcribing: false,
    result: null,
    resultView: null,
    featuredIndex: 0,
    hasLineTrans: false,
    wholeTrans: "",
    hideMode: false,
    hidePick: "sent",
    hideAll: false,
    hideRevealed: {},
    hideHidden: {},
    hintLevel: 0,
    hintText: "",
    hintShown: false,
    manualBlank: false,
    ttsPlaying: false,
    showTtsModal: false,
    ttsCustom: "",
    ttsSents: [],
    ttsWords: [],
    ttsPickStatus: "",
    waveBars: [0.12, 0.12, 0.12, 0.12, 0.12, 0.12, 0.12, 0.12, 0.12, 0.12, 0.12, 0.12, 0.12, 0.12, 0.12, 0.12],
    voiceTip: "",
    stealth: false,
    writeState: "idle", // idle / running / paused / done
    writeSeconds: 0,
    writeTimeText: "00:00",
    writePauses: 0,
    writeRemainText: "剩余暂停 3 次",
    writeNote: "",
    writeFocus: false,
    audioUploading: false,
    uploadedName: ""
  },

  onLoad() {
    this._devtools = !!(api.isDevtools && api.isDevtools());
    // 语音识别使用微信官方「同声传译」插件（免费，无需任何付费 API）。
    // 该插件必须在微信公众平台为当前 AppID 授权添加；未授权时若 app.json 声明了插件，
    // 开发者工具会直接报「插件未授权使用」而打不开。因此默认 USE_WECHAT_SI=false 先保证能打开，
    // 授权后到 config.js 打开开关并在 app.json 补回 plugins 即可恢复语音背诵。
    this.recorder = null;
    this.voiceEngine = "";
    this.serverRM = null;
    this._activeSeq = 0;
    this._recording = false;
    this._serverStopMode = "";
    this._asrChain = Promise.resolve();
    this._liveParts = [];
    this._liveSession = 0;
    this._liveBusy = false;
    this._lastLiveAt = 0;
    this.baseText = "";
    this.sessionText = "";
    this.elapsedMs = 0;
    this.runStart = 0;
    this.pausing = false;
    this.ignoreStop = false;
    this.writeElapsed = 0;
    this.writeRunStart = 0;
    this.writePauses = 0;
    this.writeTimer = null;
    this._skipWriteBlur = false;
    this._newAch = [];
    this.blankElapsed = 0;
    this.blankRunStart = 0;
    this.blankTimer = null;
    this.blankPauses = 0;
    this._blankBlurTimer = null;
    this.wordBlanks = [];
    this._pickIndex = {};
    this.initQueue();
    if (cfg.USE_WECHAT_SI) {
      try {
        const plugin = requirePlugin("WechatSI");
        const mgr = plugin.getRecordRecognitionManager();
        mgr.onStart = () => {};
        mgr.onRecognize = (res) => {
          if (!res || !res.result) return;
          if (this.data.voiceState !== "running") return;
          this.sessionText = res.result;
          this.setData({ voiceText: (this.baseText || "") + res.result });
        };
        mgr.onStop = (res) => this.handleRecordStop(res);
        mgr.onError = (res) => {
          this.clearTimer();
          this.ignoreStop = false;
          this.setData({ voiceState: "idle", listening: false, canPause: false, pauseText: "暂停计时" });
          app.toast((res && (res.msg || res.retcode)) ? "语音识别出错：" + (res.msg || res.retcode) : "语音识别出错，请重试");
        };
        this.recorder = mgr;
      } catch (e) {
        this.recorder = null;
      }
    }
    this.load();
  },

  onReady() {
    rail.init(this);
  },

  onPageScroll(e) {
    rail.onScroll(this, e);
  },

  onShow() {
    rail.refresh(this);
    this.reloadQueueFromStorage();
    const id = app.globalData.pendingPoemId;
    if (id) {
      app.globalData.pendingPoemId = 0;
      this._pendingPoemId = id;
      this.loadPoem(id);
    }
    if (!this._shownOnce) this._shownOnce = true;
    else this.syncQuoteFavs();
    if (app.globalData && app.globalData.openQueueOnShow) {
      app.globalData.openQueueOnShow = false;
      setTimeout(() => this.openQueue(), 120);
    }
  },

  syncQuoteFavs() {
    const quotes = this.data.quotes || [];
    if (!quotes.length) return;
    api
      .get("/api/favorites")
      .then((res) => {
        const keys = new Set(res.quote_keys || []);
        const next = (this.data.quotes || []).map((q) => Object.assign({}, q, { fav: keys.has(q.q) }));
        this.setData({ quotes: next });
      })
      .catch(() => {});
  },

  onUnload() {
    this.clearTimer();
    this.clearWriteTimer();
    this.clearHintTimer();
    this.stopTts();
  },

  onPullDownRefresh() {
    this.load().then(() => wx.stopPullDownRefresh());
  },

  load() {
    this.detectNetwork();
    this.setData({ loading: true, error: "", serverBlocked: false, serverUrl: api.getBase() });
    // 没有待跳转篇目时，随机篇目与 bootstrap 并行请求，减少启动串行等待
    const preRandom = (!app.globalData.pendingPoemId && !this._pendingPoemId)
      ? api.get("/api/random-poem").catch(() => null)
      : null;
    return app
      .ensure()
      .then((boot) => {
        this._loadedOnce = true;
        this.boot = boot;
        this._boot = boot;
        this.ensureQueue(boot);
        // 语音引擎：优先用后端本地语音识别（sherpa-onnx 离线模型，不依赖微信插件授权）；
        // 只有显式开启 USE_WECHAT_SI 且插件可用时才用同声传译。
        if (this.recorder) {
          this.voiceEngine = "si";
        } else if (boot.asr && boot.asr.enabled && this.initServerRecorder()) {
          this.voiceEngine = "server";
        } else {
          this.voiceEngine = "";
        }
        const asrReady = !!this.voiceEngine;
        this.setData({
          quotes: boot.quotes || [],
          asrReady: asrReady,
          serverUrl: api.getBase(),
          // 没有可用语音识别时进入「默写」；有语音时首次进入直接是语音背诵
          mode: asrReady ? (this.data.poem ? this.data.mode : "voice") : "text",
          loading: false
        });
        // 默认出现哪一首：全库随机，不再固定第一篇；从自背/诗库跳转过来时优先加载指定篇目
        const wanted = this._pendingPoemId;
        this._pendingPoemId = 0;
        if (wanted) return this.loadPoem(wanted);
        // 若诗单里已有当前位置且不是首次默认诗单，优先从诗单当前篇开始
        const q = this.data.queue || [];
        const qi = Math.max(0, Math.min(q.length - 1, this.data.queueIndex || 0));
        if (this._queueFromStorage && q.length && q[qi] && q[qi].id) {
          return this.loadPoem(q[qi].id);
        }
        return (preRandom || api.get("/api/random-poem").catch(() => null))
          .then((r) => (r && r.poem ? r.poem.id : 0))
          .catch(() => {
            const first = (boot.featured || [])[0];
            return first ? first.id : 1;
          })
          .then((id) => this.loadPoem(id || 1));
      })
      .catch((err) => {
        const msg = (err && err.message) || "网络异常";
        this.detectNetwork();
        this.setData({
          loading: false,
          error: msg,
          serverBlocked: /domain list/i.test(msg),
          serverUrl: api.getBase()
        });
        this.updateSubnetWarn();
      });
  },

  detectNetwork() {
    if (typeof wx.getNetworkType !== "function") return;
    try {
      wx.getNetworkType({
        success: (res) => {
          const t = (res && res.networkType) || "";
          const labels = {
            wifi: "Wi-Fi",
            "5g": "5G 移动网络",
            "4g": "4G 移动网络",
            "3g": "3G 移动网络",
            "2g": "2G 移动网络",
            none: "无网络",
            unknown: "未知网络"
          };
          this.setData({ netType: t, netLabel: labels[t] || t || "未知网络" });
          this.updateSubnetWarn();
        }
      });
      if (typeof wx.getLocalIPAddress === "function") {
        wx.getLocalIPAddress({
          success: (res) => {
            const ip = String((res && res.localip) || "").split(",")[0].trim();
            if (ip) {
              this.setData({ localIp: ip });
              this.updateSubnetWarn();
            }
          }
        });
      }
    } catch (e) {
      /* ignore */
    }
  },

  updateSubnetWarn() {
    const url = this.data.serverUrl || api.getBase();
    const m = /^https?:\/\/([^/:]+)/i.exec(url);
    const host = m ? m[1] : "";
    const ipRe = /^\d{1,3}(\.\d{1,3}){3}$/;
    let mismatch = false;
    let same = false;
    if (host && this.data.localIp && ipRe.test(host) && ipRe.test(this.data.localIp)) {
      const a = host.split(".");
      const b = this.data.localIp.split(".");
      same = a[0] === b[0] && a[1] === b[1] && a[2] === b[2];
      mismatch = !same;
    }
    this.setData({ subnetMismatch: mismatch, netSameSubnet: same, serverHost: host });
  },

  editServer() {
    this.setData({ showServerModal: true, serverInput: api.getBase() });
  },

  closeServerModal() {
    this.setData({ showServerModal: false });
  },

  onServerInput(e) {
    this.setData({ serverInput: (e && e.detail && e.detail.value) || "" });
  },

  saveServer() {
    const val = String(this.data.serverInput || "").trim();
    if (!val) {
      app.toast("请先填写电脑的局域网地址");
      return;
    }
    if (api.isLoopback && api.isLoopback(val) && !(api.isDevtools && api.isDevtools())) {
      app.toast("手机上不能填 127.0.0.1，请填电脑窗口显示的「局域网」地址");
      return;
    }
    const saved = api.setBase(val);
    if (app.resetBoot) app.resetBoot();
    else if (app.globalData) app.globalData.boot = null;
    this.setData({ showServerModal: false, serverUrl: saved, error: "", serverBlocked: false, loading: true });
    this.updateSubnetWarn();
    this.load();
  },

  enableDebugAndRetry() {
    if (typeof wx.setEnableDebug !== "function") {
      wx.showModal({
        title: "请手动开启调试",
        content: "点右上角「···」→「开启调试」，再重新进入小程序。",
        showCancel: false
      });
      return;
    }
    if (this.data.debugBusy) return;
    this.setData({ debugBusy: true });
    const retry = () => {
      if (app.resetBoot) app.resetBoot();
      this.setData({ debugBusy: false });
      this.load();
    };
    wx.setEnableDebug({
      enableDebug: true,
      success: () => {
        app.toast("调试模式已开启，正在重连…");
        setTimeout(() => {
          if (typeof wx.restartMiniProgram === "function") {
            try {
              wx.restartMiniProgram({ path: "/pages/recite/recite", fail: retry });
              return;
            } catch (e) {
              /* fall through */
            }
          }
          retry();
        }, 500);
      },
      fail: () => {
        this.setData({ debugBusy: false });
        wx.showModal({
          title: "请手动开启调试",
          content: "点右上角「···」→「开启调试」，再重新进入小程序。",
          showCancel: false
        });
      }
    });
  },

  initServerRecorder() {
    if (this.serverRM) return true;
    try {
      const rm = wx.getRecorderManager();
      if (rm.onStart) rm.onStart(() => {});
      if (rm.onStop) rm.onStop((res) => this.onServerStop(res));
      if (rm.onError) rm.onError((err) => this.onServerError(err));
      if (rm.onFrameRecorded) rm.onFrameRecorded((res) => this.onServerFrame(res));
      this.serverRM = rm;
      return true;
    } catch (e) {
      this.serverRM = null;
      return false;
    }
  },

  isServerVoice() {
    return this.voiceEngine === "server" && !!this.serverRM;
  },

  loadPoem(id) {
    if (!id) return Promise.resolve();
    this.clearTimer();
    this.resetVoice();
    this.resetWrite();
    this.stopTts();
    return api
      .get("/api/poem?id=" + id)
      .then((res) => {
        const poem = res.poem;
        const featured = (this.boot && this.boot.featured) || [];
        let fi = 0;
        featured.forEach((p, i) => {
          if (p.id === poem.id) fi = i;
        });
        const favs = (app.globalData && app.globalData.favorites) || [];
        this.setData({
          poem: poem,
          featuredIndex: fi,
          fav: favs.indexOf(poem.id) >= 0,
          pinyin: false,
          trans: false,
          hideMode: false,
          hidePick: "sent",
          hideAll: false,
          hideRevealed: {},
          hideHidden: {},
          hintLevel: 0,
          hintText: "",
          hintShown: false,
          manualBlank: false,
          blankUnit: "char",
          blankCount: 8,
          blankCounts: ["5 空", "8 空", "12 空", "16 空"],
          blankCountValues: [5, 8, 12, 16],
          blankCountIndex: 1,
          sentenceBlanks: [],
          manualSents: [],
          ttsPlaying: false,
          showTtsModal: false,
          ttsPickStatus: "",
          voiceText: "",
          textInput: "",
          answers: {},
          blanks: [],
          seconds: 0,
          timeText: "00:00",
          result: null,
          resultView: null,
          stealth: false,
          writeState: "idle",
          writeSeconds: 0,
          writeTimeText: "00:00",
          writePauses: 0,
          writeRemainText: "剩余暂停 3 次",
          writeNote: "",
          writeFocus: false,
          audioUploading: false,
          uploadedName: ""
        });
        this._newAch = [];
        this.resetBlankRun();
        this.clearHintTimer();
        this.render();
        this.syncQueueWithPoem(poem);
        if (this.data.mode === "blank") this.loadBlanks();
        app
          .refreshProfile()
          .then((p) => this.setData({ fav: (p.favorites || []).indexOf(poem.id) >= 0 }))
          .catch(() => {});
        return true;
      })
      .catch((err) => {
        app.toast(err.message);
        return false;
      });
  },

  render() {
    const poem = this.data.poem;
    if (!poem) return;
    const d = this.data;
    const hideAll = !!d.hideAll;
    const revealed = d.hideRevealed || {};
    const hidden = d.hideHidden || {};
    const hide = d.hideMode
      ? {
          pick: d.hidePick,
          isHidden: (key) => (hideAll ? !revealed[key] : !!hidden[key])
        }
      : null;
    const lines = buildLines(poem, {
      pinyin: d.pinyin,
      blanks: [],
      sentenceBlanks: [],
      hide: hide
    });
    // 有些诗文的逐行翻译缺失，此时退回整段翻译
    const hasLineTrans = !!(poem.lines || []).some((l) => l && String(l.trans || "").trim());
    this.setData({
      viewLines: lines,
      hasLineTrans: hasLineTrans,
      wholeTrans: !hasLineTrans && d.trans ? poem.translation || "" : ""
    });
  },

  // 隐藏模式只更新发生变化的 hidden 字段，不重建整篇逐字结构，避免长诗切换时卡顿
  // 可传入本次要同时修改的状态，一次 setData 合并完成，避免切换隐藏模式时两次渲染卡顿
  applyHideFlags(extra) {
    const base = extra || {};
    const d = Object.keys(base).length ? Object.assign({}, this.data, base) : this.data;
    const lines = d.viewLines || [];
    if (!lines.length) {
      if (Object.keys(base).length) this.setData(base);
      return;
    }
    const patch = Object.assign({}, base);
    if (!d.hideMode) {
      for (let i = 0; i < lines.length; i++) {
        const ln = lines[i];
        if (ln.hidden) patch["viewLines[" + i + "].hidden"] = false;
        const sents = ln.sentences || [];
        for (let j = 0; j < sents.length; j++) {
          if (sents[j].hidden) patch["viewLines[" + i + "].sentences[" + j + "].hidden"] = false;
        }
      }
      if (Object.keys(patch).length) this.setData(patch);
      return;
    }
    const pick = d.hidePick;
    const all = !!d.hideAll;
    const revealed = d.hideRevealed || {};
    const hidden = d.hideHidden || {};
    const isHidden = (key) => (all ? !revealed[key] : !!hidden[key]);
    for (let i = 0; i < lines.length; i++) {
      const ln = lines[i];
      const sents = ln.sentences || [];
      if (pick === "para") {
        const pv = !ln.empty && isHidden("p" + ln.no);
        if (!!ln.hidden !== pv) patch["viewLines[" + i + "].hidden"] = pv;
        for (let j = 0; j < sents.length; j++) {
          if (sents[j].hidden) patch["viewLines[" + i + "].sentences[" + j + "].hidden"] = false;
        }
      } else if (pick === "sent") {
        if (ln.hidden) patch["viewLines[" + i + "].hidden"] = false;
        for (let j = 0; j < sents.length; j++) {
          const sidx = sents[j].index;
          const sv = sidx >= 0 && isHidden("s" + sidx);
          if (!!sents[j].hidden !== sv) patch["viewLines[" + i + "].sentences[" + j + "].hidden"] = sv;
        }
      }
    }
    if (Object.keys(patch).length) this.setData(patch);
  },

  togglePinyin() {
    const next = !this.data.pinyin;
    this.setData({ pinyin: next }, () => this.render());
    const p = this.data.poem || {};
    if (next && p.py_show && p.py_show.indexOf(1) < 0) {
      app.toast("这篇都是常用字，没有需要注音的字");
    }
  },

  toggleTrans() {
    this.setData({ trans: !this.data.trans }, () => this.render());
  },

  switchMode(e) {
    const mode = e.currentTarget.dataset.mode;
    if (mode === this.data.mode) return;
    this.resetVoice();
    this.resetWrite();
    this.stopTts();
    this.clearHintTimer();
    const keepBlank = mode === "blank";
    this.resetBlankRun();
    const patch = {
      mode: mode,
      result: null,
      resultView: null,
      stealth: false,
      writeState: "idle",
      writeSeconds: 0,
      writeTimeText: "00:00",
      writePauses: 0,
      writeRemainText: "剩余暂停 3 次",
      writeNote: "",
      writeFocus: false,
      audioUploading: false,
      uploadedName: "",
      listening: false,
      voiceText: "",
      seconds: 0,
      timeText: "00:00",
      textInput: "",
      hintLevel: 0,
      hintText: "",
      hintShown: false,
      blanks: keepBlank ? this.data.blanks : [],
      sentenceBlanks: keepBlank ? this.data.sentenceBlanks : [],
      answers: keepBlank ? this.data.answers : {},
      manualSents: keepBlank ? this.data.manualSents : []
    };
    if (this.data.hideMode) {
      patch.hideMode = false;
      patch.hideRevealed = {};
      patch.hideHidden = {};
    }
    if (!keepBlank) patch.manualBlank = false;
    this.setData(patch, () => {
      if (keepBlank && !this.data.blanks.length && !this.data.sentenceBlanks.length) this.loadBlanks();
      this.render();
    });
  },

  /* ---------------- 隐藏模式 / 提示 ---------------- */
  toggleHide() {
    if (!this.data.hideMode && this.data.mode === "blank") {
      app.toast("挖空需要看原文，请先切到语音或默写");
      return;
    }
    const next = !this.data.hideMode;
    this.applyHideFlags({
      hideMode: next,
      hidePick: "sent",
      hideAll: next,
      hideRevealed: {},
      hideHidden: {}
    });
  },

  onHideScopeChange(e) {
    const idx = Number(e.detail.value) || 0;
    if (idx === 4) {
      this.applyHideFlags({ hideMode: false, hideRevealed: {}, hideHidden: {} });
      return;
    }
    if (idx === 0) {
      this.applyHideFlags({ hideMode: true, hideAll: true, hidePick: "sent", hideRevealed: {}, hideHidden: {} });
      app.toast("已整首隐藏，点正文逐段显示");
      return;
    }
    if (idx === 3) {
      this.applyHideFlags({ hideMode: true, hideAll: false, hideRevealed: {}, hideHidden: {} });
      return;
    }
    this.applyHideFlags({ hideMode: true, hidePick: idx === 1 ? "para" : "sent", hideAll: false, hideRevealed: {}, hideHidden: {} });
    app.toast(idx === 1 ? "点正文里的段落可隐藏 / 显示" : "点正文里的句子可隐藏 / 显示");
  },

  onTtsScopeChange(e) {
    const idx = Number(e.detail.value) || 0;
    if (idx === 0) {
      this.toggleRead();
      return;
    }
    this.openTtsPicker();
    if (idx === 2) app.toast("可在弹窗里选择单字或输入想听的内容");
    else app.toast("可在弹窗里选择要朗读的句子");
  },

  onHideAct(e) {
    const act = e.currentTarget.dataset.act;
    if (act === "exit") {
      this.applyHideFlags({ hideMode: false, hideRevealed: {}, hideHidden: {} });
      return;
    }
    if (act === "all") {
      this.applyHideFlags({ hideMode: true, hideAll: true, hideRevealed: {}, hideHidden: {} });
      return;
    }
    if (act === "revealAll") {
      this.applyHideFlags({ hideMode: true, hideAll: false, hideRevealed: {}, hideHidden: {} });
      return;
    }
    if (act === "para" || act === "sent") {
      this.applyHideFlags({ hideMode: true, hidePick: act, hideAll: false, hideRevealed: {}, hideHidden: {} });
    }
  },

  toggleHiddenKey(key) {
    const all = !!this.data.hideAll;
    if (all) {
      const map = Object.assign({}, this.data.hideRevealed || {});
      if (map[key]) delete map[key];
      else map[key] = true;
      this.applyHideFlags({ hideRevealed: map });
    } else {
      const map = Object.assign({}, this.data.hideHidden || {});
      if (map[key]) delete map[key];
      else map[key] = true;
      this.applyHideFlags({ hideHidden: map });
    }
  },

  onParaTap(e) {
    if (!this.data.hideMode || this.data.hidePick !== "para") return;
    const no = e.currentTarget.dataset.para;
    if (no === undefined || no === null) return;
    this.toggleHiddenKey("p" + no);
  },

  onSentenceTap(e) {
    if (this.data.mode === "blank" && this.data.manualBlank && this.data.blankUnit === "sentence") {
      const sidx = Number(e.currentTarget.dataset.sidx);
      if (isNaN(sidx) || sidx < 0) return;
      this.toggleManualSentence(sidx);
      return;
    }
    if (!this.data.hideMode || this.data.hidePick !== "sent") return;
    const sidx = e.currentTarget.dataset.sidx;
    if (sidx === undefined || sidx === null || Number(sidx) < 0) return;
    this.toggleHiddenKey("s" + sidx);
  },

  toggleManualSentence(sidx) {
    const list = (this.data.manualSents || []).slice();
    const at = list.indexOf(sidx);
    const answers = Object.assign({}, this.data.answers);
    if (at >= 0) {
      list.splice(at, 1);
      delete answers["s" + sidx];
    } else {
      if (list.length >= 6) {
        app.toast("最多挖 6 句");
        return;
      }
      list.push(sidx);
      list.sort((a, b) => a - b);
      answers["s" + sidx] = "";
    }
    this.setData({ manualSents: list, answers: answers, result: null }, () => this.render());
  },

  clearHintTimer() {
    if (this._hintTimer) {
      clearTimeout(this._hintTimer);
      this._hintTimer = null;
    }
  },

  nextHint() {
    const level = this.data.hintLevel >= 3 ? 1 : (this.data.hintLevel || 0) + 1;
    const poem = this.data.poem || {};
    let lines = (poem.sentences || []).map((s) => String(s.text || "").trim()).filter(Boolean);
    if (!lines.length) {
      lines = String(poem.content || "").split("\n").map((s) => s.trim()).filter(Boolean);
    }
    if (!lines.length) return;
    let text = "";
    if (level === 1) {
      text = "全篇共 " + lines.length + " 句。每句开头是：" + lines.map((l) => l.charAt(0)).join("、") + "。";
    } else if (level === 2) {
      text = lines.map((l) => l.slice(0, 2) + "……").join("　");
    } else {
      text = lines.map((l) => l.slice(0, Math.max(2, Math.ceil(l.length / 2))) + "……").join("　");
    }
    this.clearHintTimer();
    this.setData({ hintLevel: level, hintText: text, hintShown: true });
    // 显示 9 秒后自动慢慢收起，也可点「收起」立即收起
    this._hintTimer = setTimeout(() => {
      this._hintTimer = null;
      if (this.data.hintText) this.setData({ hintShown: false });
    }, 9000);
  },

  closeHint() {
    this.clearHintTimer();
    this.setData({ hintShown: false });
  },

  /* ---------------- 语音朗读 ---------------- */
  stopTts() {
    if (this.audioCtx) {
      try { this.audioCtx.stop(); } catch (e) { /* ignore */ }
      try { this.audioCtx.destroy(); } catch (e) { /* ignore */ }
      this.audioCtx = null;
    }
    const patch = {};
    if (this.data.ttsPlaying) patch.ttsPlaying = false;
    if (this.data.ttsPickStatus) patch.ttsPickStatus = "";
    if (Object.keys(patch).length) this.setData(patch);
  },

  playTtsUrl(url, statusText) {
    if (typeof wx.createInnerAudioContext !== "function") {
      app.toast("当前环境不支持语音朗读");
      return;
    }
    try {
      this.stopTts();
      const a = wx.createInnerAudioContext();
      this.audioCtx = a;
      a.src = url;
      a.autoplay = true;
      this.setData({ ttsPlaying: true, ttsPickStatus: statusText || "正在朗读…" });
      a.onEnded(() => {
        if (this.audioCtx === a) {
          this.audioCtx = null;
          this.setData({ ttsPlaying: false, ttsPickStatus: "" });
        }
      });
      a.onError(() => {
        if (this.audioCtx === a) {
          this.audioCtx = null;
          this.setData({ ttsPlaying: false, ttsPickStatus: "" });
          app.toast("语音朗读加载失败，请确认电脑后端正在运行");
        }
      });
      if (a.play) a.play();
    } catch (e) {
      this.setData({ ttsPlaying: false, ttsPickStatus: "" });
      app.toast("语音朗读启动失败");
    }
  },

  toggleRead() {
    if (this.data.ttsPlaying) {
      this.stopTts();
      return;
    }
    const poem = this.data.poem;
    if (!poem) return;
    this.playTtsUrl(api.getBase() + "/api/tts?poem_id=" + poem.id + "&part=all", "正在朗读整首…");
  },

  ttsParts() {
    const poem = this.data.poem || {};
    const sents = Array.isArray(poem.sentences) ? poem.sentences : [];
    const notes = Array.isArray(poem.notes) ? poem.notes : [];
    const words = [];
    const seen = {};
    notes.forEach((n) => {
      const w = String((n && (n.word || n.term)) || "").trim();
      if (w && !seen[w]) {
        seen[w] = true;
        words.push(w);
      }
    });
    sents.forEach((s) => {
      const text = String(s.text || "").replace(/[，。！？；、,.!?;：:“”"'‘’（）()\s]/g, "");
      for (let i = 0; i + 1 < text.length && words.length < 16; i += 2) {
        const w = text.slice(i, i + 2);
        if (!seen[w]) {
          seen[w] = true;
          words.push(w);
        }
      }
    });
    return {
      sentences: sents.map((s) => ({ index: s.index, text: s.text })),
      words: words.slice(0, 18)
    };
  },

  openTtsPicker() {
    const parts = this.ttsParts();
    this.setData({
      showTtsModal: true,
      ttsSents: parts.sentences,
      ttsWords: parts.words,
      ttsCustom: "",
      ttsPickStatus: this.data.ttsPlaying ? "正在朗读…" : ""
    });
  },

  closeTtsPicker() {
    this.setData({ showTtsModal: false });
  },

  ttsReadAll() {
    const poem = this.data.poem;
    if (!poem) return;
    this.playTtsUrl(api.getBase() + "/api/tts?poem_id=" + poem.id + "&part=all", "正在朗读整首…");
  },

  ttsReadSent(e) {
    const idx = Number(e.currentTarget.dataset.sent);
    const text = (this.data.ttsSents || []).find((s) => Number(s.index) === idx);
    if (!text) return;
    this.playTtsUrl(api.getBase() + "/api/tts?text=" + encodeURIComponent(text.text), "正在朗读这一句…");
  },

  ttsReadWord(e) {
    const w = String(e.currentTarget.dataset.word || "").trim();
    if (!w) return;
    this.playTtsUrl(api.getBase() + "/api/tts?text=" + encodeURIComponent(w), "正在朗读「" + w + "」…");
  },

  onTtsCustomInput(e) {
    this.setData({ ttsCustom: e.detail.value });
  },

  ttsReadCustom() {
    const t = String(this.data.ttsCustom || "").trim();
    if (!t) {
      app.toast("先输入想听的字词或句子");
      return;
    }
    this.playTtsUrl(api.getBase() + "/api/tts?text=" + encodeURIComponent(t), "正在朗读「" + t + "」…");
  },

  /* ---------------- 挖空：范围自选 / 下方作答 / 隐藏原文计时 / 框外暂停 3 次 ---------------- */
clearBlankTimer() {
    if (this.blankTimer) {
      clearInterval(this.blankTimer);
      this.blankTimer = null;
    }
    if (this._blankBlurTimer) {
      clearTimeout(this._blankBlurTimer);
      this._blankBlurTimer = null;
    }
  },

  resetBlankRun() {
    this.clearBlankTimer();
    this.blankElapsed = 0;
    this.blankRunStart = 0;
    this.blankPauses = 0;
    this.data.blankRunState = "idle";
    this.setData({
      blankRunState: "idle",
      blankSeconds: 0,
      blankTimeText: "00:00",
      blankPauses: 0,
      blankRemainText: "剩余暂停 3 次",
      blankTip: "选好挖空范围后点「开始挖空」，原文与翻译会自动隐藏并开始计时",
      blankFocus: false,
      blankInputValues: {},
      pickOpen: false,
      stealth: false
    });
  },

  blankScope() {
    const vals = this.data.blankScopeValues || [];
    return vals[this.data.blankScopeIndex || 0] || "random";
  },

  sentenceStartList() {
    const poem = this.data.poem || {};
    const plain = String(poem.plain || "");
    const sents = Array.isArray(poem.sentences) ? poem.sentences : [];
    let cur = 0;
    return sents.map((s) => {
      const t = String(s.text || "");
      const at = plain.indexOf(t, cur);
      const st = at >= 0 ? at : cur;
      cur = st + t.length;
      return st;
    });
  },

  applyBlankSelection(blanks, sentenceIndices, wordBlanks) {
    const sorted = Array.from(new Set((blanks || []).filter((x) => !isNaN(Number(x))).map(Number))).sort((a, b) => a - b);
    const sents = Array.from(new Set((sentenceIndices || []).map(Number))).sort((a, b) => a - b);
    const wb = (wordBlanks && wordBlanks.length ? wordBlanks : sorted.map((p) => ({ start: p, len: 1 }))).slice();
    this.resetBlankRun();
    this.setData({
      blanks: sorted,
      sentenceBlanks: sents,
      wordBlanks: wb,
      answers: {},
      manualBlank: false,
      manualSents: [],
      result: null,
      resultView: null,
      pickOpen: false,
      blankSheetMode: sents.length ? "sentence" : "char"
    }, () => {
      this.buildBlankSheet();
      this.render();
    });
  },

  buildBlankSheet() {
    const poem = this.data.poem;
    if (!poem) return;
    const sents = Array.isArray(poem.sentences) ? poem.sentences : [];
    const sentenceMode = (this.data.sentenceBlanks || []).length > 0;
    const inputs = [];
    const values = {};
    if (sentenceMode) {
      const rows = this.data.sentenceBlanks.map((idx) => {
        const key = "s" + idx;
        inputs.push({ key: key, positions: [], len: 0 });
        values[key] = "";
        return { key: "row" + idx, sidx: idx, text: (sents[idx] && sents[idx].text) || "", parts: [] };
      });
      this.setData({ blankSheetMode: "sentence", blankSheetRows: rows, blankInputs: inputs, blankInputValues: values });
      return;
    }
    const starts = this.sentenceStartList();
    const wb = (this.data.wordBlanks || []).slice().sort((a, b) => a.start - b.start);
    const byStart = {};
    wb.forEach((g) => {
      const len = Math.max(1, Number(g.len) || 1);
      const key = len > 1 ? "w" + g.start + "_" + len : "p" + g.start;
      byStart[Number(g.start)] = { key: key, len: len };
      const positions = [];
      for (let i = 0; i < len; i++) positions.push(Number(g.start) + i);
      inputs.push({ key: key, positions: positions, len: len });
      values[key] = "";
    });
    const rows = [];
    sents.forEach((s, si) => {
      const text = String(s.text || "");
      const st = starts[si];
      const parts = [];
      let k = 0;
      while (k < text.length) {
        const grp = byStart[st + k];
        if (grp) {
          parts.push({ t: "in", key: grp.key, len: grp.len });
          k += grp.len;
        } else {
          parts.push({ t: "txt", ch: text[k] });
          k++;
        }
      }
      if (parts.some((p) => p.t === "in")) rows.push({ key: "row" + si, sidx: s.index, parts: parts });
    });
    this.setData({ blankSheetMode: "char", blankSheetRows: rows, blankInputs: inputs, blankInputValues: values });
  },

  loadBlanks(opts) {
    const poem = this.data.poem;
    if (!poem) return;
    opts = opts || {};
    const scope = this.blankScope();
    this.resetBlankRun();
    if (scope === "whole") {
      const all = (poem.sentences || []).map((s) => Number(s.index));
      this.applyBlankSelection([], all, []);
      if (opts.feedback) app.toast("已选整首，共 " + all.length + " 句，将在下方逐句挖空");
      return;
    }
    if (scope !== "random") {
      this.openBlankPicker(scope);
      return;
    }
    const nonce = Date.now() + "_" + Math.random().toString(36).slice(2, 8);
    this.setData({ manualBlank: false, manualSents: [] });
    api
      .get("/api/blank?poem_id=" + poem.id + "&count=" + this.data.blankCount + "&unit=char&nonce=" + nonce)
      .then((res) => {
        if (!this.data.poem || this.data.poem.id !== poem.id || this.data.mode !== "blank" || this.blankScope() !== "random") return;
        const positions = (res.positions || []).slice().sort((a, b) => a - b);
        this.applyBlankSelection(positions, [], positions.map((p) => ({ start: p, len: 1 })));
        if (opts.feedback) app.toast("已随机挖空 " + positions.length + " 处，点击「开始挖空」");
      })
      .catch((err) => app.toast(err.message));
  },

  onBlankScopeChange(e) {
    const idx = Number(e.detail.value) || 0;
    this.setData({ blankScopeIndex: idx, result: null, resultView: null }, () => this.loadBlanks());
  },

  switchBlankUnit(e) {
    const unit = e.currentTarget.dataset.unit;
    if (unit !== "char" && unit !== "sentence") return;
    if (unit === "sentence") {
      const idx = (this.data.blankScopeValues || []).indexOf("pick_sent");
      if (idx >= 0) this.setData({ blankScopeIndex: idx }, () => this.loadBlanks());
    } else {
      const idx = (this.data.blankScopeValues || []).indexOf("random");
      if (idx >= 0) this.setData({ blankScopeIndex: idx }, () => this.loadBlanks());
    }
  },

  openBlankPicker(scope) {
    const poem = this.data.poem || {};
    const sents = Array.isArray(poem.sentences) ? poem.sentences : [];
    const starts = this.sentenceStartList();
    const opts = [];
    const indexMap = {};
    let kind = "list";
    if (scope === "pick_sent") {
      sents.forEach((s, i) => opts.push({ key: String(i), label: (i + 1) + ". " + (s.text || ""), on: false }));
    } else if (scope === "pick_para") {
      const byLine = {};
      sents.forEach((s) => {
        const ln = Number(s.line) || 0;
        if (!byLine[ln]) byLine[ln] = [];
        byLine[ln].push(s.text || "");
      });
      Object.keys(byLine).sort((a, b) => a - b).forEach((ln) => {
        opts.push({ key: String(ln), label: "第 " + (Number(ln) + 1) + " 段：" + byLine[ln].join(""), on: false });
      });
    } else if (scope === "pick_word") {
      sents.forEach((s, si) => {
        const text = String(s.text || "");
        let run = [];
        const flush = () => {
          for (let i = 0; i + 1 < run.length; i += 2) {
            const a = run[i], b = run[i + 1];
            opts.push({ key: "w_" + a.pos + "_" + (b.pos - a.pos + 1), label: a.ch + b.ch, sub: "第 " + (si + 1) + " 句", on: false });
          }
          run = [];
        };
        for (let k = 0; k < text.length; k++) {
          const ch = text[k];
          if (/[\u4e00-\u9fa5]/.test(ch)) run.push({ ch: ch, pos: starts[si] + k });
          else flush();
        }
        flush();
      });
    } else if (scope === "pick_char") {
      // 按字自选：改用紧凑字块网格（一行十多个），避免逐行列表 + 每次全量 setData 造成卡顿
      kind = "char";
      const plain = String(poem.plain || "");
      for (let i = 0; i < plain.length; i++) {
        const ch = plain[i];
        const isHan = /[\u4e00-\u9fa5]/.test(ch);
        const key = isHan ? "c_" + i : "";
        opts.push({ key: key, label: ch, punct: !isHan, on: false });
      }
    }
    opts.forEach((o, i) => { if (o.key) indexMap[o.key] = i; });
    this._pickIndex = indexMap;
    this.setData({
      pickOpen: true,
      pickKind: kind,
      pickTitle: scope === "pick_para" ? "点选要挖空的段落" : scope === "pick_sent" ? "点选要挖空的句子" : scope === "pick_word" ? "点选要挖空的词语" : "点选要挖空的字（可多选）",
      pickOptions: opts,
      pickSel: {},
      pickSelCount: 0
    });
  },

  togglePick(e) {
    const ds = e.currentTarget.dataset || {};
    const key = String(ds.key || "");
    if (!key) return;
    let idx = Number(ds.index);
    if (!isFinite(idx) || idx < 0) idx = this._pickIndex ? this._pickIndex[key] : -1;
    if (idx < 0) return;
    const sel = Object.assign({}, this.data.pickSel || {});
    const on = !sel[key];
    sel[key] = on;
    const patch = { pickSel: sel, pickSelCount: Object.keys(sel).filter((k) => sel[k]).length };
    patch["pickOptions." + idx + ".on"] = on;
    this.setData(patch);
    try { if (wx.vibrateShort) wx.vibrateShort({ type: "light" }); } catch (err) {}
  },

  closeBlankPicker() {
    this.setData({ pickOpen: false });
  },

  confirmBlankPick() {
    const scope = this.blankScope();
    const sel = this.data.pickSel || {};
    const keys = Object.keys(sel).filter((k) => sel[k]);
    if (!keys.length) {
      app.toast("请先点选至少一项");
      return;
    }
    const poem = this.data.poem || {};
    const sents = Array.isArray(poem.sentences) ? poem.sentences : [];
    if (scope === "pick_sent") {
      this.applyBlankSelection([], keys.map(Number), []);
      app.toast("已自选 " + keys.length + " 句");
      return;
    }
    if (scope === "pick_para") {
      const lines = {};
      keys.forEach((k) => (lines[k] = true));
      const idxs = sents.filter((s) => lines[String(Number(s.line) || 0)]).map((s) => Number(s.index));
      if (!idxs.length) return app.toast("所选段落里没有可挖的句子");
      this.applyBlankSelection([], idxs, []);
      app.toast("已选 " + keys.length + " 段，共 " + idxs.length + " 句");
      return;
    }
    if (scope === "pick_word") {
      const positions = [];
      const wordBlanks = [];
      keys.forEach((k) => {
        const parts = k.split("_");
        const start = Number(parts[1]);
        const len = Number(parts[2]) || 2;
        wordBlanks.push({ start: start, len: len });
        for (let i = 0; i < len; i++) positions.push(start + i);
      });
      wordBlanks.sort((a, b) => a.start - b.start);
      this.applyBlankSelection(positions, [], wordBlanks);
      app.toast("已自选 " + wordBlanks.length + " 个词（共 " + positions.length + " 字）");
      return;
    }
    const positions = keys.map((k) => Number(k.slice(2)));
    this.applyBlankSelection(positions, [], positions.map((p) => ({ start: p, len: 1 })));
    app.toast("已自选 " + positions.length + " 个字");
  },

  blankSecondsNow() {
    const running = this.data.blankRunState === "running" && this.blankRunStart;
    return (this.blankElapsed || 0) + (running ? Date.now() - this.blankRunStart : 0);
  },

  startBlankRun() {
    if (!this.data.poem || this.data.mode !== "blank") return;
    const hasChoice = (this.data.blanks || []).length || (this.data.sentenceBlanks || []).length;
    if (!hasChoice) {
      app.toast(this.blankScope() === "random" ? "正在准备挖空题目，请稍候" : "请先选择要挖空的范围");
      if (this.blankScope() === "random") this.loadBlanks();
      return;
    }
    this.clearBlankTimer();
    this.blankElapsed = 0;
    this.blankRunStart = Date.now();
    this.blankPauses = 0;
    this._skipBlankBlur = false;
    this._newAch = [];
    this.buildBlankSheet();
    this.setData({
      blankRunState: "running",
      blankSeconds: 0,
      blankTimeText: "00:00",
      blankPauses: 0,
      blankRemainText: "剩余暂停 3 次（点击答题区外自动暂停）",
      blankTip: "正在计时挖空，点击答题区外会自动暂停",
      blankFocus: true,
      stealth: true,
      result: null,
      resultView: null,
      seconds: 0,
      timeText: "00:00"
    }, () => this.startBlankTimer());
  },

  startBlankTimer() {
    this.clearBlankTimer();
    this.blankTimer = setInterval(() => {
      if (this.data.blankRunState !== "running") return;
      const sec = Math.floor(this.blankSecondsNow() / 1000);
      this.setData({ blankSeconds: sec, blankTimeText: this.clockText(sec) });
    }, 300);
  },

  onBlankFocus() {
    if (this._blankBlurTimer) {
      clearTimeout(this._blankBlurTimer);
      this._blankBlurTimer = null;
    }
    if (this.data.blankRunState !== "paused") return;
    this.blankRunStart = Date.now();
    const left = 3 - this.blankPauses;
    this.setData({
      blankRunState: "running",
      blankRemainText: left > 0 ? "剩余暂停 " + left + " 次（点击答题区外自动暂停）" : "暂停次数已用完（3/3）",
      blankTip: "正在计时挖空，点击答题区外会自动暂停"
    }, () => this.startBlankTimer());
  },

  onBlankBlur() {
    if (this._skipBlankBlur) return;
    if (this.data.blankRunState !== "running") return;
    if (this._blankBlurTimer) clearTimeout(this._blankBlurTimer);
    this._blankBlurTimer = setTimeout(() => {
      this._blankBlurTimer = null;
      if (this.data.blankRunState === "running") this.pauseBlankRun();
    }, 160);
  },

  pauseBlankRun() {
    if (this.data.blankRunState !== "running") return;
    if (this.blankPauses >= 3) {
      app.toast("3 次暂停机会已用完，计时继续");
      return;
    }
    this.blankElapsed = this.blankSecondsNow();
    this.blankRunStart = 0;
    this.blankPauses += 1;
    this.clearBlankTimer();
    const left = 3 - this.blankPauses;
    this.setData({
      blankRunState: "paused",
      blankPauses: this.blankPauses,
      blankSeconds: Math.floor(this.blankElapsed / 1000),
      blankTimeText: this.clockText(Math.floor(this.blankElapsed / 1000)),
      blankRemainText: left > 0 ? "剩余暂停 " + left + " 次（点击填空框继续）" : "暂停次数已用完（3/3）",
      blankTip: "已暂停，点击任意填空框继续计时",
      blankFocus: false
    });
    app.toast("已自动暂停挖空（剩余 " + left + " 次暂停机会）");
  },

  onBlankSubmitTouch() {
    this._skipBlankBlur = true;
    if (this._blankBlurTimer) {
      clearTimeout(this._blankBlurTimer);
      this._blankBlurTimer = null;
    }
    setTimeout(() => { this._skipBlankBlur = false; }, 600);
  },

  onSheetInput(e) {
    const key = String(e.currentTarget.dataset.key || "");
    const val = e.detail.value;
    const inp = (this.data.blankInputs || []).find((x) => x.key === key);
    if (!inp) return;
    const answers = Object.assign({}, this.data.answers || {});
    if (this.data.blankSheetMode === "sentence") {
      answers["s" + inp.key.slice(1)] = val;
    } else {
      const s = String(val || "");
      inp.positions.forEach((p, i) => { answers[p] = s.charAt(i) || ""; });
    }
    const patch = { answers: answers };
    patch["blankInputValues." + key] = val;
    this.setData(patch);
  },

  onBlankInput(e) {
    const pos = e.currentTarget.dataset.pos;
    const answers = this.data.answers;
    answers[pos] = e.detail.value;
    this.setData({ answers: answers });
  },

  onSentenceBlankInput(e) {
    const sidx = e.currentTarget.dataset.sidx;
    const answers = this.data.answers;
    answers["s" + sidx] = e.detail.value;
    this.setData({ answers: answers });
  },

  onBlankCountChange(e) {
    const idx = Number(e.detail.value);
    const count = (this.data.blankCountValues || [5, 8, 12, 16])[idx] || 8;
    this.setData({ blankCountIndex: idx, blankCount: count }, () => {
      if (this.blankScope() === "random") this.loadBlanks();
    });
  },

  onCharTap() {},

  submitBlank() {
    if (this.data.blankRunState === "idle") {
      app.toast("请先点击「开始挖空」");
      return;
    }
    const sentenceUnit = this.data.blankUnit === "sentence" || (this.data.sentenceBlanks || []).length > 0;
    const chosen = sentenceUnit ? this.data.sentenceBlanks : this.data.blanks;
    if (!chosen || !chosen.length) {
      app.toast("还没有挖空内容");
      return;
    }
    const answers = this.data.answers || {};
    const empty = chosen.some((x) => {
      if (sentenceUnit) return !String(answers["s" + x] || "").trim();
      if (this.data.blankSheetMode === "sentence") return !String(answers["s" + x] || "").trim();
      return !String(answers[x] || "").trim();
    });
    if (empty) {
      app.toast(sentenceUnit || this.data.blankSheetMode === "sentence" ? "还有句子没填" : "还有空没填");
      return;
    }
    const sec = Math.max(1, Math.round(this.blankSecondsNow() / 1000));
    this.clearBlankTimer();
    this.data.seconds = sec;
    this.setData({ blankRunState: "done", blankSeconds: sec, blankTimeText: this.clockText(sec), blankFocus: false });
    this.submitCheck("blank", "");
  },

  onTextInput(e) {
    this.setData({ textInput: e.detail.value });
  },

  /* ---------------- 语音背诵（微信同声传译插件，免费） ----------------
   计时规则：点击麦克风才开始计时；可随时暂停，继续后接着上次的用时累加；
   最多只能暂停 3 次；暂停时不再收音，继续时开启新一段识别并拼接到已有文本。 */
  clockText(sec) {
    const s = Math.max(0, Math.floor(sec || 0));
    return ("0" + Math.floor(s / 60)).slice(-2) + ":" + ("0" + (s % 60)).slice(-2);
  },

  elapsedNow() {
    const running = this.data.voiceState === "running" && this.runStart;
    return (this.elapsedMs || 0) + (running ? Date.now() - this.runStart : 0);
  },

  resetVoice() {
    this.clearTimer();
    this._activeSeq = (this._activeSeq || 0) + 1;
    if (this.isServerVoice()) {
      if (this._recording) {
        this._serverStopMode = "reset";
        try {
          this.serverRM.stop();
        } catch (e) {
          /* ignore */
        }
      }
      this._recording = false;
      this._serverStopMode = "";
      this._asrChain = Promise.resolve();
      this._liveSession = (this._liveSession || 0) + 1;
      this._liveParts = [];
      this._liveBusy = false;
    } else if (this.data.voiceState === "running") {
      this.ignoreStop = true;
      try { this.recorder && this.recorder.stop(); } catch (e) { /* ignore */ }
    }
    this.baseText = "";
    this.sessionText = "";
    this.elapsedMs = 0;
    this.runStart = 0;
    this.pausing = false;
    this.ignoreStop = false;
    this.setData({
      voiceState: "idle",
      listening: false,
      transcribing: false,
      pauses: 0,
      canPause: false,
      pauseText: "暂停计时",
      remainText: "剩余暂停 3 次",
      seconds: 0,
      timeText: "00:00",
      voiceText: "",
      stealth: false,
      audioUploading: false,
      uploadedName: ""
    });
  },

  /* ---------------- 默写计时（点击输入框外自动暂停，最多 3 次） ---------------- */
  clearWriteTimer() {
    if (this.writeTimer) {
      clearInterval(this.writeTimer);
      this.writeTimer = null;
    }
  },

  resetWrite() {
    this.clearWriteTimer();
    this.writeElapsed = 0;
    this.writeRunStart = 0;
    this.writePauses = 0;
    this.data.writeState = "idle";
  },

  writeElapsedNow() {
    const running = this.data.writeState === "running" && this.writeRunStart;
    return (this.writeElapsed || 0) + (running ? Date.now() - this.writeRunStart : 0);
  },

  startWrite() {
    if (!this.data.poem) return;
    this.clearWriteTimer();
    this.writeElapsed = 0;
    this.writeRunStart = Date.now();
    this.writePauses = 0;
    this._newAch = [];
    this.setData({
      writeState: "running",
      writeSeconds: 0,
      writeTimeText: "00:00",
      writePauses: 0,
      writeRemainText: "剩余暂停 3 次（离开输入框自动暂停）",
      writeNote: "正在计时默写，点击输入框以外会自动暂停",
      writeFocus: true,
      textInput: "",
      stealth: true,
      result: null,
      resultView: null,
      seconds: 0,
      timeText: "00:00"
    }, () => this.startWriteTimer());
  },

  startWriteTimer() {
    this.clearWriteTimer();
    this.writeTimer = setInterval(() => {
      if (this.data.writeState !== "running") return;
      const sec = Math.floor(this.writeElapsedNow() / 1000);
      this.setData({ writeSeconds: sec, writeTimeText: this.clockText(sec) });
    }, 300);
  },

  preSubmitBlur() {
    this._skipWriteBlur = true;
    setTimeout(() => { this._skipWriteBlur = false; }, 600);
  },

  onWriteBlur() {
    if (this._skipWriteBlur) return;
    // 电脑端模拟器没有软键盘，点「提交」时的失焦不应触发暂停/重渲染，否则会吞掉这次点击
    if (this._devtools) return;
    if (this.data.writeState !== "running" || this.data.resultView) return;
    if (this.writePauses >= 3) {
      app.toast("3 次暂停机会已用完，计时继续");
      return;
    }
    this.writeElapsed = this.writeElapsedNow();
    this.writeRunStart = 0;
    this.writePauses += 1;
    this.clearWriteTimer();
    const left = 3 - this.writePauses;
    const sec = Math.floor(this.writeElapsed / 1000);
    this.setData({
      writeState: "paused",
      writePauses: this.writePauses,
      writeSeconds: sec,
      writeTimeText: this.clockText(sec),
      writeRemainText: left > 0 ? "剩余暂停 " + left + " 次（点击输入框继续）" : "暂停次数已用完（3/3）",
      writeNote: "已暂停，点击输入框继续默写",
      writeFocus: false
    });
    app.toast("已自动暂停默写（剩余 " + left + " 次暂停机会）");
  },

  onWriteFocus() {
    if (this.data.writeState !== "paused") return;
    this.writeRunStart = Date.now();
    const left = 3 - this.writePauses;
    this.setData({
      writeState: "running",
      writeRemainText: left > 0 ? "剩余暂停 " + left + " 次（离开输入框自动暂停）" : "暂停次数已用完（3/3）",
      writeNote: "正在计时默写，点击输入框以外会自动暂停",
      writeFocus: true
    }, () => this.startWriteTimer());
  },

  chooseVoiceAudio() {
    if (this.data.audioUploading) return;
    if (this.data.voiceState === "running" || this.data.voiceState === "paused") {
      app.toast("请先提交或重来当前录音，再上传音频");
      return;
    }
    if (!wx.chooseMessageFile) {
      app.toast("当前微信版本不支持选择音频文件，请升级微信");
      return;
    }
    wx.chooseMessageFile({
      count: 1,
      type: "file",
      success: (res) => {
        const f = (res.tempFiles || [])[0];
        if (!f) return;
        if (f.size && f.size > 15 * 1024 * 1024) {
          app.toast("音频文件请不要超过 15MB");
          return;
        }
        this.setData({ audioUploading: true, uploadedName: "" });
        wx.showLoading({ title: "正在读取音频…", mask: true });
        wx.getFileSystemManager().readFile({
          filePath: f.path,
          encoding: "base64",
          success: (r) => {
            wx.showLoading({ title: "正在识别音频…", mask: true });
            api.post("/api/transcribe", { filename: f.name || "audio.wav", audio: r.data })
              .then((out) => {
                wx.hideLoading();
                const text = String((out && out.text) || "").trim();
                if (!text) throw new Error("没有识别到内容，请换个更清晰的音频");
                const dur = Number(out.duration || 0);
                const sec = Math.max(1, Math.round(dur));
                this.clearTimer();
                this.baseText = text;
                this.sessionText = "";
                this.elapsedMs = Math.round(dur * 1000);
                this.runStart = 0;
                this.data.seconds = sec;
                this.setData({
                  voiceState: "uploaded",
                  listening: false,
                  transcribing: false,
                  canPause: false,
                  pauseText: "音频已识别",
                  remainText: "音频用时 " + this.clockText(sec) + " · 可直接提交",
                  voiceText: text,
                  seconds: sec,
                  timeText: this.clockText(sec),
                  audioUploading: false,
                  uploadedName: f.name || "音频文件",
                  stealth: true,
                  result: null,
                  resultView: null
                });
                app.toast("音频识别完成，可直接提交");
              })
              .catch((err) => {
                wx.hideLoading();
                this.setData({ audioUploading: false });
                app.toast((err && err.message) || "音频识别失败，请重试");
              });
          },
          fail: () => {
            wx.hideLoading();
            this.setData({ audioUploading: false });
            app.toast("读取音频文件失败，请重试");
          }
        });
      },
      fail: (err) => {
        const msg = (err && err.errMsg) || "";
        if (/cancel/i.test(msg)) app.toast("已取消选择音频");
        else app.toast("未能打开文件选择，请重试");
      }
    });
  },

  startTimer() {
    this.clearTimer();
    this.timer = setInterval(() => {
      const ms = this.elapsedNow();
      const sec = Math.floor(ms / 1000);
      this.setData({ seconds: sec, timeText: this.clockText(sec) });
      // 9 秒没有新的识别文字，自动给 1 级小提示（开发者工具模拟器同样生效）
      if (
        this.data.voiceState === "running" &&
        !this.data.hintLevel &&
        !this._autoHintShown &&
        Date.now() - (this._lastVoiceProgressAt || 0) > 9000
      ) {
        this._autoHintShown = true;
        this.nextHint();
      }
      if (this.data.voiceState === "running" && ms >= 180000) {
        app.toast("已达到 3 分钟上限，自动提交");
        if (this.isServerVoice()) {
          this.finishAndSubmitServer();
        } else {
          this.finishVoice();
          if ((this.baseText || "").trim().length >= 2) this.submitCheck("voice", this.baseText.trim());
        }
      }
    }, 300);
  },

  startVoice() {
    this._activeSeq = (this._activeSeq || 0) + 1;
    this.baseText = "";
    this.sessionText = "";
    this.elapsedMs = 0;
    this.pauses = 0;
    this.pausing = false;
    this.ignoreStop = false;
    this.runStart = Date.now();
    this._autoHintShown = false;
    this._lastVoiceProgressAt = Date.now();
    const idleWave = [];
    for (let i = 0; i < 16; i++) idleWave.push(0.12);
    this.setData({
      voiceState: "running",
      listening: true,
      transcribing: false,
      pauses: 0,
      canPause: true,
      pauseText: "暂停一下",
      remainText: "剩余暂停 3 次（最多 3 次）",
      seconds: 0,
      timeText: "00:00",
      voiceText: "",
      voiceTip: "",
      waveBars: idleWave,
      result: null,
      resultView: null,
      stealth: true,
      uploadedName: "",
      audioUploading: false
    });
    this.startTimer();
    try {
      if (this.isServerVoice()) this.startServerRecord();
      else this.recorder.start({ duration: 60000, lang: "zh_CN" });
    } catch (e) {
      this.clearTimer();
      this._recording = false;
      this.setData({ voiceState: "idle", listening: false, canPause: false, stealth: false });
      app.toast("麦克风启动失败，请检查录音授权");
    }
  },

  resumeVoice() {
    if (this.data.voiceState !== "paused") return;
    this.runStart = Date.now();
    this.sessionText = "";
    this.ignoreStop = false;
    this.pausing = false;
    const left = 3 - this.data.pauses;
    this.setData({
      voiceState: "running",
      listening: true,
      transcribing: false,
      canPause: left > 0,
      pauseText: left > 0 ? "暂停一下" : "暂停次数已用完",
      remainText: left > 0 ? "剩余暂停 " + left + " 次（最多 3 次）" : "暂停次数已用完（3/3）",
      result: null,
      resultView: null
    });
    this.startTimer();
    try {
      if (this.isServerVoice()) this.startServerRecord();
      else this.recorder.start({ duration: 60000, lang: "zh_CN" });
    } catch (e) {
      this.clearTimer();
      this.runStart = 0;
      this._recording = false;
      this.setData({ voiceState: "paused", listening: false, pauseText: "继续背诵" });
      app.toast("麦克风启动失败，请检查录音授权");
    }
  },

  pauseVoice() {
    if (this.data.voiceState !== "running") return;
    if (this.data.pauses >= 3) {
      app.toast("最多只能暂停 3 次哦，坚持一下！");
      return;
    }
    this.elapsedMs = this.elapsedNow();
    this.runStart = 0;
    if (!this.isServerVoice()) {
      this.baseText = (this.baseText || "") + (this.sessionText || "");
      this.sessionText = "";
    }
    const pauses = this.data.pauses + 1;
    const left = 3 - pauses;
    this.clearTimer();
    this.pausing = true;
    const sec = Math.floor(this.elapsedMs / 1000);
    this.setData({
      voiceState: "paused",
      listening: false,
      pauses: pauses,
      canPause: false,
      pauseText: "继续背诵",
      remainText: left > 0 ? "剩余暂停 " + left + " 次（最多 3 次）" : "暂停次数已用完（3/3）",
      seconds: sec,
      timeText: this.clockText(sec),
      voiceText: this.baseText
    });
    if (this.isServerVoice()) {
      if (this._recording) {
        this._serverStopMode = "pause";
        try {
          this.serverRM.stop();
        } catch (e) {
          this._recording = false;
        }
      }
      return;
    }
    try { this.recorder.stop(); } catch (e) { this.pausing = false; }
  },

  ensureRecordPermission() {
    if (typeof wx.getSetting !== "function") return Promise.resolve(true);
    return new Promise((resolve) => {
      wx.getSetting({
        success: (res) => {
          const setting = (res && res.authSetting) || {};
          if (setting["scope.record"] === false) {
            wx.showModal({
              title: "需要麦克风权限",
              content: "语音背诵需要使用麦克风实时转写，请在设置中允许录音。",
              confirmText: "去设置",
              success: (r) => {
                if (r.confirm && typeof wx.openSetting === "function") {
                  wx.openSetting({
                    success: (s) => resolve(!!(s && s.authSetting && s.authSetting["scope.record"])),
                    fail: () => resolve(false)
                  });
                } else {
                  resolve(false);
                }
              },
              fail: () => resolve(false)
            });
            return;
          }
          if (typeof wx.authorize === "function" && setting["scope.record"] !== true) {
            wx.authorize({
              scope: "scope.record",
              success: () => resolve(true),
              fail: () => {
                app.toast("没有麦克风权限，无法语音背诵");
                resolve(false);
              }
            });
            return;
          }
          resolve(true);
        },
        fail: () => resolve(true)
      });
    });
  },

  toggleRecord() {
    if (!this.data.asrReady || !this.voiceEngine) {
      wx.showModal({
        title: "语音识别未就绪",
        content:
          "没有检测到可用的语音识别服务。请确认电脑后端 app.py 正在运行，且 runtime/ 运行库与 models/paraformer-zh-small 模型文件存在（可执行 scripts/fetch_asr_model.py 重新下载）；现在可以先用「默写」「挖空」练习。",
        showCancel: false
      });
      return;
    }
    if (this.data.voiceState === "running") { this.pauseVoice(); return; }
    if (this.data.voiceState === "paused") { this.resumeVoice(); return; }
    if (typeof wx.getSetting !== "function") {
      this.startVoice();
      return;
    }
    this.ensureRecordPermission().then((ok) => {
      if (ok) this.startVoice();
    });
  },

  onPauseTap() {
    if (this.data.voiceState === "running") this.pauseVoice();
    else if (this.data.voiceState === "paused") this.resumeVoice();
  },

  clearTimer() {
    if (this.timer) {
      clearInterval(this.timer);
      this.timer = null;
    }
  },

  /* ---------------- 后端语音识别（sherpa-onnx 本地离线模型，按需调用） ---------------- */
  startServerRecord() {
    this._recording = true;
    this._liveParts = [];
    this._liveSession = (this._liveSession || 0) + 1;
    this._liveBusy = false;
    this._lastLiveAt = 0;
    this._lastVoiceProgressAt = Date.now();
    const wave = [];
    for (let i = 0; i < 16; i++) wave.push(0.12);
    this.setData({ waveBars: wave });
    // 统一用 PCM：真机所有机型都能稳定触发 onFrameRecorded，后端补 WAV 头再送本地 sherpa-onnx 识别
    if (this._devtools) {
      // 电脑端（微信开发者工具）模拟器不会回调 onFrameRecorded，改为录成 mp3 文件，停下后整段送 /api/transcribe
      this.setData({ voiceTip: "电脑端模拟器：正在录音，说完点「提交」会自动整段识别" });
      this.serverRM.start({
        duration: 60000,
        sampleRate: 16000,
        numberOfChannels: 1,
        encodeBitRate: 64000,
        format: "mp3"
      });
      return;
    }
    this.serverRM.start({
      duration: 60000,
      sampleRate: 16000,
      numberOfChannels: 1,
      encodeBitRate: 48000,
      format: "PCM",
      frameSize: 8
    });
  },

  // 真机录音时按帧回调：边背边把当前已录的音频送去识别，实时刷新文字气泡和声波
  onServerFrame(res) {
    if (!this._recording || !res || !res.frameBuffer) return;
    try {
      this._liveParts.push(res.frameBuffer);
    } catch (e) {
      return;
    }
    // 用 PCM 帧计算实时音量，驱动声波条
    try {
      const bytes = new Uint8Array(res.frameBuffer);
      let sum = 0, n = 0;
      for (let i = 0; i + 1 < bytes.length; i += 2) {
        let val = bytes[i] | (bytes[i + 1] << 8);
        if (val >= 32768) val -= 65536;
        sum += val * val;
        n += 1;
      }
      const rms = n ? Math.sqrt(sum / n) / 32768 : 0;
      const level = Math.min(1, Math.max(0.08, rms * 10));
      const nowWave = Date.now();
      if (!this._lastWaveAt || nowWave - this._lastWaveAt > 90) {
        this._lastWaveAt = nowWave;
        const bars = (this.data.waveBars || []).slice();
        while (bars.length < 16) bars.push(0.12);
        bars.shift();
        bars.push(level);
        this.setData({ waveBars: bars.slice(-16) });
      }
    } catch (e) {
      /* ignore */
    }
    const now = Date.now();
    const elapsed = this.elapsedNow();
    if (this._liveBusy || elapsed < 900 || now - (this._lastLiveAt || 0) < 1500) return;
    this._lastLiveAt = now;
    let total = 0;
    for (let i = 0; i < this._liveParts.length; i++) {
      total += this._liveParts[i].byteLength || this._liveParts[i].length || 0;
    }
    if (total < 12000 || total > 1900000) return;
    const session = this._liveSession;
    const seq = this._activeSeq;
    let b64 = "";
    try {
      const merged = new Uint8Array(total);
      let off = 0;
      this._liveParts.forEach((p) => {
        const u = new Uint8Array(p);
        merged.set(u, off);
        off += u.length;
      });
      if (typeof wx.arrayBufferToBase64 === "function") {
        b64 = wx.arrayBufferToBase64(merged.buffer);
      } else if (typeof Buffer !== "undefined") {
        b64 = Buffer.from(merged.buffer).toString("base64");
      }
    } catch (e) {
      b64 = "";
    }
    if (!b64) return;
    this._liveBusy = true;
    api
      .post("/api/asr", { audio: b64, format: "pcm", rate: 16000 }, 12000)
      .then((r) => {
        if (session !== this._liveSession || seq !== this._activeSeq) return;
        const text = String((r && r.text) || "").trim();
        if (text && this.data.voiceState === "running") {
          this.sessionText = text;
          this._lastVoiceProgressAt = Date.now();
          this.setData({ voiceText: (this.baseText || "") + text, voiceTip: "" });
        }
      })
      .catch((err) => {
        if (session === this._liveSession && seq === this._activeSeq) {
          this.setData({ voiceTip: "语音识别：" + ((err && err.message) || "请稍后重试") });
        }
      })
      .then(() => {
        if (session === this._liveSession) this._liveBusy = false;
      });
  },

  recognizeServerAudio(filePath) {
    return new Promise((resolve) => {
      try {
        wx.getFileSystemManager().readFile({
          filePath: filePath,
          encoding: "base64",
          success: (r) => {
            const b64 = String((r && r.data) || "");
            if (!b64) {
              resolve({ text: "", error: "录音为空" });
              return;
            }
            api
              .post("/api/asr", { audio: b64, format: "pcm", rate: 16000 }, 45000)
              .then((res) => resolve({ text: (res && res.text) || "", error: "" }))
              .catch((err) => resolve({ text: "", error: (err && err.message) || "识别失败" }));
          },
          fail: () => resolve({ text: "", error: "读取录音失败" })
        });
      } catch (e) {
        resolve({ text: "", error: "读取录音失败" });
      }
    });
  },

  recognizeServerFile(filePath) {
    return new Promise((resolve) => {
      try {
        const m = /\.([a-z0-9]+)(\?|$)/i.exec(String(filePath || ""));
        const ext = m ? String(m[1]).toLowerCase() : "mp3";
        const filename = "rec-" + Date.now() + "." + (/^(mp3|wav|m4a|aac|ogg|flac|amr|opus|wma|mp4)$/.test(ext) ? ext : "mp3");
        wx.getFileSystemManager().readFile({
          filePath: filePath,
          encoding: "base64",
          success: (r) => {
            const b64 = String((r && r.data) || "");
            if (!b64) {
              resolve({ text: "", error: "录音为空，没录到声音" });
              return;
            }
            api
              .post("/api/transcribe", { filename: filename, audio: b64 }, 90000)
              .then((res) => resolve({ text: (res && res.text) || "", error: "" }))
              .catch((err) => resolve({ text: "", error: (err && err.message) || "识别失败" }));
          },
          fail: () => resolve({ text: "", error: "读取录音失败" })
        });
      } catch (e) {
        resolve({ text: "", error: "读取录音失败" });
      }
    });
  },

  onServerStop(res) {
    this._recording = false;
    this._liveSession = (this._liveSession || 0) + 1;
    this._liveParts = [];
    this._liveBusy = false;
    const mode = this._serverStopMode || "";
    this._serverStopMode = "";
    const seq = this._activeSeq;
    const file = res && res.tempFilePath;
    if (!file) {
      if (mode === "submit") this.finishServerSubmit(seq);
      return;
    }
    this._asrChain = (this._asrChain || Promise.resolve()).then(() =>
      this.processServerAudio(file, seq, mode, this._devtools)
    );
  },

  processServerAudio(file, seq, mode, asFile) {
    const rec = asFile ? this.recognizeServerFile(file) : this.recognizeServerAudio(file);
    return rec.then((r) => {
      if (seq !== this._activeSeq) return; // 已切换诗文或重来，丢弃旧录音
      const text = String(r.text || "").trim();
      if (text) {
        this.baseText = (this.baseText || "") + text;
        this.sessionText = "";
        this.setData({ voiceText: this.baseText });
      } else if (r.error && mode !== "reset") {
        app.toast("语音识别：" + r.error);
      }
      if (mode === "reset") return;
      if (mode === "submit") {
        this.finishServerSubmit(seq);
        return;
      }
      if (mode === "pause") return; // 暂停时已经停止收音，转写结果回填后等用户继续
      if (this.data.voiceState === "running") {
        if (this.elapsedNow() >= 180000) {
          this.finishAndSubmitServer();
          return;
        }
        try {
          this.startServerRecord();
        } catch (e) {
          this.onServerError(e);
        }
      }
    });
  },

  finishAndSubmitServer() {
    if (this.data.voiceState !== "running") return;
    const seq = this._activeSeq;
    this.elapsedMs = this.elapsedNow();
    this.runStart = 0;
    this.clearTimer();
    const sec = Math.max(1, Math.round((this.elapsedMs || 0) / 1000));
    this.data.seconds = sec;
    this.setData({
      voiceState: "done",
      listening: false,
      canPause: false,
      pauseText: "计时已暂停",
      transcribing: true,
      seconds: sec,
      timeText: this.clockText(sec)
    });
    if (this._recording) {
      this._serverStopMode = "submit";
      try {
        this.serverRM.stop();
      } catch (e) {
        this._recording = false;
        this.finishServerSubmit(seq);
      }
    } else {
      // 可能刚满 60 秒自然停下，正在转写上一段，等队列完成再判分
      Promise.resolve(this._asrChain).then(() => this.finishServerSubmit(seq));
    }
  },

  finishServerSubmit(seq) {
    if (seq !== undefined && seq !== this._activeSeq) return;
    const text = String(this.baseText || this.data.voiceText || "").trim();
    if (!text) {
      this.setData({
        voiceState: "idle",
        listening: false,
        canPause: false,
        transcribing: false,
        pauseText: "暂停计时",
        voiceText: ""
      });
      app.toast("没听清，再说一次吧");
      return;
    }
    this.setData({ transcribing: false, voiceText: text });
    this.submitCheck("voice", text);
  },

  onServerError(err) {
    this._recording = false;
    this.clearTimer();
    this.runStart = 0;
    const idleWave = [];
    for (let i = 0; i < 16; i++) idleWave.push(0.12);
    this.setData({
      voiceState: "idle",
      listening: false,
      canPause: false,
      transcribing: false,
      pauseText: "暂停计时",
      waveBars: idleWave,
      voiceTip: "录音没有启动：请确认已允许麦克风权限，且不是被其他应用占用"
    });
    app.toast("录音失败，请确认已允许麦克风权限后重试");
  },

  handleRecordStop(res) {
    const chunk = String((res && res.result) || this.sessionText || "").trim();
    if (this.pausing) { this.pausing = false; return; } // 暂停触发的 onStop，不算结束
    if (this.ignoreStop) { this.ignoreStop = false; return; } // 提交 / 重置触发的 onStop
    if (this.data.voiceState !== "running") return;
    // 插件单次最长 60 秒：到点自动停下时，无缝续听下一段，计时不中断
    this.elapsedMs = this.elapsedNow();
    this.baseText = (this.baseText || "") + chunk;
    this.sessionText = "";
    if (this.elapsedMs >= 180000) {
      this.finishVoice();
      if ((this.baseText || "").trim().length >= 2) this.submitCheck("voice", this.baseText.trim());
      return;
    }
    this.runStart = Date.now();
    try {
      this.recorder.start({ duration: 60000, lang: "zh_CN" });
    } catch (e) {
      this.pauseVoice();
    }
  },

  finishVoice() {
    const wasActive = this.data.voiceState === "running";
    if (wasActive) {
      this.elapsedMs = this.elapsedNow();
      this.runStart = 0;
      this.baseText = (this.baseText || "") + (this.sessionText || "");
      this.sessionText = "";
    } else if (this.data.voiceState === "paused") {
      this.baseText = this.baseText || this.data.voiceText || "";
    }
    this.clearTimer();
    if (wasActive) {
      this.ignoreStop = true;
      try { this.recorder.stop(); } catch (e) { this.ignoreStop = false; }
    }
    const sec = Math.max(1, Math.round((this.elapsedMs || 0) / 1000));
    const data = {
      voiceState: "done",
      listening: false,
      canPause: false,
      pauseText: "计时已暂停",
      seconds: sec,
      timeText: this.clockText(sec),
      voiceText: this.baseText || this.data.voiceText || ""
    };
    this.data.seconds = sec;
    this.setData(data);
    return data;
  },

  submitVoice() {
    if (this.isServerVoice()) {
      const state = this.data.voiceState;
      if (state === "running") {
        this.finishAndSubmitServer();
        return;
      }
      if (state === "paused") {
        const seq = this._activeSeq;
        this.runStart = 0;
        this.clearTimer();
        const sec = Math.max(1, Math.round((this.elapsedMs || 0) / 1000));
        this.data.seconds = sec;
        this.setData({
          voiceState: "done",
          listening: false,
          canPause: false,
          pauseText: "计时已暂停",
          transcribing: true,
          seconds: sec,
          timeText: this.clockText(sec)
        });
        Promise.resolve(this._asrChain).then(() => this.finishServerSubmit(seq));
        return;
      }
      if (state === "done") {
        this.finishServerSubmit();
        return;
      }
      const idleText = ((this.baseText || "") + (this.sessionText || "") || this.data.voiceText || "").trim();
      if (!idleText) {
        app.toast("先录一段背诵");
        return;
      }
      this.submitCheck("voice", idleText);
      return;
    }
    const text = ((this.baseText || "") + (this.sessionText || "") || this.data.voiceText || "").trim();
    if (!text) {
      app.toast("先录一段背诵");
      return;
    }
    this.finishVoice();
    this.submitCheck("voice", text);
  },

  addToPlan() {
    const poem = this.data.poem;
    if (!poem) return;
    if (this.data.planBusy) return;
    this.setData({ planBusy: true });
    api
      .get("/api/plans")
      .then((res) => {
        const plans = (res && res.items) || [];
        if (!plans.length) {
          wx.showModal({
            title: "还没有背诵计划",
            content: "先到「我的」页新建一个计划，之后再点这里就能一键加入。",
            confirmText: "去新建",
            success: (r) => {
              if (r.confirm) wx.switchTab({ url: "/pages/mine/mine" });
            }
          });
          return;
        }
        const list = plans.slice(0, 6);
        wx.showActionSheet({
          itemList: list.map((p) => (p.title || "未命名计划") + (p.done ? "（已完成）" : "")),
          success: (r) => {
            const pl = list[r.tapIndex];
            if (!pl) return;
            api
              .post("/api/plans/poems", { plan_id: pl.id, action: "add", poem_ids: [poem.id] })
              .then(() => app.toast("已加入计划「" + (pl.title || "未命名") + "」"))
              .catch((err) => app.toast((err && err.message) || "加入计划失败"));
          }
        });
      })
      .catch((err) => app.toast((err && err.message) || "加载计划失败"))
      .then(() => this.setData({ planBusy: false }));
  },

  toggleFav() {
    const poem = this.data.poem;
    if (!poem) return;
    api
      .post("/api/favorites", { poem_id: poem.id, action: "toggle" })
      .then((res) => {
        const fav = !!res.favorite;
        this.setData({ fav: fav });
        try { if (wx.vibrateShort) wx.vibrateShort({ type: fav ? "medium" : "light" }); } catch (e) {}
        app.refreshProfile().catch(() => {});
        app.toast(fav ? "已收藏" : "已取消收藏");
      })
      .catch((err) => app.toast(err.message));
  },

  submitManual() {
    if (this.data.mode === "blank") {
      this.submitBlank();
      return;
    }
    if (this.data.submitting) {
      app.toast("上一次判分还没返回，请稍等两秒");
      return;
    }
    const text = (this.data.textInput || "").trim();
    if (!text) {
      app.toast("先写下你记得的内容");
      return;
    }
    if (this.data.writeState === "idle") {
      app.toast("请先点击「开始默写」，写完再点提交");
      return;
    }
    const sec = Math.max(1, Math.round(this.writeElapsedNow() / 1000));
    this.clearWriteTimer();
    this.data.seconds = sec;
    this.data.writeState = "done";
    this.setData({ writeState: "done", writeSeconds: sec, writeTimeText: this.clockText(sec), writeFocus: false });
    this.submitCheck("text", text);
  },

  submitCheck(mode, text) {
    if (this.data.submitting || !this.data.poem) return;
    this.setData({ submitting: true });
    wx.showLoading({ title: "正在判分…", mask: true });
    if (this._submitGuard) clearTimeout(this._submitGuard);
    // 兜底：网络卡住时按钮不能一直灰着，25 秒后自动解锁并提示
    this._submitGuard = setTimeout(() => {
      this._submitGuard = null;
      if (!this.data.submitting) return;
      this.setData({ submitting: false });
      wx.hideLoading();
      app.toast("判分超时：确认电脑端 app.py 还在运行，再试一次");
    }, 25000);
    const payload = {
      poem_id: this.data.poem.id,
      mode: mode,
      seconds: this.data.seconds
    };
    if (mode === "blank") {
      if (this.data.blankSheetMode === "sentence" || (this.data.sentenceBlanks || []).length) {
        payload.unit = "sentence";
        payload.sentence_indices = this.data.sentenceBlanks.slice();
        payload.answers = this.data.answers;
      } else {
        payload.unit = "char";
        payload.positions = this.data.blanks;
        payload.answers = this.data.answers;
      }
    } else {
      payload.text = text;
    }
    api
      .post("/api/check", payload)
      .then((res) => {
        if (this._submitGuard) clearTimeout(this._submitGuard);
        this._submitGuard = null;
        wx.hideLoading();
        this.setData({ submitting: false });
        this._newAch = res.new_achievements || [];
        if (this._newAch.length) {
          app.toast("解锁成就：" + this._newAch.map((a) => a.name).join("、"));
        }
        const result = res.result || res;
        if (result.mode === "text" && res.result && res.result.seconds != null) {
          this.data.seconds = res.result.seconds;
        }
        this.showResult(result);
      })
      .catch((err) => {
        if (this._submitGuard) clearTimeout(this._submitGuard);
        this._submitGuard = null;
        wx.hideLoading();
        this.setData({ submitting: false });
        app.toast((err && err.message) || "提交失败，请重试");
      });
  },

  showResult(res) {
    const errors = res.errors || [];
    const pick = (type) =>
      errors
        .filter((e) => e.type === type)
        .map((e) => (e.orig || "?") + (e.got ? "→" + e.got : ""))
        .slice(0, 8);
    const acc = Math.round((res.accuracy || 0) * 100);
    const weightGroups = ["重点", "难点", "易错点"]
      .filter((k) => res.weights && res.weights.groups && res.weights.groups[k] && res.weights.groups[k].total)
      .map((k) => {
        const g = res.weights.groups[k];
        return { label: k, text: g.ok + "/" + g.total, ok: g.ok === g.total };
      });
    const wrong = pick("wrong");
    const missing = pick("missing");
    const extra = pick("extra");
    const errGroups = [];
    const sentUnit = res.unit === "sentence";
    if (wrong.length) errGroups.push({ label: sentUnit ? "错句" : "错字", cls: "bad", items: wrong });
    if (missing.length) errGroups.push({ label: sentUnit ? "漏句" : "漏字", cls: "warn", items: missing });
    if (extra.length) errGroups.push({ label: sentUnit ? "多句" : "多字", cls: "plain", items: extra });
    const homophones = (res.homophones || []).slice(0, 6).map((h) => {
      if (typeof h === "string") return h;
      return (h.orig || "") + (h.got ? "≈" + h.got : "");
    });
    const seenTips = {};
    const tips = (res.tips || [])
      .map((t) => String(t || "").trim())
      .filter((t) => {
        if (!t || seenTips[t]) return false;
        seenTips[t] = true;
        return true;
      })
      .slice(0, 3);
    const perfect = res.score >= 95;
    const view = {
      score: res.score,
      perfect: perfect,
      grade: perfect ? "字字不差" : (res.score >= 85 ? "渐入佳境" : (res.score >= 70 ? "粗具风骨" : "再读几遍")),
      stars: star(res.score),
      stamp: perfect ? "出口成章" : "",
      accuracyText: acc + "%",
      ringStyle: "background: conic-gradient(#7c5cff 0%, #f43f5e " + acc + "%, #efe9ff " + acc + "%, #efe9ff 100%);",
      weightGroups: weightGroups,
      showTime: res.mode === "voice" || res.mode === "text" || res.mode === "blank",
      timeText: fmtTime(res.seconds != null ? res.seconds : this.data.seconds),
      newAch: (this._newAch || []).slice(),
      comment: res.comment || "",
      errGroups: errGroups,
      homophones: homophones,
      tips: tips,
      correct: res.correct,
      total: res.total,
      unit: res.unit || "char"
    };
    this.clearWriteTimer();
    this.clearBlankTimer();
    const donePatch = { result: res, resultView: view, stealth: false, writeFocus: false, blankFocus: false };
    if (res.mode === "blank") donePatch.blankRunState = "done";
    this.setData(donePatch);
    try { if (wx.vibrateShort) wx.vibrateShort({ type: perfect ? "medium" : "light" }); } catch (e) {}
    wx.pageScrollTo({ scrollTop: 99999, duration: 250 });
  },

  retry() {
    this.resetVoice();
    this.resetWrite();
    this.resetBlankRun();
    this.clearHintTimer();
    this._newAch = [];
    this.setData({
      result: null,
      resultView: null,
      voiceText: "",
      textInput: "",
      answers: {},
      hintLevel: 0,
      hintText: "",
      hintShown: false,
      seconds: 0,
      timeText: "00:00",
      stealth: false,
      writeState: "idle",
      writeSeconds: 0,
      writeTimeText: "00:00",
      writePauses: 0,
      writeRemainText: "剩余暂停 3 次",
      writeNote: "",
      writeFocus: false,
      audioUploading: false,
      uploadedName: ""
    });
    if (this.data.mode === "blank") this.loadBlanks();
    else this.render();
  },

  /* ---------------- 诗单（可随机 / 顺序 / 逆序切换） ---------------- */
  queueStorageKey() { return "poemQueueV1"; },

  initQueue() {
    let saved = null;
    try { saved = wx.getStorageSync(this.queueStorageKey()); } catch (e) {}
    if (saved && Array.isArray(saved.list)) {
      const mode = ["random", "asc", "desc"].indexOf(saved.mode) >= 0 ? saved.mode : "random";
      const q = saved.list;
      const curId = this.data.poem ? this.data.poem.id : 0;
      const curIdx = q.findIndex((p) => p.id === curId);
      this._queueFromStorage = true;
      this.setData({
        queue: q,
        queueMode: mode,
        queueIndex: q.length
          ? (curIdx >= 0 ? curIdx : Math.max(0, Math.min(q.length - 1, Number(saved.index) || 0)))
          : 0,
        queueHas: curIdx >= 0
      });
    }
  },

  reloadQueueFromStorage() {
    let saved = null;
    try { saved = wx.getStorageSync(this.queueStorageKey()); } catch (e) {}
    if (!saved || !Array.isArray(saved.list)) return;
    const q = saved.list;
    const mode = ["random", "asc", "desc"].indexOf(saved.mode) >= 0 ? saved.mode : "random";
    const curId = this.data.poem ? this.data.poem.id : 0;
    const curIdx = q.findIndex((p) => p.id === curId);
    const idx = curIdx >= 0
      ? curIdx
      : Math.max(0, Math.min(Math.max(0, q.length - 1), Number(saved.index) || 0));
    this._queueFromStorage = true;
    this.setData({ queue: q, queueMode: mode, queueIndex: idx, queueHas: curIdx >= 0 });
  },

  ensureQueue(boot) {
    if (this._queueFromStorage) return;
    if ((this.data.queue || []).length) return;
    const featured = ((boot && boot.featured) || []).slice(0, 60).map((p) => ({
      id: p.id, title: p.title, author: p.author || "佚名", dynasty: p.dynasty || ""
    }));
    if (!featured.length) return;
    this._queueFromStorage = true;
    this.setData({ queue: featured, queueMode: "random", queueIndex: 0 });
    this.saveQueue();
  },

  saveQueue() {
    try {
      wx.setStorageSync(this.queueStorageKey(), {
        list: this.data.queue || [],
        mode: this.data.queueMode || "random",
        index: this.data.queueIndex || 0,
        inited: true
      });
    } catch (e) {}
  },

  syncQueueWithPoem(poem) {
    if (!poem || !poem.id) return;
    let q = (this.data.queue || []).slice();
    if (!q.length && !this._queueFromStorage && this._boot) {
      this.ensureQueue(this._boot);
      q = (this.data.queue || []).slice();
    }
    const idx = q.findIndex((p) => p.id === poem.id);
    if (idx < 0) {
      // 不在诗单里时不再自动塞进去，保留「加入诗单」入口与按筛选移出的结果
      this.setData({ queueHas: false });
      return;
    }
    this.setData({ queueIndex: idx, queueHas: true });
    this.saveQueue();
  },

  openQueue() {
    const cur = this.data.poem;
    const has = !!(cur && (this.data.queue || []).some((p) => p.id === cur.id));
    this.setData({ showQueue: true, queueHas: has });
    try { if (wx.vibrateShort) wx.vibrateShort({ type: "light" }); } catch (e) {}
  },

  closeQueue() { this.setData({ showQueue: false }); },

  toggleQueueAdd() {
    const p = this.data.poem;
    if (!p) return;
    let q = (this.data.queue || []).slice();
    const i = q.findIndex((x) => x.id === p.id);
    if (i >= 0) {
      if (q.length <= 1) return app.toast("诗单至少保留一首");
      q.splice(i, 1);
      const cur = q.findIndex((x) => x.id === p.id);
      this.setData({ queue: q, queueHas: false, queueIndex: Math.min(this.data.queueIndex, q.length - 1) });
      app.toast("已从诗单移出");
    } else {
      q.push({ id: p.id, title: p.title, author: p.author || "佚名", dynasty: p.dynasty || "" });
      this.setData({ queue: q, queueHas: true, queueIndex: q.length - 1 });
      app.toast("已加入诗单");
    }
    this.saveQueue();
  },

  _shuffle(list) {
    const arr = list.slice();
    for (let i = arr.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      const t = arr[i]; arr[i] = arr[j]; arr[j] = t;
    }
    return arr;
  },

  setQueueMode(e) {
    const mode = (e.currentTarget.dataset || {}).mode;
    if (["random", "asc", "desc"].indexOf(mode) < 0) return;
    const curId = this.data.poem ? this.data.poem.id : 0;
    let q = (this.data.queue || []).slice();
    if (mode === "asc") q.sort((a, b) => Number(a.id) - Number(b.id));
    else if (mode === "desc") q.sort((a, b) => Number(b.id) - Number(a.id));
    else q = this._shuffle(q);
    const idx = Math.max(0, q.findIndex((p) => p.id === curId));
    this.setData({ queue: q, queueMode: mode, queueIndex: idx });
    this.saveQueue();
    app.toast(mode === "random" ? "已随机打乱诗单" : mode === "asc" ? "已按编号正序排列" : "已按编号逆序排列");
    try { if (wx.vibrateShort) wx.vibrateShort({ type: "light" }); } catch (err) {}
  },

  shuffleQueue() { this.setQueueMode({ currentTarget: { dataset: { mode: "random" } } }); },

  queuePrev() { this._queueMove(-1); },

  queueNext() { this._queueMove(1); },

  _queueMove(dir) {
    const q = this.data.queue || [];
    if (q.length <= 1) return app.toast("诗单里只有这一首，先去诗库多加几首吧");
    const mode = this.data.queueMode || "random";
    let cur = q.findIndex((p) => p.id === (this.data.poem || {}).id);
    if (cur < 0) cur = Math.max(0, Math.min(q.length - 1, this.data.queueIndex || 0));
    let next;
    if (mode === "random") {
      next = cur;
      while (next === cur) next = Math.floor(Math.random() * q.length);
    } else if (mode === "asc") {
      next = (cur + dir + q.length) % q.length;
    } else {
      next = (cur - dir + q.length) % q.length;
    }
    this._goQueueIndex(next);
  },

  jumpQueue(e) {
    const idx = Number((e.currentTarget.dataset || {}).index);
    if (!isFinite(idx) || idx < 0) return;
    this._goQueueIndex(idx);
  },

  _goQueueIndex(idx) {
    const q = this.data.queue || [];
    const item = q[idx];
    if (!item) return;
    this.setData({ showQueue: false, queueIndex: idx });
    this.saveQueue();
    this.loadPoem(item.id).then((ok) => {
      if (ok) {
        wx.pageScrollTo({ scrollTop: 0, duration: 200 });
        app.toast("已换到《" + item.title + "》");
      }
    });
  },

  removeFromQueue(e) {
    const idx = Number((e.currentTarget.dataset || {}).index);
    const q = (this.data.queue || []).slice();
    if (!isFinite(idx) || idx < 0 || idx >= q.length) return;
    if (q.length <= 1) return app.toast("诗单至少保留一首");
    const removed = q.splice(idx, 1)[0];
    const curId = this.data.poem ? this.data.poem.id : 0;
    const curIdx = q.findIndex((p) => p.id === curId);
    this.setData({ queue: q, queueIndex: curIdx >= 0 ? curIdx : 0, queueHas: curIdx >= 0 });
    this.saveQueue();
    app.toast("已移出《" + removed.title + "》");
  },

  nextPoem() {
    const cur = this.data.poem ? this.data.poem.id : 0;
    this.stopTts();
    // 优先在「我的诗单」里随机换一首（顺序 / 逆序模式则按当前顺序取下一首）
    const q = this.data.queue || [];
    if (q.length > 1) {
      this._queueMove(1);
      return;
    }
    wx.showLoading({ title: "正在换一首…", mask: true });
    api
      .get("/api/random-poem?exclude=" + cur)
      .then((res) => {
        const id = res && res.poem ? res.poem.id : 0;
        if (!id) throw new Error("empty");
        return this.loadPoem(id).then((ok) => {
          wx.hideLoading();
          if (ok) {
            app.toast("已换一首");
            wx.pageScrollTo({ scrollTop: 0, duration: 200 });
          }
        });
      })
      .catch(() => {
        // 网络异常时兜底从首页推荐里换一首，仍然不固定首篇
        const featured = (this.boot && this.boot.featured) || [];
        if (!featured.length) {
          wx.hideLoading();
          return;
        }
        const next = featured[(this.data.featuredIndex + 1) % featured.length];
        return this.loadPoem(next.id).then((ok) => {
          wx.hideLoading();
          if (ok) app.toast("已换一首");
        });
      });
  },

  openDetail() {
    if (this.data.poem) wx.navigateTo({ url: "/pages/detail/detail?id=" + this.data.poem.id });
  },

  openLucky() {
    try { if (wx.vibrateShort) wx.vibrateShort({ type: "light" }); } catch (e) {}
    if (this.data.lucky) {
      this.setData({ showLuckyModal: true });
      return;
    }
    // 今日诗签当天固定不变，读本地缓存立即打开，避免每次进页面首次打开都要等接口和 loading 遮罩
    try {
      const cache = wx.getStorageSync(LUCKY_CACHE_KEY);
      if (cache && cache.day === todayKey() && cache.lucky) {
        this.setData({ lucky: cache.lucky, showLuckyModal: true });
        return;
      }
    } catch (e) { /* ignore */ }
    wx.showLoading({ title: "正在抽取今日诗签…", mask: true });
    api
      .get("/api/lucky")
      .then((res) => {
        wx.hideLoading();
        const lucky = res.lucky || null;
        if (lucky) {
          try { wx.setStorageSync(LUCKY_CACHE_KEY, { day: todayKey(), lucky: lucky }); } catch (e) { /* ignore */ }
        }
        this.setData({ lucky: lucky, showLuckyModal: true });
      })
      .catch((err) => {
        wx.hideLoading();
        app.toast(err.message);
      });
  },

  closeLuckyModal() {
    this.setData({ showLuckyModal: false });
  },

  goLuckyPoem() {
    const l = this.data.lucky;
    if (!l) return;
    this.setData({ showLuckyModal: false });
    this.loadPoem(l.id);
    wx.pageScrollTo({ scrollTop: 0, duration: 220 });
  },

  openAuthor() {
    if (this.data.poem) {
      wx.navigateTo({ url: "/pages/author/author?name=" + encodeURIComponent(this.data.poem.author) });
    }
  },

  /* ---------------- 名言 ---------------- */
  onQuoteChange(e) {
    const prev = this.data.quoteIndex;
    const cur = e.detail.current;
    this.setData({ quoteIndex: cur });
    if (prev === this.data.quotes.length - 1 && cur === 0) {
      this.loadMoreQuotes();
    }
  },

  prevQuote() {
    if (!this.data.quotes.length) return;
    const cur = this.data.quoteIndex || 0;
    const prev = cur > 0 ? cur - 1 : this.data.quotes.length - 1;
    this.setData({ quoteIndex: prev });
  },

  shuffleQuotes() {
    if (this._quoteShuffling) return;
    this._quoteShuffling = true;
    app.toast("⏳ 正在换一批…");
    const seen = this.data.quotes.map((q) => q.q).slice(-40).join("|");
    api
      .get("/api/quotes?limit=24&exclude=" + encodeURIComponent(seen))
      .then((res) => {
        this._quoteShuffling = false;
        const items = res.items || [];
        if (!items.length) {
          app.toast("暂时没有更多名言啦");
          return;
        }
        this.setData({ quotes: items, quoteIndex: 0 });
        app.toast("已换一批，共 " + items.length + " 句");
      })
      .catch((err) => {
        this._quoteShuffling = false;
        app.toast(err.message || "换一批失败");
      });
  },

  originSegments(line, quote) {
    const normQuote = String(quote || "").replace(/[^\u4e00-\u9fa5]/g, "");
    const chars = Array.from(String(line || ""));
    if (!normQuote || !chars.length) return [{ t: chars.join(""), hit: false }];
    let norm = "";
    const map = [];
    chars.forEach((ch, i) => {
      if (/[\u4e00-\u9fa5]/.test(ch)) {
        norm += ch;
        map.push(i);
      }
    });
    const pos = norm.indexOf(normQuote);
    if (pos < 0) return [{ t: chars.join(""), hit: false }];
    const st = map[pos];
    const en = map[pos + normQuote.length - 1];
    const segs = [];
    if (st > 0) segs.push({ t: chars.slice(0, st).join(""), hit: false });
    segs.push({ t: chars.slice(st, en + 1).join(""), hit: true });
    if (en + 1 < chars.length) segs.push({ t: chars.slice(en + 1).join(""), hit: false });
    return segs;
  },

  viewQuoteOrigin() {
    const q = (this.data.quotes || [])[this.data.quoteIndex || 0];
    if (!q) return;
    const pid = Number(q.poem_id) || 0;
    if (!pid) {
      app.toast("这句暂时没有收录原文出处");
      return;
    }
    wx.showLoading({ title: "正在翻开原文…", mask: true });
    api
      .get("/api/poem?id=" + pid)
      .then((res) => {
        const p = res.poem || res;
        if (!p || !p.content) throw new Error("原文载入失败");
        const quote = q.q || "";
        const originLines = String(p.content || "").split("\n").map((line) => ({
          segs: this.originSegments(line, quote)
        }));
        wx.hideLoading();
        this.setData({
          showOriginModal: true,
          originPoem: {
            id: p.id,
            title: p.title || "",
            author: p.author || "",
            dynasty: p.dynasty || ""
          },
          originQuote: quote,
          originLines: originLines
        });
      })
      .catch((err) => {
        wx.hideLoading();
        app.toast((err && err.message) || "原文载入失败");
      });
  },

  closeOriginModal() {
    this.setData({ showOriginModal: false });
  },

  goOriginPoem() {
    const p = this.data.originPoem;
    if (!p || !p.id) return;
    this.setData({ showOriginModal: false });
    wx.showLoading({ title: "正在翻开诗卷…", mask: true });
    this.loadPoem(p.id).then((ok) => {
      wx.hideLoading();
      if (ok) {
        app.toast("已翻开《" + (p.title || "原文") + "》");
        wx.pageScrollTo({ scrollTop: 0, duration: 220 });
      }
    });
  },

  nextQuote() {
    if (!this.data.quotes.length) return;
    if (this.data.quoteIndex + 1 < this.data.quotes.length) {
      this.setData({ quoteIndex: this.data.quoteIndex + 1 });
      return;
    }
    this.loadMoreQuotes();
  },

  toggleQuoteFav() {
    const idx = this.data.quoteIndex;
    const q = this.data.quotes[idx];
    if (!q || !q.q) return;
    api
      .post("/api/favorites/quote", {
        q: q.q,
        author: q.author || "",
        title: q.title || "",
        poem_id: q.poem_id || 0,
        action: "toggle"
      })
      .then((res) => {
        const fav = !!res.favorite;
        const quotes = this.data.quotes.slice();
        quotes[idx] = Object.assign({}, quotes[idx], { fav: fav });
        this.setData({ quotes: quotes });
        app.refreshProfile().catch(() => {});
        app.toast(fav ? "已收藏到「我的」" : "已取消收藏");
      })
      .catch((err) => app.toast(err.message));
  },

  loadMoreQuotes() {
    const seen = this.data.quotes.map((q) => q.q).slice(-40).join("|");
    api
      .get("/api/quotes?limit=24&exclude=" + encodeURIComponent(seen))
      .then((res) => {
        const items = res.items || [];
        if (!items.length) {
          this.setData({ quoteIndex: 0 });
          return;
        }
        this.setData({ quotes: items, quoteIndex: 0 });
      })
      .catch((err) => app.toast(err.message));
  },

  deleteQuote(e) {
    const idx = Number(e.currentTarget.dataset.index);
    const q = this.data.quotes[idx];
    if (!q || !q.mine || !q.id) return;
    wx.showModal({
      title: "删除名言",
      content: "确定删除「" + q.q + "」？",
      success: (r) => {
        if (!r.confirm) return;
        api
          .post("/api/quotes/delete", { id: q.id })
          .then(() => {
            const quotes = this.data.quotes.slice();
            quotes.splice(idx, 1);
            if (!quotes.length) {
              this.setData({ quotes: [] }, () => this.loadMoreQuotes());
              return;
            }
            this.setData({
              quotes: quotes,
              quoteIndex: Math.min(idx, quotes.length - 1)
            });
            app.toast("已删除");
          })
          .catch((err) => app.toast(err.message));
      }
    });
  },

  openQuoteModal() {
    this.setData({
      showQuoteModal: true,
      quoteEditing: false,
      quoteEditingId: 0,
      quoteText: "",
      quoteAuthor: "",
      quoteSource: ""
    });
  },

  editQuote(e) {
    const idx = Number(e.currentTarget.dataset.index);
    const q = this.data.quotes[idx];
    if (!q || !q.mine || !q.id) return;
    this.setData({
      showQuoteModal: true,
      quoteEditing: true,
      quoteEditingId: q.id,
      quoteText: q.q || "",
      quoteAuthor: q.author && q.author !== "我" ? q.author : "",
      quoteSource: q.title || ""
    });
  },

  closeQuoteModal() {
    this.setData({ showQuoteModal: false, quoteEditing: false, quoteEditingId: 0 });
  },

  onQuoteInput(e) {
    this.setData({ quoteText: e.detail.value });
  },

  onQuoteAuthorInput(e) {
    this.setData({ quoteAuthor: e.detail.value });
  },

  onQuoteSourceInput(e) {
    this.setData({ quoteSource: e.detail.value });
  },

  saveQuote() {
    const q = (this.data.quoteText || "").trim();
    if (q.length < 2) {
      app.toast("至少写两个字");
      return;
    }
    const editing = !!this.data.quoteEditing && !!this.data.quoteEditingId;
    const payload = {
      text: q,
      author: (this.data.quoteAuthor || "").trim(),
      source: (this.data.quoteSource || "").trim()
    };
    if (editing) payload.id = this.data.quoteEditingId;
    api
      .post(editing ? "/api/quotes/update" : "/api/quotes", payload)
      .then(() => {
        this.setData({ showQuoteModal: false, quoteEditing: false, quoteEditingId: 0 });
        return api.get("/api/quotes?limit=24");
      })
      .then((res) => {
        this.setData({ quotes: res.items || [], quoteIndex: 0 });
        app.toast(editing ? "已修改" : "已添加");
      })
      .catch((err) => app.toast(err.message));
  },

  noop() {},

  onShareAppMessage() {
    const poem = this.data.poem;
    return {
      title: poem ? "我在诗诵小检背《" + poem.title + "》，来试试" : "诗诵小检 · 古诗文背诵检查助手",
      path: "/pages/recite/recite"
    };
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