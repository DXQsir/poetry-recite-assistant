const app = getApp();
const rail = require("../../utils/rail");
const fx = require("../../utils/fx");
const api = require("../../utils/api");

function readBase64(path) {
  return new Promise((resolve, reject) => {
    wx.getFileSystemManager().readFile({
      filePath: path,
      encoding: "base64",
      success: (r) => resolve(r.data),
      fail: () => reject(new Error("读取文件失败"))
    });
  });
}

Page({
  data: {
    fxTaps: [],
    fxTrail: [],
    railOn: false,
    railPct: 0,
    railEnd: false,
    loading: true,
    items: [],
    showEditor: false,
    editingId: 0,
    title: "",
    author: "",
    content: "",
    status: "",
    saving: false,
    recognizing: false,
    recording: false
  },

  onReady() {
    rail.init(this);
  },

  onPageScroll(e) {
    rail.onScroll(this, e);
  },

  onLoad(options) {
    this._recording = false;
    this._rm = null;
    this._pendingFile = false;
    this.initRecorder();
    this.load().then(() => {
      if (options && String(options.add) === "1") setTimeout(() => this.openAdd(), 200);
    });
  },

  onUnload() {
    if (this._recording && this._rm) {
      try { this._rm.stop(); } catch (e) { /* ignore */ }
    }
  },

  onPullDownRefresh() {
    this.load().then(() => wx.stopPullDownRefresh());
  },

  initRecorder() {
    try {
      const rm = wx.getRecorderManager();
      rm.onStart(() => {
        this._recording = true;
        this.setData({ recording: true, status: "正在录音，再点一次结束并识别…" });
      });
      rm.onStop((res) => {
        this._recording = false;
        const wasVoice = this._pendingFile;
        this._pendingFile = false;
        if (!wasVoice) {
          this.setData({ recording: false });
          return;
        }
        this.setData({ recording: false, recognizing: true, status: "正在识别语音，请稍候…" });
        wx.showLoading({ title: "正在识别语音…", mask: true });
        readBase64(res.tempFilePath)
          .then((b64) => api.post("/api/transcribe", { filename: "voice.mp3", audio: b64 }))
          .then((out) => {
            wx.hideLoading();
            const text = String((out && out.text) || "").trim();
            if (text) this.appendContent(text);
            this.setData({
              recognizing: false,
              status: text ? "语音识别完成，已填入 " + text.length + " 字，请校对后保存" : "没有识别到内容，请再说一遍"
            });
            app.toast(text ? "语音识别完成" : "没有识别到内容，请再说一遍");
          })
          .catch((err) => {
            wx.hideLoading();
            this.setData({ recognizing: false, status: "" });
            app.toast((err && err.message) || "语音识别失败");
          });
      });
      rm.onError((err) => {
        this._recording = false;
        this._pendingFile = false;
        this.setData({ recording: false, recognizing: false, status: "" });
        const msg = (err && err.errMsg) || "";
        app.toast(msg.indexOf("auth") >= 0 ? "请先允许使用麦克风" : "录音失败，请重试或改用粘贴 / 上传");
      });
      this._rm = rm;
    } catch (e) {
      this._rm = null;
    }
  },

  load() {
    return api.get("/api/customs")
      .then((res) => {
        const items = (res.items || []).map((x) => Object.assign({}, x, {
          metaText: (x.author || "自选") + " · " + (x.chars || 0) + " 字 · " + (x.sentence_count || 0) + " 句",
          preview: String(x.content || "").replace(/\s+/g, " ").slice(0, 42)
        }));
        this.setData({ loading: false, items: items });
      })
      .catch((err) => {
        this.setData({ loading: false });
        app.toast(err.message || "加载失败");
      });
  },

  openAdd() {
    this.setData({
      showEditor: true, editingId: 0, title: "", author: "", content: "",
      status: "", saving: false, recognizing: false, recording: false
    });
  },

  openEdit(e) {
    const id = Number(e.currentTarget.dataset.id);
    const item = (this.data.items || []).find((x) => x.id === id);
    if (!item) return;
    this.setData({
      showEditor: true, editingId: item.id, title: item.title || "", author: item.author || "",
      content: item.content || "", status: "", saving: false, recognizing: false, recording: false
    });
  },

  closeEditor() {
    if (this._recording && this._rm) {
      this._pendingFile = false;
      try { this._rm.stop(); } catch (e) { /* ignore */ }
    }
    this.setData({ showEditor: false, recording: false, recognizing: false, status: "" });
  },

  noop() {},

  onTitle(e) { this.setData({ title: e.detail.value }); },
  onAuthor(e) { this.setData({ author: e.detail.value }); },
  onContent(e) { this.setData({ content: e.detail.value }); },

  appendContent(text) {
    const add = String(text || "").trim();
    if (!add) return;
    let cur = String(this.data.content || "").replace(/\s+$/, "");
    if (!cur) this.setData({ content: add });
    else if (cur.indexOf(add) < 0) this.setData({ content: cur + "\n" + add });
  },

  pasteContent() {
    wx.getClipboardData({
      success: (res) => {
        const text = String(res.data || "").trim();
        if (!text) return app.toast("剪贴板里没有文字");
        this.appendContent(text);
        this.setData({ status: "已粘贴 " + text.length + " 字，可继续修改" });
      },
      fail: () => app.toast("读取剪贴板失败，请长按输入框手动粘贴")
    });
  },

  voiceInput() {
    if (this.data.recognizing) return;
    if (!this._rm) {
      app.toast("当前环境不支持录音，请改用粘贴或上传文件");
      return;
    }
    if (this._recording) {
      this._rm.stop();
      return;
    }
    wx.authorize({
      scope: "scope.record",
      success: () => {
        this._pendingFile = true;
        try {
          this._rm.start({ duration: 60000, format: "mp3", sampleRate: 16000, numberOfChannels: 1, encodeBitRate: 48000 });
        } catch (e) {
          this._pendingFile = false;
          app.toast("录音启动失败");
        }
      },
      fail: () => app.toast("需要麦克风权限才能语音输入，请在设置中允许")
    });
  },

  choosePhoto() {
    if (this.data.recognizing) {
      app.toast("正在识别上一份内容，请稍候");
      return;
    }
    wx.chooseMedia({
      count: 1,
      mediaType: ["image"],
      sourceType: ["camera", "album"],
      sizeType: ["compressed"],
      success: (res) => {
        const f = (res.tempFiles || [])[0];
        if (!f) {
          app.toast("没有选择图片");
          return;
        }
        this.recognizeFile(f.tempFilePath, "photo.jpg", f.size || 0);
      },
      fail: (err) => {
        const msg = (err && err.errMsg) || "";
        if (/cancel/i.test(msg)) app.toast("已取消选择图片");
        else {
          wx.showModal({
            title: "无法打开相册",
            content: "请检查微信的相机 / 相册权限后重试，也可以改用「粘贴 / 语音 / 文件」导入。",
            showCancel: false,
            confirmText: "知道了"
          });
        }
      }
    });
  },

  chooseFile() {
    if (this.data.recognizing) {
      app.toast("正在识别上一份内容，请稍候");
      return;
    }
    if (!wx.chooseMessageFile) {
      app.toast("当前微信版本不支持选择文件，请升级微信");
      return;
    }
    wx.chooseMessageFile({
      count: 1,
      type: "file",
      success: (res) => {
        const f = (res.tempFiles || [])[0];
        if (!f) {
          app.toast("没有选中文件");
          return;
        }
        app.toast("已选择「" + (f.name || "文件") + "」，开始识别");
        this.recognizeFile(f.path, f.name || "file.txt", f.size || 0);
      },
      fail: (err) => {
        const msg = (err && err.errMsg) || "";
        if (/cancel/i.test(msg)) app.toast("已取消选择文件");
        else {
          wx.showModal({
            title: "没能打开文件选择",
            content: "请确认微信已获得文件访问权限；如果是从聊天记录选文件，请先把文件发到任意会话（如「文件传输助手」）再选择。错误信息：" + msg,
            showCancel: false,
            confirmText: "知道了"
          });
        }
      }
    });
  },

  recognizeFile(path, filename, size) {
    if (size && size > 15 * 1024 * 1024) {
      app.toast("文件请不要超过 15MB");
      return;
    }
    this._pendingFile = false;
    this.setData({ recognizing: true, status: "正在识别「" + filename + "」，请稍候…" });
    wx.showLoading({ title: "正在识别文字…", mask: true });
    readBase64(path)
      .then((b64) => api.post("/api/ocr", { filename: filename, data: b64 }))
      .then((out) => {
        wx.hideLoading();
        const text = String((out && out.text) || "").trim();
        if (text) this.appendContent(text);
        this.setData({
          recognizing: false,
          status: text ? "已识别 " + (out.chars || text.length) + " 字，请校对后保存" : "没有识别到文字，请换一张更清晰的图片"
        });
        if (text) app.toast("识别完成，请校对文字");
        else app.toast("没有识别到文字，请换一张更清晰的图片");
      })
      .catch((err) => {
        wx.hideLoading();
        this.setData({ recognizing: false, status: "" });
        app.toast((err && err.message) || "识别失败，请重试");
      });
  },

  saveCustom() {
    if (this.data.saving) return;
    const content = String(this.data.content || "").trim();
    if (!content) return app.toast("请填写要背诵的正文");
    this.setData({ saving: true });
    api.post("/api/custom/save", {
      action: this.data.editingId ? "update" : "create",
      id: this.data.editingId || 0,
      title: this.data.title || "",
      author: this.data.author || "",
      content: content
    }).then((res) => {
      this.setData({ saving: false, showEditor: false, status: "" });
      const newly = res.new_achievements || [];
      app.toast(newly.length ? "解锁成就：" + newly.map((a) => a.name).join("、") : (this.data.editingId ? "已保存修改" : "已添加自背篇目"));
      this.load();
    }).catch((err) => {
      this.setData({ saving: false });
      app.toast(err.message || "保存失败");
    });
  },

  deleteCustom(e) {
    const id = Number(e.currentTarget.dataset.id);
    const item = (this.data.items || []).find((x) => x.id === id);
    if (!item) return;
    wx.showModal({
      title: "删除自背篇目",
      content: "确定删除《" + item.title + "》？删除后无法恢复。",
      success: (r) => {
        if (!r.confirm) return;
        api.post("/api/custom/save", { action: "delete", id: id })
          .then(() => {
            app.toast("已删除");
            this.load();
          })
          .catch((err) => app.toast(err.message || "删除失败"));
      }
    });
  },

  recite(e) {
    const pid = Number(e.currentTarget.dataset.poemId);
    app.globalData.pendingPoemId = pid;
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