/* 诗诵小检 · 前端逻辑（原生 JS，无框架） */
(function () {
  "use strict";

  var view = document.getElementById("view");
  var toastEl = document.getElementById("toast");
  var modal = document.getElementById("modal");
  var modalCard = document.getElementById("modalCard");

  var state = {
    boot: null,
    openid: localStorage.getItem("ss_openid") || "",
    favorites: new Set(),
    profile: null,
    route: "recite",
    arg: "",
    poem: null,
    mode: "voice",
    pinyin: false,
    trans: false,
    result: null,
    hideMode: false,
    hideAll: true,
    hidePick: "sent",
    hideRevealed: {},
    hideHidden: {},
    hideChars: {},
    hintLevel: 0,
    hintShown: false,
    hintTimer: null,
    manualBlank: false,
    blankUnit: "char",
    sentenceBlanks: [],
    manualSents: [],
    blankCount: 8,
    ttsAudio: null,
    ttsPlaying: false,
    quotes: [],
    quoteIndex: 0,
    quoteTimer: null,
    quoteLoading: false,
    answers: {},
    blanks: [],
    wordBlanks: [],
    blankType: "random",
    blankRun: { status: "idle", elapsedMs: 0, runStart: 0, pauses: 0, timer: null },
    poemStart: Date.now(),
    stealth: false,
    write: { status: "idle", elapsedMs: 0, runStart: 0, pauses: 0, timer: null, text: "" },
    resultNewAch: [],
    custom: { items: [] },
    achGroup: "全部",
    games: { kinds: [], stats: {}, recent: [], totalPlays: 0, active: null, loading: false, grade: "" },
    voice: {
      rec: null, listening: false, text: "", interim: "", timer: null,
      status: "idle", elapsedMs: 0, runStart: 0, pauses: 0, restarting: false,
      stream: null, audioCtx: null, sourceNode: null, procNode: null,
      rawRate: 48000, chunks: [], sampleCount: 0, segmentId: 0,
      committed: "", segmentText: "", asrBusy: false, asrPromise: null,
      lastAsrAt: 0, lastProgressAt: 0, levels: [], rms: 0, silenceMs: 0,
      stuckAt: 0, autoHintShown: false,
      flushPromise: null, autoSubmitted: false, uploading: false, uploaded: false,
      uploadDuration: 0, uploadName: ""
    },
    lib: { q: "", stage: "", dynasty: "", author: "", emotion: "", genre: "", featured: "", seed: "", offset: 0, loading: false, total: 0 },
    qa: { msgs: [], busy: false, asked: [], suggest: [], seenSuggest: [], pool: [], waitText: "", waitTimer: null },
    circle: { offset: 0, items: [], total: 0, userTotal: 0, scope: "all", loading: false, replyTo: "", seed: "", hasMore: true },
    author: null,
    authorReplyTo: "",
    postDetail: null,
    postDetailReplyOpen: false,
    detail: null,
    mineFold: { poem: false, line: false, quote: false, ach: false, fx: false, metrics: false, records: false },
    lastKey: ""
  };

  /* ------------------------------------------------------------ 基础工具 */
  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function toast(text) {
    toastEl.textContent = text;
    toastEl.classList.add("on");
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { toastEl.classList.remove("on"); }, 1800);
  }

  function timeAgo(s) {
    var t = new Date(String(s).replace(/-/g, "/"));
    if (isNaN(t.getTime())) return "刚刚";
    var sec = Math.max(0, Math.floor((Date.now() - t.getTime()) / 1000));
    if (sec < 60) return "刚刚";
    if (sec < 3600) return Math.floor(sec / 60) + " 分钟前";
    if (sec < 86400) return Math.floor(sec / 3600) + " 小时前";
    return Math.floor(sec / 86400) + " 天前";
  }

  function ensureOpenid() {
    var fromUrl = "";
    try {
      fromUrl = new URLSearchParams(location.search || "").get("openid") || "";
    } catch (e) { fromUrl = ""; }
    if (/^[A-Za-z0-9_-]{4,40}$/.test(fromUrl)) {
      state.openid = fromUrl;
    }
    if (!state.openid) {
      state.openid = "web_" + Math.random().toString(36).slice(2, 10);
    }
    localStorage.setItem("ss_openid", state.openid);
  }

  /* 互动特效开关（滑动轨迹 / 点击波纹），本地持久化 */
  var FX_KEY_RAIL = "ss_fx_rail", FX_KEY_TAP = "ss_fx_tap";
  function fxFlag(key, def) {
    var v = null;
    try { v = localStorage.getItem(key); } catch (e) {}
    return v === null || v === undefined ? def : v !== "0";
  }
  function fxRailOn() { return fxFlag(FX_KEY_RAIL, true); }
  function fxTapOn() { return fxFlag(FX_KEY_TAP, true); }
  function setFxFlag(key, on) { try { localStorage.setItem(key, on ? "1" : "0"); } catch (e) {} }
  function readPoemQueue() {
    try {
      var saved = JSON.parse(localStorage.getItem("poemQueueV1") || "null");
      if (saved && Array.isArray(saved.list) && (saved.list.length || saved.inited)) {
        return { list: saved.list, mode: ["random", "asc", "desc"].indexOf(saved.mode) >= 0 ? saved.mode : "random", index: Number(saved.index) || 0 };
      }
    } catch (e) {}
    return null;
  }
  function writePoemQueue() {
    var q = state.poemQueue || [];
    try {
      localStorage.setItem("poemQueueV1", JSON.stringify({ list: q, mode: state.poemQueueMode || "random", index: state.poemQueueIndex || 0, inited: true }));
    } catch (e) {}
  }
  function ensurePoemQueue() {
    if (state.poemQueue && (state.poemQueue.length || state._queueInited)) return state.poemQueue;
    var saved = readPoemQueue();
    if (saved) {
      state.poemQueue = saved.list;
      state.poemQueueMode = saved.mode;
      state.poemQueueIndex = saved.list.length ? Math.max(0, Math.min(saved.list.length - 1, saved.index)) : 0;
      state._queueInited = true;
    } else if (state.boot && Array.isArray(state.boot.featured) && state.boot.featured.length) {
      state.poemQueue = state.boot.featured.slice(0, 60).map(function (p) {
        return { id: p.id, title: p.title, author: p.author || "佚名", dynasty: p.dynasty || "" };
      });
      state.poemQueueMode = "random";
      state.poemQueueIndex = 0;
      state._queueInited = true;
      writePoemQueue();
    } else {
      state.poemQueue = [];
      state.poemQueueMode = "random";
      state.poemQueueIndex = 0;
    }
    return state.poemQueue;
  }
  function queueAddPoems(items) {
    var list = ensurePoemQueue().slice();
    var seen = {};
    list.forEach(function (x) { seen[Number(x.id)] = true; });
    var added = 0, skipped = 0;
    (items || []).forEach(function (p) {
      var id = Number(p && p.id) || 0;
      if (!id) return;
      if (seen[id]) { skipped += 1; return; }
      seen[id] = true;
      list.push({ id: id, title: p.title || "", author: p.author || "佚名", dynasty: p.dynasty || "" });
      added += 1;
    });
    if (added) {
      state.poemQueue = list;
      state._queueInited = true;
      writePoemQueue();
    }
    return { added: added, skipped: skipped, total: ensurePoemQueue().length };
  }
  function queueRemoveIds(ids) {
    var drop = {};
    (ids || []).forEach(function (id) { var n = Number(id) || 0; if (n) drop[n] = true; });
    var list = ensurePoemQueue().slice();
    var keep = list.filter(function (x) { return !drop[Number(x.id)]; });
    var removed = list.length - keep.length;
    if (removed) {
      state.poemQueue = keep;
      state._queueInited = true;
      state.poemQueueIndex = Math.max(0, Math.min(Math.max(0, keep.length - 1), Number(state.poemQueueIndex) || 0));
      writePoemQueue();
    }
    return { removed: removed, total: ensurePoemQueue().length };
  }
  function queueMatchesCount(ids) {
    var drop = {};
    (ids || []).forEach(function (id) { drop[Number(id)] = true; });
    return ensurePoemQueue().filter(function (x) { return drop[Number(x.id)]; }).length;
  }
  function queueCurrentCount() {
    if (state.poemQueue && (state.poemQueue.length || state._queueInited)) return state.poemQueue.length;
    var saved = readPoemQueue();
    return saved ? saved.list.length : 0;
  }
  function queueShuffle(arr) {
    var a = arr.slice();
    for (var i = a.length - 1; i > 0; i--) {
      var j = Math.floor(Math.random() * (i + 1));
      var t = a[i]; a[i] = a[j]; a[j] = t;
    }
    return a;
  }

  function api(path, opts) {
    opts = opts || {};
    var ctrl = window.AbortController ? new AbortController() : null;
    var timeout = opts.timeout == null ? 30000 : opts.timeout;
    var timer = null;
    if (ctrl && timeout > 0) {
      timer = setTimeout(function () { try { ctrl.abort(); } catch (e) {} }, timeout);
    }
    var init = {
      method: opts.method || (opts.body ? "POST" : "GET"),
      headers: { "X-Openid": state.openid }
    };
    if (ctrl) init.signal = ctrl.signal;
    if (opts.body) {
      init.headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(opts.body);
    }
    return fetch(path, init).then(function (res) {
      return res.json().catch(function () { return { ok: false, error: "返回内容异常" }; })
        .then(function (data) {
          if (!res.ok || data.ok === false) throw new Error(data.error || "请求失败");
          return data;
        });
    }).then(function (data) {
      if (timer) clearTimeout(timer);
      return data;
    }, function (err) {
      if (timer) clearTimeout(timer);
      if (err && (err.name === "AbortError" || /aborted/i.test(err.message || ""))) {
        throw new Error("连接超时，请确认电脑上的服务正在运行、手机和电脑在同一 Wi-Fi 后重试");
      }
      if (err && /Failed to fetch|NetworkError|Load failed/i.test(err.message || "")) {
        throw new Error("连不上本地服务，请确认电脑上的服务正在运行、手机和电脑在同一 Wi-Fi");
      }
      throw err;
    });
  }

  function showModal(html, cls) {
    modalCard.className = "modal-card" + (cls ? " " + cls : "");
    modalCard.innerHTML = html;
    modal.hidden = false;
  }

  function hideModal() {
    if (state.ttsPlaying) stopTts();
    if (customRec && customRec.recording) stopCustomRec(true);
    modal.hidden = true;
    modalCard.className = "modal-card";
    modalCard.innerHTML = "";
    state.postDetail = null;
    state.postDetailReplyOpen = false;
  }

  modal.addEventListener("click", function (e) {
    if (e.target === modal || e.target.dataset.close === "1") {
      var wasPost = !!state.postDetail;
      hideModal();
      if (wasPost) refreshAfterPostModal();
    }
  });

  function debounce(fn, wait) {
    var t;
    return function () {
      var args = arguments, self = this;
      clearTimeout(t);
      t = setTimeout(function () { fn.apply(self, args); }, wait);
    };
  }

  /* ------------------------------------------------------------ 路由 */
  function parseHash() {
    var raw = (location.hash || "#recite").replace(/^#/, "");
    var parts = raw.split("/");
    state.route = parts[0] || "recite";
    state.arg = parts[1] || "";
  }

  function navOn(name) {
    var map = { recite: "recite", library: "library", games: "games", qa: "qa", circle: "circle", mine: "mine" };
    var target = map[name] || "";
    ["railNav", "tabbar"].forEach(function (id) {
      var box = document.getElementById(id);
      if (!box) return;
      Array.prototype.forEach.call(box.querySelectorAll("a"), function (a) {
        a.classList.toggle("on", a.dataset.nav === target);
      });
    });
  }

  function stopQuoteTimer() {
    clearInterval(state.quoteTimer);
    state.quoteTimer = null;
  }

  function render() {
    parseHash();
    if (state.paintScroll) {
      clearTimeout(state._scrollPaintTimer);
      state._scrollPaintTimer = setTimeout(state.paintScroll, 70);
    }
    stopQuoteTimer();
    stopTts();
    navOn(state.route);
    var titles = { recite: "背诵", library: "诗库", games: "玩法", qa: "问答", circle: "动态", mine: "我的", poem: "诗文详情", author: "作者主页" };
    document.title = (titles[state.route] || "背诵") + " · 诗诵小检";
    var key = state.route + "/" + (state.arg || "");
    if (state.lastKey !== key) {
      window.scrollTo(0, 0);
      state.lastKey = key;
      view.classList.remove("route-enter");
      void view.offsetWidth;
      view.classList.add("route-enter");
      clearTimeout(state.routeAnimTimer);
      state.routeAnimTimer = setTimeout(function () { view.classList.remove("route-enter"); }, 340);
    }
    if (state.route === "library") return renderLibrary();
    if (state.route === "games") return renderGames();
    if (state.route === "qa") return renderQA();
    if (state.route === "circle") return renderCircle();
    if (state.route === "mine") return renderMine();
    if (state.route === "poem") return renderDetail();
    if (state.route === "author") return renderAuthor();
    if (state.route === "supervise") { location.hash = "#mine"; return; }
    return renderRecite();
  }

  /* ------------------------------------------------------------ 名言轮播 */
  function quoteHTML(q) {
    return '<div class="quote-top"><p class="quote-text" id="quoteText">' + esc(q.q) + "</p>" +
      '<div class="quote-owner-acts">' +
      '<button class="quote-del quote-edit" id="quoteEdit" title="编辑这句">编辑</button>' +
      '<button class="quote-del" id="quoteDel" title="删除这句">删除</button></div></div>' +
      '<div class="quote-meta"><span class="quote-from" id="quoteFrom"></span>' +
      '<div class="quote-dots" id="quoteDots"></div></div>' +
      '<div class="quote-bar">' +
      '<div class="quote-nav">' +
      '<button class="quote-next" id="quotePrev" title="上一首名言">← 上一首</button>' +
      '<button class="quote-next quote-shuffle" id="quoteShuffle" title="换一批名言">🎲 换一批</button>' +
      '<button class="quote-next" id="quoteNext" title="下一首名言">下一首 →</button>' +
      '<button class="quote-origin" id="quoteOrigin" title="查看这句名言的原文">📖 查看原文</button>' +
      "</div>" +
      '<div class="quote-acts"><button class="quote-fav' + (q.fav ? " on" : "") + '" id="quoteFav" title="收藏这句名言">' +
      (q.fav ? "★ 已收藏" : "☆ 收藏") + '</button>' +
      '<button class="link-btn" id="addQuote">＋ 添加</button></div></div>';
  }

  function mountQuote(box) {
    box.innerHTML = quoteHTML(state.quotes[state.quoteIndex] || { q: "", author: "", title: "" });
    paintDots();
    var add = box.querySelector("#addQuote");
    if (add) add.addEventListener("click", function () { openQuoteModal(); });
    var next = box.querySelector("#quoteNext");
    if (next) next.addEventListener("click", function () { nextQuote(false); });
    var prev = box.querySelector("#quotePrev");
    if (prev) prev.addEventListener("click", prevQuote);
    var shuffle = box.querySelector("#quoteShuffle");
    if (shuffle) shuffle.addEventListener("click", function () { shuffleQuotes(false); });
    var origin = box.querySelector("#quoteOrigin");
    if (origin) origin.addEventListener("click", viewQuoteOrigin);
    var del = box.querySelector("#quoteDel");
    if (del) del.addEventListener("click", deleteQuote);
    var edit = box.querySelector("#quoteEdit");
    if (edit) edit.addEventListener("click", editQuote);
    var fav = box.querySelector("#quoteFav");
    if (fav) fav.addEventListener("click", toggleQuoteFav);
    paintQuote();
    stopQuoteTimer();
    state.quoteTimer = setInterval(function () {
      if (state.route !== "recite" || document.hidden || state.quoteLoading) return;
      nextQuote(true);
    }, 7000);
  }

  function paintDots() {
    var dots = document.getElementById("quoteDots");
    if (!dots) return;
    dots.innerHTML = state.quotes.map(function (_, i) {
      return '<button data-dot="' + i + '" class="' + (i === state.quoteIndex ? "on" : "") + '" aria-label="第' + (i + 1) + '句"></button>';
    }).join("");
    dots.querySelectorAll("[data-dot]").forEach(function (b) {
      b.addEventListener("click", function () {
        state.quoteIndex = parseInt(b.dataset.dot, 10);
        paintQuote();
      });
    });
  }

  function paintQuote() {
    var q = state.quotes[state.quoteIndex];
    if (!q) return;
    var text = document.getElementById("quoteText");
    var from = document.getElementById("quoteFrom");
    if (!text) return;
    text.style.opacity = "0";
    setTimeout(function () {
      text.textContent = q.q;
      var bits = [];
      if (q.author) bits.push(q.author);
      if (q.title) bits.push("《" + q.title + "》");
      if (q.mine) bits.push("我添加的");
      if (from) from.textContent = bits.join(" · ");
      text.style.opacity = "1";
    }, 150);
    var del = document.getElementById("quoteDel");
    if (del) del.style.display = q.mine && q.id ? "inline-block" : "none";
    var edit = document.getElementById("quoteEdit");
    if (edit) edit.style.display = q.mine && q.id ? "inline-block" : "none";
    var fav = document.getElementById("quoteFav");
    if (fav) {
      fav.classList.toggle("on", !!q.fav);
      fav.textContent = q.fav ? "★ 已收藏" : "☆ 收藏";
    }
    var origin = document.getElementById("quoteOrigin");
    if (origin) {
      if (q.poem_id) {
        origin.disabled = false;
        origin.textContent = "📖 查看原文";
        origin.title = "查看这句名言的原文";
      } else {
        origin.disabled = true;
        origin.textContent = "原文未收录";
        origin.title = "这句暂未关联到诗库原文";
      }
    }
    var dots = document.getElementById("quoteDots");
    if (dots) {
      Array.prototype.forEach.call(dots.children, function (b, i) {
        b.classList.toggle("on", i === state.quoteIndex);
      });
    }
  }

  function prevQuote() {
    if (!state.quotes.length) return;
    state.quoteIndex = (state.quoteIndex - 1 + state.quotes.length) % state.quotes.length;
    paintQuote();
  }

  function nextQuote(auto) {
    if (!state.quotes.length) return shuffleQuotes(true);
    if (state.quoteIndex + 1 < state.quotes.length) {
      state.quoteIndex++;
      paintQuote();
      return;
    }
    shuffleQuotes(!!auto);
  }

  function loadMoreQuotes(opts) {
    opts = opts || {};
    if (state.quoteLoading) return Promise.resolve();
    state.quoteLoading = true;
    var seen = state.quotes.map(function (q) { return q.q; }).slice(-40);
    return api("/api/quotes?limit=24&exclude=" + encodeURIComponent(seen.join("|"))).then(function (res) {
      var items = res.items || [];
      if (!items.length) {
        state.quoteIndex = 0;
        paintQuote();
        return;
      }
      state.quotes = items;
      state.quoteIndex = 0;
      paintDots();
      paintQuote();
    }).catch(function (e) {
      if (opts.manual) toast("换一批失败：" + (e.message || "请稍后再试"));
      state.quoteIndex = 0;
      paintQuote();
    }).then(function () {
      state.quoteLoading = false;
    });
  }

  function shuffleQuotes(silent) {
    if (state.quoteLoading) return;
    var btn = document.getElementById("quoteShuffle");
    if (!silent) {
      if (btn) { btn.disabled = true; btn.textContent = "正在换…"; }
      toast("正在换一批名言…");
    }
    loadMoreQuotes({ manual: !silent }).then(function () {
      var b2 = document.getElementById("quoteShuffle");
      if (b2) { b2.disabled = false; b2.textContent = "🎲 换一批"; }
      if (!silent) toast("已换一批名言，点击「查看原文」可看全篇");
    });
  }

  function quoteHighlightHTML(content, quote) {
    content = String(content || "");
    var target = String(quote || "").replace(/[^\u4e00-\u9fa5]/g, "");
    if (!target) return esc(content);
    var norm = "", map = [];
    for (var i = 0; i < content.length; i++) {
      if (/[\u4e00-\u9fa5]/.test(content.charAt(i))) { norm += content.charAt(i); map.push(i); }
    }
    var pos = norm.indexOf(target);
    if (pos < 0) return esc(content);
    var start = map[pos], end = map[pos + target.length - 1] + 1;
    return esc(content.slice(0, start)) + '<mark class="quote-hit">' + esc(content.slice(start, end)) + "</mark>" + esc(content.slice(end));
  }

  function viewQuoteOrigin() {
    var q = state.quotes[state.quoteIndex];
    if (!q || !q.poem_id) return toast("这句名言暂未关联到诗库原文");
    api("/api/poem?id=" + encodeURIComponent(q.poem_id)).then(function (res) {
      var p = res.poem || {};
      showModal(
        '<div class="modal-head"><h3>名言原文</h3><button class="back detail-close" data-close="1">关闭</button></div>' +
        '<div class="quote-origin-poem">' +
        '<h3>' + esc(p.title || q.title || "") + "</h3>" +
        '<div class="qo-meta">' + esc(p.dynasty || "") + " · " + esc(p.author || q.author || "") + "</div>" +
        '<div class="quote-origin-text">' + quoteHighlightHTML(p.content || "", q.q) + "</div>" +
        "</div>" +
        '<div class="modal-actions"><button class="btn ghost" data-close="1">关闭</button>' +
        '<a class="btn primary" href="#poem/' + p.id + '" data-close="1">查看详情 / 去背诵</a></div>',
        "quote-origin-card"
      );
    }).catch(function (e) { toast("原文加载失败：" + e.message); });
  }

  function toggleQuoteFav() {
    var q = state.quotes[state.quoteIndex];
    if (!q || !q.q) return;
    var btn = document.getElementById("quoteFav");
    if (btn) btn.disabled = true;
    api("/api/favorites/quote", {
      body: { q: q.q, author: q.author || "", title: q.title || "", poem_id: q.poem_id || 0, action: "toggle" }
    }).then(function (res) {
      q.fav = !!res.favorite;
      if (btn) {
        btn.classList.toggle("on", q.fav);
        btn.textContent = q.fav ? "★ 已收藏" : "☆ 收藏";
      }
      toast(q.fav ? "已收藏到「我的」" : "已取消收藏");
    }).catch(function (e) { toast(e.message); }).then(function () {
      if (btn) btn.disabled = false;
    });
  }

  function deleteQuote() {
    var q = state.quotes[state.quoteIndex];
    if (!q || !q.mine || !q.id) return;
    if (!window.confirm("删除这句自添名言？")) return;
    api("/api/quotes/delete", { body: { id: q.id } }).then(function () {
      state.quotes.splice(state.quoteIndex, 1);
      if (state.quoteIndex >= state.quotes.length) state.quoteIndex = 0;
      if (!state.quotes.length) return loadMoreQuotes();
      paintDots();
      paintQuote();
      toast("已删除");
    }).catch(function (e) { toast(e.message); });
  }

  function editQuote() {
    var q = state.quotes[state.quoteIndex];
    if (!q || !q.mine || !q.id) return;
    openQuoteModal(q);
  }

  function openQuoteModal(editQ) {
    var editing = !!(editQ && editQ.id);
    showModal(
      '<h3>' + (editing ? "编辑名言" : "添加一句名言") + "</h3>" +
      '<div class="form-row"><label>内容</label><input id="mqText" maxlength="60" placeholder="例如：人间有味是清欢" value="' +
      esc(editing ? (editQ.q || "") : "") + '"></div>' +
      '<div class="form-row"><label>作者（可不填）</label><input id="mqAuthor" maxlength="20" placeholder="苏轼" value="' +
      esc(editing && editQ.author !== "我" ? (editQ.author || "") : "") + '"></div>' +
      '<div class="form-row"><label>出处（可不填）</label><input id="mqFrom" maxlength="30" placeholder="浣溪沙" value="' +
      esc(editing ? (editQ.title || "") : "") + '"></div>' +
      '<div class="modal-actions"><button class="btn ghost" data-close="1">取消</button>' +
      '<button class="btn primary" id="mqSave">' + (editing ? "保存修改" : "添加") + "</button></div>"
    );
    var input = document.getElementById("mqText");
    if (input) input.focus();
    document.getElementById("mqSave").addEventListener("click", function () {
      var text = document.getElementById("mqText").value.trim();
      if (!text) return toast("先写一句");
      var payload = {
        text: text,
        author: document.getElementById("mqAuthor").value.trim(),
        source: document.getElementById("mqFrom").value.trim()
      };
      if (editing) {
        payload.id = editQ.id;
        api("/api/quotes/update", { body: payload }).then(function (res) {
          state.quotes[state.quoteIndex] = res.item || Object.assign({}, editQ, payload);
          paintQuote();
          hideModal();
          toast("已修改");
        }).catch(function (e) { toast(e.message); });
      } else {
        api("/api/quotes", { body: payload }).then(function (res) {
          state.quotes.push(res.item);
          state.quoteIndex = state.quotes.length - 1;
          paintDots();
          paintQuote();
          hideModal();
          toast("已加入轮播");
        }).catch(function (e) { toast(e.message); });
      }
    });
  }

  /* ------------------------------------------------------------ 诗文渲染 */
  function isHan(ch) { return /[\u4e00-\u9fa5]/.test(ch); }

  function sentenceLayout(poem) {
    var lines = String(poem.content || "").split("\n");
    var sents = poem.sentences || [];
    var byLine = {};
    sents.forEach(function (s) { (byLine[s.line] = byLine[s.line] || []).push(s); });
    var nonEmpty = 0;
    return lines.map(function (line, li) {
      var parts = [], cursor = 0;
      var lineNo = line.trim() ? nonEmpty++ : -1;
      var lineSents = lineNo >= 0 ? (byLine[lineNo] || []) : [];
      lineSents.forEach(function (s) {
        var idx = line.indexOf(s.text, cursor);
        if (idx < 0) return;
        if (idx > cursor) parts.push({ text: line.slice(cursor, idx), sidx: -1 });
        parts.push({ text: s.text, sidx: s.index });
        cursor = idx + s.text.length;
      });
      if (cursor < line.length) parts.push({ text: line.slice(cursor), sidx: -1 });
      if (!parts.length) parts.push({ text: line, sidx: -1 });
      return parts;
    });
  }

  function poemBodyHTML(poem, opts) {
    opts = opts || {};
    var pinyin = !!opts.pinyin;
    var blanks = opts.blanks || null;
    var sentenceBlanks = opts.sentenceBlanks || null;
    var answers = opts.answers || {};
    var result = opts.result || null;
    var hide = opts.hide || null;
    var lines = String(poem.content || "").split("\n");
    var layout = sentenceLayout(poem);
    var starts = [], idxStarts = [], P = 0, I = 0;
    lines.forEach(function (line, li) {
      var cLen = Array.from(line).length;
      starts[li] = P; idxStarts[li] = I; P += cLen; I += cLen + 1;
    });
    var contentLen = Array.from(String(poem.content || "")).length;
    var pyOk = !!(poem.py_chars && poem.py_chars.length === contentLen);
    var pyShowOk = !!(poem.py_show && poem.py_show.length === contentLen);
    var out = [];
    for (var li = 0; li < lines.length; li++) {
      var line = lines[li];
      var linePlain = starts[li], lineIdx = idxStarts[li];
      var paraHidden = !!(hide && hide.pick === "para" && hide.isHidden("p" + li));
      if (paraHidden) {
        out.push('<p class="poem-line hidden-para" data-para="' + li + '"><span class="hide-mask para-mask">此段已隐藏 · 点按显示</span></p>');
        continue;
      }
      var inner = "";
      var parts = layout[li] || [{ text: line, sidx: -1 }];
      var off = 0;
      for (var pi = 0; pi < parts.length; pi++) {
        var part = parts[pi];
        var sidx = part.sidx;
        var partChars = Array.from(part.text);
        var partLen = partChars.length;
        var sentHidden = !!(hide && hide.pick === "sent" && sidx >= 0 && hide.isHidden("s" + sidx));
        if (sentHidden) {
          inner += '<span class="sentence hidden-sent" data-sidx="' + sidx + '"><span class="hide-mask sent-mask">··· 点按显示 ···</span></span>';
          off += partLen;
          continue;
        }
        var sentBlank = !!(sentenceBlanks && sidx >= 0 && sentenceBlanks.indexOf(sidx) >= 0);
        if (sentBlank) {
          var sidxVal = answers[String(sidx)] || "";
          var scls = "blank sentence-blank";
          if (result) {
            var srow = (result.blanks || []).filter(function (b) { return b.sidx === sidx; })[0];
            if (srow) scls += srow.ok ? " ok" : " bad";
          }
          inner += '<span class="sentence is-blank" data-sidx="' + sidx + '">' +
            '<input class="' + scls + '" data-sidx="' + sidx + '" value="' + esc(sidxVal) + '" placeholder="写下这一句" aria-label="第' + (sidx + 1) + '句">' +
            '</span>';
          off += partLen;
          continue;
        }
        var chunk = "";
        for (var k = 0; k < partLen; k++) {
          var ch = partChars[k];
          var plain = linePlain + off + k;
          var idx = lineIdx + off + k;
          var py = pyOk ? poem.py_chars[idx] : "";
          var needPy = pyShowOk ? !!poem.py_show[idx] : !!py;
          var isBlank = !!(blanks && blanks.indexOf(plain) >= 0);
          var charHidden = !!(hide && hide.pick === "char" && isHan(ch) && hide.isHidden("x" + plain));
          if (charHidden) {
            chunk += '<span class="hide-mask inline-mask char-masked" data-hpos="x' + plain + '" data-pos="' + plain + '" title="点按显示">·</span>';
          } else if (isBlank) {
            var val = answers[String(plain)] || "";
            var cls = "blank char-blank" + (val ? " has-val" : "");
            if (result) {
              var row = (result.blanks || []).filter(function (b) { return b.pos === plain; })[0];
              if (row) cls += row.ok ? " ok" : " bad";
            }
            chunk += '<input class="' + cls + '" data-pos="' + plain + '" maxlength="1" value="' + esc(val) + '" placeholder="字" autocomplete="off" aria-label="第' + (plain + 1) + '字">';
          } else if (pinyin && isHan(ch) && py && needPy && (!hide || !hide.isHidden("x" + plain))) {
            chunk += '<span class="ch" data-pos="' + plain + '">' + esc(ch) + "<i>" + esc(py) + "</i></span>";
          } else {
            chunk += '<span class="zi-char" data-pos="' + plain + '">' + esc(ch) + "</span>";
          }
        }
        if (sidx >= 0) inner += '<span class="sentence" data-sidx="' + sidx + '">' + chunk + "</span>";
        else inner += chunk;
        off += partLen;
      }
      var lineCls = "poem-line" + (opts.lineFavs || opts.lineTts ? " poem-line-action" : "");
      var lineHtml = '<p class="' + lineCls + '" data-para="' + li + '">' + inner + "</p>";
      if (opts.lineFavs || opts.lineTts) {
        if (line.trim()) {
          var acts = "";
          if (opts.lineTts) acts += '<button class="line-tts" data-line="' + li + '" title="朗读这句" aria-label="朗读这句">🔊</button>';
          if (opts.lineFavs) {
            var lineFav = opts.lineFavs.indexOf(li) >= 0;
            acts += '<button class="line-fav' + (lineFav ? " on" : "") + '" data-line="' + li +
              '" title="' + (lineFav ? "取消收藏这句" : "收藏这句") + '" aria-label="' +
              (lineFav ? "取消收藏这句" : "收藏这句") + '">' + (lineFav ? "★" : "☆") + "</button>";
          }
          out.push('<div class="poem-line-row">' + lineHtml + '<span class="line-acts">' + acts + "</span></div>");
        } else {
          out.push(lineHtml);
        }
      } else {
        out.push(lineHtml);
      }
    }
    return out.join("");
  }

  function plainIndexMap(content) {
    var map = [];
    var lines = content.split("\n");
    var idx = 0;
    lines.forEach(function (line) {
      for (var i = 0; i < line.length; i++) { map[idx] = line[i]; idx++; }
    });
    return map.join("");
  }

  function translationHTML(poem, force) {
    if (!state.trans && !force) return "";
    if (!poem.translation) {
      return '<div class="translation"><p>暂无译文。</p></div>';
    }
    var paras = poem.lines && poem.lines.length && poem.lines[0].trans
      ? poem.lines.map(function (l) { return "<p>" + esc(l.trans) + "</p>"; }).join("")
      : "<p>" + esc(poem.translation) + "</p>";
    return '<div class="translation">' + paras + "</div>";
  }

  /* ------------------------------------------------------------ 背诵页 */
  function renderRecite() {
    var id = parseInt(state.arg, 10) || 0;
    view.innerHTML = '<div class="page"><div class="loading">正在翻开诗集…</div></div>';
    stopTts();
    resetVoice();
    resetWrite();
    resetBlankRun();
    state.stealth = false;
    clearTimeout(state.hintTimer);
    state.hintTimer = null;
    state.hintLevel = 0;
    state.hintShown = false;
    state.resultNewAch = [];
    state.hideMode = false;
    state.hideAll = true;
    state.hidePick = "para";
    state.hideRevealed = {};
    state.hideHidden = {};
    state.hideChars = {};
    state.manualBlank = false;
    state.blankUnit = "char";
    state.sentenceBlanks = [];
    state.manualSents = [];
    state.blankType = "random";
    state.wordBlanks = [];
    if (state.mode === "blank") state.blankCount = 8;
    var req = id ? api("/api/poem?id=" + id) : api("/api/random-poem");
    req.then(function (res) {
      state.poem = res.poem;
      state.answers = {};
      state.result = null;
      state.blanks = [];
      state.wordBlanks = [];
      state.blankType = "random";
      state.poemStart = Date.now();
      state.blankCount = 8;
      state.mode = state.mode || "voice";
      state.stealth = false;
      resetVoice();
      resetWrite();
      resetBlankRun();
      drawRecite();
      if (state.mode === "blank") loadBlanks();
    }).catch(function (e) {
      view.innerHTML = '<div class="page"><div class="empty">' + esc(e.message) + "</div></div>";
    });
  }

  function hidePanelHTML() {
    if (!state.hideMode) return "";
    return '<div class="hide-panel"><span class="hide-label">隐藏已开启</span>' +
      '<span class="hide-tip">' + (state.hidePick === "para"
        ? "点任意一段可单独显示或重新隐藏。"
        : (state.hidePick === "sent" ? "点任意一句可单独显示或重新隐藏。"
          : "点任意汉字/词语可单独显示或重新隐藏。")) +
      '</span><button class="chip hide-show" type="button" data-hide="show">全部显示</button>' +
      '<button class="chip hide-exit" type="button" data-hide="exit">退出隐藏</button></div>';
  }

  function clearHide() {
    state.hideMode = false;
    state.hideAll = true;
    state.hideRevealed = {};
    state.hideHidden = {};
    state.hideChars = {};
  }

  function applyHideAll() {
    if (state.mode === "blank") {
      resetBlankRun();
      state.mode = "voice";
      state.result = null;
      setStealth(false);
      drawRecite();
    }
    state.hideMode = true;
    state.hidePick = "para";
    state.hideAll = true;
    state.hideRevealed = {};
    state.hideHidden = {};
    paintHideUI();
    toast("已隐藏整首，点任意一段可显示");
  }

  function applyHideSelection(unit, selected) {
    if (state.mode === "blank") {
      resetBlankRun();
      state.mode = "voice";
      state.result = null;
      setStealth(false);
      drawRecite();
    }
    state.hideMode = true;
    state.hideAll = false;
    state.hideRevealed = {};
    state.hideHidden = {};
    if (unit === "para") {
      state.hidePick = "para";
      selected.forEach(function (li) { state.hideHidden["p" + li] = true; });
    } else if (unit === "sent") {
      state.hidePick = "sent";
      selected.forEach(function (si) { state.hideHidden["s" + si] = true; });
    } else {
      state.hidePick = "char";
      selected.forEach(function (pos) { state.hideHidden["x" + pos] = true; });
    }
    paintHideUI();
    toast("已隐藏所选内容，点遮住的位置可显示");
  }

  function paintHideUI() {
    var wrap = document.getElementById("hidePanelWrap");
    if (wrap) { wrap.innerHTML = hidePanelHTML(); bindHidePanel(); }
    var hb = document.getElementById("hideBtn");
    if (hb) {
      hb.classList.toggle("on", state.hideMode);
      hb.textContent = (state.hideMode ? "隐藏中" : "隐藏") + " ▾";
    }
    drawBody();
  }

  function bindHidePanel() {
    Array.prototype.forEach.call(document.querySelectorAll("#hidePanelWrap [data-hide]"), function (b) {
      b.addEventListener("click", function () {
        clearHide();
        paintHideUI();
      });
    });
  }

  function setStealth(on) {
    state.stealth = !!on;
    paintStealth();
  }

  function paintStealth() {
    var scene = document.querySelector(".recite-scene");
    if (scene) scene.classList.toggle("stealth", !!state.stealth);
  }

  function fmtDuration(sec) {
    sec = Math.max(0, Math.round(sec || 0));
    if (sec < 60) return sec + " 秒";
    var m = Math.floor(sec / 60), s = sec % 60;
    if (m < 60) return m + " 分" + (s ? " " + s + " 秒" : "");
    var h = Math.floor(m / 60);
    return h + " 小时 " + (m % 60) + " 分";
  }

  function drawRecite() {
    var poem = state.poem;
    if (!poem) return;
    var pq = ensurePoemQueue();
    var pidx = -1;
    for (var pi = 0; pi < pq.length; pi++) { if (pq[pi].id === poem.id) { pidx = pi; break; } }
    if (pidx >= 0) state.poemQueueIndex = pidx;
    var poemInQueue = pidx >= 0;
    var starred = state.favorites.has(poem.id);
    var hide = state.hideMode;
    var html = '<div class="page recite-scene' + (hide ? " hide-mode" : "") + (state.stealth ? " stealth" : "") + '">' +
      '<div class="card quote-card" id="quoteBox"></div>' +
      '<div class="card poem-card">' +
      '<div class="poem-head"><div><h1 class="poem-title">' + esc(poem.title) + '<span class="stealth-badge">专注中 · 原文已隐藏</span></h1>' +
      '<div class="poem-meta">' + esc(poem.dynasty) + " · " +
      (poem.custom ? '<span class="author-plain">' + esc(poem.author) + '</span> <span class="stage-pill">自背</span>'
        : '<a class="author-link" href="#author/' + encodeURIComponent(poem.author) + '" title="查看作者主页">' + esc(poem.author) + " ›</a>" +
          (poem.stage ? ' <span class="stage-pill">' + esc(poem.stage) + "</span>" : "")) + "</div></div>" +
      '<div class="poem-head-acts">' +
      (poem.custom ? "" : '<button class="star ' + (starred ? "on" : "") + '" id="starBtn" aria-label="收藏">' + (starred ? "★" : "☆") + "</button>") +
      '<button class="chip another" id="another">换一首</button>' +
      '<button class="chip lucky-chip" id="luckyBtn">今日诗签</button>' +
      '<button class="chip queue-btn" id="queueToggleBtn">' + (poemInQueue ? "✓ 在诗单中" : "＋ 加入诗单") + '</button>' +
      '<button class="chip queue-btn" id="queueBtn">📃 诗单列表 ' + pq.length + '</button>' +
      "</div></div>" +
      '<div class="poem-main">' +
      '<div class="poem-tools">' +
      '<button class="chip ' + (state.pinyin ? "on" : "") + '" id="togglePy">注音</button>' +
      '<button class="chip ' + (state.trans ? "on" : "") + '" id="toggleTrans">翻译</button>' +
      '<div class="tool-drop" id="ttsDrop">' +
      '<button class="chip tts-btn" id="ttsBtn" type="button" aria-haspopup="true" aria-expanded="false">' + (state.ttsPlaying ? "⏹ 停止朗读" : "🔊 朗读") + ' <i class="caret">▾</i></button>' +
      '<div class="tool-menu" role="menu">' +
      '<div class="tool-menu-head"><b>选择朗读范围</b><span>整首、单段、单句，或单字正音</span></div>' +
      '<div class="tool-menu-grid">' +
      '<button type="button" data-tts="all"><span class="tm-ico warm">🎧</span><span class="tm-txt"><b>整首朗读</b><small>从第一句读到末句</small></span></button>' +
      '<button type="button" data-tts="para"><span class="tm-ico gold">段</span><span class="tm-txt"><b>按段自选</b><small>挑出想听的诗段</small></span></button>' +
      '<button type="button" data-tts="sent"><span class="tm-ico violet">句</span><span class="tm-txt"><b>按句自选</b><small>点选一句或几句</small></span></button>' +
      '<button type="button" data-tts="char"><span class="tm-ico pink">字</span><span class="tm-txt"><b>按字自选</b><small>单字正音，逐字听</small></span></button>' +
      "</div></div></div>" +
      '<div class="tool-drop" id="hideDrop">' +
      '<button class="chip ' + (hide ? "on" : "") + '" id="hideBtn" type="button" aria-haspopup="true" aria-expanded="false">' + (hide ? "🙈 隐藏中" : "🙈 隐藏") + ' <i class="caret">▾</i></button>' +
      '<div class="tool-menu" role="menu">' +
      '<div class="tool-menu-head"><b>选择隐藏范围</b><span>遮住想不起来的部分，点一下还能偷看</span></div>' +
      '<div class="tool-menu-grid">' +
      '<button type="button" data-hide-act="all"><span class="tm-ico violet">全</span><span class="tm-txt"><b>整首隐藏</b><small>原文与译文全部遮住</small></span></button>' +
      '<button type="button" data-hide-act="para"><span class="tm-ico gold">段</span><span class="tm-txt"><b>按段自选</b><small>选择要遮住的段落</small></span></button>' +
      '<button type="button" data-hide-act="sent"><span class="tm-ico sky">句</span><span class="tm-txt"><b>按句自选</b><small>选择要遮住的句子</small></span></button>' +
      '<button type="button" data-hide-act="char"><span class="tm-ico pink">字</span><span class="tm-txt"><b>按字自选</b><small>只留下要考的字</small></span></button>' +
      '<button type="button" data-hide-act="show"><span class="tm-ico jade">显</span><span class="tm-txt"><b>全部显示</b><small>退出隐藏，恢复原文</small></span></button>' +
      "</div></div></div>" +
      '<button class="chip plan-add-chip" id="poemPlanBtn" type="button">＋ 加入计划</button>' +
      '<a class="chip" href="#poem/' + poem.id + '">详情</a>' +
      "</div>" +
      '<div id="hidePanelWrap">' + hidePanelHTML() + "</div>" +
      '<div class="poem-body' + (state.pinyin ? " pinyin" : "") +
        (state.mode === "blank" && state.manualBlank ? " manual-pick" : "") +
        (state.mode === "blank" && state.manualBlank && state.blankUnit === "sentence" ? " manual-pick-sentence" : "") +
        (hide ? " hide-on hide-" + state.hidePick : "") + '" id="poemBody">' +
      poemBodyHTML(poem, {
        pinyin: state.pinyin,
        blanks: null,
        sentenceBlanks: null,
        answers: state.answers, result: state.result,
        hide: hide ? { pick: state.hidePick, isHidden: isItemHidden } : null
      }) + "</div>" +
      '<div id="transBox">' + translationHTML(poem) + "</div>" +
      "</div>" +
      "</div>" +
      '<div class="card practice">' +
      '<div class="mode-tabs">' +
      '<button class="mode-tab ' + (state.mode === "voice" ? "on" : "") + '" data-mode="voice">背诵</button>' +
      '<button class="mode-tab ' + (state.mode === "text" ? "on" : "") + '" data-mode="text">默写</button>' +
      '<button class="mode-tab ' + (state.mode === "blank" ? "on" : "") + '" data-mode="blank">挖空</button>' +
      "</div>" +
      '<div class="hint-bar"><button class="btn small ghost" id="hintBtn">💡 卡住了？给点提示</button>' +
      '<span class="sub" id="hintMeta"></span></div>' +
      '<div class="hint-box" id="hintBox"></div>' +
      '<div id="practicePanel"></div>' +
      "</div>" +
      '<div id="resultBox"></div>' +
      '<div id="luckyModal"></div>' +
      "</div>";

    view.innerHTML = html;
    mountQuote(document.getElementById("quoteBox"));
    var starBtn = document.getElementById("starBtn");
    if (starBtn) starBtn.addEventListener("click", toggleFavorite);
    document.getElementById("another").addEventListener("click", anotherPoem);
    bindReciteToolDrops();
    var hintBtn = document.getElementById("hintBtn");
    if (hintBtn) hintBtn.addEventListener("click", nextHint);
    var luckyBtn = document.getElementById("luckyBtn");
    if (luckyBtn) luckyBtn.addEventListener("click", openLucky);
    var queueBtn = document.getElementById("queueBtn");
    if (queueBtn) queueBtn.addEventListener("click", openQueueModal);
    var queueToggleBtn = document.getElementById("queueToggleBtn");
    if (queueToggleBtn) queueToggleBtn.addEventListener("click", function () {
      var list = ensurePoemQueue().slice();
      var at = -1;
      for (var qi = 0; qi < list.length; qi++) { if (Number(list[qi].id) === Number(poem.id)) { at = qi; break; } }
      if (at >= 0) {
        if (list.length <= 1) return toast("诗单至少保留一首");
        list.splice(at, 1);
        state.poemQueue = list;
        state._queueInited = true;
        state.poemQueueIndex = Math.max(0, Math.min(list.length - 1, Number(state.poemQueueIndex) || 0));
        writePoemQueue();
        toast("已移出诗单");
      } else {
        list.push({ id: poem.id, title: poem.title, author: poem.author || "佚名", dynasty: poem.dynasty || "" });
        state.poemQueue = list;
        state._queueInited = true;
        state.poemQueueIndex = list.length - 1;
        writePoemQueue();
        toast("已加入诗单，共 " + list.length + " 篇");
      }
      render();
    });
    var planBtn = document.getElementById("poemPlanBtn");
    if (planBtn) planBtn.addEventListener("click", function () {
      openPlanPickModal({ poemIds: [poem.id], action: "add" });
    });
    var pyBtn = document.getElementById("togglePy");
    if (pyBtn) pyBtn.addEventListener("click", function (e) {
      state.pinyin = !state.pinyin;
      e.currentTarget.classList.toggle("on", state.pinyin);
      drawBody();
      if (state.pinyin && !(state.poem.py_show || []).some(function (x) { return x; })) {
        toast("这篇都是常用字，没有需要注音的字");
      }
    });
    var trBtn = document.getElementById("toggleTrans");
    if (trBtn) trBtn.addEventListener("click", function (e) {
      state.trans = !state.trans;
      e.currentTarget.classList.toggle("on", state.trans);
      var box = document.getElementById("transBox");
      if (box) box.innerHTML = translationHTML(state.poem);
    });
    Array.prototype.forEach.call(document.querySelectorAll(".mode-tab"), function (b) {
      b.addEventListener("click", function () { switchMode(b.dataset.mode); });
    });
    var bodyBox = document.getElementById("poemBody");
    if (bodyBox) {
      bodyBox.addEventListener("click", onPoemBodyClick);
      bodyBox.addEventListener("input", onPoemBodyInput);
    }
    bindHidePanel();
    drawPractice();
    drawHint();
    if (state.result) drawResult();
  }

  /* ------------------------------------------------------------ 工具下拉 / 自选面板 */
  function closeToolMenus() {
    Array.prototype.forEach.call(document.querySelectorAll(".tool-drop.open"), function (d) {
      d.classList.remove("open");
      d.classList.remove("up");
      var menu = d.querySelector(".tool-menu");
      if (menu) {
        menu.style.position = "";
        menu.style.left = "";
        menu.style.top = "";
        menu.style.right = "";
        menu.style.bottom = "";
        menu.style.width = "";
      }
      var b = d.querySelector("button[aria-haspopup]");
      if (b) b.setAttribute("aria-expanded", "false");
    });
  }

  // 菜单用 fixed 定位并按视口夹紧：既不会被卡片裁切，也不会在窄屏上跑出屏幕
  function placeToolMenu(drop) {
    var btn = drop.querySelector("button[aria-haspopup]");
    var menu = drop.querySelector(".tool-menu");
    if (!btn || !menu) return;
    var b = btn.getBoundingClientRect();
    var w = menu.offsetWidth;
    var h = menu.offsetHeight;
    var vw = window.innerWidth;
    var vh = window.innerHeight;
    var left = Math.max(8, Math.min(b.left, vw - w - 8));
    var top = b.bottom + 6;
    if (top + h > vh - 8) top = Math.max(8, b.top - h - 6);
    menu.style.position = "fixed";
    menu.style.left = left + "px";
    menu.style.top = top + "px";
    menu.style.right = "auto";
    menu.style.bottom = "auto";
    menu.style.width = w + "px";
  }

  function toggleToolDrop(drop) {
    var wasOpen = drop.classList.contains("open");
    closeToolMenus();
    if (!wasOpen) {
      drop.classList.add("open");
      var b = drop.querySelector("button[aria-haspopup]");
      if (b) b.setAttribute("aria-expanded", "true");
      placeToolMenu(drop);
    }
  }

  function bindReciteToolDrops() {
    Array.prototype.forEach.call(document.querySelectorAll(".tool-drop"), function (drop) {
      var main = drop.querySelector("button[aria-haspopup]");
      if (main) main.addEventListener("click", function (e) {
        e.stopPropagation();
        toggleToolDrop(drop);
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("#ttsDrop [data-tts]"), function (b) {
      b.addEventListener("click", function () {
        closeToolMenus();
        var act = b.dataset.tts;
        if (act === "all") {
          if (state.ttsPlaying) stopTts(); else toggleReadPoem();
          return;
        }
        openSpanPicker("朗读", act, function (values) {
          readSelection(act, values);
        });
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("#hideDrop [data-hide-act]"), function (b) {
      b.addEventListener("click", function () {
        closeToolMenus();
        var act = b.dataset.hideAct;
        if (act === "show") {
          clearHide();
          paintHideUI();
          toast("已显示全文，退出隐藏");
          return;
        }
        if (act === "all") { applyHideAll(); return; }
        openSpanPicker("隐藏", act, function (values) {
          if (act === "word") {
            var occ = wordOccurrences(values);
            values = occ.map(function (o) { return o.positions[0]; });
          }
          if (!values.length) return toast("至少选择一项");
          applyHideSelection(act, values);
        });
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("#blankDrop [data-blank-act]"), function (b) {
      b.addEventListener("click", function () {
        closeToolMenus();
        handleBlankAction(b.dataset.blankAct);
      });
    });
  }

  function readSelection(unit, values) {
    if (!state.poem || !values.length) return;
    var text = "";
    var label = "";
    if (unit === "para") {
      var lines = String(state.poem.content || "").split("\n");
      text = values.map(function (li) { return (lines[li] || "").trim(); }).filter(Boolean).join("，");
      label = "所选 " + values.length + " 段";
    } else if (unit === "sent") {
      var sents = state.poem.sentences || [];
      text = values.map(function (si) {
        var s = sents.filter(function (x) { return x.index === si; })[0];
        return s ? String(s.text || "").trim() : "";
      }).filter(Boolean).join("，");
      label = "所选 " + values.length + " 句";
    } else if (unit === "word") {
      text = values.join("，");
      label = "所选词语：" + values.slice(0, 6).join("、") + (values.length > 6 ? "…" : "");
    } else {
      var plain = state.poem.plain || "";
      text = values.map(function (pos) { return plain.charAt(pos); }).filter(Boolean).join("，");
      label = "所选 " + values.length + " 字";
    }
    if (!text) return toast("所选内容为空");
    startAudio("/api/tts?text=" + encodeURIComponent(text), text, label);
  }

  function poemWordCandidates(poem) {
    var out = [], seen = {};
    (poem.notes || []).forEach(function (n) {
      var w = String((n && n.w) || "").trim();
      if (w && !seen[w] && /^[\u4e00-\u9fa5]{1,6}$/.test(w)) { seen[w] = true; out.push(w); }
    });
    var lines = String(poem.content || "").split("\n");
    lines.forEach(function (line) {
      var segs = line.split(/[^\u4e00-\u9fa5]+/);
      segs.forEach(function (seg) {
        for (var i = 0; i + 1 < seg.length; i++) {
          var w = seg.slice(i, i + 2);
          if (!seen[w] && out.length < 120) { seen[w] = true; out.push(w); }
        }
      });
    });
    return out;
  }

  function wordOccurrences(words, poem) {
    var p = poem || state.poem || {};
    var plain = String(p.plain || "");
    var used = {};
    var occ = [];
    (words || []).forEach(function (w) {
      w = String(w || "").trim();
      if (!w) return;
      var from = 0;
      while (from <= plain.length - w.length) {
        var idx = plain.indexOf(w, from);
        if (idx < 0) break;
        from = idx + w.length;
        var positions = [];
        var overlap = false;
        for (var k = 0; k < w.length; k++) {
          if (used[idx + k]) { overlap = true; break; }
          positions.push(idx + k);
        }
        if (!overlap) {
          positions.forEach(function (pos) { used[pos] = true; });
          occ.push({ word: w, positions: positions });
        }
      }
    });
    occ.sort(function (a, b) { return a.positions[0] - b.positions[0]; });
    return occ;
  }

  function openSpanPicker(goal, unit, onConfirm) {
    if (!state.poem) return;
    var p = state.poem;
    var lines = String(p.content || "").split("\n");
    var sents = p.sentences || [];
    var items = [];
    var unitLabel = { para: "段", sent: "句", word: "词", char: "字" }[unit] || "句";
    if (unit === "para") {
      lines.forEach(function (line, li) {
        if (line.trim()) items.push({ val: li, label: line.trim(), sub: "第 " + (items.length + 1) + " 段" });
      });
    } else if (unit === "sent") {
      sents.forEach(function (s) {
        items.push({ val: s.index, label: String(s.text || "").trim(), sub: "第 " + (s.index + 1) + " 句" });
      });
    } else if (unit === "word") {
      poemWordCandidates(p).forEach(function (w) {
        items.push({ val: w, label: w, sub: "" });
      });
    } else {
      var plain = p.plain || "";
      for (var i = 0; i < plain.length; i++) {
        if (isHan(plain.charAt(i))) {
          items.push({ val: i, label: plain.charAt(i), sub: "#" + (i + 1), charMode: true });
        }
      }
    }
    var body = items.map(function (it, i) {
      if (unit === "char") {
        return '<label class="span-pick-item char-item" title="第 ' + (i + 1) + ' 字"><input class="sp-input" type="checkbox" data-pick value="' + it.val + '">' +
          '<span class="span-pick-check"></span><span class="span-pick-body"><b>' + esc(it.label) + '</b><i>' + (i + 1) + '</i></span></label>';
      }
      if (unit === "word") {
        return '<label class="span-pick-item word-item"><input class="sp-input" type="checkbox" data-pick value="' + esc(it.val) + '">' +
          '<span class="span-pick-check"></span><span class="span-pick-body"><b>' + esc(it.label) + "</b></span></label>";
      }
      var no = ("0" + (i + 1)).slice(-2);
      return '<label class="span-pick-item"><input class="sp-input" type="checkbox" data-pick value="' + esc(it.val) + '">' +
        '<span class="pick-seq">' + no + '</span><span class="span-pick-body"><b>' + esc(it.label) + "</b>" +
        (it.sub ? "<i>" + esc(it.sub) + "</i>" : "") + '</span><span class="span-pick-check"></span></label>';
    }).join("");
    var goalIcon = goal === "朗读" ? "🔊" : (goal === "隐藏" ? "🙈" : "✏️");
    var goalKicker = goal === "朗读" ? "听见诗句的声韵" : (goal === "隐藏" ? "留住记忆的线索" : "定制作答范围");
    var goalDesc = unit === "word" ? "可多选词语，会作用于这个词在全文中的所有出现。"
      : (unit === "char" ? "点一下选中这个字，再点一次取消；也可以全选或清空。" : "可多选" + unitLabel + "，选中后点「确定」即可生效。");
    showModal(
      '<div class="picker-hero">' +
      '<div class="picker-title"><span class="picker-ico">' + goalIcon + '</span>' +
      '<div class="picker-title-text"><span class="picker-kicker">' + goalKicker + '</span>' +
      '<h3>' + esc(goal) + " · 自选" + unitLabel + '</h3><p>' + esc(goalDesc) + "</p></div>" +
      '<button class="picker-close" type="button" data-close="1" aria-label="关闭">×</button></div>' +
      '<div class="picker-summary"><span class="pick-count" id="spanPickCount">已选 0 ' + unitLabel + '</span>' +
      '<div class="pick-actions"><button class="pick-act" type="button" id="spanPickAll"><i>✓</i>全选</button>' +
      '<button class="pick-act ghost" type="button" id="spanPickNone">清空</button></div></div></div>' +
      '<div class="span-pick-scroll"><div class="span-pick-grid' + (unit === "char" ? " char-grid" : "") + (unit === "para" ? " para-grid" : "") + (unit === "word" ? " word-grid" : "") +
      '" id="spanPickGrid">' + (body || '<div class="empty">没有可选内容</div>') + "</div></div>" +
      '<div class="picker-foot"><div class="picker-tip"><span class="picker-tip-dot"></span><span id="spanPickHint">选好后点「确定」即可生效</span></div>' +
      '<div class="picker-foot-btns"><button class="btn ghost" type="button" data-close="1">取消</button>' +
      '<button class="btn primary picker-ok" type="button" id="spanPickOk">确定选择</button></div></div>',
      "span-pick-card"
    );
    var grid = document.getElementById("spanPickGrid");
    var hintBox = document.getElementById("spanPickHint");
    var picked = Object.create(null);
    var pickedCount = 0;
    function upd() {
      var cnt = document.getElementById("spanPickCount");
      if (cnt) cnt.textContent = "已选 " + pickedCount + " " + unitLabel;
      if (hintBox) hintBox.textContent = pickedCount ? "已选好 " + pickedCount + " " + unitLabel + "，点「确定选择」即可生效" : "选好后点「确定选择」即可生效";
    }
    if (grid) grid.addEventListener("change", function (e) {
      var b = e.target;
      if (!b || !b.matches || !b.matches("[data-pick]")) return;
      if (b.checked) {
        if (!picked[b.value]) { picked[b.value] = 1; pickedCount++; }
      } else if (picked[b.value]) {
        delete picked[b.value]; pickedCount--;
      }
      var lab = b.closest ? b.closest(".span-pick-item") : null;
      if (lab) lab.classList.toggle("on", b.checked);
      upd();
    });
    upd();
    var allBtn = document.getElementById("spanPickAll");
    if (allBtn) allBtn.addEventListener("click", function () {
      if (!grid) return;
      var boxes = grid.querySelectorAll("[data-pick]");
      picked = Object.create(null); pickedCount = 0;
      for (var i = 0; i < boxes.length; i++) {
        var b = boxes[i];
        b.checked = true;
        if (!picked[b.value]) { picked[b.value] = 1; pickedCount++; }
        var lab = b.closest ? b.closest(".span-pick-item") : null;
        if (lab) lab.classList.add("on");
      }
      upd();
    });
    var noneBtn = document.getElementById("spanPickNone");
    if (noneBtn) noneBtn.addEventListener("click", function () {
      if (!grid) return;
      var boxes = grid.querySelectorAll("[data-pick]");
      picked = Object.create(null); pickedCount = 0;
      for (var i = 0; i < boxes.length; i++) {
        boxes[i].checked = false;
        var lab = boxes[i].closest ? boxes[i].closest(".span-pick-item") : null;
        if (lab) lab.classList.remove("on");
      }
      upd();
    });
    var ok = document.getElementById("spanPickOk");
    if (ok) ok.addEventListener("click", function () {
      if (!grid) return;
      var boxes = grid.querySelectorAll("[data-pick]");
      var vals = [];
      for (var i = 0; i < boxes.length; i++) {
        if (!boxes[i].checked) continue;
        if (unit === "word") { if (boxes[i].value) vals.push(boxes[i].value); }
        else { var n = parseInt(boxes[i].value, 10); if (!isNaN(n)) vals.push(n); }
      }
      if (!vals.length) return toast("请至少选择一项");
      hideModal();
      onConfirm(vals);
    });
  }

  function prepareBlankBase() {
    resetVoice();
    resetWrite();
    resetBlankRun();
    clearHide();
    clearTimeout(state.hintTimer);
    state.hintTimer = null;
    state.hintLevel = 0;
    state.hintShown = false;
    state.mode = "blank";
    state.result = null;
    state.resultNewAch = [];
    state.answers = {};
    state.stealth = false;
    state.manualBlank = false;
  }

  function handleBlankAction(act) {
    if (!state.poem) return;
    if (act === "random") {
      prepareBlankBase();
      state.blankType = "random";
      state.blankUnit = "char";
      if ([5, 8, 12, 16].indexOf(state.blankCount) < 0) state.blankCount = 8;
      state.blanks = []; state.sentenceBlanks = []; state.wordBlanks = [];
      drawRecite();
      loadBlanks();
      return;
    }
    if (act === "whole") {
      prepareBlankBase();
      state.blankType = "whole";
      state.blankUnit = "sentence";
      state.sentenceBlanks = (state.poem.sentences || []).map(function (s) { return s.index; });
      state.blanks = []; state.wordBlanks = [];
      drawRecite();
      toast("已选整首（逐句挖空），点「开始挖空」隐藏原文并计时");
      return;
    }
    if (["para", "sent", "char"].indexOf(act) < 0) return;
    openSpanPicker("挖空", act, function (values) {
      prepareBlankBase();
      state.blankType = "pick_" + act;
      if (act === "para") {
        var sents = state.poem.sentences || [];
        state.blankUnit = "sentence";
        state.sentenceBlanks = sents.filter(function (s) {
          var li = s.line !== undefined ? s.line : 0;
          return values.indexOf(li) >= 0;
        }).map(function (s) { return s.index; });
        state.blanks = []; state.wordBlanks = [];
        if (!state.sentenceBlanks.length) {
          // 句子信息缺失时退回按行挖空
          state.sentenceBlanks = [];
          toast("所选段落没有可挖空的句子");
          drawRecite();
          return;
        }
      } else if (act === "sent") {
        state.blankUnit = "sentence";
        state.sentenceBlanks = values.slice().sort(function (a, b) { return a - b; });
        state.blanks = []; state.wordBlanks = [];
      } else {
        state.blankUnit = "char";
        state.blanks = values.slice().sort(function (a, b) { return a - b; });
        state.wordBlanks = state.blanks.map(function (pos) {
          return { word: state.poem.plain.charAt(pos), positions: [pos] };
        });
        state.sentenceBlanks = [];
      }
      state.answers = {};
      drawRecite();
      toast("已选好挖空范围，点「开始挖空」隐藏原文并计时");
    });
  }

  function isItemHidden(key) {
    if (state.hideAll) return !state.hideRevealed[key];
    return !!state.hideHidden[key];
  }

  function charPlainInfo(poem, pos) {
    var lines = String(poem.content || "").split("\n");
    var P = 0, I = 0;
    for (var li = 0; li < lines.length; li++) {
      var arr = Array.from(lines[li]);
      if (pos < P + arr.length) {
        var offset = pos - P;
        return { ch: arr[offset], idx: I + offset };
      }
      P += arr.length;
      I += arr.length + 1;
    }
    return null;
  }

  function charDisplayHTML(pos, hidden) {
    var poem = state.poem;
    if (hidden) {
      return '<span class="hide-mask inline-mask char-masked" data-hpos="x' + pos + '" data-pos="' + pos + '" title="点按显示">·</span>';
    }
    var info = charPlainInfo(poem, pos);
    if (!info) return "";
    var contentLen = Array.from(String(poem.content || "")).length;
    var pyOk = !!(poem.py_chars && poem.py_chars.length === contentLen);
    var pyShowOk = !!(poem.py_show && poem.py_show.length === contentLen);
    var py = pyOk ? poem.py_chars[info.idx] : "";
    var needPy = pyShowOk ? !!poem.py_show[info.idx] : !!py;
    if (state.pinyin && isHan(info.ch) && py && needPy) {
      return '<span class="ch" data-pos="' + pos + '">' + esc(info.ch) + "<i>" + esc(py) + "</i></span>";
    }
    return '<span class="zi-char" data-pos="' + pos + '">' + esc(info.ch) + "</span>";
  }

  // 点按隐藏项时只替换目标节点，不重绘整篇正文，长诗切换也不卡顿
  function patchHiddenItem(key, hidden) {
    var pick = state.hidePick;
    var box = document.getElementById("poemBody");
    if (!box) return;
    if (pick === "para") {
      var li = key.slice(1);
      var el = box.querySelector('.poem-line[data-para="' + li + '"]');
      if (!el) return;
      if (hidden) {
        if (el.querySelector(".para-mask")) return;
        el._origHTML = el.innerHTML;
        el.classList.add("hidden-para");
        el.innerHTML = '<span class="hide-mask para-mask">此段已隐藏 · 点按显示</span>';
      } else if (el._origHTML !== undefined) {
        el.innerHTML = el._origHTML;
        delete el._origHTML;
        el.classList.remove("hidden-para");
      } else {
        drawBody();
      }
      return;
    }
    if (pick === "sent") {
      var sidx = key.slice(1);
      var sent = box.querySelector('.sentence[data-sidx="' + sidx + '"]');
      if (!sent) return;
      if (hidden) {
        if (sent.classList.contains("hidden-sent")) return;
        sent._origHTML = sent.innerHTML;
        sent.classList.add("hidden-sent");
        sent.innerHTML = '<span class="hide-mask sent-mask">··· 点按显示 ···</span>';
      } else if (sent._origHTML !== undefined) {
        sent.innerHTML = sent._origHTML;
        delete sent._origHTML;
        sent.classList.remove("hidden-sent");
      } else {
        drawBody();
      }
      return;
    }
    if (pick === "char") {
      var pos = key.slice(1);
      var old = box.querySelector('[data-pos="' + pos + '"]');
      if (!old || !old.parentNode) return;
      var tmp = document.createElement("span");
      tmp.innerHTML = charDisplayHTML(pos, hidden);
      if (tmp.firstChild) old.parentNode.replaceChild(tmp.firstChild, old);
    }
  }

  function toggleItemHidden(key) {
    if (state.hideAll) {
      if (state.hideRevealed[key]) delete state.hideRevealed[key];
      else state.hideRevealed[key] = true;
    } else {
      if (state.hideHidden[key]) delete state.hideHidden[key];
      else state.hideHidden[key] = true;
    }
    patchHiddenItem(key, isItemHidden(key));
  }

  function toggleHideMode() {
    if (!state.hideMode) {
      if (state.mode === "blank") {
        toast("挖空需要看原文，请先切到语音或默写");
        return;
      }
      state.hideMode = true;
      state.hideAll = true;
      state.hidePick = "sent";
      state.hideRevealed = {};
      state.hideHidden = {};
    } else {
      state.hideMode = false;
    }
    paintHideUI();
  }

  function hintLines() {
    var p = state.poem || {};
    var sents = (p.sentences || []).map(function (s) { return String(s.text || "").trim(); }).filter(Boolean);
    if (sents.length) return sents;
    return String(p.content || "").split("\n").map(function (s) { return s.trim(); }).filter(Boolean);
  }

  function nextHint() {
    clearTimeout(state.hintTimer);
    state.hintLevel = state.hintLevel >= 3 ? 1 : state.hintLevel + 1;
    state.hintShown = true;
    drawHint();
    state.hintTimer = setTimeout(function () {
      state.hintTimer = null;
      state.hintShown = false;
      drawHint();
    }, 9000);
  }

  function hideHint(manual) {
    clearTimeout(state.hintTimer);
    state.hintTimer = null;
    state.hintShown = false;
    drawHint();
    if (manual) toast("已收起提示");
  }

  function drawHint() {
    var box = document.getElementById("hintBox");
    var meta = document.getElementById("hintMeta");
    if (!box || !state.poem) return;
    var lvl = state.hintLevel || 0;
    var lines = hintLines();
    if (meta) meta.textContent = lvl ? ("提示 " + lvl + " / 3") : "";
    if (!lvl || !lines.length) {
      box.classList.remove("on");
      box.innerHTML = "";
      return;
    }
    var text = "";
    if (lvl === 1) {
      text = "全篇共 " + lines.length + " 句。每句开头是：" + lines.map(function (l) { return l.charAt(0); }).join("、") + "。";
    } else if (lvl === 2) {
      text = lines.map(function (l) { return l.slice(0, 2) + "……"; }).join("　");
    } else {
      text = lines.map(function (l) { return l.slice(0, Math.max(2, Math.ceil(l.length / 2))) + "……"; }).join("　");
    }
    box.innerHTML = '<div class="hint-inner"><button class="hint-close" id="hintClose" type="button">收起</button>' +
      '<b>小提示</b> ' + esc(text) + '</div>';
    box.classList.toggle("on", !!state.hintShown);
    var close = document.getElementById("hintClose");
    if (close) close.addEventListener("click", function () { hideHint(true); });
  }

  /* ------------------------------------------------------------ 语音朗读 */
  function stopTts() {
    if (state.ttsAudio) {
      try { state.ttsAudio.pause(); } catch (e) { /* ignore */ }
      state.ttsAudio = null;
    }
    if (window.speechSynthesis) {
      try { window.speechSynthesis.cancel(); } catch (e) { /* ignore */ }
    }
    state.ttsPlaying = false;
    paintTtsUI();
  }

  function paintTtsUI() {
    Array.prototype.forEach.call(document.querySelectorAll(".tts-btn"), function (b) {
      b.innerHTML = state.ttsPlaying ? '⏹ 停止 <i class="caret">▾</i>' : '🔊 朗读 <i class="caret">▾</i>';
      b.classList.toggle("on", state.ttsPlaying);
    });
  }

  function setTtsStatus(label) {
    var st = document.getElementById("ttsPickStatus");
    if (st) st.textContent = label || "";
  }

  function startAudio(url, fallbackText, label) {
    stopTts();
    var a = new Audio(url);
    state.ttsAudio = a;
    state.ttsPlaying = true;
    paintTtsUI();
    setTtsStatus(label ? "正在朗读：" + label : "");
    a.onended = function () {
      if (state.ttsAudio === a) { state.ttsAudio = null; state.ttsPlaying = false; paintTtsUI(); }
      setTtsStatus(label ? "已读完：" + label : "");
    };
    a.onerror = function () {
      if (state.ttsAudio === a) { state.ttsAudio = null; state.ttsPlaying = false; paintTtsUI(); }
      fallbackReadAloud(fallbackText, label);
    };
    var play = a.play();
    if (play && play.catch) play.catch(function () {
      if (state.ttsAudio === a) { state.ttsAudio = null; state.ttsPlaying = false; paintTtsUI(); }
      fallbackReadAloud(fallbackText, label);
    });
  }

  function toggleReadPoem() {
    if (state.ttsPlaying) { stopTts(); return; }
    if (!state.poem) return;
    startAudio("/api/tts?poem_id=" + state.poem.id + "&part=all",
      "《" + state.poem.title + "》" + state.poem.author + "。" + state.poem.content, "整首《" + state.poem.title + "》");
  }

  function fallbackReadAloud(text, label) {
    if (!window.speechSynthesis || !window.SpeechSynthesisUtterance || !state.poem) {
      setTtsStatus("");
      toast("朗读暂不可用，请确认设备扬声器正常");
      return;
    }
    try {
      window.speechSynthesis.cancel();
      var u = new SpeechSynthesisUtterance(text || ("《" + state.poem.title + "》" + state.poem.author + "。" + state.poem.content));
      u.lang = "zh-CN";
      u.rate = 0.9;
      u.onend = function () { state.ttsPlaying = false; paintTtsUI(); setTtsStatus(label ? "已读完：" + label : ""); };
      u.onerror = function () { state.ttsPlaying = false; paintTtsUI(); };
      state.ttsPlaying = true;
      paintTtsUI();
      setTtsStatus(label ? "正在朗读：" + label : "");
      window.speechSynthesis.speak(u);
    } catch (e) {
      state.ttsPlaying = false;
      paintTtsUI();
      toast("朗读暂不可用");
    }
  }

  function playTextTts(text, label) {
    text = String(text || "").trim();
    if (!text) { toast("请先输入要朗读的字词"); return; }
    startAudio("/api/tts?text=" + encodeURIComponent(text), text, label || text);
  }

  function playSentenceTts(sidx) {
    if (!state.poem) return;
    var sents = state.poem.sentences || [];
    var item = sents[sidx];
    if (!item) return;
    playTextTts(item.text, "第 " + (sidx + 1) + " 句");
  }

  function playLineTts(li, poem) {
    poem = poem || state.poem;
    if (!poem) return;
    var lines = String(poem.content || "").split("\n");
    if (!lines[li]) return;
    playTextTts(lines[li], "第 " + (li + 1) + " 句");
  }

  function openTtsPicker() {
    if (!state.poem) return;
    var p = state.poem;
    var sents = p.sentences || [];
    var words = [], seen = {};
    (p.notes || []).forEach(function (n) {
      var w = String((n && n.w) || "").trim();
      if (w && w.length <= 6 && !seen[w]) { seen[w] = true; words.push(w); }
    });
    sents.forEach(function (s) {
      var han = String(s.text || "").replace(/[^\u4e00-\u9fa5]/g, "");
      for (var k = 0; k + 2 <= han.length && words.length < 24; k += 2) {
        var w = han.slice(k, k + 2);
        if (!seen[w]) { seen[w] = true; words.push(w); }
      }
    });
    var sentHtml = sents.length ? sents.map(function (s) {
      return '<button class="tts-sent" data-sent="' + s.index + '"><i>🔊</i><span>' + esc(s.text) + "</span></button>";
    }).join("") : '<div class="empty small-empty">这篇暂无分句信息</div>';
    var wordHtml = words.length ? words.map(function (w) {
      return '<button class="tts-word" data-word="' + esc(w) + '">' + esc(w) + "</button>";
    }).join("") : "";
    showModal(
      '<div class="modal-head"><h3>自选朗读</h3><button class="back detail-close" data-close="1">关闭</button></div>' +
      '<div class="tts-pick-top">' +
      '<button class="btn primary" id="ttsPickAll">🔊 朗读整首</button>' +
      '<button class="btn small ghost" id="ttsPickStop">⏹ 停止</button>' +
      '<span class="sub" id="ttsPickStatus"></span></div>' +
      '<div class="tts-group"><h4>按句朗读</h4><div class="tts-sent-list">' + sentHtml + "</div></div>" +
      '<div class="tts-group"><h4>字词朗读</h4>' +
      (wordHtml ? '<div class="tts-word-list">' + wordHtml + "</div>" : "") +
      '<div class="tts-custom"><input id="ttsCustomInput" maxlength="24" placeholder="输入想听的字或词，如：明月">' +
      '<button class="btn small primary" id="ttsCustomBtn">朗读</button></div></div>',
      "tts-pick-card"
    );
    document.getElementById("ttsPickAll").addEventListener("click", function () {
      toggleReadPoem();
      if (!state.ttsPlaying) setTtsStatus("已停止");
    });
    document.getElementById("ttsPickStop").addEventListener("click", function () { stopTts(); setTtsStatus("已停止"); });
    Array.prototype.forEach.call(modalCard.querySelectorAll("[data-sent]"), function (b) {
      b.addEventListener("click", function () { playSentenceTts(parseInt(b.dataset.sent, 10)); });
    });
    Array.prototype.forEach.call(modalCard.querySelectorAll("[data-word]"), function (b) {
      b.addEventListener("click", function () { playTextTts(b.dataset.word, b.dataset.word); });
    });
    var custom = document.getElementById("ttsCustomInput");
    var goCustom = function () {
      var v = (custom && custom.value || "").trim();
      if (!v) { toast("输入想听的字或词"); if (custom) custom.focus(); return; }
      playTextTts(v, v);
    };
    document.getElementById("ttsCustomBtn").addEventListener("click", goCustom);
    custom.addEventListener("keydown", function (e) { if (e.key === "Enter") goCustom(); });
  }

  function queueNextPick(dir) {
    var q = ensurePoemQueue();
    if (q.length <= 1) return null;
    var curId = state.poem ? state.poem.id : 0;
    var cur = -1;
    for (var i = 0; i < q.length; i++) { if (q[i].id === curId) { cur = i; break; } }
    if (cur < 0) cur = Math.max(0, Math.min(q.length - 1, state.poemQueueIndex || 0));
    var mode = state.poemQueueMode || "random";
    var next;
    if (mode === "random") {
      do { next = Math.floor(Math.random() * q.length); } while (next === cur && q.length > 1);
    } else if (mode === "asc") {
      next = (cur + dir + q.length) % q.length;
    } else {
      next = (cur - dir + q.length) % q.length;
    }
    state.poemQueueIndex = next;
    writePoemQueue();
    return q[next];
  }

  function anotherPoem() {
    if (!state.poem) return;
    var pick = queueNextPick(1);
    if (pick) {
      hideModal();
      location.hash = "#recite/" + pick.id;
      return;
    }
    api("/api/random-poem?exclude=" + state.poem.id).then(function (res) {
      location.hash = "#recite/" + res.poem.id;
    }).catch(function (e) { toast(e.message); });
  }

  function openQueueModal() {
    var q = ensurePoemQueue();
    var curId = state.poem ? state.poem.id : 0;
    function paint() {
      q = ensurePoemQueue();
      var mode = state.poemQueueMode || "random";
      var rows = q.map(function (it, idx) {
        return '<div class="mine-queue-row' + (it.id === curId ? " on" : "") + '">' +
          '<span class="q-idx">' + (idx + 1) + '</span>' +
          '<div style="flex:1;min-width:0"><div class="q-t">' + esc(it.title) + '</div><div class="q-s">' + esc(it.author || "佚名") + " · " + esc(it.dynasty || "") + "</div></div>" +
          '<button type="button" class="chip" data-qjump="' + it.id + '">背诵</button>' +
          '<button type="button" class="queue-row-act" data-qrm="' + idx + '">移出</button></div>';
      }).join("");
      showModal(
        '<div class="queue-modal-card">' +
        '<div class="row-between"><h3 style="margin:0">我的诗单 · ' + q.length + ' 篇</h3><button type="button" class="link-btn" data-close="1">关闭 ✕</button></div>' +
        '<div class="queue-modes">' +
          '<button type="button" class="chip' + (mode === "random" ? " on" : "") + '" data-qmode="random">🔀 随机</button>' +
          '<button type="button" class="chip' + (mode === "asc" ? " on" : "") + '" data-qmode="asc">↑ 顺序</button>' +
          '<button type="button" class="chip' + (mode === "desc" ? " on" : "") + '" data-qmode="desc">↓ 逆序</button>' +
          '<button type="button" class="chip" data-qmode="shuffle">🔁 换一批</button>' +
        '</div>' +
        '<div class="queue-modal-scroll">' + rows + '</div>' +
        '<div class="row" style="gap:8px;justify-content:space-between">' +
          '<button type="button" class="btn small ghost" id="qPrev">← 上一首</button>' +
          '<button type="button" class="btn small primary" id="qNext">' + (mode === "random" ? "🎲 随机换一首" : "下一首 →") + '</button>' +
        '</div></div>', "queue-modal");
      Array.prototype.forEach.call(modalCard.querySelectorAll("[data-qmode]"), function (b) {
        b.addEventListener("click", function () {
          var m = b.dataset.qmode;
          if (m === "shuffle" || m === "random") { state.poemQueue = queueShuffle(ensurePoemQueue()); state.poemQueueMode = "random"; }
          else if (m === "asc") { state.poemQueue = ensurePoemQueue().slice().sort(function (a, b2) { return Number(a.id) - Number(b2.id); }); state.poemQueueMode = "asc"; }
          else { state.poemQueue = ensurePoemQueue().slice().sort(function (a, b2) { return Number(b2.id) - Number(a.id); }); state.poemQueueMode = "desc"; }
          state.poemQueueIndex = Math.max(0, state.poemQueue.findIndex(function (x) { return x.id === curId; }));
          writePoemQueue(); paint();
        });
      });
      Array.prototype.forEach.call(modalCard.querySelectorAll("[data-qjump]"), function (b) {
        b.addEventListener("click", function () { hideModal(); location.hash = "#recite/" + b.dataset.qjump; });
      });
      Array.prototype.forEach.call(modalCard.querySelectorAll("[data-qrm]"), function (b) {
        b.addEventListener("click", function () {
          var i = Number(b.dataset.qrm);
          var list = ensurePoemQueue().slice();
          if (list.length <= 1) { toast("诗单至少保留一首"); return; }
          list.splice(i, 1); state.poemQueue = list; writePoemQueue(); paint(); toast("已移出诗单");
        });
      });
      var prev = document.getElementById("qPrev"), next = document.getElementById("qNext");
      if (prev) prev.addEventListener("click", function () { var p = queueNextPick(-1); if (p) { hideModal(); location.hash = "#recite/" + p.id; } });
      if (next) next.addEventListener("click", function () { var p = queueNextPick(1); if (p) { hideModal(); location.hash = "#recite/" + p.id; } });
    }
    paint();
  }

  function openLucky() {
    api("/api/lucky").then(function (res) {
      var l = res.lucky || {};
      var box = document.getElementById("luckyModal");
      if (!box) return;
      box.innerHTML = '<div class="modal-mask" id="luckyMask"><div class="lucky-card" role="dialog" aria-modal="true" aria-label="今日诗签">' +
        '<div class="lucky-top"><span class="lucky-level">' + esc(l.level || "今日诗签") + '</span><span class="lucky-date">' + esc(l.date_label || "") + "</span></div>" +
        '<div class="lucky-line">“' + esc(l.line || "") + "”</div>" +
        '<div class="lucky-from">—— ' + esc(l.dynasty || "") + " · " + esc(l.author || "") + "《" + esc(l.title || "") + "》</div>" +
        '<div class="lucky-advice"><span>宜 <b>' + esc(l.yi || "") + "</b></span><span>忌 <b>" + esc(l.ji || "") + "</b></span></div>" +
        '<div class="lucky-actions"><button class="btn" id="luckyClose">收下</button><a class="btn primary" id="luckyGo" href="#recite/' + l.id + '">去背这首</a></div>' +
        "</div></div>";
      var mask = document.getElementById("luckyMask");
      mask.addEventListener("click", function (e) { if (e.target === mask) closeLucky(); });
      document.getElementById("luckyClose").addEventListener("click", closeLucky);
      document.getElementById("luckyGo").addEventListener("click", closeLucky);
    }).catch(function (e) { toast(e.message); });
  }

  function closeLucky() {
    var box = document.getElementById("luckyModal");
    if (box) box.innerHTML = "";
  }

  function toggleFavorite() {
    if (!state.poem) return;
    api("/api/favorites", { body: { poem_id: state.poem.id } }).then(function (res) {
      if (res.favorite) state.favorites.add(state.poem.id); else state.favorites.delete(state.poem.id);
      var btn = document.getElementById("starBtn");
      if (btn) {
        btn.classList.toggle("on", res.favorite);
        btn.textContent = res.favorite ? "★" : "☆";
      }
      toast(res.favorite ? "已收藏" : "已取消收藏");
    }).catch(function (e) { toast(e.message); });
  }

  function switchMode(mode) {
    if (mode === state.mode) return;
    resetVoice();
    resetWrite();
    resetBlankRun();
    state.stealth = false;
    clearHide();
    state.mode = mode;
    state.result = null;
    state.resultNewAch = [];
    state.hintLevel = 0;
    state.hintShown = false;
    clearTimeout(state.hintTimer);
    state.hintTimer = null;
    state.answers = {};
    state.manualBlank = false;
    state.blanks = [];
    state.wordBlanks = [];
    state.sentenceBlanks = [];
    state.manualSents = [];
    state.blankUnit = "char";
    state.blankType = "random";
    if (mode === "blank") {
      state.blankCount = 8;
      drawRecite();
      loadBlanks();
      return;
    }
    drawRecite();
  }

  function bodyOptions() {
    var hide = state.hideMode;
    return {
      pinyin: state.pinyin,
      blanks: null,
      sentenceBlanks: null,
      answers: state.answers, result: state.result,
      hide: hide ? { pick: state.hidePick, isHidden: isItemHidden } : null
    };
  }

  function drawBody() {
    var box = document.getElementById("poemBody");
    if (!box || !state.poem) return;
    box.className = "poem-body" + (state.pinyin ? " pinyin" : "") +
      (state.mode === "blank" && state.manualBlank ? " manual-pick" : "") +
      (state.mode === "blank" && state.manualBlank && state.blankUnit === "sentence" ? " manual-pick-sentence" : "") +
      (state.hideMode ? " hide-on hide-" + state.hidePick : "");
    box.innerHTML = poemBodyHTML(state.poem, bodyOptions());
  }

  function onPoemBodyInput(e) {
    var inp = e.target;
    if (!inp || !inp.classList) return;
    if (inp.classList.contains("sentence-blank")) {
      var sidx = inp.dataset.sidx;
      state.answers[sidx] = inp.value;
      return;
    }
    if (inp.classList.contains("char-blank")) {
      var pos = inp.dataset.pos;
      var v = inp.value.slice(-1);
      inp.value = v;
      state.answers[pos] = v;
      inp.classList.toggle("has-val", !!v);
    }
  }

  function onPoemBodyClick(e) {
    if (!state.poem || !state.hideMode) return;
    var ht = e.target;
    if (state.hidePick === "para") {
      var para = ht.closest ? ht.closest("[data-para]") : null;
      if (para && para.dataset.para !== undefined) toggleItemHidden("p" + para.dataset.para);
      return;
    }
    if (state.hidePick === "sent") {
      var sent = ht.closest ? ht.closest(".sentence[data-sidx]") : null;
      if (sent && sent.dataset.sidx !== undefined) toggleItemHidden("s" + sent.dataset.sidx);
      return;
    }
    if (state.hidePick === "char") {
      var el = ht.closest ? ht.closest("[data-pos]") : null;
      if (!el) return;
      var pos = parseInt(el.dataset.pos, 10);
      if (isNaN(pos)) return;
      if (!isHan(state.poem.plain.charAt(pos))) return;
      toggleItemHidden("x" + pos);
    }
  }

  function loadBlanks(opts) {
    if (!state.poem) return;
    opts = opts || {};
    state.blankType = "random";
    state.blankUnit = "char";
    state.manualBlank = false;
    state.answers = {};
    state.wordBlanks = [];
    state.sentenceBlanks = [];
    state.result = null;
    resetBlankRun();
    setStealth(false);
    drawResult();
    var poemId = state.poem.id;
    var count = state.blankCount;
    var nonce = Date.now() + "_" + Math.random().toString(36).slice(2, 8);
    api("/api/blank?poem_id=" + poemId + "&unit=char&count=" + count + "&nonce=" + nonce)
      .then(function (res) {
        if (!state.poem || state.poem.id !== poemId || state.mode !== "blank" || state.blankType !== "random") return;
        state.blanks = res.positions || [];
        state.wordBlanks = state.blanks.map(function (pos) {
          return { word: state.poem.plain.charAt(pos), positions: [pos] };
        });
        state.answers = {};
        drawBody();
        drawPractice();
        if (opts.feedback) toast("已随机挖空 " + state.blanks.length + " 处");
      }).catch(function (e) { toast(e.message); });
  }

  function blankMetaText() {
    var type = state.blankType;
    if (type === "random") {
      return "已随机挖空 " + state.blanks.length + " 处，空着不填按 0 分计。";
    }
    if (type === "whole") {
      return "已选整首，共 " + state.sentenceBlanks.length + " 句（下方逐句挖空）。";
    }
    if (state.blankUnit === "sentence") {
      return "已自选 " + state.sentenceBlanks.length + " 句，下方逐句挖空。";
    }
    return "已自选 " + state.blanks.length + " 个字，下方逐字挖空。";
  }

  function voiceSupported() {
    return !!(window.isSecureContext !== false && navigator.mediaDevices &&
      navigator.mediaDevices.getUserMedia && (window.AudioContext || window.webkitAudioContext));
  }

  function secureVoiceUrl() {
    if (location.protocol === "https:" || /^(localhost|127\.0\.0\.1)$/i.test(location.hostname)) return "";
    return "https://" + location.hostname + ":8443" + (location.pathname || "/") +
      "?openid=" + encodeURIComponent(state.openid || "") +
      (location.hash || ("#recite/" + (state.poem ? state.poem.id : "")));
  }

      function drawPractice() {
    var panel = document.getElementById("practicePanel");
    if (!panel || !state.poem) return;
    if (state.mode === "voice") {
      if (!voiceSupported()) {
        var httpsUrl = secureVoiceUrl();
        panel.innerHTML = '<div class="voice-panel"><div class="voice-warn">' +
          (httpsUrl
            ? '当前是局域网 HTTP 地址，浏览器出于安全限制不允许调用麦克风。<br>请打开安全语音地址（首次提示证书时点「高级」→「继续前往」）：'
            : '当前浏览器不支持网页录音（建议使用 Edge / Chrome，并允许麦克风权限）。') +
          "</div>" +
          (httpsUrl ? '<a class="btn primary" id="httpsVoiceLink" href="' + esc(httpsUrl) + '">打开安全语音版</a>' : "") +
          '<button class="btn" id="toText">改用默写</button>' +
          '<p class="mic-hint">安全语音版同样支持实时转文字和语音波形，电脑与手机都可使用。</p></div>';
        var t = document.getElementById("toText");
        if (t) t.addEventListener("click", function () { switchMode("text"); });
        return;
      }
      var v = state.voice;
      var bars = "";
      for (var bi = 0; bi < 24; bi++) {
        var h = v.status === "running" && v.levels[bi] ? Math.max(12, Math.round(v.levels[bi] * 100)) : 12;
        bars += '<i class="wave-bar' + (v.status === "running" ? " live" : "") + '" style="height:' + h + '%"></i>';
      }
      panel.innerHTML = '<div class="voice-panel">' +
        '<button class="mic ' + (v.status === "running" ? "on" : (v.status === "paused" ? "paused" : "")) + '" id="micBtn" aria-label="开始背诵"><b>诵</b><span class="mic-ring"></span></button>' +
        '<p class="mic-hint" id="micLabel"></p>' +
        '<div class="voice-visual">' +
        '<div class="voice-wave" id="voiceWave">' + bars + "</div>" +
        '<div class="voice-engine" id="voiceEngine"><span class="engine-dot' + (v.status === "running" ? " on" : "") + '"></span></div>' +
        "</div>" +
        '<div class="pause-row">' +
        '<button class="btn small ghost" id="pauseBtn">暂停计时</button>' +
        '<span class="pause-rem" id="pauseRem">剩余暂停 3 次</span></div>' +
        '<div class="audio-upload-row">' +
        '<button class="chip" id="voiceUploadBtn" type="button">🎵 上传音频背诵</button>' +
        '<input type="file" id="voiceFileInput" accept="audio/*,.mp3,.m4a,.wav,.ogg,.flac,.aac,.webm,.amr" hidden>' +
        '<span class="sub" id="voiceUploadName">也可以上传录好的背诵音频（mp3 / m4a / wav 等）</span></div>' +
        '<div class="transcript' + (v.status === "running" && !voiceFullText() ? " listening" : "") + '" id="transcript"></div>' +
        '<div class="practice-foot" style="width:100%">' +
        '<span class="timer" id="timer">00:00</span>' +
        '<button class="btn primary" id="submitVoice">提交</button></div></div>';
      document.getElementById("micBtn").addEventListener("click", toggleListening);
      document.getElementById("pauseBtn").addEventListener("click", pauseOrResume);
      document.getElementById("submitVoice").addEventListener("click", submitVoiceNow);
      document.getElementById("voiceUploadBtn").addEventListener("click", function () {
        var inp = document.getElementById("voiceFileInput");
        if (inp) inp.click();
      });
      document.getElementById("voiceFileInput").addEventListener("change", onVoiceFile);
      paintVoiceUI();
      if (state.voice.status === "running") startTimer();
      return;
    }
    if (state.mode === "text") {
      var w = state.write;
      if (w.status === "idle") {
        panel.innerHTML = '<div class="write-start">' +
          '<div class="write-rules"><b>✍️ 默写计时</b>' +
          '<p>点击「开始默写」后，原文、译文、工具和提示会立即隐藏，只保留标题，并开始计时。点击输入框开始/继续计时，点击输入框以外会自动暂停，最多 3 次；3 次用完后会一直计时到提交。</p></div>' +
          '<button class="btn primary" id="startWriteBtn">开始默写</button></div>';
        document.getElementById("startWriteBtn").addEventListener("click", startWrite);
        return;
      }
      var left = Math.max(0, 3 - (w.pauses || 0));
      panel.innerHTML = '<div class="write-top" id="writeTimerBox"><span class="write-timer" id="writeTimer">' + fmtClock(writeSeconds()) + "</span>" +
        '<span class="pause-rem" id="writeRem">' + (left > 0 ? "剩余暂停 " + left + " 次（离开输入框自动暂停）" : "暂停次数已用完（3/3）") + "</span></div>" +
        '<textarea class="textarea" id="writeBox" placeholder="凭记忆写下整篇，标点可以不写">' + esc(w.text || "") + "</textarea>" +
        '<div class="practice-foot"><span class="sub" id="writeStateTip"></span><button class="btn primary" id="submitText">提交</button></div>';
      var box = document.getElementById("writeBox");
      box.addEventListener("blur", onWriteBlur);
      box.addEventListener("focus", onWriteFocus);
      box.addEventListener("input", function (e) { state.write.text = e.target.value; });
      document.getElementById("submitText").addEventListener("click", function () {
        var val = document.getElementById("writeBox").value.trim();
        if (!val) return toast("还什么都没写");
        submit("text", val);
      });
      document.getElementById("submitText").addEventListener("mousedown", function (e) { e.preventDefault(); });
      paintWriteUI();
      if (w.status === "running") {
        try { box.focus(); box.setSelectionRange(box.value.length, box.value.length); } catch (e) { /* ignore */ }
      }
      return;
    }
    drawBlankPractice(panel);
  }

  /* ------------------------------------------------------------ 挖空（下方答题区 + 计时） */
  function newBlankRun() {
    return { status: "idle", elapsedMs: 0, runStart: 0, pauses: 0, timer: null };
  }

  function clearBlankTimer() {
    if (state.blankRun && state.blankRun.timer) {
      clearInterval(state.blankRun.timer);
      state.blankRun.timer = null;
    }
  }

  function resetBlankRun() {
    clearBlankTimer();
    state.blankRun = newBlankRun();
  }

  function blankSeconds() {
    var b = state.blankRun;
    var ms = (b.elapsedMs || 0) + (b.status === "running" && b.runStart ? Date.now() - b.runStart : 0);
    return Math.max(0, Math.round(ms / 1000));
  }

  function paintBlankTimerUI() {
    var b = state.blankRun;
    var t = document.getElementById("blankTimer");
    if (t) t.textContent = fmtClock(blankSeconds());
    var rem = document.getElementById("blankRem");
    var left = Math.max(0, 3 - (b.pauses || 0));
    if (rem) rem.textContent = left > 0 ? "剩余暂停 " + left + " 次（点击答题区外自动暂停）" : "暂停次数已用完（3/3），将持续计时到提交";
    var tip = document.getElementById("blankStateTip");
    if (tip) {
      if (b.status === "running") tip.textContent = "正在计时挖空，点击答题区外会自动暂停";
      else if (b.status === "paused") tip.textContent = "已暂停，点击任意填空框继续计时";
      else if (b.status === "done") tip.textContent = "已提交";
      else tip.textContent = "";
    }
    var box = document.getElementById("blankTimerBox");
    if (box) box.classList.toggle("paused", b.status === "paused");
  }

  function startBlankTimerInterval() {
    clearBlankTimer();
    state.blankRun.timer = setInterval(function () {
      if (state.blankRun.status !== "running" && state.blankRun.status !== "paused") return;
      paintBlankTimerUI();
    }, 250);
  }

  function pauseBlankRun() {
    var b = state.blankRun;
    if (b.status !== "running" || state.result) return;
    if (b.pauses >= 3) {
      toast("3 次暂停机会已用完，计时继续");
      return;
    }
    b.elapsedMs += Date.now() - (b.runStart || Date.now());
    b.runStart = 0;
    b.pauses += 1;
    b.status = "paused";
    paintBlankTimerUI();
    toast("已自动暂停挖空（剩余 " + (3 - b.pauses) + " 次暂停机会），点击填空框继续");
  }

  function resumeBlankRun() {
    var b = state.blankRun;
    if (b.status !== "paused" || state.result) return;
    b.status = "running";
    b.runStart = Date.now();
    startBlankTimerInterval();
    paintBlankTimerUI();
  }

  function startBlankRun() {
    if (!state.poem) return;
    if (state.blankUnit === "sentence" && !state.sentenceBlanks.length) return toast("还没有挖空，请先选择范围");
    if (state.blankUnit !== "sentence" && !state.blanks.length) return toast("还没有挖空，请先选择范围");
    resetBlankRun();
    state.result = null;
    state.resultNewAch = [];
    state.blankRun.status = "running";
    state.blankRun.runStart = Date.now();
    setStealth(true);
    drawResult();
    drawPractice();
    startBlankTimerInterval();
    paintBlankTimerUI();
    toast("原文与译文已隐藏，计时开始；下方独立挖空答题");
    var sheet = document.getElementById("blankSheet");
    if (sheet) sheet.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  function sentenceStartMap(poem) {
    var nonEmpty = String(poem.content || "").split("\n").filter(function (l) { return l.trim(); });
    var lineStarts = [], p = 0;
    nonEmpty.forEach(function (l) { lineStarts.push(p); p += l.length; });
    var cursors = {}, map = {};
    (poem.sentences || []).forEach(function (s) {
      var line = nonEmpty[s.line] || "";
      var cur = cursors[s.line] || 0;
      var at = line.indexOf(s.text, cur);
      if (at < 0) at = line.indexOf(s.text);
      if (at < 0) at = 0;
      cursors[s.line] = at + s.text.length;
      map[s.index] = lineStarts[s.line] + at;
    });
    return map;
  }

  function blankGroups() {
    var poem = state.poem || {};
    var plain = poem.plain || "";
    if (!state.blanks.length) return [];
    var groups = [], covered = {};
    (state.wordBlanks || []).forEach(function (g) {
      var positions = (g.positions || []).filter(function (pos) {
        return state.blanks.indexOf(pos) >= 0 && !covered[pos];
      });
      if (!positions.length) return;
      positions.forEach(function (pos) { covered[pos] = true; });
      groups.push({ key: "p" + positions[0], positions: positions, word: g.word || positions.map(function (p) { return plain.charAt(p); }).join("") });
    });
    state.blanks.forEach(function (pos) {
      if (covered[pos]) return;
      groups.push({ key: "p" + pos, positions: [pos], word: plain.charAt(pos) });
    });
    groups.sort(function (a, b) { return a.positions[0] - b.positions[0]; });
    return groups;
  }

  function blankRowResult(row) {
    var r = state.result;
    if (!r) return "";
    if (row.type === "sentence") {
      var sr = (r.blanks || []).filter(function (b) { return b.sidx === row.sidx; })[0];
      return sr ? (sr.ok ? " ok" : " bad") : "";
    }
    var rows = (r.blanks || []).filter(function (b) { return row.positions.indexOf(b.pos) >= 0; });
    if (!rows.length) return "";
    return rows.every(function (x) { return x.ok; }) ? " ok" : " bad";
  }

  function blankSheetHTML() {
    var poem = state.poem || {};
    var sents = poem.sentences || [];
    var out = [];
    var disabled = state.result ? " disabled" : "";
    if (state.blankUnit === "sentence") {
      var chosen = state.sentenceBlanks.slice().sort(function (a, b) { return a - b; });
      chosen.forEach(function (sidx) {
        var s = sents.filter(function (x) { return x.index === sidx; })[0];
        if (!s) return;
        var key = "s" + sidx;
        var val = state.answers[key] || "";
        var pattern = String(s.text || "").replace(/[\u4e00-\u9fa5]/g, "＿");
        var row = { type: "sentence", sidx: sidx };
        out.push('<div class="sheet-sent-row"><div class="sheet-sent-head"><span>第 ' + (out.length + 1) + ' 句</span>' +
          '<i>' + esc(pattern) + "</i></div>" +
          '<input class="sheet-input sheet-sent-input' + blankRowResult(row) + '" data-key="' + key + '" data-sidx="' + sidx + '" value="' + esc(val) + '"' + disabled +
          ' placeholder="写出这一句（共 ' + (pattern.match(/＿/g) || []).length + ' 字）" autocomplete="off" aria-label="第' + (sidx + 1) + '句"></div>');
      });
      return out.join("") || '<div class="empty">还没有选择要挖空的句子</div>';
    }
    var groups = blankGroups();
    var byStart = {};
    groups.forEach(function (g) { byStart[g.positions[0]] = g; });
    var coveredPos = {};
    groups.forEach(function (g) { g.positions.forEach(function (p) { coveredPos[p] = true; }); });
    var starts = sentenceStartMap(poem);
    sents.forEach(function (s) {
      var text = String(s.text || "");
      var st = starts[s.index];
      if (st === undefined) return;
      var has = false;
      for (var p = st; p < st + text.length; p++) if (coveredPos[p]) { has = true; break; }
      if (!has) return;
      var inner = "", i = 0;
      while (i < text.length) {
        var pos = st + i;
        var g = byStart[pos];
        if (g) {
          var key = g.key;
          var val = state.answers[key] || "";
          var row = { type: "group", positions: g.positions };
          var width = Math.max(2.0, g.positions.length * 1.35 + 0.9);
          inner += '<input class="sheet-input char-input' + blankRowResult(row) + '" data-key="' + key + '" data-poslist="' + g.positions.join(",") + '"' +
            ' maxlength="' + g.positions.length + '" value="' + esc(val) + '"' + disabled +
            ' style="width:' + width.toFixed(1) + 'em" placeholder="' + (g.positions.length > 1 ? "填" + g.positions.length + "字" : "字") + '"' +
            ' autocomplete="off" spellcheck="false" aria-label="第' + (g.positions[0] + 1) + '字填空">';
          i += g.positions.length;
          continue;
        }
        inner += '<span class="sheet-char">' + esc(text.charAt(i)) + "</span>";
        i++;
      }
      out.push('<div class="sheet-cloze-row"><span class="sheet-row-no">' + (out.length + 1) + '</span><div class="sheet-cloze">' + inner + "</div></div>");
    });
    return out.join("") || '<div class="empty">还没有挖空内容</div>';
  }

  function blankGroupList() {
    if (state.blankUnit === "sentence") {
      return state.sentenceBlanks.map(function (sidx) { return { key: "s" + sidx, sidx: sidx, positions: [] }; });
    }
    return blankGroups();
  }

  function onBlankSheetInput(e) {
    var inp = e.target;
    if (!inp || !inp.classList || !inp.classList.contains("sheet-input") || inp.disabled) return;
    var key = inp.dataset.key;
    if (!key) return;
    if (inp.dataset.poslist) {
      var pos = inp.dataset.poslist.split(",");
      var raw = inp.value.replace(/[^\u4e00-\u9fa5]/g, "");
      var cut = raw.slice(0, pos.length);
      inp.value = cut;
      state.answers[key] = cut;
    } else {
      state.answers[key] = inp.value;
    }
  }

  function collectBlankAnswers() {
    if (state.blankUnit === "sentence") {
      var outS = {};
      state.sentenceBlanks.forEach(function (sidx) {
        var val = String(state.answers["s" + sidx] || "").trim();
        if (val) outS[String(sidx)] = val;
      });
      return outS;
    }
    var outC = {};
    blankGroups().forEach(function (g) {
      var raw = String(state.answers[g.key] || "").replace(/[^\u4e00-\u9fa5]/g, "");
      g.positions.forEach(function (pos, i) {
        if (raw.charAt(i)) outC[String(pos)] = raw.charAt(i);
      });
    });
    return outC;
  }

  function drawBlankPractice(panel) {
    var b = state.blankRun;
    if (b.status === "idle") {
      var typeDefs = [
        ["random", "🎲", "随机挖字", "系统抽字"],
        ["whole", "整", "整首按句", "逐句默写"],
        ["pick_para", "段", "按段自选", "挑选段落"],
        ["pick_sent", "句", "按句自选", "挑选句子"],
        ["pick_char", "字", "按字自选", "挑选单字"]
      ];
      var typeChips = typeDefs.map(function (it) {
        return '<button type="button" class="blank-type-chip' + (state.blankType === it[0] ? " on" : "") +
          '" data-blank-type="' + it[0] + '"><i>' + it[1] + "</i><b>" + it[2] + "</b><small>" + it[3] + "</small></button>";
      }).join("");
      var countChips = [5, 8, 12, 16].map(function (n) {
        return '<button type="button" class="blank-count-chip' + (state.blankCount === n ? " on" : "") +
          '" data-blank-count="' + n + '">' + n + " 空</button>";
      }).join("");
      var retryLabel = state.blankType === "random" ? "🎲 换一组" : "重新选择范围";
      panel.innerHTML = '<div class="blank-config">' +
        '<div class="blank-config-head"><b>选择挖空方式</b><span class="sub">先选范围，再点下方「开始挖空」</span></div>' +
        '<div class="blank-type-grid" id="blankTypeSel" role="group" aria-label="挖空范围">' + typeChips + "</div>" +
        (state.blankType === "random"
          ? '<div class="blank-count-row"><span class="blank-count-label">挖空数量</span>' +
            '<div class="blank-count-chips" id="blankCountSel" role="group" aria-label="挖空数量">' + countChips + "</div></div>"
          : "") +
        '<div class="blank-config-foot"><p class="mic-hint blank-meta" id="blankMeta">' + esc(blankMetaText()) + "</p>" +
        '<button class="chip" id="moreBlankBtn" type="button">' + retryLabel + "</button></div>" +
        '<p class="blank-start-tip">点击「开始挖空」后，原文与翻译会自动隐藏并开始计时；挖空题单独显示在下方，不在原文上挖空。点击答题区外会暂停，最多 3 次，3 次后持续计时到提交。</p>' +
        '<div class="blank-start-row"><button class="btn primary" id="startBlankBtn" type="button">开始挖空</button></div>' +
        "</div>";
      Array.prototype.forEach.call(panel.querySelectorAll("[data-blank-type]"), function (btn) {
        btn.addEventListener("click", function () {
          var t = btn.dataset.blankType;
          if (t === "pick_para") t = "para";
          else if (t === "pick_sent") t = "sent";
          else if (t === "pick_char") t = "char";
          handleBlankAction(t);
        });
      });
      Array.prototype.forEach.call(panel.querySelectorAll("[data-blank-count]"), function (btn) {
        btn.addEventListener("click", function () {
          state.blankCount = parseInt(btn.dataset.blankCount, 10) || 8;
          Array.prototype.forEach.call(panel.querySelectorAll("[data-blank-count]"), function (x) {
            x.classList.toggle("on", x === btn);
          });
          loadBlanks();
        });
      });
      document.getElementById("moreBlankBtn").addEventListener("click", function () {
        if (state.blankType === "random") loadBlanks({ feedback: true });
        else handleBlankAction(state.blankType === "whole" ? "whole" : state.blankType.replace(/^pick_/, ""));
      });
      document.getElementById("startBlankBtn").addEventListener("click", startBlankRun);
      return;
    }
    var left = Math.max(0, 3 - (b.pauses || 0));
    panel.innerHTML = '<div class="write-top" id="blankTimerBox"><span class="write-timer" id="blankTimer">' + fmtClock(blankSeconds()) + "</span>" +
      '<span class="pause-rem" id="blankRem">' + (left > 0 ? "剩余暂停 " + left + " 次（点击答题区外自动暂停）" : "暂停次数已用完（3/3），将持续计时到提交") + "</span></div>" +
      '<div class="blank-sheet-head"><span class="sheet-locked">🔒 原文与译文已隐藏</span><span class="sub">在下方独立答题区填空</span></div>' +
      '<div class="blank-sheet" id="blankSheet">' + blankSheetHTML() + "</div>" +
      '<div class="practice-foot"><span class="sub" id="blankStateTip"></span><button class="btn primary" id="submitBlank" type="button">提交</button></div>';
    var sheet = document.getElementById("blankSheet");
    if (sheet) sheet.addEventListener("input", onBlankSheetInput);
    document.getElementById("submitBlank").addEventListener("click", submitBlankNow);
    paintBlankTimerUI();
    if (b.status === "running") startBlankTimerInterval();
  }

  function submitBlankNow() {
    var answers = collectBlankAnswers();
    if (!Object.keys(answers).length) return toast("还一个空都没填");
    if (state.blankUnit === "sentence") {
      submit("blank", "", { unit: "sentence", sentence_indices: state.sentenceBlanks.slice(), answers: answers });
    } else {
      submit("blank", "", { unit: "char", positions: state.blanks.slice(), answers: answers });
    }
  }

  /* ------------------------------------------------------------ 默写计时 */
  function newWriteState() {
    return { status: "idle", elapsedMs: 0, runStart: 0, pauses: 0, timer: null, text: "" };
  }

  function clearWriteTimer() {
    if (state.write && state.write.timer) {
      clearInterval(state.write.timer);
      state.write.timer = null;
    }
  }

  function resetWrite() {
    clearWriteTimer();
    state.write = newWriteState();
  }

  function writeSeconds() {
    var w = state.write;
    var ms = (w.elapsedMs || 0) + (w.status === "running" && w.runStart ? Date.now() - w.runStart : 0);
    return Math.max(0, Math.round(ms / 1000));
  }

  function paintWriteUI() {
    var w = state.write;
    var t = document.getElementById("writeTimer");
    if (t) t.textContent = fmtClock(writeSeconds());
    var rem = document.getElementById("writeRem");
    var left = Math.max(0, 3 - (w.pauses || 0));
    if (rem) rem.textContent = left > 0 ? "剩余暂停 " + left + " 次（离开输入框自动暂停）" : "暂停次数已用完（3/3）";
    var tip = document.getElementById("writeStateTip");
    if (tip) {
      if (w.status === "running") tip.textContent = "正在计时默写，点击输入框以外会自动暂停";
      else if (w.status === "paused") tip.textContent = "已暂停，点击输入框继续默写";
      else tip.textContent = "";
    }
    var box = document.getElementById("writeTimerBox");
    if (box) box.classList.toggle("paused", w.status === "paused");
  }

  function startWriteTimer() {
    clearWriteTimer();
    state.write.timer = setInterval(function () {
      if (state.write.status !== "running" && state.write.status !== "paused") return;
      paintWriteUI();
    }, 250);
  }

  function startWrite() {
    if (!state.poem) return;
    state.result = null;
    state.resultNewAch = [];
    state.write = newWriteState();
    state.write.status = "running";
    state.write.runStart = Date.now();
    setStealth(true);
    drawResult();
    drawPractice();
    startWriteTimer();
    var box = document.getElementById("writeBox");
    if (box) {
      try { box.focus(); } catch (e) { /* ignore */ }
      box.scrollIntoView({ behavior: "smooth", block: "center" });
    }
    paintWriteUI();
  }

  function onWriteBlur() {
    var w = state.write;
    if (state._writeSkipBlur) return;
    if (w.status !== "running" || state.result) return;
    if (w.pauses >= 3) {
      toast("3 次暂停机会已用完，计时继续");
      return;
    }
    w.elapsedMs += Date.now() - (w.runStart || Date.now());
    w.runStart = 0;
    w.pauses += 1;
    w.status = "paused";
    paintWriteUI();
    toast("已自动暂停默写（剩余 " + (3 - w.pauses) + " 次暂停机会），点击输入框继续");
  }

  function onWriteFocus() {
    var w = state.write;
    if (state.result) return;
    if (w.status === "paused") {
      w.status = "running";
      w.runStart = Date.now();
      startWriteTimer();
      paintWriteUI();
    }
  }

  function onWritePointerDown(e) {
    if (state.route !== "recite" || state.mode !== "text" || state.result) return;
    var w = state.write;
    if (w.status !== "running" && w.status !== "paused") return;
    var box = document.getElementById("writeBox");
    if (!box) return;
    var t = e.target;
    if (t === box || (box.contains && box.contains(t))) {
      if (w.status === "paused") {
        w.status = "running";
        w.runStart = Date.now();
        startWriteTimer();
        paintWriteUI();
      }
      return;
    }
    if (t && t.closest && (t.closest("#submitText") || t.closest(".mode-tab"))) {
      state._writeSkipBlur = true;
      setTimeout(function () { state._writeSkipBlur = false; }, 350);
      return;
    }
    if (w.status === "running") onWriteBlur();
  }

  function onBlankPointerDown(e) {
    if (state.route !== "recite" || state.mode !== "blank" || state.result) return;
    var b = state.blankRun;
    if (b.status !== "running" && b.status !== "paused") return;
    var sheet = document.getElementById("blankSheet");
    if (!sheet) return;
    var t = e.target;
    if (sheet === t || (sheet.contains && sheet.contains(t))) {
      if (b.status === "paused") resumeBlankRun();
      return;
    }
    if (t && t.closest && (t.closest("#submitBlank") || t.closest(".mode-tab") || t.closest(".tool-drop"))) return;
    if (b.status === "running") pauseBlankRun();
  }

  function newVoiceState() {
    return {
      rec: null, listening: false, text: "", interim: "", timer: null,
      status: "idle", elapsedMs: 0, runStart: 0, pauses: 0, restarting: false,
      stream: null, audioCtx: null, sourceNode: null, procNode: null,
      rawRate: 48000, chunks: [], sampleCount: 0, segmentId: 0,
      committed: "", segmentText: "", asrBusy: false, asrPromise: null,
      lastAsrAt: 0, lastProgressAt: 0, levels: [], rms: 0, silenceMs: 0,
      stuckAt: 0, autoHintShown: false,
      flushPromise: null, autoSubmitted: false, submitting: false, flushingAuto: false,
      uploading: false, uploaded: false, uploadDuration: 0, uploadName: ""
    };
  }

  function stopCapture() {
    var v = state.voice;
    if (v.procNode) {
      try { v.procNode.onaudioprocess = null; v.procNode.disconnect(); } catch (e) { /* ignore */ }
      v.procNode = null;
    }
    if (v.sourceNode) {
      try { v.sourceNode.disconnect(); } catch (e) { /* ignore */ }
      v.sourceNode = null;
    }
    if (v.stream) {
      try { v.stream.getTracks().forEach(function (t) { t.stop(); }); } catch (e) { /* ignore */ }
      v.stream = null;
    }
    if (v.audioCtx) {
      try { if (v.audioCtx.state !== "closed") v.audioCtx.close(); } catch (e) { /* ignore */ }
      v.audioCtx = null;
    }
  }

  function resetVoice() {
    var v = state.voice;
    if (v.timer) clearInterval(v.timer);
    stopCapture();
    if (v.rec) {
      try { v.rec.onend = null; v.rec.onerror = null; v.rec.stop(); } catch (e) { /* ignore */ }
    }
    state.voice = newVoiceState();
    paintVoiceUI();
    paintVoiceTimer();
  }

  function voiceFullText() {
    var v = state.voice;
    return ((v.committed || "") + (v.segmentText || "")).trim();
  }

  function joinSpeech(a, b) {
    a = String(a || "").trim();
    b = String(b || "").trim();
    if (!a) return b;
    if (!b) return a;
    return a + b;
  }

  function voiceSeconds() {
    var v = state.voice;
    var ms = v.elapsedMs + (v.status === "running" && v.runStart ? Date.now() - v.runStart : 0);
    return Math.max(0, Math.round(ms / 1000));
  }

  function fmtClock(sec) {
    return ("0" + Math.floor(sec / 60)).slice(-2) + ":" + ("0" + (sec % 60)).slice(-2);
  }

  function paintVoiceTimer() {
    var el = document.getElementById("timer");
    if (el) el.textContent = fmtClock(voiceSeconds());
  }

  function paintTranscript() {
    var box = document.getElementById("transcript");
    if (!box) return;
    var v = state.voice;
    var text = voiceFullText();
    if (text) {
      box.textContent = text;
      box.classList.remove("listening");
    } else if (v.status === "running") {
      box.textContent = "正在听你背诵，说的话会实时转成文字显示在这里…";
      box.classList.add("listening");
    } else {
      box.textContent = "";
      box.classList.remove("listening");
    }
  }

  function paintWave() {
    var box = document.getElementById("voiceWave");
    if (!box) return;
    var bars = box.querySelectorAll(".wave-bar");
    var v = state.voice;
    for (var i = 0; i < bars.length; i++) {
      bars[i].classList.toggle("live", v.status === "running");
      if (v.status === "running") {
        var lv = v.levels.length ? v.levels[Math.floor(i / bars.length * v.levels.length)] : 0.12;
        bars[i].style.height = Math.max(14, Math.min(100, Math.round((lv || 0.12) * 100))) + "%";
      } else {
        bars[i].style.height = "12%";
      }
    }
  }

  function startTimer() {
    var v = state.voice;
    if (v.timer) clearInterval(v.timer);
    v.timer = setInterval(function () {
      if (state.voice !== v) return;
      paintVoiceTimer();
      if (v.status === "running") {
        if (state.hintLevel === 0 && !v.autoHintShown) {
          // 以「多久没有新的识别文字」为准，而不是麦克风音量：静音、没开麦、识别为空都能兜底
          var since = v.stuckAt || v.runStart || Date.now();
          if (Date.now() - since > 9000) {
            v.autoHintShown = true;
            nextHint();
            toast("卡住 9 秒了，先给你一句首字提示");
          }
        }
        if (voiceSeconds() >= 180 && !v.autoSubmitted) {
          v.autoSubmitted = true;
          toast("已达到 3 分钟上限，自动提交");
          submitVoiceNow();
        }
      }
    }, 250);
    paintVoiceTimer();
  }

  function paintVoiceUI() {
    var v = state.voice;
    var mic = document.getElementById("micBtn");
    var label = document.getElementById("micLabel");
    var pauseBtn = document.getElementById("pauseBtn");
    var rem = document.getElementById("pauseRem");
    var left = Math.max(0, 3 - v.pauses);
    if (mic) {
      mic.classList.toggle("on", v.status === "running");
      mic.classList.toggle("paused", v.status === "paused");
    }
    if (label) {
      if (v.status === "running") label.textContent = "正在听…";
      else if (v.status === "paused") label.textContent = "已暂停";
      else if (v.status === "uploaded") label.textContent = "已识别上传的音频，可直接提交";
      else label.textContent = "点击开始背诵（自动隐藏原文与翻译并计时）";
    }
    if (pauseBtn) {
      if (v.status === "running") {
        pauseBtn.textContent = left > 0 ? "暂停一下" : "暂停次数已用完";
        pauseBtn.disabled = left <= 0;
      } else if (v.status === "paused") {
        pauseBtn.textContent = "继续背诵";
        pauseBtn.disabled = false;
      } else if (v.status === "uploaded") {
        pauseBtn.textContent = "音频已识别";
        pauseBtn.disabled = true;
      } else {
        pauseBtn.textContent = "暂停计时";
        pauseBtn.disabled = true;
      }
    }
    if (rem) {
      if (v.status === "uploaded") rem.textContent = "音频用时 " + fmtClock(v.uploadDuration || 0) + " · 可直接提交或重新录音";
      else rem.textContent = left > 0 ? "剩余暂停 " + left + " 次（最多 3 次）" : "暂停次数已用完（3/3）";
    }
    var upName = document.getElementById("voiceUploadName");
    if (upName) {
      if (v.uploading) upName.textContent = "正在识别音频，请稍候…";
      else if (v.uploaded) upName.textContent = "已识别：" + (v.uploadName || "音频文件");
      else upName.textContent = "也可以上传录好的背诵音频（mp3 / m4a / wav 等）";
    }
    var engine = document.getElementById("voiceEngine");
    if (engine) {
      var dot = engine.querySelector(".engine-dot");
      if (dot) dot.classList.toggle("on", v.status === "running");
    }
    paintTranscript();
    paintWave();
    paintVoiceTimer();
  }

  function downsamplePcm(input, inRate) {
    var outLen = Math.max(0, Math.floor(input.length * 16000 / (inRate || 48000)));
    var out = new Int16Array(outLen);
    var ratio = (inRate || 48000) / 16000;
    for (var i = 0; i < outLen; i++) {
      var pos = i * ratio;
      var i0 = Math.floor(pos);
      var frac = pos - i0;
      var s = input[i0] * (1 - frac) + (input[Math.min(i0 + 1, input.length - 1)] || 0) * frac;
      s = Math.max(-1, Math.min(1, s));
      out[i] = s < 0 ? Math.round(s * 0x8000) : Math.round(s * 0x7fff);
    }
    return out;
  }

  function buildWavBase64(chunks, total) {
    var size = 44 + total * 2;
    var buf = new ArrayBuffer(size);
    var view = new DataView(buf);
    function ws(off, s) { for (var i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i)); }
    ws(0, "RIFF"); view.setUint32(4, 36 + total * 2, true); ws(8, "WAVE");
    ws(12, "fmt "); view.setUint32(16, 16, true); view.setUint16(20, 1, true);
    view.setUint16(22, 1, true); view.setUint32(24, 16000, true);
    view.setUint32(28, 32000, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true);
    ws(36, "data"); view.setUint32(40, total * 2, true);
    var off = 44;
    for (var c = 0; c < chunks.length; c++) {
      var ch = chunks[c];
      for (var i = 0; i < ch.length; i++) { view.setInt16(off, ch[i], true); off += 2; }
    }
    var bytes = new Uint8Array(buf);
    var binary = "";
    var STEP = 0x8000;
    for (var p = 0; p < bytes.length; p += STEP) {
      binary += String.fromCharCode.apply(null, bytes.subarray(p, Math.min(bytes.length, p + STEP)));
    }
    return btoa(binary);
  }

  function onPcmFrame(input) {
    var v = state.voice;
    if (!v || v.status !== "running") return;
    var sum = 0;
    for (var i = 0; i < input.length; i++) sum += input[i] * input[i];
    var rawRms = Math.sqrt(sum / (input.length || 1));
    v.rms = v.rms * 0.55 + rawRms * 0.45;
    var lvl = Math.min(1, Math.max(0.08, v.rms * 10));
    v.levels.push(lvl);
    if (v.levels.length > 24) v.levels.shift();
    paintWave();
    var pcm = downsamplePcm(input, v.rawRate || 48000);
    if (!pcm.length) return;
    v.chunks.push(pcm);
    v.sampleCount += pcm.length;
    var frameMs = pcm.length / 16;
    if (rawRms < 0.012) v.silenceMs += frameMs;
    else { v.silenceMs = 0; v.lastProgressAt = Date.now(); }
    if (v.silenceMs > 1700 && v.segmentText && !v.asrBusy) {
      commitVoiceSegment();
      return;
    }
    if (v.flushingAuto) return;
    if (v.sampleCount >= 16000 * 42 && !v.asrBusy) {
      v.flushingAuto = true;
      sendAsrChunk(true);
      return;
    }
    var now = Date.now();
    if (!v.asrBusy && v.sampleCount >= 14000 && now - v.lastAsrAt >= 1150) {
      sendAsrChunk(false);
    }
  }

  function commitVoiceSegment() {
    var v = state.voice;
    if (v.segmentText) v.committed = joinSpeech(v.committed, v.segmentText);
    v.segmentText = "";
    v.interim = "";
    v.text = v.committed || "";
    v.chunks = [];
    v.sampleCount = 0;
    v.segmentId += 1;
    v.silenceMs = 0;
    v.flushingAuto = false;
    paintTranscript();
  }

  function sendAsrChunk(commitAfter) {
    var v = state.voice;
    if (v.asrBusy && v.asrPromise) {
      if (commitAfter) {
        return v.asrPromise.then(function () {
          if (state.voice === v) return sendAsrChunk(true);
        });
      }
      return v.asrPromise;
    }
    if (!v.sampleCount) {
      if (commitAfter) commitVoiceSegment();
      return Promise.resolve();
    }
    var segId = v.segmentId;
    var chunks = v.chunks.slice();
    var total = v.sampleCount;
    var b64 = buildWavBase64(chunks, total);
    v.asrBusy = true;
    v.lastAsrAt = Date.now();
    var p = api("/api/asr", { body: { audio: b64, format: "wav", rate: 16000 } }).then(function (res) {
      if (state.voice !== v || segId !== v.segmentId) return;
      var text = String((res && res.text) || "").trim();
      if (text) {
        v.segmentText = text;
        v.interim = text;
        v.text = voiceFullText();
        v.lastProgressAt = Date.now();
        v.stuckAt = Date.now();
        paintTranscript();
      }
    }).catch(function (err) {
      if (state.voice === v && segId === v.segmentId) v.asrError = (err && err.message) || "识别失败";
    }).then(function () {
      if (state.voice === v && segId === v.segmentId) v.asrBusy = false;
      v.asrPromise = null;
      if (commitAfter && state.voice === v && segId === v.segmentId) commitVoiceSegment();
    });
    v.asrPromise = p;
    return p;
  }

  function flushVoiceSegment() {
    var v = state.voice;
    var segId = v.segmentId;
    if (v.asrBusy && v.asrPromise) {
      return v.asrPromise.then(function () {
        if (state.voice === v && v.segmentId === segId) return flushVoiceSegment();
      });
    }
    if (v.sampleCount < 3000) {
      commitVoiceSegment();
      return Promise.resolve();
    }
    return sendAsrChunk(false).then(function () {
      if (state.voice === v && v.segmentId === segId) commitVoiceSegment();
    });
  }

  function startCapture() {
    var v = state.voice;
    if (!voiceSupported()) return Promise.reject(new Error("当前页面无法使用麦克风"));
    return navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 }
    }).then(function (stream) {
      if (state.voice !== v || v.status !== "running") {
        try { stream.getTracks().forEach(function (t) { t.stop(); }); } catch (e) { /* ignore */ }
        return;
      }
      v.stream = stream;
      var AC = window.AudioContext || window.webkitAudioContext;
      var ctx = new AC();
      v.audioCtx = ctx;
      v.rawRate = ctx.sampleRate || 48000;
      var src = ctx.createMediaStreamSource(stream);
      var proc = ctx.createScriptProcessor(4096, 1, 1);
      v.sourceNode = src;
      v.procNode = proc;
      v.chunks = [];
      v.sampleCount = 0;
      v.segmentId += 1;
      v.segmentText = "";
      v.interim = "";
      v.lastAsrAt = 0;
      v.lastProgressAt = Date.now();
      v.silenceMs = 0;
      v.asrBusy = false;
      v.asrPromise = null;
      v.levels = [];
      v.flushingAuto = false;
      proc.onaudioprocess = function (ev) {
        if (state.voice !== v || v.status !== "running") return;
        onPcmFrame(ev.inputBuffer.getChannelData(0));
      };
      src.connect(proc);
      proc.connect(ctx.destination);
      if (ctx.state === "suspended" && ctx.resume) {
        try { ctx.resume(); } catch (e) { /* ignore */ }
      }
    });
  }

  function readFileBase64(file) {
    return new Promise(function (resolve, reject) {
      var reader = new FileReader();
      reader.onload = function () {
        var s = String(reader.result || "");
        var i = s.indexOf(",");
        resolve(i >= 0 ? s.slice(i + 1) : s);
      };
      reader.onerror = function () { reject(new Error("读取文件失败")); };
      reader.readAsDataURL(file);
    });
  }

  function onVoiceFile(e) {
    var file = e.target && e.target.files && e.target.files[0];
    if (e.target) e.target.value = "";
    if (!file) return;
    var v = state.voice;
    if (v.status === "running" || v.status === "paused") {
      toast("请先提交或重来当前录音，再上传音频");
      return;
    }
    if (file.size > 15 * 1024 * 1024) {
      toast("音频文件请不要超过 15MB");
      return;
    }
    v.uploading = true;
    v.uploaded = false;
    paintVoiceUI();
    readFileBase64(file).then(function (b64) {
      return api("/api/transcribe", { body: { filename: file.name || "audio.wav", audio: b64 } });
    }).then(function (res) {
      if (state.voice !== v) return;
      var text = String((res && res.text) || "").trim();
      if (!text) throw new Error("没有识别到内容，请换个更清晰的音频");
      v.uploading = false;
      v.uploaded = true;
      v.status = "uploaded";
      v.committed = text;
      v.text = text;
      v.segmentText = "";
      v.interim = "";
      v.elapsedMs = Math.round((res.duration || 0) * 1000);
      v.uploadDuration = res.duration || 0;
      v.uploadName = file.name || "音频文件";
      v.runStart = 0;
      v.pauses = 0;
      v.autoSubmitted = false;
      v.submitting = false;
      setStealth(true);
      paintVoiceUI();
      toast("音频识别完成，用时 " + fmtClock(v.uploadDuration));
    }).catch(function (err) {
      if (state.voice !== v) return;
      v.uploading = false;
      v.uploaded = false;
      paintVoiceUI();
      toast((err && err.message) || "音频识别失败");
    });
  }

  function toggleListening() {
    var v = state.voice;
    if (v.status === "running") { pauseVoice(); return; }
    if (v.status === "paused") { resumeVoice(); return; }
    v.elapsedMs = 0;
    v.pauses = 0;
    v.text = "";
    v.interim = "";
    v.committed = "";
    v.segmentText = "";
    v.segmentId = 0;
    v.autoSubmitted = false;
    v.submitting = false;
    v.flushingAuto = false;
    v.asrError = "";
    v.uploading = false;
    v.uploaded = false;
    v.uploadDuration = 0;
    v.uploadName = "";
    v.status = "running";
    v.runStart = Date.now();
    v.lastProgressAt = Date.now();
    v.stuckAt = Date.now();
    v.autoHintShown = false;
    state.hintLevel = 0;
    state.hintShown = false;
    drawHint();
    setStealth(true);
    paintVoiceUI();
    startTimer();
    startCapture().catch(function (err) {
      if (state.voice !== v) return;
      if (v.status !== "running") return;
      v.status = "idle";
      v.runStart = 0;
      if (v.timer) { clearInterval(v.timer); v.timer = null; }
      setStealth(false);
      paintVoiceUI();
      toast("无法使用麦克风：" + ((err && err.message) || "请允许麦克风权限"));
    });
  }

  function pauseOrResume() {
    if (state.voice.status === "running") pauseVoice();
    else if (state.voice.status === "paused") resumeVoice();
  }

  function pauseVoice(force) {
    var v = state.voice;
    if (v.status !== "running") return;
    if (v.pauses >= 3 && force !== true) {
      toast("最多只能暂停 3 次哦，坚持一下！");
      return;
    }
    v.elapsedMs += Date.now() - v.runStart;
    v.runStart = 0;
    if (force !== true) v.pauses += 1;
    v.status = "paused";
    stopCapture();
    if (v.timer) { clearInterval(v.timer); v.timer = null; }
    v.flushPromise = flushVoiceSegment();
    paintVoiceUI();
  }

  function resumeVoice() {
    var v = state.voice;
    if (v.status !== "paused") return;
    v.status = "running";
    v.runStart = Date.now();
    v.lastProgressAt = Date.now();
    v.stuckAt = Date.now();
    v.autoSubmitted = false;
    v.flushingAuto = false;
    v.segmentText = "";
    v.chunks = [];
    v.sampleCount = 0;
    v.segmentId += 1;
    paintVoiceUI();
    startTimer();
    startCapture().catch(function () {
      if (state.voice !== v) return;
      v.status = "paused";
      v.runStart = 0;
      if (v.timer) { clearInterval(v.timer); v.timer = null; }
      paintVoiceUI();
      toast("麦克风启动失败，请检查录音授权");
    });
  }

  function haltVoice() {
    var v = state.voice;
    if (v.status === "running") {
      v.elapsedMs += Date.now() - (v.runStart || Date.now());
      v.runStart = 0;
      v.status = "paused";
    }
    stopCapture();
    if (v.timer) { clearInterval(v.timer); v.timer = null; }
    paintVoiceUI();
    var prev = v.flushPromise || Promise.resolve();
    var segId = v.segmentId;
    var p = prev.then(function () {
      if (state.voice !== v || v.segmentId !== segId) return;
      return flushVoiceSegment();
    }).catch(function () {});
    v.flushPromise = p;
    return p;
  }

  function submitVoiceNow() {
    var v = state.voice;
    if (v.submitting) return;
    if (v.status === "idle" && !voiceFullText()) { toast("还没有识别到内容"); return; }
    v.submitting = true;
    haltVoice().then(function () {
      if (state.voice !== v) return;
      v.submitting = false;
      var spoken = voiceFullText();
      if (!spoken) {
        toast("还没有识别到内容");
        paintVoiceUI();
        return;
      }
      submit("voice", spoken);
    });
  }

  function submit(mode, text, extra) {
    extra = extra || {};
    if (mode === "blank") {
      var unit = extra.unit === "sentence" ? "sentence" : "char";
      var items = unit === "sentence" ? extra.sentence_indices : extra.positions;
      if (!items || !items.length) {
        toast(unit === "sentence" ? "至少挖一句再提交" : "至少挖一个空再提交");
        return;
      }
    }
    var seconds = 0;
    if (mode === "voice") {
      seconds = Math.max(1, voiceSeconds());
    } else if (mode === "text") {
      if (state.write.status === "idle") {
        toast("请先点击「开始默写」");
        return;
      }
      seconds = Math.max(1, writeSeconds());
    } else {
      if (state.blankRun.status === "idle") {
        toast("请先点击「开始挖空」");
        return;
      }
      seconds = Math.max(1, blankSeconds());
    }
    var body = { poem_id: state.poem.id, mode: mode, seconds: seconds, text: text || "" };
    if (mode === "blank") {
      body.unit = extra.unit === "sentence" ? "sentence" : "char";
      if (body.unit === "sentence") body.sentence_indices = extra.sentence_indices;
      else body.positions = extra.positions;
      body.answers = extra.answers;
    }
    api("/api/check", { body: body }).then(function (res) {
      res.result.seconds = seconds;
      if (mode === "text") {
        clearWriteTimer();
        state.write.elapsedMs = seconds * 1000;
        state.write.runStart = 0;
        state.write.status = "done";
      }
      if (mode === "blank") {
        clearBlankTimer();
        state.blankRun.elapsedMs = seconds * 1000;
        state.blankRun.runStart = 0;
        state.blankRun.status = "done";
      }
      state.result = res.result;
      state.resultNewAch = res.new_achievements || [];
      setStealth(false);
      drawBody();
      if (mode === "blank") drawPractice();
      drawResult();
      var box = document.getElementById("resultBox");
      if (box) box.scrollIntoView({ behavior: "smooth", block: "start" });
      if (state.resultNewAch.length) toast("🏅 解锁成就：" + state.resultNewAch.map(function (a) { return a.name; }).join("、"));
      refreshProfileQuietly();
    }).catch(function (e) { toast(e.message); });
  }

  function drawResult() {
    var box = document.getElementById("resultBox");
    if (!box) return;
    var r = state.result;
    if (!r) { box.innerHTML = ""; return; }
    var errors = (r.errors || []).slice(0, 14).map(function (e) {
      var cls = e.type === "missing" ? "err miss" : "err";
      return '<span class="' + cls + '"><span class="o">' + esc(e.orig || "·") + "</span>" +
        '<span class="g">' + esc(e.got || "缺") + "</span></span>";
    }).join("");
    var homo = (r.homophones || []).slice(0, 8).map(function (h) {
      return '<span class="err homo"><span class="o">' + esc(h.orig) + '</span><span class="g">' + esc(h.got) + "</span></span>";
    }).join("");
    var stats = ["加权得分率 <b>" + Math.round(r.accuracy * 100) + "%</b>",
      "原文 <b>" + (r.ref_len || state.poem.plain.length) + "</b> 字"];
    if ((r.mode === "voice" || r.mode === "text" || r.mode === "blank") && r.seconds) {
      var secName = r.mode === "text" ? "默写用时" : (r.mode === "blank" ? "挖空用时" : "用时");
      stats.push(secName + " <b>" + r.seconds + "</b> 秒");
    }
    if (r.mode === "blank") stats.push((r.unit === "sentence" ? "填句" : "填空") + " <b>" + r.correct + "/" + r.total + "</b>");
    var wg = (r.weights && r.weights.groups) || {};
    var pills = ["重点", "难点", "易错点"].filter(function (k) { return wg[k] && wg[k].total; }).map(function (k) {
      var ok = wg[k].ok === wg[k].total;
      return '<span class="wg ' + (ok ? "ok" : "bad") + '">' + k + " " + wg[k].ok + "/" + wg[k].total + "</span>";
    }).join("");
    var seenTips = {};
    var tips = (r.tips || []).filter(function (t) {
      var s = String(t || "").trim();
      if (!s || seenTips[s]) return false;
      seenTips[s] = true;
      return true;
    }).slice(0, 3);
    var acc = Math.max(0, Math.min(100, Math.round((r.accuracy || 0) * 100)));
    var perfect = r.score >= 95;
    var petals = perfect ? '<div class="result-petals" aria-hidden="true">' + '<i></i><i></i><i></i><i></i><i></i><i></i>' + "</div>" : "";
    var grade = perfect ? "字字不差" : (r.score >= 85 ? "渐入佳境" : (r.score >= 70 ? "粗具风骨" : "再读几遍"));
    var notes = "";
    if (errors || homo) {
      notes = '<div class="result-notes">' +
        (errors ? '<div class="note-row"><span class="note-label">需留意</span><div class="err-list">' + errors + "</div></div>" : "") +
        (homo ? '<div class="note-row"><span class="note-label good-label">同音已计对</span><div class="err-list">' + homo + "</div></div>" : "") +
        "</div>";
    }
    box.innerHTML = '<div class="card practice result' + (perfect ? " perfect" : "") + '">' + petals +
      '<div class="result-hero">' +
      '<div class="score-ring" style="--pct:' + acc + '"><div class="score-ring-in"><span class="score">' + r.score + "<small>分</small></span></div></div>" +
      '<div class="result-hero-main">' +
      '<div class="result-headline"><span class="result-grade">' + grade + "</span>" +
      (perfect ? '<span class="result-seal">出口成章</span>' : "") + "</div>" +
      '<p class="result-comment">' + esc(r.comment) + "</p>" +
      '<div class="result-grid">' + stats.map(function (s) { return "<span>" + s + "</span>"; }).join("") + "</div>" +
      (pills ? '<div class="wg-row" title="重点、难点、易错点权重更高">' + pills + "</div>" : "") +
      "</div></div>" +
      notes +
      (tips.length ? '<ul class="tips">' + tips.map(function (t) { return "<li>" + esc(t) + "</li>"; }).join("") + "</ul>" : "") +
      ((state.resultNewAch || []).length ? '<div class="result-new-ach">' + state.resultNewAch.map(function (a) {
        return '<span class="new-ach-pill"><i>' + esc(a.icon || "🏅") + "</i>解锁成就 <b>" + esc(a.name) + "</b></span>";
      }).join("") + "</div>" : "") +
      '<div class="result-actions">' +
      '<button class="btn primary" id="retry">再背一次</button>' +
      '<a class="btn" href="#poem/' + state.poem.id + '">详情</a>' +
      '<button class="btn ghost" id="anotherBtn">换一首</button>' +
      "</div></div>";
    document.getElementById("retry").addEventListener("click", function () {
      state.result = null;
      state.resultNewAch = [];
      state.answers = {};
      state.poemStart = Date.now();
      state.stealth = false;
      resetVoice();
      resetWrite();
      paintStealth();
      drawBody();
      drawPractice();
      box.innerHTML = "";
    });
    document.getElementById("anotherBtn").addEventListener("click", anotherPoem);
  }

  /* ------------------------------------------------------------ 诗库 */
  function libRowHTML(p, opts) {
    opts = opts || {};
    var fav = state.favorites.has(p.id);
    var sel = !!(state.lib.sel && state.lib.sel[p.id]);
    return '<div class="row' + (state.lib.batch ? " batch" : "") + (sel ? " picked" : "") + '" data-id="' + p.id + '">' +
      '<input type="checkbox" class="row-check" data-check="' + p.id + '"' + (sel ? " checked" : "") + ' aria-label="选择《' + esc(p.title) + '》">' +
      '<div class="row-main"><span class="row-title">' +
      (p.featured ? '<i class="row-badge">精</i>' : "") + esc(p.title) + "</span>" +
      '<span class="row-meta">' + esc(p.dynasty) + " · " + esc(p.author) +
      (p.stage ? " · " + esc(p.stage) : "") + (p.genre ? " · " + esc(p.genre) : "") + "</span></div>" +
      '<button class="row-fav' + (fav ? " on" : "") + '" data-fav="' + p.id + '" title="' +
      (fav ? "取消收藏" : "收藏这首") + '" aria-label="' + (fav ? "取消收藏" : "收藏这首") + '">' +
      (fav ? "★" : "☆") + "</button></div>";
  }

  function libFilterQuery(extra) {
    var q = "q=" + encodeURIComponent(state.lib.q) +
      "&stage=" + encodeURIComponent(state.lib.stage) +
      "&dynasty=" + encodeURIComponent(state.lib.dynasty) +
      "&author=" + encodeURIComponent(state.lib.author) +
      "&emotion=" + encodeURIComponent(state.lib.emotion) +
      "&genre=" + encodeURIComponent(state.lib.genre) +
      (state.lib.featured ? "&featured=1" : "");
    if (extra) q += "&" + extra;
    return q;
  }

  function libSelectedIds() {
    return Object.keys(state.lib.sel || {}).map(function (k) { return parseInt(k, 10); }).filter(function (n) { return n > 0; });
  }

  function paintLibBatchBar() {
    var bar = document.getElementById("libBatchBar");
    if (!bar) return;
    if (!state.lib.batch) { bar.hidden = true; bar.innerHTML = ""; return; }
    bar.hidden = false;
    var n = libSelectedIds().length;
    bar.innerHTML = '<div class="batch-info"><b>已选 ' + n + " 篇</b>" +
      '<span class="sub">当前筛选共 ' + (state.lib.total || 0) + ' 篇</span></div>' +
      '<div class="batch-tools">' +
      '<button class="chip" type="button" data-lb="page">全选本页</button>' +
      '<button class="chip" type="button" data-lb="all">全选筛选结果</button>' +
      '<button class="chip" type="button" data-lb="none">取消全选</button>' +
      '<button class="chip" type="button" data-lb="fav">★ 收藏所选</button>' +
      '<button class="chip" type="button" data-lb="unfav">取消收藏</button>' +
      '<button class="chip" type="button" data-lb="qadd">＋ 加入诗单</button>' +
      '<button class="chip" type="button" data-lb="qremove">− 移出诗单</button>' +
      '<button class="chip" type="button" data-lb="plan">＋ 加入计划</button>' +
      '<button class="chip" type="button" data-lb="unplan">从计划移除</button>' +
      '<button class="chip ghost" type="button" data-lb="exit">退出批量</button>' +
      "</div>";
  }

  function setLibBatch(on) {
    state.lib.batch = !!on;
    if (!on) state.lib.sel = {};
    var btn = document.getElementById("libBatchBtn");
    if (btn) {
      btn.classList.toggle("on", !!on);
      btn.textContent = on ? "✅ 退出批量" : "☑️ 批量选择";
    }
    var rows = document.getElementById("libRows");
    if (rows) {
      rows.classList.toggle("batch", !!on);
      Array.prototype.forEach.call(rows.querySelectorAll(".row"), function (row) {
        row.classList.toggle("batch", !!on);
      });
      Array.prototype.forEach.call(rows.querySelectorAll(".row-check"), function (cb) {
        cb.checked = !!(state.lib.sel && state.lib.sel[cb.dataset.check]);
      });
    }
    paintLibBatchBar();
  }

  function syncLibChecks() {
    var rows = document.getElementById("libRows");
    if (!rows) return;
    Array.prototype.forEach.call(rows.querySelectorAll(".row-check"), function (cb) {
      cb.checked = !!(state.lib.sel && state.lib.sel[cb.dataset.check]);
    });
  }

  function applyLibFavUI(ids, fav) {
    ids.forEach(function (id) {
      if (fav) state.favorites.add(id); else state.favorites.delete(id);
      Array.prototype.forEach.call(document.querySelectorAll('.row-fav[data-fav="' + id + '"]'), function (b) {
        b.classList.toggle("on", fav);
        b.textContent = fav ? "★" : "☆";
        b.title = fav ? "取消收藏" : "收藏这首";
        b.setAttribute("aria-label", b.title);
      });
    });
  }

  function openPlanPickModal(opts) {
    var ids = opts.poemIds || [];
    if (!ids.length) return toast("请先选择要操作的古诗文");
    var action = opts.action === "remove" ? "remove" : "add";
    showModal('<div class="modal-head"><h3>' + (action === "add" ? "选择要加入的背诵计划" : "选择要从哪个计划移除") + '</h3>' +
      '<button class="back detail-close" data-close="1">关闭</button></div>' +
      '<div class="plan-pick-list" id="planPickList"><div class="empty">正在加载计划…</div></div>' +
      (action === "add" ? '<div class="plan-pick-foot"><span class="sub">还没有合适的计划？</span> <a class="btn small primary" href="#mine" data-close="1">去「我的」新建计划</a></div>' : ""),
      "plan-pick-card");
    api("/api/plans").then(function (res) {
      var box = document.getElementById("planPickList");
      if (!box) return;
      var plans = res.items || [];
      if (!plans.length) {
        box.innerHTML = '<div class="empty">还没有背诵计划，先到「我的」页新建一个吧</div>';
        return;
      }
      box.innerHTML = plans.map(function (pl) {
        var count = pl.plan_mode === "poems" ? "已列 " + (pl.poem_count || 0) + " 篇" : "目标 " + (pl.goal_count || 0) + " 篇";
        var has = action === "add" && (pl.poem_items || []).some(function (x) { return ids.indexOf(x.poem_id) >= 0; });
        return '<button class="plan-pick-row" type="button" data-plan-id="' + pl.id + '" data-plan-title="' + esc(pl.title) + '">' +
          '<span><b>' + esc(pl.title) + "</b><small>" + count + (pl.done ? " · 已完成" : "") + (has ? " · 已包含所选" : "") + "</small></span>" +
          "<i>" + (action === "add" ? (has ? "再加入" : "加入") : "移除") + "</i></button>";
      }).join("");
      box.onclick = function (e) {
        var row = e.target.closest ? e.target.closest(".plan-pick-row") : null;
        if (!row) return;
        var planId = parseInt(row.dataset.planId, 10);
        if (!planId) return;
        api("/api/plans/poems", { body: { plan_id: planId, action: action, poem_ids: ids } }).then(function () {
          hideModal();
          toast(action === "add" ? "已加入计划「" + row.dataset.planTitle + "」（" + ids.length + " 篇）"
            : "已从计划「" + row.dataset.planTitle + "」移除 " + ids.length + " 篇");
          if (opts.onDone) opts.onDone();
        }).catch(function (err) { toast(err.message); });
      };
    }).catch(function (err) {
      var box = document.getElementById("planPickList");
      if (box) box.innerHTML = '<div class="empty">加载失败：' + esc(err.message) + "</div>";
    });
  }

  function renderLibrary() {
    if (!state.lib.seed) state.lib.seed = newSeed();
    if (typeof state.lib.batch === "undefined") state.lib.batch = false;
    if (!state.lib.sel) state.lib.sel = {};
    var f = state.boot.filters;
    var authors = f.authors.map(function (a) {
      return '<option value="' + esc(a) + '">' + esc(a) + "</option>";
    }).join("");
    var stageChips = '<button type="button" class="stage-pill' + (!state.lib.stage ? " on" : "") + '" data-stage="">全部</button>' +
      f.stages.map(function (s) {
        return '<button type="button" class="stage-pill' + (state.lib.stage === s ? " on" : "") + '" data-stage="' + esc(s) + '">' +
          esc(s) + '<em>' + (state.boot.stats.stages[s] || 0) + "</em></button>";
      }).join("");
    view.innerHTML = '<div class="page library-page">' +
      '<div class="page-head"><div><h1 class="h1">诗库</h1>' +
      '<p class="sub">共 ' + state.boot.stats.poems + " 篇 · " + state.boot.stats.authors + " 位作者 · 教材必背与拓展名篇都能筛</p></div></div>" +
      '<div class="filter-card">' +
      '<div class="filter-top">' +
      '<div class="search"><input id="libQ" placeholder="搜篇名、诗句、译文、创作背景、字词赏析…" value="' + esc(state.lib.q) + '"></div>' +
      '<button type="button" class="feature-chip' + (state.lib.featured ? " on" : "") + '" id="libFeatured">' +
      '<span class="fc-star">✦</span><span class="fc-txt"><b>精选古诗文</b><small>教材必背 + 拓展名篇</small></span></button>' +
      "</div>" +
      '<div class="filter-row"><span class="filter-label">学段</span><div class="filter-pills" id="libStageChips">' + stageChips + "</div></div>" +
      '<div class="filter-grid">' +
      '<label class="filter-field"><span>朝代</span><select class="select" id="libDynasty"><option value="">不限</option>' + options(f.dynasties, state.lib.dynasty) + "</select></label>" +
      '<label class="filter-field"><span>作者</span><select class="select" id="libAuthor"><option value="">不限</option>' + authors + "</select></label>" +
      '<label class="filter-field"><span>情绪</span><select class="select" id="libEmotion"><option value="">不限</option>' + options(f.emotions, state.lib.emotion) + "</select></label>" +
      '<label class="filter-field"><span>体裁</span><select class="select" id="libGenre"><option value="">不限</option>' + options(f.genres, state.lib.genre) + "</select></label>" +
      "</div>" +
      '<div class="filter-foot"><div class="active-tags" id="libActiveTags"></div>' +
      '<button class="link-btn filter-reset" id="libReset">清空筛选</button></div>' +
      "</div>" +
      '<div class="queue-filter-strip">' +
      '<div class="queue-filter-info"><b>按当前筛选加入 / 移出诗单</b>' +
      '<span class="sub">当前筛选 <em id="libQueueTotal">0</em> 篇 · 我的诗单 <em id="libQueueCount">' + queueCurrentCount() + '</em> 篇</span></div>' +
      '<div class="queue-filter-btns">' +
      '<button type="button" class="btn small primary" id="libQueueAdd">＋ 全部加入诗单</button>' +
      '<button type="button" class="btn small ghost" id="libQueueRemove">− 按筛选移出</button>' +
      "</div></div>" +
      '<div class="custom-strip" id="customStrip">' +
      '<div class="custom-head"><div><b>我的自背篇目</b><span class="sub">粘贴、语音输入、拍照或上传文件识别，添加你想背的文字</span></div>' +
      '<button class="btn small primary" id="addCustomBtn">＋ 添加自背篇目</button></div>' +
      '<div class="custom-list" id="customList"><span class="sub">正在整理你的自背篇目…</span></div></div>' +
      '<div class="list-head"><span id="libCount">正在检索…</span>' +
      '<div class="list-head-acts"><button class="chip' + (state.lib.batch ? " on" : "") + '" id="libBatchBtn">' + (state.lib.batch ? "✅ 退出批量" : "☑️ 批量选择") + "</button>" +
      '<button class="chip shuffle-chip" id="libShuffle">🎲 换一批</button></div></div>' +
      '<div class="batch-bar" id="libBatchBar" hidden></div>' +
      '<div id="libRows" class="' + (state.lib.batch ? "batch" : "") + '"></div><div class="pager" id="libPager"></div></div>';

    document.getElementById("libAuthor").value = state.lib.author;
    document.getElementById("libDynasty").value = state.lib.dynasty;
    document.getElementById("libEmotion").value = state.lib.emotion;
    document.getElementById("libGenre").value = state.lib.genre;

    document.getElementById("libQ").addEventListener("input", debounce(function (e) {
      state.lib.q = e.target.value.trim(); loadLibrary(true);
    }, 260));
    Array.prototype.forEach.call(document.querySelectorAll("#libStageChips [data-stage]"), function (b) {
      b.addEventListener("click", function () {
        state.lib.stage = b.dataset.stage || "";
        Array.prototype.forEach.call(document.querySelectorAll("#libStageChips [data-stage]"), function (x) {
          x.classList.toggle("on", x === b);
        });
        loadLibrary(true);
      });
    });
    ["libDynasty", "libAuthor", "libEmotion", "libGenre"].forEach(function (id) {
      document.getElementById(id).addEventListener("change", function (e) {
        state.lib[id.replace("lib", "").toLowerCase()] = e.target.value;
        loadLibrary(true);
      });
    });
    var activeTags = document.getElementById("libActiveTags");
    if (activeTags) activeTags.addEventListener("click", function (e) {
      var t = e.target.closest ? e.target.closest("[data-clear-filter]") : null;
      if (!t) return;
      var key = t.dataset.clearFilter;
      state.lib[key] = "";
      if (key === "q") { var qi = document.getElementById("libQ"); if (qi) qi.value = ""; }
      if (key === "stage") {
        Array.prototype.forEach.call(document.querySelectorAll("#libStageChips [data-stage]"), function (x) {
          x.classList.toggle("on", !x.dataset.stage);
        });
      } else if (key !== "featured") {
        var el = document.getElementById("lib" + key.charAt(0).toUpperCase() + key.slice(1));
        if (el) el.value = "";
      } else {
        var fb = document.getElementById("libFeatured");
        if (fb) fb.classList.remove("on");
      }
      loadLibrary(true);
    });
    paintLibActiveTags();
    document.getElementById("libFeatured").addEventListener("click", function () {
      state.lib.featured = state.lib.featured ? "" : "1";
      this.classList.toggle("on", !!state.lib.featured);
      state.lib.seed = newSeed();
      loadLibrary(true);
    });
    document.getElementById("libShuffle").addEventListener("click", function () {
      if (state.lib.loading) return;
      var btn = this;
      var oldText = btn.textContent;
      btn.disabled = true;
      btn.classList.add("loading");
      btn.textContent = "⏳ 正在换一批…";
      state.lib.seed = newSeed();
      loadLibrary(true).then(function (res) {
        btn.disabled = false;
        btn.classList.remove("loading");
        btn.textContent = oldText;
        if (res) {
          window.scrollTo({ top: 0, behavior: "smooth" });
          toast("已换一批诗文，共 " + state.lib.total + " 篇" + (state.lib.batch ? "（批量选择保留）" : ""));
        }
      });
    });
    document.getElementById("libBatchBtn").addEventListener("click", function () {
      setLibBatch(!state.lib.batch);
    });
    document.getElementById("libReset").addEventListener("click", function () {
      state.lib = { q: "", stage: "", dynasty: "", author: "", emotion: "", genre: "", featured: "", seed: newSeed(), offset: 0, loading: false, total: 0, batch: false, sel: {} };
      renderLibrary();
    });
    function paintLibQueueUI() {
      var totalEl = document.getElementById("libQueueTotal");
      if (totalEl) totalEl.textContent = state.lib.total || 0;
      var cntEl = document.getElementById("libQueueCount");
      if (cntEl) cntEl.textContent = queueCurrentCount();
    }
    paintLibQueueUI();
    function fetchLibCompact() {
      return api("/api/poems?" + libFilterQuery("compact=1")).then(function (res) { return res.items || []; });
    }
    var libQueueAddBtn = document.getElementById("libQueueAdd");
    if (libQueueAddBtn) libQueueAddBtn.addEventListener("click", function () {
      var btn = this;
      if (btn.disabled) return;
      btn.disabled = true;
      btn.textContent = "正在加入…";
      fetchLibCompact().then(function (items) {
        btn.disabled = false;
        btn.textContent = "＋ 全部加入诗单";
        if (!items.length) return toast("当前筛选没有匹配的诗文");
        var r = queueAddPoems(items);
        paintLibQueueUI();
        toast(r.added ? "已按筛选加入 " + r.added + " 篇，诗单共 " + r.total + " 篇（" + r.skipped + " 篇已存在）" : "这 " + r.skipped + " 篇已经全部在诗单里了");
      }).catch(function (err) {
        btn.disabled = false;
        btn.textContent = "＋ 全部加入诗单";
        toast(err.message);
      });
    });
    var libQueueRemoveBtn = document.getElementById("libQueueRemove");
    if (libQueueRemoveBtn) libQueueRemoveBtn.addEventListener("click", function () {
      var btn = this;
      if (btn.disabled) return;
      btn.disabled = true;
      btn.textContent = "正在核对…";
      fetchLibCompact().then(function (items) {
        btn.disabled = false;
        btn.textContent = "− 按筛选移出";
        var ids = items.map(function (p) { return Number(p.id); }).filter(Boolean);
        if (!ids.length) return toast("当前筛选没有匹配的诗文");
        if (!queueMatchesCount(ids)) return toast("当前筛选的诗文都不在诗单里");
        var r = queueRemoveIds(ids);
        paintLibQueueUI();
        toast("已按筛选移出 " + r.removed + " 篇，诗单剩余 " + r.total + " 篇");
      }).catch(function (err) {
        btn.disabled = false;
        btn.textContent = "− 按筛选移出";
        toast(err.message);
      });
    });
    var batchBar = document.getElementById("libBatchBar");
    if (batchBar) batchBar.addEventListener("click", function (e) {
      var btn = e.target.closest ? e.target.closest("[data-lb]") : null;
      if (!btn) return;
      var act = btn.dataset.lb;
      if (act === "exit") return setLibBatch(false);
      if (act === "page") {
        Array.prototype.forEach.call(document.querySelectorAll("#libRows .row"), function (row) {
          if (row.dataset.id) state.lib.sel[row.dataset.id] = true;
        });
        syncLibChecks();
        paintLibBatchBar();
        toast("已选中本页 " + document.querySelectorAll("#libRows .row").length + " 篇");
        return;
      }
      if (act === "none") {
        state.lib.sel = {};
        syncLibChecks();
        paintLibBatchBar();
        return;
      }
      if (act === "all") {
        btn.disabled = true;
        btn.textContent = "正在全选…";
        api("/api/poems?" + libFilterQuery("ids_only=1")).then(function (res) {
          btn.disabled = false;
          btn.textContent = "全选筛选结果";
          var ids = res.ids || [];
          state.lib.sel = {};
          ids.forEach(function (id) { state.lib.sel[id] = true; });
          syncLibChecks();
          paintLibBatchBar();
          toast(ids.length ? "已选中当前筛选全部 " + ids.length + " 篇" : "当前筛选没有可选的诗文");
        }).catch(function (err) {
          btn.disabled = false;
          btn.textContent = "全选筛选结果";
          toast(err.message);
        });
        return;
      }
      var ids = libSelectedIds();
      if (!ids.length) return toast("请先勾选要操作的古诗文");
      if (act === "fav" || act === "unfav") {
        var add = act === "fav";
        btn.disabled = true;
        api("/api/favorites/batch", { body: { poem_ids: ids, action: add ? "add" : "remove" } }).then(function (res) {
          btn.disabled = false;
          applyLibFavUI(ids, add);
          if (Array.isArray(res.ids)) state.favorites = new Set(res.ids);
          toast((add ? "已收藏所选 " : "已取消收藏 ") + ids.length + " 篇");
        }).catch(function (err) { btn.disabled = false; toast(err.message); });
        return;
      }
      if (act === "plan") {
        openPlanPickModal({ poemIds: ids, action: "add" });
        return;
      }
      if (act === "unplan") {
        openPlanPickModal({ poemIds: ids, action: "remove" });
        return;
      }
      if (act === "qadd" || act === "qremove") {
        var selMap = {};
        ids.forEach(function (id) { selMap[id] = true; });
        btn.disabled = true;
        api("/api/poems?" + libFilterQuery("compact=1")).then(function (res) {
          btn.disabled = false;
          var chosen = (res.items || []).filter(function (p) { return selMap[Number(p.id)]; });
          if (!chosen.length) return toast("选中的篇目不在当前筛选结果里，请重新选择");
          if (act === "qadd") {
            var r1 = queueAddPoems(chosen);
            paintLibQueueUI();
            toast("已选 " + r1.added + " 篇加入诗单" + (r1.skipped ? "（" + r1.skipped + " 篇已存在）" : ""));
          } else {
            var hit = queueMatchesCount(ids);
            if (!hit) return toast("所选篇目都不在诗单里");
            var r2 = queueRemoveIds(ids);
            paintLibQueueUI();
            toast("已从诗单移出 " + r2.removed + " 篇");
          }
          state.lib.sel = {};
          syncLibChecks();
          paintLibBatchBar();
        }).catch(function (err) { btn.disabled = false; toast(err.message); });
      }
    });
    document.getElementById("addCustomBtn").addEventListener("click", function () { openCustomModal(null); });
    bindCustomList();
    loadCustomList();
    loadLibrary(true);
  }

  /* ------------------------------------------------------------ 自背篇目 */
  function loadCustomList() {
    return api("/api/customs").then(function (res) {
      state.custom.items = res.items || [];
      paintCustomList();
    }).catch(function () {
      var box = document.getElementById("customList");
      if (box) box.innerHTML = '<span class="sub">自背篇目暂时加载失败</span>';
    });
  }

  function paintCustomList() {
    var box = document.getElementById("customList");
    if (!box) return;
    var items = state.custom.items || [];
    if (!items.length) {
      box.innerHTML = '<span class="sub custom-empty">还没有自背篇目，点右上角「添加自背篇目」试试：可以粘贴文字、语音输入、拍照或上传文件识别。</span>';
      return;
    }
    box.innerHTML = items.map(function (c) {
      return '<div class="custom-card" data-cid="' + c.id + '">' +
        '<div class="custom-card-main"><b>' + esc(c.title) + "</b>" +
        '<span>' + esc(c.author || "自选") + " · " + c.chars + " 字 · " + c.sentence_count + " 句</span></div>" +
        '<div class="custom-card-acts">' +
        '<button class="chip on" data-c-recite="' + c.poem_id + '">开始背诵</button>' +
        '<button class="chip" data-c-edit="' + c.id + '">编辑</button>' +
        '<button class="chip" data-c-del="' + c.id + '">删除</button>' +
        "</div></div>";
    }).join("");
  }

  function bindCustomList() {
    var box = document.getElementById("customList");
    if (!box) return;
    box.onclick = function (e) {
      var t = e.target;
      if (!t || !t.dataset) return;
      if (t.dataset.cRecite) {
        location.hash = "#recite/" + t.dataset.cRecite;
        return;
      }
      if (t.dataset.cEdit) {
        var item = (state.custom.items || []).filter(function (x) { return String(x.id) === String(t.dataset.cEdit); })[0];
        if (item) openCustomModal(item);
        return;
      }
      if (t.dataset.cDel) {
        var cid = parseInt(t.dataset.cDel, 10);
        var cur = (state.custom.items || []).filter(function (x) { return x.id === cid; })[0];
        if (!cur) return;
        if (!window.confirm("确定删除自背篇目《" + cur.title + "》？")) return;
        api("/api/custom/save", { body: { action: "delete", id: cid } }).then(function () {
          toast("已删除自背篇目");
          loadCustomList();
        }).catch(function (err) { toast(err.message); });
      }
    };
  }

  var customRec = { recording: false, mediaRecorder: null, stream: null, chunks: [], busy: false };

  function stopCustomRec(abort) {
    if (customRec.mediaRecorder) {
      try {
        if (abort) customRec.mediaRecorder.onstop = null;
        if (customRec.mediaRecorder.state !== "inactive") customRec.mediaRecorder.stop();
      } catch (e) { /* ignore */ }
    }
    if (customRec.stream) {
      try { customRec.stream.getTracks().forEach(function (t) { t.stop(); }); } catch (e) { /* ignore */ }
    }
    customRec.mediaRecorder = null;
    customRec.stream = null;
    customRec.recording = false;
    customRec.chunks = [];
    var btn = document.getElementById("cVoiceBtn");
    if (btn) btn.textContent = "🎙️ 语音输入";
  }

  function setCustomStatus(text) {
    var el = document.getElementById("cStatus");
    if (el) el.textContent = text || "";
  }

  function appendCustomContent(text) {
    var ta = document.getElementById("cContent");
    if (!ta || !text) return;
    var cur = ta.value.replace(/\s+$/, "");
    var add = String(text).trim();
    if (!add) return;
    if (!cur) {
      ta.value = add;
    } else if (cur.indexOf(add) < 0) {
      ta.value = cur + "\n" + add;
    }
    ta.dispatchEvent(new Event("input"));
    ta.focus();
  }

  function toggleCustomVoice() {
    var btn = document.getElementById("cVoiceBtn");
    if (customRec.busy) return;
    if (customRec.recording) {
      try { customRec.mediaRecorder.stop(); } catch (e) { stopCustomRec(true); }
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || !window.MediaRecorder) {
      toast("当前浏览器不支持语音输入，请用 Edge / Chrome 或手动粘贴文字");
      return;
    }
    if (window.isSecureContext === false) {
      toast("当前地址无法使用麦克风，请改用粘贴、拍照或上传文件");
      return;
    }
    navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
      var mr;
      try {
        mr = new MediaRecorder(stream);
      } catch (e) {
        try { stream.getTracks().forEach(function (t) { t.stop(); }); } catch (x) { /* ignore */ }
        toast("当前浏览器不支持录音，请手动输入");
        return;
      }
      customRec.stream = stream;
      customRec.mediaRecorder = mr;
      customRec.chunks = [];
      customRec.recording = true;
      if (btn) btn.textContent = "⏹ 停止并识别";
      setCustomStatus("正在录音，再点一次结束并识别…");
      mr.ondataavailable = function (ev) { if (ev.data && ev.data.size) customRec.chunks.push(ev.data); };
      mr.onstop = function () {
        var chunks = customRec.chunks.slice();
        var hadStream = customRec.stream;
        customRec.recording = false;
        customRec.mediaRecorder = null;
        customRec.stream = null;
        customRec.chunks = [];
        if (hadStream) { try { hadStream.getTracks().forEach(function (t) { t.stop(); }); } catch (e) { /* ignore */ } }
        if (btn) btn.textContent = "🎙️ 语音输入";
        if (!chunks.length) { setCustomStatus(""); return; }
        var blob = new Blob(chunks, { type: mr.mimeType || "audio/webm" });
        customRec.busy = true;
        setCustomStatus("正在识别语音，请稍候…");
        readFileBase64(blob).then(function (b64) {
          return api("/api/transcribe", { body: { filename: "voice.webm", audio: b64 } });
        }).then(function (res) {
          customRec.busy = false;
          appendCustomContent(res.text || "");
          setCustomStatus("语音识别完成，已填入 " + String(res.text || "").length + " 字，请校对后保存");
        }).catch(function (err) {
          customRec.busy = false;
          setCustomStatus("");
          toast((err && err.message) || "语音识别失败");
        });
      };
      mr.start();
    }).catch(function () {
      toast("无法使用麦克风，请允许权限或改用粘贴 / 上传文件");
    });
  }

  function handleCustomFile(input) {
    var file = input.files && input.files[0];
    if (input) input.value = "";
    if (!file) return;
    if (file.size > 15 * 1024 * 1024) {
      toast("文件请不要超过 15MB");
      return;
    }
    setCustomStatus("正在识别「" + file.name + "」，请稍候…");
    readFileBase64(file).then(function (b64) {
      return api("/api/ocr", { body: { filename: file.name || "upload.png", data: b64 } });
    }).then(function (res) {
      appendCustomContent(res.text || "");
      setCustomStatus("已从「" + (file.name || "文件") + "」识别 " + (res.chars || 0) + " 字，请校对后保存");
      toast("识别完成，请校对文字");
    }).catch(function (err) {
      setCustomStatus("");
      toast((err && err.message) || "识别失败");
    });
  }

  function openCustomModal(item) {
    stopCustomRec(true);
    var editing = !!item;
    showModal(
      '<div class="modal-head"><h3>' + (editing ? "编辑自背篇目" : "添加自背篇目") + '</h3><button class="back detail-close" data-close="1">关闭</button></div>' +
      '<p class="custom-tip">想背什么就添加什么：粘贴文字、语音说一遍、拍张书页照片，或上传 txt / Word / PDF / 图片自动识别。</p>' +
      '<div class="form-row"><label>标题（可不填，默认取正文第一句）</label><input id="cTitle" maxlength="30" placeholder="例如：将进酒" value="' + esc(editing ? item.title : "") + '"></div>' +
      '<div class="form-row"><label>作者 / 出处（可不填）</label><input id="cAuthor" maxlength="20" placeholder="例如：李白" value="' + esc(editing ? item.author : "") + '"></div>' +
      '<div class="form-row"><label>正文</label><textarea id="cContent" placeholder="在这里粘贴或输入要背诵的正文…">' + esc(editing ? item.content : "") + "</textarea></div>" +
      '<div class="custom-tools">' +
      '<button class="chip" id="cPasteBtn" type="button">📋 粘贴</button>' +
      '<button class="chip" id="cVoiceBtn" type="button">🎙️ 语音输入</button>' +
      '<button class="chip" id="cPhotoBtn" type="button">📷 拍照识别</button>' +
      '<button class="chip" id="cFileBtn" type="button">📄 上传文件</button>' +
      '<input type="file" id="cPhotoInput" accept="image/*" capture="environment" hidden>' +
      '<input type="file" id="cFileInput" accept=".txt,.md,.docx,.pdf,image/*,text/plain" hidden>' +
      "</div>" +
      '<div class="custom-status sub" id="cStatus"></div>' +
      '<div class="modal-actions"><button class="btn ghost" data-close="1">取消</button>' +
      '<button class="btn primary" id="cSaveBtn">' + (editing ? "保存修改" : "保存篇目") + "</button></div>",
      "custom-modal"
    );
    document.getElementById("cPasteBtn").addEventListener("click", function () {
      if (navigator.clipboard && navigator.clipboard.readText) {
        navigator.clipboard.readText().then(function (t) {
          if (!t || !String(t).trim()) { toast("剪贴板里没有文字"); return; }
          appendCustomContent(t);
          setCustomStatus("已粘贴 " + String(t).length + " 字，可继续修改");
        }).catch(function () {
          var ta = document.getElementById("cContent");
          if (ta) ta.focus();
          toast("请直接按 Ctrl+V 粘贴到正文框");
        });
      } else {
        var ta = document.getElementById("cContent");
        if (ta) ta.focus();
        toast("请直接按 Ctrl+V 粘贴到正文框");
      }
    });
    document.getElementById("cVoiceBtn").addEventListener("click", toggleCustomVoice);
    document.getElementById("cPhotoBtn").addEventListener("click", function () {
      document.getElementById("cPhotoInput").click();
    });
    document.getElementById("cFileBtn").addEventListener("click", function () {
      document.getElementById("cFileInput").click();
    });
    document.getElementById("cPhotoInput").addEventListener("change", function () { handleCustomFile(this); });
    document.getElementById("cFileInput").addEventListener("change", function () { handleCustomFile(this); });
    document.getElementById("cSaveBtn").addEventListener("click", function () {
      var btn = this;
      if (btn.disabled) return;
      var title = (document.getElementById("cTitle").value || "").trim();
      var author = (document.getElementById("cAuthor").value || "").trim();
      var content = (document.getElementById("cContent").value || "").trim();
      if (!content) { toast("请填写要背诵的正文"); return; }
      btn.disabled = true;
      api("/api/custom/save", { body: { action: editing ? "update" : "create", id: editing ? item.id : 0, title: title, author: author, content: content } })
        .then(function (res) {
          stopCustomRec(true);
          hideModal();
          loadCustomList();
          if ((res.new_achievements || []).length) toast("🏅 解锁成就：" + res.new_achievements.map(function (a) { return a.name; }).join("、"));
          else toast(editing ? "已保存修改" : "已添加自背篇目，点「开始背诵」练起来吧");
        }).catch(function (err) {
          btn.disabled = false;
          toast(err.message);
        });
    });
  }

  function options(list, current) {
    return list.map(function (v) {
      return '<option value="' + esc(v) + '"' + (v === current ? " selected" : "") + ">" + esc(v) + "</option>";
    }).join("");
  }

  function bindLibRows(rows) {
    Array.prototype.forEach.call(rows.querySelectorAll(".row"), function (row) {
      row.addEventListener("click", function (e) {
        if (e.target.closest && e.target.closest(".row-fav")) return;
        if (e.target.closest && e.target.closest(".row-check")) return;
        if (state.lib.batch) {
          var id = row.dataset.id;
          if (state.lib.sel[id]) delete state.lib.sel[id]; else state.lib.sel[id] = true;
          var cb = row.querySelector(".row-check");
          if (cb) cb.checked = !!state.lib.sel[id];
          row.classList.toggle("picked", !!state.lib.sel[id]);
          paintLibBatchBar();
          return;
        }
        location.hash = "#poem/" + row.dataset.id;
      });
    });
    Array.prototype.forEach.call(rows.querySelectorAll(".row-check"), function (cb) {
      cb.addEventListener("click", function (e) { e.stopPropagation(); });
      cb.addEventListener("change", function (e) {
        var id = cb.dataset.check;
        if (cb.checked) state.lib.sel[id] = true; else delete state.lib.sel[id];
        var row = cb.closest ? cb.closest(".row") : null;
        if (row) row.classList.toggle("picked", cb.checked);
        paintLibBatchBar();
      });
    });
    Array.prototype.forEach.call(rows.querySelectorAll(".row-fav"), function (btn) {
      btn.addEventListener("click", function (e) {
        e.stopPropagation();
        var id = parseInt(btn.dataset.fav, 10);
        if (!id) return;
        api("/api/favorites", { body: { poem_id: id, action: "toggle" } }).then(function (res) {
          if (res.favorite) state.favorites.add(id); else state.favorites.delete(id);
          Array.prototype.forEach.call(document.querySelectorAll('.row-fav[data-fav="' + id + '"]'), function (b) {
            b.classList.toggle("on", !!res.favorite);
            b.textContent = res.favorite ? "★" : "☆";
            b.title = res.favorite ? "取消收藏" : "收藏这首";
            b.setAttribute("aria-label", b.title);
          });
          toast(res.favorite ? "已收藏这首" : "已取消收藏");
        }).catch(function (err) { toast(err.message); });
      });
    });
  }

  function paintLibActiveTags() {
    var box = document.getElementById("libActiveTags");
    if (!box) return;
    var defs = [
      ["q", "搜索", state.lib.q], ["stage", "学段", state.lib.stage],
      ["dynasty", "朝代", state.lib.dynasty], ["author", "作者", state.lib.author],
      ["emotion", "情绪", state.lib.emotion], ["genre", "体裁", state.lib.genre],
      ["featured", "范围", state.lib.featured ? "精选古诗文" : ""]
    ];
    var tags = defs.filter(function (d) { return d[2]; }).map(function (d) {
      return '<button type="button" class="active-tag" data-clear-filter="' + d[0] + '" title="点一下移除这个条件">' +
        "<span>" + d[1] + "</span>" + esc(d[2]) + "<i>×</i></button>";
    });
    box.innerHTML = tags.length ? tags.join("") : '<span class="tag-empty">还没有筛选条件，点上方标签快速筛选</span>';
  }

  function loadLibrary(reset, opts) {
    opts = opts || {};
    paintLibActiveTags();
    if (reset) {
      state.lib.offset = 0;
      if (!opts.keepSel) state.lib.sel = {};
    }
    state.lib.seq = (state.lib.seq || 0) + 1;
    var seq = state.lib.seq;
    state.lib.loading = true;
    var q = "/api/poems?" + libFilterQuery() +
      "&seed=" + encodeURIComponent(state.lib.seed || "") +
      "&offset=" + state.lib.offset + "&limit=30";
    return api(q).then(function (res) {
      if (seq !== state.lib.seq) return null;
      state.lib.loading = false;
      state.lib.total = res.total;
      var rows = document.getElementById("libRows");
      if (!rows) return res;
      rows.classList.toggle("batch", !!state.lib.batch);
      var html = res.items.map(function (p) { return libRowHTML(p); }).join("");
      if (reset) rows.innerHTML = html; else rows.insertAdjacentHTML("beforeend", html);
      if (!res.total) rows.innerHTML = '<div class="rows"><div class="empty">没有找到符合条件的诗文，换个筛选或点「换一批」试试</div></div>';
      state.lib.offset += res.items.length;
      var countEl = document.getElementById("libCount");
      if (countEl) countEl.textContent = (state.lib.featured ? "精选 " : "") + "共 " + res.total + " 篇";
      var queueTotalEl = document.getElementById("libQueueTotal");
      if (queueTotalEl) queueTotalEl.textContent = res.total;
      var pager = document.getElementById("libPager");
      pager.innerHTML = res.has_more ? '<button class="btn" id="moreBtn">加载更多</button>' : (res.total ? '<span class="sub">已经到底啦</span>' : "");
      if (res.has_more) {
        document.getElementById("moreBtn").addEventListener("click", function () { loadLibrary(false); });
      }
      bindLibRows(rows);
      paintLibBatchBar();
      return res;
    }).catch(function (e) {
      if (seq !== state.lib.seq) return null;
      state.lib.loading = false;
      toast(e.message);
      return null;
    });
  }

  /* ------------------------------------------------------------ 详情 */
  function renderDetail() {
    var id = parseInt(state.arg, 10) || 1;
    view.innerHTML = '<div class="page"><div class="loading">正在展开…</div></div>';
    api("/api/poem?id=" + id).then(function (res) {
      state.detail = res.poem;
      state.pinyin = true;
      state.trans = false;
      drawDetail();
    }).catch(function (e) {
      view.innerHTML = '<div class="page"><div class="empty">' + esc(e.message) + "</div></div>";
    });
  }

  function drawDetail() {
    var p = state.detail;
    if (!p) return;
    var starred = state.favorites.has(p.id);
    var notes = (p.notes || []).map(function (n) {
      return '<div class="note"><span class="note-word">' + esc(n.w) + "</span><i>" + esc(n.py) + "</i>　" + esc(n.g) + "</div>";
    }).join("");
    view.innerHTML = '<div class="page detail-page">' +
      '<button class="back" id="backBtn">← 返回</button>' +
      '<div class="card poem-card detail-card">' +
      '<div class="detail-head-row">' +
      '<div class="detail-head-main"><h1 class="poem-title">' + esc(p.title) + "</h1>" +
      '<div class="poem-meta">' + esc(p.dynasty) + " · " +
      (p.custom ? '<span>' + esc(p.author) + '</span> <span class="stage-pill">自背</span>'
        : '<a class="author-link" href="#author/' + encodeURIComponent(p.author) + '" title="查看作者背景与动态">' + esc(p.author) + " ›</a>") + "</div>" +
      '<div class="tag-row">' +
      (p.genre ? '<span class="tag">' + esc(p.genre) + "</span>" : "") +
      (p.emotion ? '<span class="tag warm">' + esc(p.emotion) + "</span>" : "") +
      (p.stage ? '<span class="tag sky">' + esc(p.stage) + "</span>" : "") +
      "</div></div>" +
      '<div class="detail-head-acts">' +
      (p.custom ? "" : '<button class="chip detail-fav' + (starred ? " on" : "") + '" id="detailFavBtn">' +
      (starred ? "★ 已收藏全诗" : "☆ 收藏全诗") + "</button>") +
      '<a class="chip primary detail-go" href="#recite/' + p.id + '">去背诵</a>' +
      '<button class="chip plan-add-chip" id="detailPlanBtn" type="button">＋ 加入计划</button>' +
      "</div></div>" +
      '<div class="poem-body pinyin" id="detailBody"></div>' +
      (p.custom ? "" : '<p class="line-fav-tip">点每句末尾的 ☆ 收藏这句</p>') +
      "</div>" +
      '<div class="card detail-section"><h2>译文</h2><div id="detailTrans"></div></div>' +
      '<div class="card detail-section"><h2>创作背景</h2><p>' + esc(p.background || "暂无创作背景资料。") + "</p></div>" +
      '<div class="card detail-section"><h2>赏析</h2><p>' + esc(p.analysis || "暂无赏析资料。") + "</p></div>" +
      (notes ? '<div class="card detail-section notes-card"><h2>字词赏析（' + (p.notes || []).length + '）</h2><div class="note-list" id="notesList">' + notes + "</div></div>" : "") +
      "</div>";
    paintDetailBody();
    document.getElementById("backBtn").addEventListener("click", function () {
      if (history.length > 1) history.back(); else location.hash = "#recite";
    });
    var detailFav = document.getElementById("detailFavBtn");
    if (detailFav) {
      detailFav.addEventListener("click", function () {
        api("/api/favorites", { body: { poem_id: p.id, action: "toggle" } }).then(function (res) {
          if (res.favorite) state.favorites.add(p.id); else state.favorites.delete(p.id);
          detailFav.classList.toggle("on", !!res.favorite);
          detailFav.textContent = res.favorite ? "★ 已收藏全诗" : "☆ 收藏全诗";
          toast(res.favorite ? "已收藏整首" : "已取消收藏整首");
        }).catch(function (e) { toast(e.message); });
      });
    }
    var detailPlan = document.getElementById("detailPlanBtn");
    if (detailPlan) detailPlan.addEventListener("click", function () {
      openPlanPickModal({ poemIds: [p.id], action: "add" });
    });
    document.getElementById("detailBody").addEventListener("click", function (e) {
      var btn = e.target.closest ? e.target.closest(".line-fav") : null;
      if (!btn) return;
      toggleLineFavorite(parseInt(btn.dataset.line, 10));
    });
  }

  function toggleLineFavorite(lineIndex) {
    var p = state.detail;
    if (!p || isNaN(lineIndex)) return;
    api("/api/favorites/line", {
      body: { poem_id: p.id, line_index: lineIndex, action: "toggle" }
    }).then(function (res) {
      var li = typeof res.line_index === "number" ? res.line_index : lineIndex;
      var list = (p.line_favs || []).slice();
      if (res.favorite) {
        if (list.indexOf(li) < 0) list.push(li);
      } else {
        list = list.filter(function (x) { return x !== li; });
      }
      p.line_favs = list;
      var btn = document.querySelector('#detailBody .line-fav[data-line="' + li + '"]');
      if (btn) {
        btn.classList.toggle("on", !!res.favorite);
        btn.textContent = res.favorite ? "★" : "☆";
        btn.title = res.favorite ? "取消收藏这句" : "收藏这句";
        btn.setAttribute("aria-label", btn.title);
      }
      toast(res.favorite ? "已收藏这句" : "已取消收藏这句");
    }).catch(function (e) { toast(e.message); });
  }

  function paintDetailBody() {
    var p = state.detail;
    var body = document.getElementById("detailBody");
    body.className = "poem-body pinyin";
    body.innerHTML = poemBodyHTML(p, { pinyin: true, lineFavs: p.custom ? null : (p.line_favs || []), lineTts: false });
    document.getElementById("detailTrans").innerHTML = translationHTML(p, true);
  }

  /* ------------------------------------------------------------ 问答 */
  function renderQA() {
    if (!state.qa.msgs.length) {
      state.qa.msgs.push({
        role: "bot",
        text: "问点什么？可以问某首诗的情感、翻译、创作背景、赏析，也可以问怎么背、推荐几首同主题的诗。下面的推荐问句点一下就能直接问，每次都会换一批新的。"
      });
    }
    if (!state.qa.suggest.length) rollQASuggest();
    view.innerHTML = '<div class="page qa-wrap">' +
      '<div class="page-head"><div><h1 class="h1">问答</h1><p class="sub">诗库检索优先 · 支持拓展回答</p></div></div>' +
      '<div class="qa-list" id="qaList"></div>' +
      '<div class="qa-suggest-wrap" id="qaSuggestWrap">' +
      '<div class="qa-suggest-head"><span><b id="qaSuggestTitle">✨ 试试这样问</b><em class="qa-suggest-note" id="qaSuggestNote">点一下直接问，其他推荐会继续保留</em></span><button class="link-btn" id="qaShuffle">换一批</button></div>' +
      '<div class="qa-suggest" id="qaSuggest"></div></div>' +
      '<div class="qa-guide" id="qaGuide">' +
      '<div class="qa-guide-title">问答能做什么</div>' +
      '<div class="qa-guide-grid">' +
      '<div class="qa-guide-card"><span class="gi">典</span><b>诗库速答</b><p>情感、翻译、创作背景、赏析、字词注音，诗库有答案时直接秒回并标注出处。</p></div>' +
      '<div class="qa-guide-card"><span class="gi">拓</span><b>拓展回答</b><p>推荐同主题诗篇、比较诗人风格、继续追问细节，会补充更完整的回答。</p></div>' +
      '<div class="qa-guide-card"><span class="gi">问</span><b>提问小窍门</b><p>带上篇名或作者更好命中，例如「《春望》的情感」「推荐几首写乡愁的诗」。</p></div>' +
      '</div>' +
      '<div class="qa-guide-tags"><span>支持问法</span><em>情感赏析</em><em>全文翻译</em><em>创作背景</em><em>字词注音</em><em>作者朝代</em><em>背诵方法</em><em>同题推荐</em><em>名句解析</em></div>' +
      '</div>' +
      '<div class="qa-input"><textarea id="qaInput" rows="1" placeholder="问一首诗，如《春望》的情感"></textarea>' +
      '<button class="btn primary" id="qaSend">发送</button></div></div>';
    paintQA();
    document.getElementById("qaShuffle").addEventListener("click", function () {
      rollQASuggest();
      paintSuggest();
    });
    var input = document.getElementById("qaInput");
    input.addEventListener("keydown", function (e) {
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendQA(); }
    });
    input.addEventListener("input", function () {
      input.style.height = "auto";
      input.style.height = Math.min(120, input.scrollHeight) + "px";
    });
    document.getElementById("qaSend").addEventListener("click", function () { sendQA(); });
  }

  function ensureSuggestPool() {
    var base = state.boot.qa_suggestions || [];
    if (!state.qa.pool.length) state.qa.pool = base.slice();
    else base.forEach(function (q) { if (q && state.qa.pool.indexOf(q) < 0) state.qa.pool.push(q); });
  }

  function mergeSuggestPool(list) {
    ensureSuggestPool();
    (list || []).forEach(function (q) {
      if (q && state.qa.pool.indexOf(q) < 0) state.qa.pool.push(q);
    });
  }

  function rollQASuggest() {
    ensureSuggestPool();
    var pool = state.qa.pool;
    if (!pool.length) return;
    var asked = {};
    state.qa.asked.forEach(function (q) { asked[q] = 1; });
    var seen = {};
    state.qa.seenSuggest.forEach(function (q) { seen[q] = 1; });
    var avail = pool.filter(function (q) { return !asked[q] && !seen[q]; });
    if (avail.length < 8) {
      state.qa.seenSuggest = [];
      avail = pool.filter(function (q) { return !asked[q]; });
    }
    if (avail.length < 8) avail = pool.slice();
    avail = avail.slice();
    for (var i = avail.length - 1; i > 0; i--) {
      var j = Math.floor(Math.random() * (i + 1));
      var t = avail[i]; avail[i] = avail[j]; avail[j] = t;
    }
    state.qa.suggest = avail.slice(0, 8);
    state.qa.seenSuggest = state.qa.seenSuggest.concat(state.qa.suggest);
  }

  function paintSuggest() {
    var box = document.getElementById("qaSuggest");
    if (!box) return;
    box.innerHTML = state.qa.suggest.map(function (q) {
      var asked = state.qa.asked.indexOf(q) >= 0;
      return '<button class="suggest-chip' + (asked ? " asked" : "") + '" data-suggest="' + esc(q) + '" title="' +
        (asked ? "再问一次" : "点击直接提问") + '"><span>' + esc(q) + "</span>" +
        (asked ? '<i class="sug-asked">已问</i>' : "") + "</button>";
    }).join("");
    Array.prototype.forEach.call(box.querySelectorAll("[data-suggest]"), function (b) {
      b.addEventListener("click", function () { sendQA(b.dataset.suggest); });
    });
  }

  function paintQA() {
    var list = document.getElementById("qaList");
    if (!list) return;
    var html = state.qa.msgs.map(function (m) {
      var cite = m.ref && m.ref.poem_id
        ? '<div class="cite"><b>《' + esc(m.ref.title) + "》" + esc(m.ref.author) + "</b>" +
        '<a href="#poem/' + m.ref.poem_id + '">查看诗文</a></div>'
        : (m.ref && m.ref.author
          ? '<div class="cite"><b>' + esc(m.ref.author) + "</b>" +
            '<a href="#author/' + encodeURIComponent(m.ref.author) + '">查看作者主页</a></div>'
          : "");
      var chips = m.chips && m.chips.length
        ? '<div class="chips">' + m.chips.map(function (c) { return '<button class="chip" data-chip="' + esc(c) + '">' + esc(c) + "</button>"; }).join("") + "</div>"
        : "";
      var note = m.note ? '<div class="sub" style="margin-top:6px">' + esc(m.note) + "</div>" : "";
      return '<div class="qa-msg ' + (m.role === "user" ? "user" : "bot") + '">' +
        '<span class="avatar">' + (m.role === "user" ? "我" : "诗") + "</span>" +
        '<div class="bubble">' + esc(m.text) + note + cite + chips + "</div></div>";
    }).join("");
    if (state.qa.busy) {
      html += '<div class="qa-msg bot thinking-msg"><span class="avatar">诗</span>' +
        '<div class="bubble thinking-bubble"><span class="typing-dots"><i></i><i></i><i></i></span>' +
        '<span class="thinking-text">' + esc(state.qa.waitText || "正在组织回答，可能需要几秒，请稍候…") + "</span></div></div>";
    }
    list.innerHTML = html;
    Array.prototype.forEach.call(list.querySelectorAll("[data-chip]"), function (b) {
      b.addEventListener("click", function () {
        document.getElementById("qaInput").value = b.dataset.chip;
        sendQA();
      });
    });
    paintSuggest();
    var guide = document.getElementById("qaGuide");
    if (guide) guide.hidden = state.qa.msgs.length > 1;
    var suggestWrap = document.getElementById("qaSuggestWrap");
    if (suggestWrap) {
      suggestWrap.hidden = false;
      suggestWrap.classList.toggle("after-chat", state.qa.msgs.length > 1);
      var sugTitle = document.getElementById("qaSuggestTitle");
      var sugNote = document.getElementById("qaSuggestNote");
      if (sugTitle) sugTitle.textContent = state.qa.msgs.length > 1 ? "✨ 还想问点什么" : "✨ 试试这样问";
      if (sugNote) sugNote.textContent = state.qa.msgs.length > 1
        ? "没点过的推荐还在这里，也可以「换一批」找新的"
        : "点一下直接问，其他推荐会继续保留";
    }
    if (state.qa.msgs.length > 1) window.scrollTo(0, document.body.scrollHeight);
  }

  function sendQA(preset) {
    if (state.qa.busy) return;
    var input = document.getElementById("qaInput");
    var q = (typeof preset === "string" ? preset : input.value).trim();
    if (!q) return;
    if (input) { input.value = ""; input.style.height = "auto"; }
    if (state.qa.asked.indexOf(q) < 0) state.qa.asked.push(q);
    state.qa.msgs.push({ role: "user", text: q });
    // 保留当前这批推荐，只把点过的标成“已问”，方便继续在预设问题里挑选
    state.qa.busy = true;
    var waitHints = ["正在组织回答，可能需要几秒，请稍候…", "正在翻检诗囊，马上就好，请稍候…",
      "正在向诗仙请教，再等一小会儿…", "正在斟酌字句，请稍候…"];
    var waitIdx = 0;
    state.qa.waitText = waitHints[0];
    if (state.qa.waitTimer) clearInterval(state.qa.waitTimer);
    state.qa.waitTimer = setInterval(function () {
      if (!state.qa.busy) return;
      waitIdx = (waitIdx + 1) % waitHints.length;
      state.qa.waitText = waitHints[waitIdx];
      var el = document.querySelector(".thinking-text");
      if (el) {
        el.textContent = state.qa.waitText;
        el.classList.remove("swap");
        void el.offsetWidth;
        el.classList.add("swap");
      }
    }, 2400);
    paintQA();
    var btn = document.getElementById("qaSend");
    if (btn) { btn.disabled = true; btn.textContent = "思考中…"; }
    api("/api/ask", { body: { question: q, exclude: state.qa.asked.concat(state.qa.seenSuggest) } }).then(function (res) {
      state.qa.msgs.push({
        role: "bot", text: res.answer, engine: res.engine, ref: res.ref,
        chips: res.chips || [],
        note: res.note || (res.engine_error ? "补充回答暂时不可用，已展示诗库结果" : ""),
        source: res.source
      });
      if (res.suggestions && res.suggestions.length) {
        // 新问句只加入题库备用，不把用户正在看的这批预设问题冲掉
        var fresh = res.suggestions.filter(function (x) { return state.qa.asked.indexOf(x) < 0; });
        if (fresh.length) mergeSuggestPool(fresh);
      }
    }).catch(function (e) {
      state.qa.msgs.push({ role: "bot", text: "出错了：" + e.message });
    }).then(function () {
      state.qa.busy = false;
      if (state.qa.waitTimer) { clearInterval(state.qa.waitTimer); state.qa.waitTimer = null; }
      state.qa.waitText = "";
      if (btn) { btn.disabled = false; btn.textContent = "发送"; }
      paintQA();
    });
  }

  /* ------------------------------------------------------------ 动态公共组件 */
  function postKindHtml(p) {
    if (p.author_type === "modern") {
      return '<span class="post-badge">当代网友 · 原创古诗</span>' +
        (p.poem_title ? "<span>· 《" + esc(p.poem_title) + "》</span>" : "");
    }
    if (p.kind === "persona") return "<span>· 自述</span>";
    if (p.poem_title) return "<span>· 《" + esc(p.poem_title) + "》</span>";
    return "";
  }

  function postAvatarHtml(p) {
    var initial = esc((p.author || "诗").slice(0, 1));
    if (p.self || p.author_type === "modern" || p.author_type === "user") {
      return '<span class="avatar' + (p.author_type === "modern" ? " modern" : (p.author_type === "user" ? " user-avatar" : "")) + '">' + initial + "</span>";
    }
    return '<a class="avatar" href="#author/' + encodeURIComponent(p.author) + '" title="查看作者主页">' + initial + "</a>";
  }

  function postIdBadgeHtml(p) {
    // 诗友号只用于后台识别，不在用户名后展示
    return "";
  }

  function postNameHtml(p) {
    var name = p.author || "诗友";
    if (p.author_type === "user") {
      return '<span class="post-name">' + esc(name) + '</span><span class="tag user-tag">当代诗友</span>' + postIdBadgeHtml(p);
    }
    if (p.self || p.author_type === "modern") {
      return '<span class="post-name">' + esc(name) + "</span>" +
        (p.author_type === "modern" ? '<span class="tag modern">当代网友</span>' : "");
    }
    return '<span class="post-name"><a href="#author/' + encodeURIComponent(p.author) + '">' + esc(name) + "</a></span>";
  }

  function postTimeStr(p) {
    if (p.created_at) return timeAgo(p.created_at);
    return p.days_ago === 0 ? "今天" : (p.days_ago + " 天前");
  }

  function replyHtml(r, author) {
    var isAuthor = author && r.who === author;
    return '<div class="reply' + (isAuthor ? " author-reply" : "") + '"><b>' + esc(r.who) + "</b>" +
      (isAuthor ? ' <span class="reply-badge">作者</span>' : "") + "：" + esc(r.text) + "</div>";
  }

  function replyListHtml(p, limit) {
    var list = p.replies || [];
    var shown;
    if (limit) {
      shown = list.slice(0, limit);
      // 自己刚发的回复即使排在后面也直接露出来，避免“发了却看不见”
      for (var i = limit; i < list.length; i++) {
        if (list[i] && list[i].mine) shown.push(list[i]);
      }
    } else {
      shown = list;
    }
    var html = shown.map(function (r) { return replyHtml(r, p.author); }).join("");
    if (limit && list.length > shown.length) {
      html += '<div class="reply-more"><button data-open="' + esc(p.id) + '">查看全部 ' + list.length + " 条评论 ›</button></div>";
    }
    return html;
  }

  function likePostById(p) {
    return api("/api/friends/like", { body: { id: p.id } }).then(function (res) {
      var delta = (res.liked ? 1 : 0) - (p.liked ? 1 : 0);
      p.liked = res.liked;
      p.likes = Math.max(0, (parseInt(p.likes, 10) || 0) + delta);
      return p;
    });
  }

  function sendPostReply(p, text) {
    return api("/api/friends/reply", { body: { id: p.id, text: text } }).then(function (res) {
      p.replies = (p.replies || []).concat([res.reply || { who: "我", text: text, mine: true }]);
      p.reply_count = p.replies.length;
      return p;
    });
  }

  function syncPostEverywhere(p) {
    var lists = [state.circle && state.circle.items, state.author && state.author.posts];
    lists.forEach(function (list) {
      if (!list) return;
      var item = list.filter(function (x) { return String(x.id) === String(p.id); })[0];
      if (!item || item === p) return;
      item.liked = p.liked;
      item.likes = p.likes;
      item.replies = p.replies;
      item.reply_count = p.reply_count;
      item.text = p.text;
    });
  }

  function isUserPost(p) {
    return !!(p && p.self === true);
  }

  function syncPostText(p) {
    var lists = [state.circle && state.circle.items, state.author && state.author.posts];
    lists.forEach(function (list) {
      if (!list) return;
      list.forEach(function (x) {
        if (String(x.id) === String(p.id)) x.text = p.text;
      });
    });
    if (state.postDetail && String(state.postDetail.id) === String(p.id)) state.postDetail.text = p.text;
  }

  function openPostEditor(post) {
    if (!isUserPost(post)) return;
    showModal(
      '<h3>编辑动态</h3>' +
      '<div class="form-row"><label>内容</label><textarea id="editPostText" maxlength="300" rows="5" placeholder="修改这条动态…">' +
      esc(post.text || "") + "</textarea></div>" +
      '<div class="modal-actions"><button class="btn ghost" data-close="1">取消</button>' +
      '<button class="btn primary" id="editPostSave">保存修改</button></div>'
    );
    var box = document.getElementById("editPostText");
    if (box) box.focus();
    document.getElementById("editPostSave").addEventListener("click", function () {
      var text = (box && box.value || "").trim();
      if (!text) return toast("内容不能为空");
      api("/api/friends/update", { body: { id: post.id, text: text } }).then(function (res) {
        post.text = res.text || text;
        syncPostText(post);
        hideModal();
        refreshAfterPostModal();
        toast("已修改");
      }).catch(function (e) { toast(e.message); });
    });
  }

  function deletePostConfirm(post) {
    if (!isUserPost(post)) return;
    if (!window.confirm("确定删除这条动态？删除后无法恢复。")) return;
    api("/api/friends/delete", { body: { id: post.id } }).then(function () {
      var pid = String(post.id);
      var wasDetail = state.postDetail && String(state.postDetail.id) === pid;
      state.circle.items = (state.circle.items || []).filter(function (x) { return String(x.id) !== pid; });
      if (state.circle.offset > 0) state.circle.offset = Math.max(0, state.circle.offset - 1);
      if (state.author) state.author.posts = (state.author.posts || []).filter(function (x) { return String(x.id) !== pid; });
      if (wasDetail) hideModal();
      refreshAfterPostModal();
      toast("已删除");
    }).catch(function (e) { toast(e.message); });
  }

  function postDetailHtml(p) {
    var headTitle = "";
    if (p.author_type === "modern" && p.poem_title) {
      headTitle = '<div class="post-poem-title">《' + esc(p.poem_title) + "》</div>";
    }
    var body = "";
    if (p.text) body += '<div class="post-body">' + esc(p.text) + "</div>";
    if (p.quote) body += '<div class="post-quote">' + esc(p.quote) + "</div>";
    if (!body) body = '<div class="post-body">（无正文）</div>';
    var replies = (p.replies || []).map(function (r) { return replyHtml(r, p.author); }).join("");
    var replyBox = state.postDetailReplyOpen
      ? '<div class="reply-input"><input id="detailReplyInput" maxlength="120" placeholder="回一句…"><button class="btn small primary" data-detail-send>发送</button></div>'
      : "";
    return '<div class="post-detail-head">' + postAvatarHtml(p) +
      '<div class="post-who">' + postNameHtml(p) +
      '<span class="post-time">' + postTimeStr(p) + " " + postKindHtml(p) + "</span></div>" +
      '<button class="back detail-close" data-close="1">关闭</button></div>' +
      headTitle + body +
      '<div class="post-actions post-detail-actions">' +
      '<button data-detail-like class="' + (p.liked ? "on" : "") + '">' + (p.liked ? "♥" : "♡") + " " + p.likes + "</button>" +
      '<button data-detail-reply>回复</button>' +
      (isUserPost(p) ? '<button data-detail-edit>编辑</button><button data-detail-del class="danger">删除</button>' : "") +
      (p.poem_id ? '<a href="#poem/' + p.poem_id + '" data-close="1">看诗文</a>' : "") +
      "</div>" +
      (replies ? '<div class="replies post-detail-replies">' + replies + "</div>" : '<div class="empty small-empty">还没有评论，来写第一条吧</div>') +
      replyBox;
  }

  function paintPostDetail() {
    var p = state.postDetail;
    if (!p) return;
    var keep = modalCard.classList.contains("post-detail-card") ? modalCard.scrollTop : 0;
    showModal(postDetailHtml(p), "post-detail-card");
    var card = modalCard;
    card.scrollTop = keep;
    var likeBtn = card.querySelector("[data-detail-like]");
    if (likeBtn) likeBtn.addEventListener("click", function () {
      likePostById(p).then(function () {
        syncPostEverywhere(p);
        paintPostDetail();
      }).catch(function (e) { toast(e.message); });
    });
    var replyBtn = card.querySelector("[data-detail-reply]");
    if (replyBtn) replyBtn.addEventListener("click", function () {
      state.postDetailReplyOpen = !state.postDetailReplyOpen;
      paintPostDetail();
      var input = document.getElementById("detailReplyInput");
      if (input) input.focus();
    });
    var editBtn = card.querySelector("[data-detail-edit]");
    if (editBtn) editBtn.addEventListener("click", function () { openPostEditor(p); });
    var delBtn = card.querySelector("[data-detail-del]");
    if (delBtn) delBtn.addEventListener("click", function () { deletePostConfirm(p); });
    var sendBtn = card.querySelector("[data-detail-send]");
    if (sendBtn) sendBtn.addEventListener("click", function () {
      var input = document.getElementById("detailReplyInput");
      var text = input ? input.value.trim() : "";
      if (!text) return toast("写一句再发");
      sendPostReply(p, text).then(function () {
        syncPostEverywhere(p);
        state.postDetailReplyOpen = false;
        paintPostDetail();
        toast("已回复");
      }).catch(function (e) { toast(e.message); });
    });
  }

  function openPostDetail(id) {
    api("/api/friends/post?id=" + encodeURIComponent(id)).then(function (res) {
      state.postDetail = res.post;
      state.postDetailReplyOpen = false;
      paintPostDetail();
    }).catch(function (e) { toast(e.message); });
  }

  function refreshAfterPostModal() {
    if (state.route === "author" && state.author) {
      var y = window.scrollY;
      drawAuthor(state.author);
      window.scrollTo(0, y);
    } else if (state.route === "circle") {
      paintPosts(state.circle.hasMore);
    }
  }

  /* ------------------------------------------------------------ 作者主页 */
  function renderAuthor() {
    var name = decodeURIComponent(state.arg || "");
    if (!name) { location.hash = "#circle"; return; }
    state.author = null;
    state.authorReplyTo = "";
    view.innerHTML = '<div class="page"><div class="loading">正在寻访诗人…</div></div>';
    api("/api/author?name=" + encodeURIComponent(name)).then(function (res) {
      state.author = res;
      drawAuthor(res);
    }).catch(function (e) {
      view.innerHTML = '<div class="page"><button class="back" onclick="location.hash=\'#circle\'">← 返回</button>' +
        '<div class="empty">' + esc(e.message) + "</div></div>";
    });
  }

  function authorPostHtml(p) {
    var quote = p.quote ? '<div class="post-quote">' + esc(p.quote) + "</div>" : "";
    var body = p.text
      ? '<p class="post-open" data-open="' + esc(p.id) + '">' + esc(p.text) + "</p>" + quote
      : '<p class="post-open post-quote-only" data-open="' + esc(p.id) + '">“' + esc(p.quote || "") + "”</p>";
    var replyBox = state.authorReplyTo === String(p.id)
      ? '<div class="reply-input"><input id="authorReplyInput" maxlength="120" placeholder="回复这条动态…"><button class="btn small primary" data-author-send="' + esc(p.id) + '">发送</button></div>'
      : "";
    var replies = (p.replies || []).length
      ? '<div class="replies author-replies">' + replyListHtml(p, 2) + "</div>"
      : "";
    return '<div class="author-post">' + body +
      '<div class="author-post-meta"><span>' + (p.days_ago === 0 ? "今天" : p.days_ago + " 天前") + "</span>" +
      "<span>评论 " + (p.replies || []).length + "</span></div>" +
      '<div class="author-post-actions">' +
      '<button data-author-like="' + esc(p.id) + '" class="' + (p.liked ? "on" : "") + '">' + (p.liked ? "♥" : "♡") + " " + p.likes + "</button>" +
      '<button data-author-reply="' + esc(p.id) + '">回复</button>' +
      '<button data-open="' + esc(p.id) + '">查看详情 ›</button>' +
      "</div>" + replyBox + replies + "</div>";
  }

  function drawAuthor(res) {
    var a = res.author || {};
    var isUser = !!res.user_profile;
    var works = isUser ? "" : (res.works || []).map(function (p) {
      return '<div class="row" data-id="' + p.id + '"><span class="row-title">' + esc(p.title) +
        '</span><span class="row-meta">' + esc(p.dynasty) + " · " + esc(p.genre || "") + "</span></div>";
    }).join("");
    var posts = (res.posts || []).map(authorPostHtml).join("");
    var subline = isUser
      ? "诗友名片 · " + (res.posts || []).length + " 条动态"
      : esc(a.dynasty || "") + (a.years ? " · " + esc(a.years) : "") + " · 存录 " + res.total + " 篇";
    view.innerHTML = '<div class="page">' +
      '<button class="back" id="authorBack">← 返回</button>' +
      '<div class="card author-hero"><div class="author-avatar big' + (isUser ? " user-avatar" : "") + '">' + esc((a.name || "诗").slice(0, 1)) + "</div>" +
      '<div><h1 class="author-name">' + esc(a.name || "") + "</h1>" +
      '<p class="sub">' + subline + "</p></div></div>" +
      '<div class="card author-bio"><h2>' + (isUser ? "诗友简介" : "作者背景") + "</h2><p>" + esc(a.bio || (isUser ? "这位诗友还没有写简介。" : "暂无作者小传。")) + "</p>" +
      '<div class="bio-tags">' +
      "" +
      (a.alias ? '<span class="tag violet">' + esc(a.alias_label || "字号") + "：" + esc(a.alias) + "</span>" : "") +
      (a.style_brief ? '<span class="tag violet">风格：' + esc(a.style_brief) + "</span>" : "") +
      (a.dynasty ? '<span class="tag sky">' + esc(a.dynasty) + (!isUser && "唐宋元明清".indexOf(a.dynasty) >= 0 ? "代" : "") + "</span>" : "") +
      (isUser ? '<span class="tag warm">动态 ' + (res.posts || []).length + " 条</span>" : '<span class="tag warm">存录 ' + res.total + " 篇</span>") + "</div></div>" +
      (isUser ? "" : '<div class="section-title"><h2>作品</h2><span>' + res.total + " 篇</span></div>" +
        (works ? '<div class="rows" id="authorWorks">' + works + "</div>" : '<div class="empty">暂无收录</div>')) +
      '<div class="section-title"><h2>' + (isUser ? "TA 的动态" : "TA 的动态") + '</h2><span>' + (res.posts || []).length + " 条 · 可点赞 / 回复 / 看详情</span></div>" +
      (posts ? '<div class="card author-posts" id="authorPosts">' + posts + "</div>" : '<div class="empty">还没有动态</div>') +
      "</div>";
    document.getElementById("authorBack").addEventListener("click", function () {
      if (history.length > 1) history.back(); else location.hash = "#circle";
    });
    Array.prototype.forEach.call(document.querySelectorAll("#authorWorks .row"), function (row) {
      row.addEventListener("click", function () { location.hash = "#poem/" + row.dataset.id; });
    });
    Array.prototype.forEach.call(document.querySelectorAll("#authorPosts [data-open]"), function (el) {
      el.addEventListener("click", function () { openPostDetail(el.dataset.open); });
    });
    Array.prototype.forEach.call(document.querySelectorAll("#authorPosts [data-author-like]"), function (b) {
      b.addEventListener("click", function () {
        var post = (state.author.posts || []).filter(function (x) { return String(x.id) === b.dataset.authorLike; })[0];
        if (!post) return;
        likePostById(post).then(function () {
          syncPostEverywhere(post);
          var y = window.scrollY;
          drawAuthor(state.author);
          window.scrollTo(0, y);
        }).catch(function (e) { toast(e.message); });
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("#authorPosts [data-author-reply]"), function (b) {
      b.addEventListener("click", function () {
        var id = b.dataset.authorReply;
        state.authorReplyTo = state.authorReplyTo === id ? "" : id;
        var y = window.scrollY;
        drawAuthor(state.author);
        window.scrollTo(0, y);
        var input = document.getElementById("authorReplyInput");
        if (input) input.focus();
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("#authorPosts [data-author-send]"), function (b) {
      b.addEventListener("click", function () {
        var input = document.getElementById("authorReplyInput");
        var text = input ? input.value.trim() : "";
        if (!text) return toast("写一句再发");
        var post = (state.author.posts || []).filter(function (x) { return String(x.id) === b.dataset.authorSend; })[0];
        if (!post) return;
        sendPostReply(post, text).then(function () {
          syncPostEverywhere(post);
          state.authorReplyTo = "";
          var y = window.scrollY;
          drawAuthor(state.author);
          window.scrollTo(0, y);
          toast("已回复");
        }).catch(function (e) { toast(e.message); });
      });
    });
  }

  /* ------------------------------------------------------------ 动态 */
  function newSeed() {
    return Math.random().toString(36).slice(2, 9) + Date.now().toString(36);
  }

  function renderCircle() {
    state.circle.items = [];
    state.circle.offset = 0;
    state.circle.sel = {};
    state.circle.swapping = false;
    // 首次进入不洗牌：先看到最新（含用户自己发布）的动态；点「换一批」再连同用户动态一起重排
    var userScope = state.circle.scope === "user";
    view.innerHTML = '<div class="page circle-page">' +
      '<div class="page-head circle-head"><div class="grow"><h1 class="h1">动态</h1><p class="sub" id="circleSub">' +
      (userScope ? "诗友发布 " + (state.circle.total || 0) + " 条" : "共 " + (state.circle.total || 0) + " 条 · 下拉或点「换一批」刷新") + "</p></div>" +
      '<button class="btn small" id="refreshPosts" title="刷新查看其他动态">' + (userScope ? "🔄 刷新" : "🎲 换一批") + "</button></div>" +
      '<div class="scope-tabs"><button class="chip scope-tab' + (userScope ? "" : " on") + '" data-scope="all">全部动态</button>' +
      '<button class="chip scope-tab' + (userScope ? " on" : "") + '" data-scope="user">只看诗友发布' + (state.circle.userTotal ? " " + state.circle.userTotal : "") + "</button></div>" +
      '<div class="card composer"><textarea id="postText" placeholder="今天背了哪一首？写两句吧，不久就会有诗人来回复你～"></textarea>' +
      '<div class="composer-foot"><button class="btn primary small" id="postBtn">发布</button></div></div>' +
      '<div class="batch-bar circle-batch" id="postBatchBar" hidden></div>' +
      '<div id="postList"><div class="loading">正在翻看动态…</div></div>' +
      '<div class="pager" id="postPager"></div></div>';
    document.getElementById("postBtn").addEventListener("click", publishPost);
    document.getElementById("refreshPosts").addEventListener("click", function () { shuffleCircle(this); });
    Array.prototype.forEach.call(document.querySelectorAll(".scope-tabs [data-scope]"), function (b) {
      b.addEventListener("click", function () { setCircleScope(b.dataset.scope); });
    });
    var bar = document.getElementById("postBatchBar");
    if (bar) bar.addEventListener("click", function (e) {
      var btn = e.target.closest ? e.target.closest("[data-pb]") : null;
      if (!btn) return;
      var act = btn.dataset.pb;
      if (act === "all" || act === "none") {
        state.circle.sel = {};
        Array.prototype.forEach.call(document.querySelectorAll(".post-check"), function (cb) {
          cb.checked = act === "all";
          if (act === "all") state.circle.sel[cb.dataset.postCheck] = true;
        });
        paintPostBatchBar();
        return;
      }
      if (act === "del") {
        var ids = Object.keys(state.circle.sel || {});
        if (!ids.length) return toast("请先勾选要删除的动态");
        if (!window.confirm("确定删除选中的 " + ids.length + " 条动态？删除后无法恢复。")) return;
        api("/api/friends/batch_delete", { body: { ids: ids } }).then(function (res) {
          var del = {};
          (res.deleted || []).forEach(function (id) { del[String(id)] = true; });
          state.circle.items = state.circle.items.filter(function (x) { return !del[String(x.id)]; });
          state.circle.sel = {};
          var delCount = res.count || (res.deleted || []).length;
          state.circle.total = Math.max(0, (state.circle.total || 0) - delCount);
          state.circle.userTotal = Math.max(0, (state.circle.userTotal || 0) - delCount);
          toast("已删除 " + delCount + " 条动态");
          paintPosts(state.circle.hasMore);
        }).catch(function (err) { toast(err.message); });
      }
    });
    loadPosts(true);
  }

  function paintPostBatchBar() {
    var bar = document.getElementById("postBatchBar");
    if (!bar) return;
    var mine = (state.circle.items || []).filter(function (p) { return p.self; });
    if (!mine.length) { bar.hidden = true; bar.innerHTML = ""; return; }
    bar.hidden = false;
    var n = Object.keys(state.circle.sel || {}).length;
    bar.innerHTML = '<div class="batch-info"><b>我的动态</b><span class="sub">已选 ' + n + " 条 · 我的动态共 " + mine.length + " 条</span></div>" +
      '<div class="batch-tools"><button class="chip" type="button" data-pb="all">全选我的</button>' +
      '<button class="chip" type="button" data-pb="none">取消全选</button>' +
      '<button class="chip danger" type="button" data-pb="del">删除所选</button></div>';
  }

  function setCircleScope(scope) {
    scope = scope === "user" ? "user" : "all";
    if (state.circle.scope === scope) return;
    state.circle.scope = scope;
    state.circle.items = [];
    state.circle.offset = 0;
    state.circle.replyTo = "";
    state.circle.sel = {};
    Array.prototype.forEach.call(document.querySelectorAll(".scope-tabs [data-scope]"), function (b) {
      if (b.dataset.scope === scope) b.classList.add("on"); else b.classList.remove("on");
    });
    var top = document.getElementById("refreshPosts");
    if (top) top.textContent = scope === "user" ? "🔄 刷新" : "🎲 换一批";
    loadPosts(true);
  }

  function circleRefreshLabel() {
    return state.circle.scope === "user" ? "🔄 刷新诗友动态" : "🎲 换一批看其他动态";
  }

  function shuffleCircle(btn) {
    if (state.circle.loading) return;
    var onlyUser = state.circle.scope === "user";
    state.circle.swapping = true;
    if (!onlyUser) state.circle.seed = newSeed();
    state.circle.replyTo = "";
    state.circle.sel = {};
    var top = document.getElementById("refreshPosts");
    if (top) { top.disabled = true; top.textContent = "⏳ 正在刷新…"; }
    if (btn && btn.id === "shufflePosts") { btn.disabled = true; btn.textContent = "⏳ 正在刷新…"; }
    loadPosts(true).then(function (res) {
      state.circle.swapping = false;
      var t = document.getElementById("refreshPosts");
      if (t) { t.disabled = false; t.textContent = onlyUser ? "🔄 刷新" : "🎲 换一批"; }
      if (res) {
        window.scrollTo({ top: 0, behavior: "smooth" });
        toast(onlyUser ? "已刷新诗友动态，共 " + (state.circle.total || 0) + " 条" : "已换一批动态，共 " + (state.circle.total || 0) + " 条诗友动态");
      }
    });
  }

  function loadPosts(reset) {
    if (state.circle.loading) return Promise.resolve(null);
    if (reset) { state.circle.offset = 0; }
    state.circle.loading = true;
    var url = "/api/friends?offset=" + state.circle.offset + "&limit=20&seed=" + encodeURIComponent(state.circle.seed || "") +
      "&scope=" + encodeURIComponent(state.circle.scope || "all");
    return api(url).then(function (res) {
      state.circle.loading = false;
      state.circle.total = typeof res.total === "number" ? res.total : state.circle.total;
      state.circle.userTotal = typeof res.user_total === "number" ? res.user_total : state.circle.userTotal;
      if (reset) state.circle.items = res.items; else state.circle.items = state.circle.items.concat(res.items);
      state.circle.offset += res.items.length;
      paintPosts(res.has_more);
      return res;
    }).catch(function (e) {
      state.circle.loading = false;
      toast(e.message);
      return null;
    });
  }

  function paintPosts(hasMore) {
    state.circle.hasMore = hasMore;
    var box = document.getElementById("postList");
    if (!box) return;
    var subEl = document.getElementById("circleSub");
    if (subEl) subEl.textContent = state.circle.scope === "user"
      ? "诗友发布 " + (state.circle.total || 0) + " 条"
      : "共 " + (state.circle.total || 0) + " 条 · 下拉或点「换一批」刷新";
    if (!state.circle.items.length) {
      box.innerHTML = '<div class="empty">' + (state.circle.scope === "user" ? "还没有诗友发布的动态，来发第一条吧" : "暂无动态") + "</div>";
      var pg0 = document.getElementById("postPager");
      if (pg0) pg0.innerHTML = "";
      paintPostBatchBar();
      return;
    }
    box.innerHTML = state.circle.items.map(function (p) {
      var quote = p.quote ? '<div class="post-quote">' + esc(p.quote) + "</div>" : "";
      var replies = replyListHtml(p, 3);
      var replyBox = state.circle.replyTo === String(p.id)
        ? '<div class="reply-input"><input id="replyInput" maxlength="120" placeholder="回一句…"><button class="btn small primary" data-send="' + esc(p.id) + '">发送</button></div>'
        : "";
      var check = p.self ? '<input type="checkbox" class="row-check post-check" data-post-check="' + esc(p.id) + '"' +
        (state.circle.sel && state.circle.sel[p.id] ? " checked" : "") + ' aria-label="选择这条动态">' : "";
      return '<div class="card post' + (p.self ? " mine-post" : "") + '">' +
        '<div class="post-head">' + check + postAvatarHtml(p) +
        '<div class="post-who">' + postNameHtml(p) +
        '<span class="post-time">' + postTimeStr(p) + " " + postKindHtml(p) + "</span></div></div>" +
        (p.text ? '<div class="post-body post-open" data-open="' + esc(p.id) + '">' + esc(p.text) + "</div>" : "") + quote +
        '<div class="post-actions">' +
        '<button data-like="' + esc(p.id) + '" class="' + (p.liked ? "on" : "") + '">' + (p.liked ? "♥" : "♡") + " " + p.likes + "</button>" +
        '<button data-reply="' + esc(p.id) + '">回复</button>' +
        '<button data-open="' + esc(p.id) + '">详情</button>' +
        (isUserPost(p) ? '<button data-edit="' + esc(p.id) + '">编辑</button><button data-del="' + esc(p.id) + '" class="danger">删除</button>' : "") +
        (p.poem_id ? '<a href="#poem/' + p.poem_id + '">看诗文</a>' : "") +
        "</div>" +
        (replies ? '<div class="replies">' + replies + "</div>" : "") + replyBox + "</div>";
    }).join("");
    var pager = document.getElementById("postPager");
    var swapTxt = state.circle.swapping ? "⏳ 正在刷新…" : circleRefreshLabel();
    pager.innerHTML = '<div class="pager-info">共 ' + state.circle.total + ' 条诗友动态 · 已展示 ' + state.circle.items.length + " 条</div>" +
      (hasMore
        ? '<button class="btn" id="morePosts">加载更多</button><button class="btn ghost" id="shufflePosts"' + (state.circle.swapping ? " disabled" : "") + ">" + swapTxt + "</button>"
        : '<button class="btn ghost" id="shufflePosts"' + (state.circle.swapping ? " disabled" : "") + ">" + swapTxt + "</button>");
    if (hasMore) document.getElementById("morePosts").addEventListener("click", function () { loadPosts(false); });
    var sh = document.getElementById("shufflePosts");
    if (sh) sh.addEventListener("click", function () { shuffleCircle(sh); });
    Array.prototype.forEach.call(box.querySelectorAll(".post-check"), function (cb) {
      cb.addEventListener("change", function () {
        if (!state.circle.sel) state.circle.sel = {};
        if (cb.checked) state.circle.sel[cb.dataset.postCheck] = true; else delete state.circle.sel[cb.dataset.postCheck];
        var card = cb.closest ? cb.closest(".post") : null;
        if (card) card.classList.toggle("picked", cb.checked);
        paintPostBatchBar();
      });
    });
    paintPostBatchBar();

    Array.prototype.forEach.call(box.querySelectorAll("[data-like]"), function (b) {
      b.addEventListener("click", function () {
        var post = state.circle.items.filter(function (x) { return String(x.id) === b.dataset.like; })[0];
        if (!post) return;
        likePostById(post).then(function () {
          syncPostEverywhere(post);
          paintPosts(hasMore);
        }).catch(function (e) { toast(e.message); });
      });
    });
    Array.prototype.forEach.call(box.querySelectorAll("[data-reply]"), function (b) {
      b.addEventListener("click", function () {
        state.circle.replyTo = state.circle.replyTo === b.dataset.reply ? "" : b.dataset.reply;
        paintPosts(hasMore);
        var input = document.getElementById("replyInput");
        if (input) input.focus();
      });
    });
    Array.prototype.forEach.call(box.querySelectorAll("[data-send]"), function (b) {
      b.addEventListener("click", function () {
        var input = document.getElementById("replyInput");
        var text = input ? input.value.trim() : "";
        if (!text) return toast("写一句再发");
        var post = state.circle.items.filter(function (x) { return String(x.id) === b.dataset.send; })[0];
        if (!post) return;
        sendPostReply(post, text).then(function () {
          syncPostEverywhere(post);
          state.circle.replyTo = "";
          paintPosts(hasMore);
          toast("已回复");
        }).catch(function (e) { toast(e.message); });
      });
    });
    Array.prototype.forEach.call(box.querySelectorAll("[data-open]"), function (el) {
      el.addEventListener("click", function (e) {
        e.preventDefault();
        openPostDetail(el.dataset.open);
      });
    });
    Array.prototype.forEach.call(box.querySelectorAll("[data-edit]"), function (b) {
      b.addEventListener("click", function () {
        var post = state.circle.items.filter(function (x) { return String(x.id) === b.dataset.edit; })[0];
        if (post) openPostEditor(post);
      });
    });
    Array.prototype.forEach.call(box.querySelectorAll("[data-del]"), function (b) {
      b.addEventListener("click", function () {
        var post = state.circle.items.filter(function (x) { return String(x.id) === b.dataset.del; })[0];
        if (post) deletePostConfirm(post);
      });
    });
  }

  function publishPost() {
    var input = document.getElementById("postText");
    var text = input.value.trim();
    if (!text) return toast("先写两句");
    api("/api/friends", { body: { text: text } }).then(function () {
      input.value = "";
      toast("已发布");
      state.circle.seed = "";
      loadPosts(true);
      [7000, 14000, 22000].forEach(function (ms) {
        setTimeout(function () {
          if (state.route === "circle") loadPosts(true);
        }, ms);
      });
    }).catch(function (e) { toast(e.message); });
  }

  /* ------------------------------------------------------------ 我的 */
  function renderMine() {
    view.innerHTML = '<div class="page"><div class="loading">正在整理你的背诵…</div></div>';
    api("/api/profile").then(function (res) {
      state.profile = res;
      drawMine();
    }).catch(function (e) {
      view.innerHTML = '<div class="page"><div class="empty">' + esc(e.message) + "</div></div>";
    });
  }

  function modeLabel(mode, name) {
    return name || ({ voice: "语音背诵", text: "默写", blank: "挖空填空" }[mode] || "背诵");
  }

  function activityHTML(activity) {
    var list = activity || [];
    var max = 1;
    list.forEach(function (d) { if ((d.count || 0) > max) max = d.count; });
    return '<div class="activity-chart">' + list.map(function (d) {
      var h = d.count ? Math.max(8, Math.round(d.count / max * 62)) : 3;
      return '<div class="act-day" title="' + esc(d.date) + ' · ' + d.count + ' 次 · 均分 ' + d.avg + '">' +
        '<div class="act-count">' + (d.count ? d.count : "") + '</div>' +
        '<div class="act-bar-wrap"><i class="act-bar' + (d.count ? " on" : "") + '" style="height:' + h + 'px"></i></div>' +
        '<div class="act-label">' + esc(d.label) + '</div></div>';
    }).join("") + "</div>";
  }

  function recordsHTML(recs) {
    return (recs || []).map(function (r) {
      var sec = r.seconds || 0;
      var dur = sec >= 60 ? Math.floor(sec / 60) + " 分 " + (sec % 60) + " 秒" : sec + " 秒";
      return '<label class="record mine-rec-row" data-rid="' + r.id + '">' +
        '<input type="checkbox" class="row-check rec-check" data-rec-check="' + r.id + '" aria-label="选择这条背诵记录">' +
        '<span class="record-main">' + esc(r.title) + "<em>" + esc(modeLabel(r.mode, r.mode_name)) +
        " · " + esc(String(r.created_at || "").slice(5, 16)) + (sec ? " · " + dur : "") + "</em></span>" +
        "<b>" + (r.score != null ? r.score + " 分" : "") + "</b></label>";
    }).join("");
  }

  function isoDate(d) {
    return d.getFullYear() + "-" + ("0" + (d.getMonth() + 1)).slice(-2) + "-" + ("0" + d.getDate()).slice(-2);
  }

  function planStatus(pl) {
    if (pl.done) return "已完成";
    if (pl.expired) return "已过期";
    if (pl.is_today) return "今天截止";
    if (pl.days_left !== "" && pl.days_left !== undefined && pl.days_left !== null) return "还剩 " + pl.days_left + " 天";
    return "长期计划";
  }

  function plansHTML(plans) {
    if (!plans || !plans.length) {
      return '<div class="card plan-empty"><div class="plan-empty-icon">🎯</div><div><b>还没有背诵计划</b>' +
        '<p class="sub">定个小目标，比如「一周背会 10 篇必背古诗文」，完成后会自动统计进度。</p></div></div>';
    }
    return '<div class="plan-list">' + plans.map(function (pl) {
      var items = pl.poem_items || [];
      var isPoems = pl.plan_mode === "poems";
      var meta = isPoems
        ? "<span>已完成 <b>" + (pl.done_count || 0) + "</b> / " + (pl.poem_count || 0) + " 篇</span>"
        : "<span>已背 <b>" + (pl.progress || 0) + "</b> / " + (pl.target_count || 0) + " 篇</span>";
      var poemList = items.length ? '<div class="plan-poem-list">' + items.map(function (it) {
        return '<div class="plan-poem-row"><a class="plan-poem-title" href="#recite/' + it.poem_id + '">' +
          esc(it.title) + "</a><span class=\"plan-poem-meta\">" + esc(it.author || (it.custom ? "自背篇目" : "")) +
          (it.custom ? " · 自背" : "") + "</span>" +
          '<a class="chip plan-poem-go" href="#recite/' + it.poem_id + '">去背</a>' +
          '<button class="link-btn plan-poem-del" type="button" data-plan-poem-del="' + pl.id + ':' + it.poem_id + '">移除</button></div>';
      }).join("") + "</div>" : "";
      return '<div class="card plan-card' + (pl.done ? " done" : "") + (pl.expired ? " expired" : "") + '">' +
        '<div class="plan-top"><div class="plan-title">' + esc(pl.title) + "</div>" +
        '<span class="plan-status">' + esc(planStatus(pl)) + "</span></div>" +
        '<div class="plan-bar"><i style="width:' + Math.max(0, Math.min(100, pl.percent || 0)) + '%"></i></div>' +
        '<div class="plan-meta">' + meta +
        "<span>累计练习 " + (pl.attempts || 0) + " 次</span>" +
        (pl.deadline ? "<span>截止 " + esc(pl.deadline) + "</span>" : "<span>长期有效</span>") + "</div>" +
        (pl.note ? '<p class="plan-note">' + esc(pl.note) + "</p>" : "") +
        (isPoems ? poemList : '<p class="sub plan-no-poem">还没有指定要背的古诗文，点「添加篇目」添加。</p>') +
        '<div class="plan-acts">' +
        '<button class="btn small ' + (pl.done ? "ghost" : "primary") + '" data-plan-toggle="' + pl.id + '">' + (pl.done ? "恢复计划" : "标记完成") + "</button>" +
        '<button class="btn small" data-plan-add-poem="' + pl.id + '">＋ 添加篇目</button>' +
        '<button class="btn small ghost" data-plan-edit="' + pl.id + '">编辑</button>' +
        '<button class="btn small ghost plan-del" data-plan-del="' + pl.id + '">删除</button>' +
        "</div></div>";
    }).join("") + "</div>";
  }

  function openPlanPoemModal(pl) {
    if (!pl) return;
    var added = {};
    (pl.poem_items || []).forEach(function (x) { added[x.poem_id] = true; });
    showModal(
      '<div class="modal-head"><h3>为「' + esc(pl.title) + '」添加篇目</h3><button class="back detail-close" data-close="1">关闭</button></div>' +
      '<div class="plan-poem-form">' +
      '<div class="search"><input id="planPoemQ" placeholder="搜索篇名、作者或诗句，回车查找"></div>' +
      '<div class="plan-poem-results" id="planPoemResults"><div class="empty">正在加载篇目…</div></div>' +
      '<div class="modal-actions"><button class="btn ghost" data-close="1">完成</button></div></div>',
      "plan-poem-card"
    );
    var input = document.getElementById("planPoemQ");
    var lastSeq = 0;
    function paintCandidates(list) {
      var box = document.getElementById("planPoemResults");
      if (!box) return;
      if (!list.length) { box.innerHTML = '<div class="empty">没有找到相关篇目，换个关键词试试</div>'; return; }
      box.innerHTML = list.map(function (it) {
        var has = !!added[it.id];
        return '<div class="plan-poem-cand' + (has ? " added" : "") + '"><div><b>' + esc(it.title) + "</b>" +
          '<span class="sub">' + esc(it.dynasty || "") + (it.dynasty ? " · " : "") + esc(it.author || "自选") +
          (it.custom ? " · 自背" : "") + "</span></div>" +
          '<button class="chip' + (has ? "" : " on") + '" type="button" data-cand-add="' + it.id + '"' + (has ? " disabled" : "") + ">" +
          (has ? "已在计划" : "＋ 加入") + "</button></div>";
      }).join("");
      Array.prototype.forEach.call(box.querySelectorAll("[data-cand-add]"), function (btn) {
        btn.addEventListener("click", function () {
          var pid = parseInt(btn.dataset.candAdd, 10);
          if (!pid || added[pid]) return;
          btn.disabled = true;
          api("/api/plans/poems", { body: { plan_id: pl.id, action: "add", poem_ids: [pid] } }).then(function () {
            added[pid] = true;
            btn.textContent = "已在计划";
            btn.disabled = true;
            btn.classList.remove("on");
            var row = btn.closest ? btn.closest(".plan-poem-cand") : null;
            if (row) row.classList.add("added");
            toast("已加入计划「" + pl.title + "」");
            renderMine();
          }).catch(function (err) { btn.disabled = false; toast(err.message); });
        });
      });
    }
    function load(q) {
      var seq = ++lastSeq;
      q = (q || "").trim();
      var tasks = [api("/api/poems?q=" + encodeURIComponent(q) + "&limit=15"), api("/api/customs")];
      Promise.all(tasks).then(function (arr) {
        if (seq !== lastSeq) return;
        var poems = (arr[0].items || []).map(function (x) {
          return { id: x.id, title: x.title, author: x.author, dynasty: x.dynasty, custom: false };
        });
        var customs = (arr[1].items || []).filter(function (c) {
          return !q || String(c.title || "").indexOf(q) >= 0;
        }).map(function (c) {
          return { id: c.poem_id, title: c.title, author: c.author || "自选", dynasty: "", custom: true };
        });
        var list = [], seen = {};
        function push(x) { if (x && x.id && !seen[x.id]) { seen[x.id] = true; list.push(x); } }
        if (!q && state.profile && state.profile.favorite_items) {
          state.profile.favorite_items.slice(0, 8).forEach(function (f) {
            push({ id: f.id, title: f.title, author: f.author, dynasty: f.dynasty, custom: false });
          });
        }
        customs.forEach(push);
        poems.forEach(push);
        paintCandidates(list.slice(0, 20));
      }).catch(function (err) {
        if (seq !== lastSeq) return;
        var box = document.getElementById("planPoemResults");
        if (box) box.innerHTML = '<div class="empty">加载失败：' + esc(err.message) + "</div>";
      });
    }
    var timer = null;
    input.addEventListener("input", function () {
      clearTimeout(timer);
      timer = setTimeout(function () { load(input.value); }, 260);
    });
    input.addEventListener("keydown", function (e) { if (e.key === "Enter") { clearTimeout(timer); load(input.value); } });
    load("");
  }

  function openPlanModal(plan) {
    var isEdit = !!plan;
    var defDate = new Date();
    defDate.setDate(defDate.getDate() + 7);
    var deadline = isEdit ? (plan.deadline || "") : isoDate(defDate);
    showModal(
      '<div class="modal-head"><h3>' + (isEdit ? "编辑背诵计划" : "新建背诵计划") + '</h3><button class="back detail-close" data-close="1">关闭</button></div>' +
      '<div class="plan-form">' +
      '<label for="planTitle">计划名称</label><input id="planTitle" maxlength="30" placeholder="例如：本周背完 5 首宋词" value="' + esc(isEdit ? plan.title : "") + '">' +
      '<div class="plan-form-row"><div><label for="planTarget">目标篇数</label><input id="planTarget" type="number" min="1" max="200" value="' + (isEdit ? plan.target_count : 10) + '"></div>' +
      '<div><label for="planDeadline">截止日期（可不填）</label><input id="planDeadline" type="date" value="' + esc(deadline) + '"></div></div>' +
      '<label for="planNote">备注</label><input id="planNote" maxlength="60" placeholder="给未来的自己一句话（选填）" value="' + esc(isEdit ? (plan.note || "") : "") + '">' +
      '</div><div class="modal-actions"><button class="btn ghost" data-close="1">取消</button>' +
      '<button class="btn primary" id="planSave">' + (isEdit ? "保存修改" : "创建计划") + "</button></div>",
      "plan-modal"
    );
    document.getElementById("planSave").addEventListener("click", function () {
      var title = (document.getElementById("planTitle").value || "").trim();
      if (!title) return toast("请填写计划名称");
      var target = parseInt(document.getElementById("planTarget").value, 10);
      if (!target || target < 1) target = 1;
      if (target > 200) target = 200;
      var dl = (document.getElementById("planDeadline").value || "").trim();
      var note = (document.getElementById("planNote").value || "").trim();
      api("/api/plans", { body: {
        action: isEdit ? "update" : "create", id: isEdit ? plan.id : 0,
        title: title, target_count: target, deadline: dl, note: note
      } }).then(function () {
        hideModal();
        toast(isEdit ? "计划已更新" : "计划已创建，开始加油吧");
        renderMine();
      }).catch(function (e) { toast(e.message); });
    });
  }

  function deletePlanConfirm(pl) {
    showModal('<h3>删除背诵计划</h3><p class="sub" style="margin:0 0 10px">确定删除「' + esc(pl.title) + '」？背诵记录和收藏不会被删除。</p>' +
      '<div class="modal-actions"><button class="btn ghost" data-close="1">取消</button>' +
      '<button class="btn primary plan-del-confirm" id="planDelOk">删除</button></div>');
    document.getElementById("planDelOk").addEventListener("click", function () {
      api("/api/plans", { body: { action: "delete", id: pl.id } }).then(function () {
        hideModal();
        toast("计划已删除");
        renderMine();
      }).catch(function (e) { toast(e.message); });
    });
  }

  function foldSection(key, title, countText, bodyHTML, emptyText) {
    var collapsed = !!state.mineFold[key];
    var inner = bodyHTML || '<div class="empty">' + emptyText + "</div>";
    return '<div class="section-title"><h2>' + title + "</h2>" +
      '<div class="sec-tools"><span>' + countText + '</span>' +
      '<button class="link-btn fold-btn" data-fold="' + key + '" aria-expanded="' + (!collapsed ? "true" : "false") + '">' +
      (collapsed ? "展开 ▾" : "收起 ▴") + "</button></div></div>" +
      '<div class="fold-body" id="fold-' + key + '"' + (collapsed ? " hidden" : "") + ">" + inner + "</div>";
  }

  function drawMine() {
    var p = state.profile;
    var m = p.metrics || {};
    var voice = (m.voice || {}).pass_rate;
    var f1 = m.macro_f1 || 0, qa = m.qa_accuracy || 0;
    var st = p.stats || {};
    var plans = p.plans || [];
    var ach = p.achievements || { items: [], groups: [], earned_count: 0, total: 0 };
    function fold(key) { return key; }
    if (!state.mineFold) state.mineFold = {};
    ["queue", "plan", "ach", "poem", "line", "custom", "quote", "myquote", "post", "records", "fx", "metrics"].forEach(function (k) {
      if (state.mineFold[k] === undefined) state.mineFold[k] = false;
    });

    function batchBar(id, selId, unit, actsHtml) {
      return '<div class="mine-batch" id="' + id + '"><div class="batch-info"><b>☑ 批量管理</b><span class="sub" id="' + selId + '">已选 0 ' + unit + '</span></div>' +
        '<div class="batch-tools">' + actsHtml + '</div></div>';
    }
    function simpleActs(prefix, delText) {
      return '<button class="chip" type="button" data-b="' + prefix + ':all">全选</button>' +
        '<button class="chip" type="button" data-b="' + prefix + ':none">取消全选</button>' +
        '<button class="chip danger" type="button" data-b="' + prefix + ':del">' + delText + '</button>';
    }

    // 4. 我收藏的诗文
    var favRows = (p.favorite_items || []).map(function (f) {
      return '<div class="row mine-fav-row" data-id="' + f.id + '"><input type="checkbox" class="row-check mine-fav-check" data-fav-check="' + f.id + '" aria-label="选择《' + esc(f.title) + '》">' +
        '<span class="row-title">' + esc(f.title) + '</span><span class="row-meta">' + esc(f.dynasty) + " · " + esc(f.author) + "</span></div>";
    }).join("");
    var favBody = favRows ? batchBar("favBatchBar", "favSelCount", "篇",
      '<button class="chip" type="button" data-favb="all">全选</button><button class="chip" type="button" data-favb="none">取消全选</button>' +
      '<button class="chip" type="button" data-favb="unfav">取消收藏所选</button><button class="chip" type="button" data-favb="plan">＋ 加入计划</button>' +
      '<button class="chip" type="button" data-favb="unplan">从计划移除</button>') +
      '<div class="rows mine-fav-list" id="favRows">' + favRows + "</div>" : "";

    // 5. 我收藏的诗句
    var lineFavs = (p.line_favorite_items || []).map(function (q, i) {
      return '<div class="quote-fav-item"><input type="checkbox" class="row-check line-check" data-lidx="' + i + '" aria-label="选择这句诗">' +
        '<div class="quote-fav-body line-open" data-poem="' + q.poem_id + '">' +
        '<p>“' + esc(q.text) + '”</p><span>' + esc(q.poem_author) + " · 《" + esc(q.poem_title) + "》</span></div>" +
        '<button class="link-btn quote-fav-remove line-fav-remove" data-lidx="' + i + '">取消收藏</button></div>';
    }).join("");
    var lineBody = lineFavs ? batchBar("lineBatchBar", "lineSelCount", "句", simpleActs("line", "取消收藏所选")) +
      '<div class="quote-fav-list" id="lineFavRows">' + lineFavs + "</div>" : "";

    // 6. 我添加的诗文
    var customRows = (p.custom_poems || []).map(function (c) {
      var meta = [c.dynasty, c.author, c.chars ? c.chars + " 字" : "", c.sentence_count ? c.sentence_count + " 句" : ""].filter(Boolean).join(" · ");
      return '<div class="row mine-fav-row custom-row" data-pid="' + c.poem_id + '"><input type="checkbox" class="row-check custom-check" data-cid="' + c.id + '" aria-label="选择《' + esc(c.title) + '》">' +
        '<span class="row-title">' + esc(c.title) + '</span><span class="row-meta">' + esc(meta) + "</span>" +
        '<button class="link-btn custom-del" type="button" data-cid="' + c.id + '">删除</button></div>';
    }).join("");
    var customBody = customRows ? batchBar("customBatchBar", "customSelCount", "篇", simpleActs("custom", "删除所选")) +
      '<div class="rows mine-fav-list" id="customRows">' + customRows + "</div>" : "";
    var customEmpty = '<div class="empty">还没有自背篇目，点左侧「我的自背篇目 →」或去「自背篇目」粘贴 / 语音 / 拍照添加吧</div>';

    // 7. 我收藏的名言
    var quoteFavs = (p.quote_favorite_items || []).map(function (q, i) {
      var meta = [q.author, q.title ? "《" + q.title + "》" : ""].filter(Boolean).join(" · ");
      return '<div class="quote-fav-item"><input type="checkbox" class="row-check quote-check" data-qidx="' + i + '" aria-label="选择这句名言">' +
        '<div class="quote-fav-body"><p>“' + esc(q.q) + '”</p><span>' + esc(meta) + "</span></div>" +
        '<button class="link-btn quote-fav-remove quote-fav-remove2" data-qidx="' + i + '">取消收藏</button></div>';
    }).join("");
    var quoteBody = quoteFavs ? batchBar("quoteBatchBar", "quoteSelCount", "句", simpleActs("quote", "取消收藏所选")) +
      '<div class="quote-fav-list" id="quoteFavRows">' + quoteFavs + "</div>" : "";

    // 8. 我添加的名言
    var myQuotes = (p.my_quotes || []).map(function (q) {
      var meta = [q.author, q.source ? "《" + q.source + "》" : ""].filter(Boolean).join(" · ");
      return '<div class="my-quote-row" data-qid="' + q.id + '"><input type="checkbox" class="row-check my-quote-check" data-mq-check="' + q.id + '" aria-label="选择这条名言">' +
        '<div class="my-quote-body"><p>“' + esc(q.text) + '”</p><span>' + esc(meta || "我添加的名言") + "</span></div>" +
        '<button class="link-btn my-quote-del" type="button" data-mq-del="' + q.id + '">删除</button></div>';
    }).join("");
    var myQuoteBody = myQuotes ? '<div class="batch-bar my-quote-bar" id="myQuoteBar"><div class="batch-info"><b>☑ 批量管理</b><span class="sub" id="myQuoteSelCount">已选 0 条</span></div>' +
      '<div class="batch-tools"><button class="chip" type="button" data-mq-act="all">全选</button><button class="chip" type="button" data-mq-act="none">取消全选</button>' +
      '<button class="chip danger" type="button" data-mq-act="del">删除所选</button></div></div>' +
      '<div class="my-quote-list" id="myQuoteRows">' + myQuotes + "</div>" : "";

    // 9. 我发布的动态
    var myPosts = (p.my_posts || []).map(function (g) {
      var txt = String(g.text || "").replace(/\s+/g, " ").trim();
      var excerpt = txt.length > 90 ? txt.slice(0, 90) + "…" : txt;
      var time = String(g.created_at || "").slice(0, 16);
      var id = esc(String(g.id || ""));
      return '<div class="my-post-row"><input type="checkbox" class="row-check post-check" data-post-check="' + id + '" aria-label="选择这条动态">' +
        '<div class="my-post-body"><p>' + esc(excerpt || "（无正文）") + '</p><span>' + esc(time) + " · ♡ " + (Number(g.likes) || 0) +
        " · 💬 " + (Number(g.reply_count) || 0) + "</span></div>" +
        '<button class="link-btn post-del" type="button" data-post-del="' + id + '">删除</button></div>';
    }).join("");
    var postBody = myPosts ? batchBar("postBatchBar", "postSelCount", "条", simpleActs("post", "删除所选")) +
      '<div class="my-post-list" id="postRows">' + myPosts + "</div>" : "";

    // 10. 我背诵的记录
    var allRecords = p.records || [];
    var recs = recordsHTML(allRecords.slice(0, 12));
    var recBody = recs ? '<div class="mine-batch" id="recBatchBar"><div class="batch-info"><b>☑ 批量管理</b><span class="sub" id="recSelCount">已选 0 条</span></div>' +
      '<div class="batch-tools"><button class="chip" type="button" data-recb="all">全选</button><button class="chip" type="button" data-recb="none">取消全选</button>' +
      '<button class="chip" type="button" data-recb="del">删除所选</button><button class="chip danger" type="button" id="clearRecords">清空全部</button></div></div>' +
      '<div class="rows mine-rec-list" id="recRows">' + recs + "</div>" : "";

    var wq = ensurePoemQueue();
    var wqRows = wq.map(function (q, qi) {
      return '<div class="mine-queue-row" data-qpoem="' + q.id + '"><span class="q-idx">' + (qi + 1) + '</span>' +
        '<div style="flex:1;min-width:0"><div class="q-t">' + esc(q.title) + '</div><div class="q-s">' + esc(q.author || "佚名") + " · " + esc(q.dynasty || "") + "</div></div>" +
        '<span class="link-btn">背诵 ›</span></div>';
    }).join("");
    var railOnNow = fxRailOn(), tapOnNow = fxTapOn();
    view.innerHTML = '<div class="page mine-page">' +
      '<div class="page-head"><div><h1 class="h1">我的</h1><p class="sub">数据只保存在这台设备</p></div></div>' +
      '<div class="card profile"><div class="profile-avatar">' + esc(String(p.nick || "诗").slice(0, 1)) + '</div>' +
      '<div style="flex:1;min-width:0"><div class="profile-name" id="nickName">' + esc(p.nick) + "</div>" +
      '<div class="profile-sub">累计练习 ' + (st.total_attempts || 0) + " 次 · 共背 " + (st.study_days || 0) + " 天 · 今日 " + (st.today_count || 0) + " 次" +
      (st.streak_days ? ' · <b class="streak-inline">🔥 连续 ' + st.streak_days + " 天</b>" : "") + "</div>" +
      '<div class="profile-sub">🎙️ 语音 ' + (st.voice_count || 0) + " 次 · " + fmtDuration(st.voice_seconds || 0) +
      " ｜ ✍️ 默写 " + (st.text_count || 0) + " 次 · " + fmtDuration(st.text_seconds || 0) +
      " ｜ 🧩 挖空 " + (st.blank_count || 0) + " 次 ｜ ⭐ 平均 " + (st.avg_all || 0) + " 分</div></div>" +
      '<button class="btn small ghost" id="editNick">改昵称</button></div>' +

      // 1. 近 7 天背诵
      '<div class="section-title"><h2>近 7 天背诵</h2><span>每天坚持一点点</span></div>' +
      '<div class="card activity-card">' + activityHTML(p.activity || []) +
      '<div class="act-foot"><span>🔥 连续打卡 ' + (st.streak_days || 0) + ' 天</span><span>共背 ' + (st.study_days || 0) + ' 天</span><span>🎯 今日 ' + (st.today_count || 0) + ' 次</span></div></div>' +

      // 2. 我创建的诗单（可收起）
      foldSection("queue", "我创建的诗单", "共 " + wq.length + " 篇",
        '<div class="card mine-queue-card">' + (wqRows ? '<div class="mine-queue-list">' + wqRows + '</div>' : '<div class="empty">诗单还是空的，去诗库按筛选条件添加篇目吧</div>') + '</div>',
        "诗单还是空的，去诗库按筛选条件添加篇目吧") +

      // 3. 我创建的计划
      '<div class="section-title"><h2>我创建的计划</h2>' +
      '<div class="sec-tools"><span>' + (st.active_plan_count || 0) + ' 个进行中 · 共 ' + plans.length + ' 个</span>' +
      '<button class="btn small primary" id="addPlan">＋ 新建计划</button>' +
      '<button class="link-btn fold-btn" data-fold="plan" aria-expanded="' + (!state.mineFold.plan ? "true" : "false") + '">' +
      (state.mineFold.plan ? "展开 ▾" : "收起 ▴") + "</button></div></div>" +
      '<div class="fold-body" id="fold-plan"' + (state.mineFold.plan ? " hidden" : "") + ">" + plansHTML(plans) + "</div>" +

      // 3. 我获得的成就
      foldSection("ach", "我获得的成就", "已解锁 " + (ach.earned_count || 0) + " / " + (ach.total || 0) + " 枚",
        '<div class="card ach-card" id="achWall">' + achWallInner(ach) + "</div>", "还没有勋章，去背诵一篇吧") +

      // 4. 我收藏的诗文
      foldSection("poem", "我收藏的诗文", (st.favorites || 0) + " 篇", favBody, "还没有收藏古诗文，去诗库点 ☆ 一键收藏吧") +
      // 5. 我收藏的诗句
      foldSection("line", "我收藏的诗句", (st.line_favorites || 0) + " 句", lineBody, "还没有收藏诗句，去详情页点每句末尾的 ☆ 摘抄下来") +
      // 6. 我添加的诗文
      foldSection("custom", "我添加的诗文", (p.custom_poems || []).length + " 篇", customBody, "还没有自背篇目，去「我的自背篇目」粘贴 / 语音 / 拍照添加吧") +
      // 7. 我收藏的名言
      foldSection("quote", "我收藏的名言", (st.quote_favorites || 0) + " 句", quoteBody, "还没有收藏名言，去背诵页点“☆ 收藏”摘抄下来") +
      // 8. 我添加的名言
      foldSection("myquote", "我添加的名言", (p.my_quotes || []).length + " 条", myQuoteBody, "还没有自己添加的名言，去背诵页名言栏点「＋ 添加」写一句吧") +
      // 9. 我发布的动态
      foldSection("post", "我发布的动态", (p.my_posts || []).length + " 条", postBody, "还没有发布过动态，去「动态」写两句背诵感受吧") +
      // 10. 我背诵的记录
      foldSection("records", "我背诵的记录", allRecords.length + " 条", recBody, "还没有背诵记录") +
      // 11. 互动设置（可收起）
      foldSection("fx", "互动设置", "2 项",
        '<div class="card fx-card">' +
        '<div class="fx-row"><div><b>滑动轨迹</b><small>鼠标悬停 / 手指触摸屏幕即显示拖尾光效，页面右侧同步显示阅读进度</small></div><button type="button" class="fx-switch' + (railOnNow ? " on" : "") + '" id="fxRailSwitch" aria-label="滑动轨迹开关"></button></div>' +
        '<div class="fx-row"><div><b>点击特效</b><small>点击页面时出现水波纹反馈</small></div><button type="button" class="fx-switch' + (tapOnNow ? " on" : "") + '" id="fxTapSwitch" aria-label="点击特效开关"></button></div></div>',
        "") +
      // 12. 系统评测
      foldSection("metrics", "系统评测", "指标概览",
        '<div class="card metrics">' +
        metric("宏平均 F1", f1, (f1 * 100).toFixed(2) + "%") +
        metric("问答准确率", qa, (qa * 100).toFixed(2) + "%") +
        (voice ? metric("语音容错通过率", voice, (voice * 100).toFixed(2) + "%") : "") +
        '<p class="sub" style="margin-top:12px">评测样本来自 scripts/build_metrics.py，指标随数据更新。</p></div>',
        "暂无评测数据") +
      "</div>";

    bindAchTabs(ach);
    document.getElementById("editNick").addEventListener("click", openNickModal);
    var fxRailBtn = document.getElementById("fxRailSwitch");
    if (fxRailBtn) fxRailBtn.addEventListener("click", function () {
      var on = !fxRailOn(); setFxFlag(FX_KEY_RAIL, on);
      fxRailBtn.classList.toggle("on", on); if (state.paintScroll) state.paintScroll();
      if (!on && window.__fxTrailClear) window.__fxTrailClear();
      toast(on ? "已开启滑动轨迹" : "已关闭滑动轨迹");
    });
    var fxTapBtn = document.getElementById("fxTapSwitch");
    if (fxTapBtn) fxTapBtn.addEventListener("click", function () {
      var on = !fxTapOn(); setFxFlag(FX_KEY_TAP, on);
      fxTapBtn.classList.toggle("on", on);
      toast(on ? "已开启点击特效" : "已关闭点击特效");
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-qpoem]"), function (row) {
      row.addEventListener("click", function () { location.hash = "#recite/" + row.dataset.qpoem; });
    });
    document.getElementById("addPlan").addEventListener("click", function () { openPlanModal(null); });
    Array.prototype.forEach.call(document.querySelectorAll("[data-plan-toggle]"), function (b) {
      b.addEventListener("click", function () {
        api("/api/plans", { body: { action: "toggle", id: parseInt(b.dataset.planToggle, 10) } }).then(function (res) {
          toast(res.done ? "计划已完成，太棒了" : "已恢复计划");
          renderMine();
        }).catch(function (e) { toast(e.message); });
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-plan-edit]"), function (b) {
      b.addEventListener("click", function () {
        var pl = (p.plans || []).filter(function (x) { return String(x.id) === b.dataset.planEdit; })[0];
        if (pl) openPlanModal(pl);
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-plan-del]"), function (b) {
      b.addEventListener("click", function () {
        var pl = (p.plans || []).filter(function (x) { return String(x.id) === b.dataset.planDel; })[0];
        if (pl) deletePlanConfirm(pl);
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-plan-add-poem]"), function (b) {
      b.addEventListener("click", function () {
        var pl = (p.plans || []).filter(function (x) { return String(x.id) === b.dataset.planAddPoem; })[0];
        if (pl) openPlanPoemModal(pl);
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-plan-poem-del]"), function (b) {
      b.addEventListener("click", function () {
        var parts = String(b.dataset.planPoemDel || "").split(":");
        var planId = parseInt(parts[0], 10), poemId = parseInt(parts[1], 10);
        if (!planId || !poemId) return;
        api("/api/plans/poems", { body: { plan_id: planId, action: "remove", poem_ids: [poemId] } }).then(function () {
          toast("已从计划移除该篇目");
          renderMine();
        }).catch(function (e) { toast(e.message); });
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-fold]"), function (btn) {
      btn.addEventListener("click", function () {
        var key = btn.dataset.fold;
        var body = document.getElementById("fold-" + key);
        if (!body) return;
        state.mineFold[key] = !state.mineFold[key];
        body.hidden = !!state.mineFold[key];
        btn.textContent = state.mineFold[key] ? "展开 ▾" : "收起 ▴";
        btn.setAttribute("aria-expanded", state.mineFold[key] ? "false" : "true");
      });
    });

    /* ---------- 4. 收藏诗文批量 ---------- */
    Array.prototype.forEach.call(document.querySelectorAll("#favRows .row"), function (row) {
      row.addEventListener("click", function (e) {
        if (e.target.closest && e.target.closest(".row-check")) return;
        location.hash = "#poem/" + row.dataset.id;
      });
    });
    var favSel = {};
    function paintFavSel() {
      var el = document.getElementById("favSelCount");
      if (el) el.textContent = "已选 " + Object.keys(favSel).length + " 篇";
    }
    Array.prototype.forEach.call(document.querySelectorAll(".mine-fav-check"), function (cb) {
      cb.addEventListener("click", function (e) { e.stopPropagation(); });
      cb.addEventListener("change", function () {
        if (cb.checked) favSel[cb.dataset.favCheck] = true; else delete favSel[cb.dataset.favCheck];
        paintFavSel();
      });
    });
    var favBar = document.getElementById("favBatchBar");
    if (favBar) favBar.addEventListener("click", function (e) {
      var btn = e.target.closest ? e.target.closest("[data-favb]") : null;
      if (!btn) return;
      var act = btn.dataset.favb;
      if (act === "all" || act === "none") {
        favSel = {};
        Array.prototype.forEach.call(document.querySelectorAll(".mine-fav-check"), function (cb) {
          cb.checked = act === "all";
          if (act === "all") favSel[cb.dataset.favCheck] = true;
        });
        paintFavSel();
        return;
      }
      var ids = Object.keys(favSel).map(function (k) { return parseInt(k, 10); }).filter(function (n) { return n > 0; });
      if (!ids.length) return toast("请先勾选要操作的古诗文");
      if (act === "unfav") {
        api("/api/favorites/batch", { body: { poem_ids: ids, action: "remove" } }).then(function (res) {
          if (Array.isArray(res.ids)) state.favorites = new Set(res.ids);
          toast("已取消收藏所选 " + ids.length + " 篇");
          renderMine();
        }).catch(function (err) { toast(err.message); });
        return;
      }
      if (act === "plan") openPlanPickModal({ poemIds: ids, action: "add" });
      if (act === "unplan") openPlanPickModal({ poemIds: ids, action: "remove" });
    });

    /* ---------- 通用：line / quote / custom / post ---------- */
    function selectedVals(selector, attr) {
      return Array.prototype.slice.call(document.querySelectorAll(selector + ":checked")).map(function (cb) {
        return cb.dataset[attr];
      }).filter(function (v) { return v !== undefined && v !== ""; });
    }
    function splitParts(raw) {
      var arr = String(raw || "").split(":");
      return { prefix: arr[0], act: arr[1] };
    }
    function bindSimpleBatch(prefix, selector, checkAttr, countId, barId, onDelete) {
      function paint() {
        var el = document.getElementById(countId);
        if (el) el.textContent = "已选 " + selectedVals(selector, checkAttr).length + " 项";
      }
      Array.prototype.forEach.call(document.querySelectorAll(selector), function (cb) {
        cb.addEventListener("change", paint);
      });
      var bar = document.getElementById(barId);
      if (!bar) return;
      bar.addEventListener("click", function (e) {
        var btn = e.target.closest ? e.target.closest("[data-b]") : null;
        if (!btn) return;
        var parts = splitParts(btn.dataset.b);
        if (parts.prefix !== prefix) return;
        if (parts.act === "all" || parts.act === "none") {
          Array.prototype.forEach.call(document.querySelectorAll(selector), function (cb) { cb.checked = parts.act === "all"; });
          paint();
          return;
        }
        if (parts.act === "del") {
          var vals = selectedVals(selector, checkAttr);
          if (!vals.length) return toast("请先勾选要操作的条目");
          onDelete(vals);
        }
      });
    }

    // 5. 收藏诗句
    Array.prototype.forEach.call(document.querySelectorAll("#lineFavRows .line-open"), function (body) {
      body.addEventListener("click", function () { location.hash = "#poem/" + body.dataset.poem; });
    });
    function removeLineItem(item) {
      return api("/api/favorites/line", { body: { poem_id: item.poem_id, line_index: item.line_index, action: "remove" } });
    }
    Array.prototype.forEach.call(document.querySelectorAll("#lineFavRows .line-fav-remove"), function (btn) {
      btn.addEventListener("click", function () {
        var item = (state.profile.line_favorite_items || [])[parseInt(btn.dataset.lidx, 10)];
        if (!item) return;
        removeLineItem(item).then(function () { toast("已取消收藏这句"); renderMine(); }).catch(function (e) { toast(e.message); });
      });
    });
    bindSimpleBatch("line", ".line-check", "lidx", "lineSelCount", "lineBatchBar", function (vals) {
      var idxs = vals.map(function (v) { return parseInt(v, 10); });
      var items = idxs.map(function (i) { return (state.profile.line_favorite_items || [])[i]; }).filter(Boolean);
      if (!items.length) return;
      Promise.all(items.map(removeLineItem)).then(function () {
        toast("已取消收藏所选 " + items.length + " 句");
        renderMine();
      }).catch(function (e) { toast(e.message); });
    });

    // 7. 收藏名言
    function removeQuoteItem(item) {
      return api("/api/favorites/quote", { body: { q: item.q, action: "remove" } }).then(function () {
        (state.quotes || []).forEach(function (q) { if (q.q === item.q) q.fav = false; });
      });
    }
    Array.prototype.forEach.call(document.querySelectorAll("#quoteFavRows .quote-fav-remove2"), function (btn) {
      btn.addEventListener("click", function () {
        var item = (state.profile.quote_favorite_items || [])[parseInt(btn.dataset.qidx, 10)];
        if (!item) return;
        removeQuoteItem(item).then(function () { toast("已取消收藏"); renderMine(); }).catch(function (e) { toast(e.message); });
      });
    });
    bindSimpleBatch("quote", ".quote-check", "qidx", "quoteSelCount", "quoteBatchBar", function (vals) {
      var items = vals.map(function (v) { return (state.profile.quote_favorite_items || [])[parseInt(v, 10)]; }).filter(Boolean);
      if (!items.length) return;
      Promise.all(items.map(removeQuoteItem)).then(function () {
        toast("已取消收藏所选 " + items.length + " 句");
        renderMine();
      }).catch(function (e) { toast(e.message); });
    });

    // 6. 自背篇目
    function deleteCustomIds(ids) {
      api("/api/custom/save", { body: { action: "batch_delete", ids: ids } }).then(function (res) {
        toast("已删除 " + (res.deleted != null ? res.deleted : ids.length) + " 篇自背篇目");
        renderMine();
      }).catch(function (e) { toast(e.message); });
    }
    Array.prototype.forEach.call(document.querySelectorAll("#customRows .custom-row"), function (row) {
      row.addEventListener("click", function (e) {
        if (e.target.closest && (e.target.closest(".row-check") || e.target.closest(".custom-del"))) return;
        if (row.dataset.pid) location.hash = "#poem/" + row.dataset.pid;
      });
    });
    Array.prototype.forEach.call(document.querySelectorAll(".custom-del"), function (btn) {
      btn.addEventListener("click", function () {
        var cid = parseInt(btn.dataset.cid, 10);
        if (cid) deleteCustomIds([cid]);
      });
    });
    bindSimpleBatch("custom", ".custom-check", "cid", "customSelCount", "customBatchBar", function (vals) {
      deleteCustomIds(vals.map(function (v) { return parseInt(v, 10); }).filter(function (n) { return n > 0; }));
    });

    // 9. 我发布的动态
    function deletePostIds(ids) {
      api("/api/friends/batch_delete", { body: { ids: ids } }).then(function (res) {
        toast("已删除 " + (res.deleted != null ? res.deleted : ids.length) + " 条动态");
        renderMine();
      }).catch(function (e) { toast(e.message); });
    }
    Array.prototype.forEach.call(document.querySelectorAll(".post-del"), function (btn) {
      btn.addEventListener("click", function () {
        var pid = btn.dataset.postDel;
        if (pid) deletePostIds([pid]);
      });
    });
    bindSimpleBatch("post", ".post-check", "postCheck", "postSelCount", "postBatchBar", deletePostIds);

    // 8. 我添加的名言
    function myQuoteSelIds() {
      return Array.prototype.slice.call(document.querySelectorAll(".my-quote-check:checked")).map(function (cb) {
        return parseInt(cb.dataset.mqCheck, 10);
      }).filter(function (n) { return n > 0; });
    }
    function paintMyQuoteSel() {
      var el = document.getElementById("myQuoteSelCount");
      if (el) el.textContent = "已选 " + myQuoteSelIds().length + " 条";
    }
    Array.prototype.forEach.call(document.querySelectorAll(".my-quote-check"), function (cb) {
      cb.addEventListener("change", paintMyQuoteSel);
    });
    function deleteMyQuotes(ids) {
      if (!ids.length) return toast("请先勾选要删除的名言");
      api("/api/quotes/batch_delete", { body: { ids: ids } }).then(function (res) {
        toast("已删除 " + (res.count || ids.length) + " 条名言");
        renderMine();
      }).catch(function (err) { toast(err.message); });
    }
    var mqBar = document.getElementById("myQuoteBar");
    if (mqBar) mqBar.addEventListener("click", function (e) {
      var btn = e.target.closest ? e.target.closest("[data-mq-act]") : null;
      if (!btn) return;
      var act = btn.dataset.mqAct;
      if (act === "all" || act === "none") {
        Array.prototype.forEach.call(document.querySelectorAll(".my-quote-check"), function (cb) { cb.checked = act === "all"; });
        paintMyQuoteSel();
        return;
      }
      if (act === "del") deleteMyQuotes(myQuoteSelIds());
    });
    Array.prototype.forEach.call(document.querySelectorAll(".my-quote-del"), function (btn) {
      btn.addEventListener("click", function () {
        var qid = parseInt(btn.dataset.mqDel, 10);
        if (qid) deleteMyQuotes([qid]);
      });
    });

    // 10. 背诵记录
    var recSel = {};
    function recSelIds() {
      return Object.keys(recSel).map(function (k) { return parseInt(k, 10); }).filter(function (n) { return n > 0; });
    }
    function paintRecSel() {
      var el = document.getElementById("recSelCount");
      if (el) el.textContent = "已选 " + recSelIds().length + " 条";
    }
    Array.prototype.forEach.call(document.querySelectorAll(".rec-check"), function (cb) {
      cb.addEventListener("click", function (e) { e.stopPropagation(); });
      cb.addEventListener("change", function () {
        if (cb.checked) recSel[cb.dataset.recCheck] = true; else delete recSel[cb.dataset.recCheck];
        paintRecSel();
      });
    });
    var recBar = document.getElementById("recBatchBar");
    if (recBar) recBar.addEventListener("click", function (e) {
      var btn = e.target.closest ? e.target.closest("[data-recb]") : null;
      if (!btn) return;
      e.preventDefault();
      var act = btn.dataset.recb;
      if (act === "all" || act === "none") {
        recSel = {};
        Array.prototype.forEach.call(document.querySelectorAll(".rec-check"), function (cb) {
          cb.checked = act === "all";
          if (act === "all") recSel[cb.dataset.recCheck] = true;
        });
        paintRecSel();
        return;
      }
      var ids = recSelIds();
      if (!ids.length) return toast("请先勾选要删除的背诵记录");
      showModal('<h3>删除所选背诵记录</h3><p class="sub" style="margin:0 0 8px">将删除选中的 ' + ids.length +
        ' 条记录，收藏与背诵计划不受影响。</p>' +
        '<div class="modal-actions"><button class="btn ghost" data-close="1">取消</button>' +
        '<button class="btn primary" id="doRecDel">删除所选</button></div>');
      document.getElementById("doRecDel").addEventListener("click", function () {
        api("/api/records/batch_delete", { body: { ids: ids } }).then(function (res) {
          hideModal();
          toast("已删除 " + (res.count != null ? res.count : ids.length) + " 条记录");
          renderMine();
        }).catch(function (err) { toast(err.message); });
      });
    });
    var clearRecordsBtn = document.getElementById("clearRecords");
    if (clearRecordsBtn) clearRecordsBtn.addEventListener("click", function (e) {
      e.preventDefault();
      showModal('<h3>清空背诵记录</h3><p class="sub" style="margin:0 0 8px">只清除本机的背诵记录，不影响收藏和背诵计划。</p>' +
        '<div class="modal-actions"><button class="btn ghost" data-close="1">取消</button>' +
        '<button class="btn primary" id="doClear">清空</button></div>');
      document.getElementById("doClear").addEventListener("click", function () {
        api("/api/records/clear", { body: {} }).then(function () {
          hideModal();
          toast("已清空");
          renderMine();
        }).catch(function (e) { toast(e.message); });
      });
    });
  }

  function achWallInner(ach) {
    var items = ach.items || [];
    var groups = ["全部"].concat(ach.groups || []);
    if (groups.indexOf(state.achGroup) < 0) state.achGroup = "全部";
    var tabs = '<div class="ach-tabs">' + groups.map(function (g) {
      return '<button class="chip ach-tab' + (state.achGroup === g ? " on" : "") + '" data-ach-group="' + esc(g) + '">' + esc(g) + "</button>";
    }).join("") + "</div>";
    var list = items.filter(function (x) { return state.achGroup === "全部" || x.group === state.achGroup; });
    if (!list.length) return tabs + '<div class="empty">这个分类还没有勋章</div>';
    var grid = list.map(function (x) {
      var pr = x.progress || { cur: 0, goal: 1, percent: 0 };
      return '<div class="medal ' + (x.earned ? "earned" : "locked") + '" title="' + esc(x.desc) + '">' +
        '<div class="medal-icon">' + esc(x.icon || "🏅") + "</div>" +
        '<div class="medal-name">' + esc(x.name) + "</div>" +
        '<div class="medal-desc">' + esc(x.earned ? x.desc : x.hint) + "</div>" +
        (x.earned ? '<div class="medal-state earned">已获得</div>'
          : '<div class="medal-prog"><i style="width:' + Math.max(0, Math.min(100, pr.percent || 0)) + '%"></i></div>' +
            '<div class="medal-state">' + (pr.cur || 0) + " / " + (pr.goal || 1) + "</div>") +
        "</div>";
    }).join("");
    return tabs + '<div class="ach-grid">' + grid + "</div>";
  }

  function bindAchTabs(ach) {
    Array.prototype.forEach.call(document.querySelectorAll("#achWall [data-ach-group]"), function (b) {
      b.addEventListener("click", function () {
        state.achGroup = b.dataset.achGroup;
        var wall = document.getElementById("achWall");
        if (wall) wall.innerHTML = achWallInner(ach);
        bindAchTabs(ach);
      });
    });
  }

  function statCard(value, label) {
    return '<div class="card stat"><b>' + value + "</b><span>" + label + "</span></div>";
  }

  function metric(name, value, text) {
    var v = isFinite(value) ? value : 0;
    return '<div class="metric"><div class="metric-head"><span>' + name + "</span><b>" + text + "</b></div>" +
      '<div class="bar"><i style="width:' + Math.max(2, Math.min(100, v * 100)) + '%"></i></div></div>';
  }

  function openNickModal() {
    showModal('<h3>改个昵称</h3><div class="form-row"><input id="nickInput" maxlength="16" value="' +
      esc(state.profile ? state.profile.nick : "") + '"></div>' +
      '<div class="modal-actions"><button class="btn ghost" data-close="1">取消</button>' +
      '<button class="btn primary" id="nickSave">保存</button></div>');
    document.getElementById("nickSave").addEventListener("click", function () {
      var nick = document.getElementById("nickInput").value.trim();
      api("/api/profile", { body: { nick: nick } }).then(function (res) {
        if (state.profile) state.profile.nick = res.nick;
        hideModal();
        renderMine();
        toast("已保存");
      }).catch(function (e) { toast(e.message); });
    });
  }

  function refreshProfileQuietly() {
    if (state.route === "mine") return;
    api("/api/profile").then(function (res) { state.profile = res; }).catch(function () {});
  }

  /* ------------------------------------------------------------ 小玩法 */
  var GAME_KINDS_FALLBACK = [
    { kind: "chain", name: "上下句接龙", icon: "🔗", desc: "给出一句，接出下一句", rule: "每局 5 题，选出正确的下一句，答对越多分数越高。" },
    { kind: "feihua", name: "飞花令", icon: "🌸", desc: "给定令字，默写含令字的诗句（加难版）", rule: "每局 5 题，输入含令字的完整诗句（至少 4 字），可看出处/首字提示，答对得分。" },
    { kind: "guess_poem", name: "猜古诗文", icon: "🔍", desc: "读译文线索，猜出篇名", rule: "每局 5 题，根据译文或名句线索选出对应的篇名。" },
    { kind: "guess_author", name: "猜作者", icon: "🧠", desc: "读名句，猜出自哪位诗人", rule: "每局 5 题，根据名句选出作者。" }
  ];

  function gameKinds() {
    return (state.games.kinds && state.games.kinds.length) ? state.games.kinds : GAME_KINDS_FALLBACK;
  }

  function loadGamesStats() {
    return Promise.all([
      api("/api/games/stats").catch(function () { return null; }),
      api("/api/achievements").catch(function () { return null; })
    ]).then(function (arr) {
      var gs = arr[0], ach = arr[1];
      if (gs) {
        state.games.kinds = gs.kinds || [];
        state.games.stats = gs.stats || {};
        state.games.recent = gs.recent || [];
        state.games.totalPlays = gs.total_plays || 0;
      }
      if (ach) state.games.ach = ach;
      if (state.route === "games" && !state.games.active) renderGamesHome();
    });
  }

  function renderGames() {
    var a = state.games.active;
    if (a) {
      if (a.loading) {
        view.innerHTML = '<div class="page games-page"><div class="loading">正在出题…</div></div>';
        return;
      }
      if (a.final) return drawGameResult();
      return drawGameQuestion();
    }
    renderGamesHome();
    loadGamesStats();
  }

  function renderGamesHome() {
    if (state.route !== "games" || state.games.active) return;
    var kinds = gameKinds();
    var st = state.games.stats || {};
    var ach = state.games.ach || (state.profile && state.profile.achievements) || null;
    var cards = kinds.map(function (k) {
      var s = st[k.kind] || { plays: 0, best: 0 };
      var line = s.plays ? "最佳 " + s.best + "/5 · 已玩 " + s.plays + " 局" : "尚未挑战";
      return '<button class="game-card game-' + esc(k.kind) + '" data-kind="' + esc(k.kind) + '">' +
        '<div class="game-head"><span class="game-icon">' + esc(k.icon) + '</span><span class="game-best">' + line + "</span></div>" +
        '<div class="game-name">' + esc(k.name) + "</div>" +
        '<div class="game-desc">' + esc(k.desc) + "</div>" +
        '<div class="game-rule">' + esc(k.rule || "") + "</div>" +
        '<div class="game-cta">开始一局 <i>→</i></div></button>';
    }).join("");
    var recent = (state.games.recent || []).slice(0, 5).map(function (r) {
      return '<div class="game-recent-row"><span>' + esc(r.name) + '</span><b>' + r.score + " / " + r.total + "</b><i>" + esc(timeAgo(r.created_at)) + "</i></div>";
    }).join("");
    view.innerHTML = '<div class="page games-page">' +
      '<div class="page-head"><div><h1 class="h1">玩法</h1>' +
      '<p class="sub">以赛代练：上下句接龙、飞花令、猜古诗文、猜作者，每局 5 题，边玩边记。</p></div></div>' +
      '<div class="grade-bar"><span class="grade-title">🎯 玩法难度 · 按学段选</span><div class="grade-pills">' +
      [["", "不限学段"], ["小学", "小学"], ["初中", "初中"], ["高中", "高中"]].map(function (g) {
        return '<button class="chip' + ((state.games.grade || "") === g[0] ? " on" : "") + '" data-grade="' + esc(g[0]) + '">' + esc(g[1]) + "</button>";
      }).join("") + "</div></div>" +
      '<div class="games-banner"><div><b>🏅 成就勋章</b><span>' +
      (ach ? "已解锁 " + (ach.earned_count || 0) + " / " + (ach.total || 23) + " 枚，玩一局也可能解锁新勋章" : "完成练习和小玩法都能解锁勋章") +
      '</span></div><a class="btn small" href="#mine">查看勋章墙 →</a></div>' +
      '<div class="game-grid">' + cards + "</div>" +
      (recent ? '<div class="section-title"><h2>最近战绩</h2><span>共玩过 ' + (state.games.totalPlays || 0) + ' 局</span></div><div class="card game-recent">' + recent + "</div>" : "") +
      '<div class="game-tip card">💡 小提示：答错的题会给出原文出处和解释，记住它，下次在背诵页遇到就轻松啦。</div>' +
      "</div>";
    Array.prototype.forEach.call(document.querySelectorAll(".game-card"), function (b) {
      b.addEventListener("click", function () { startGame(b.dataset.kind); });
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-grade]"), function (b) {
      b.addEventListener("click", function () {
        state.games.grade = b.dataset.grade || "";
        renderGamesHome();
        toast(state.games.grade ? "难度已切换为" + state.games.grade : "已切换为不限学段");
      });
    });
  }

  function startGame(kind) {
    var grade = state.games.grade || "";
    state.games.active = { loading: true, kind: kind, grade: grade };
    renderGames();
    api("/api/game/start", { body: { kind: kind, stage: grade } }).then(function (res) {
      if (state.route !== "games") { state.games.active = null; return; }
      state.games.active = {
        session_id: res.session_id, kind: res.kind, total: res.total, questions: res.questions || [],
        index: 0, score: 0, selected: null, answered: null, final: null, submitting: false,
        hintLevel: 0, draftText: "",
        meta: res.meta || (GAME_KINDS_FALLBACK.filter(function (k) { return k.kind === kind; })[0] || { name: "小玩法", icon: "🎲" })
      };
      renderGames();
      window.scrollTo(0, 0);
    }).catch(function (e) {
      state.games.active = null;
      toast(e.message);
      renderGames();
    });
  }

  function drawGameQuestion() {
    var a = state.games.active;
    var q = a.questions[a.index];
    if (!q) { a.final = a.final || { score: a.score, total: a.total, grade: "渐入佳境", new_achievements: [] }; return drawGameResult(); }
    var ans = a.answered;
    var meta = a.meta || { name: "小玩法", icon: "🎲" };
    var isText = q.type === "text";
    var opts = "";
    if (!isText) {
      opts = '<div class="game-options">' + (q.options || []).map(function (opt, i) {
        var cls = "game-option";
        if (ans) {
          if (i === ans.answer) cls += " correct";
          if (i === a.selected && i !== ans.answer) cls += " wrong";
        }
        return '<button class="' + cls + '" data-opt="' + i + '"' + (ans ? " disabled" : "") + ">" +
          '<span class="opt-idx">' + "ABCD".charAt(i) + '</span><span class="opt-text">' + esc(opt) + "</span></button>";
      }).join("") + "</div>";
    } else {
      var typed = ans ? (ans.submitted || a.draftText || "") : (a.draftText || "");
      var hintLevel = a.hintLevel || 0;
      var hints = [];
      if (hintLevel >= 1 && q.hint1) hints.push(q.hint1);
      if (hintLevel >= 2 && q.hint2) hints.push(q.hint2);
      opts = '<div class="game-input-wrap">' +
        '<input class="game-input" id="gameInput" maxlength="60" autocomplete="off" placeholder="默写一句含「' + esc(q.char || "") + '」字的诗句（至少 4 字）" value="' + esc(typed) + '"' + (ans ? " disabled" : "") + ">" +
        (ans ? "" : '<button class="btn primary" id="gameSubmit" type="button">提交答案</button>') + "</div>" +
        (ans ? "" : '<div class="game-hint-bar"><button class="chip game-hint-btn" id="gameHintBtn" type="button">💡 提示（' + hintLevel + "/2）</button>" +
          '<span class="sub">可看提示：出处 + 首字，不扣分</span></div>') +
        (hints.length ? '<div class="game-hint-box">' + hints.map(function (h) { return '<div class="game-hint-line">' + esc(h) + "</div>"; }).join("") + "</div>" : "");
    }
    var feedback = "";
    if (ans) {
      var explain = esc(ans.explain || "").replace(/\n/g, "<br>");
      if (isText) {
        var refText = ans.reference ? esc(ans.reference) : "";
        var refSrc = ans.reference_source ? esc(ans.reference_source) : "";
        feedback = '<div class="game-feedback ' + (ans.correct ? "ok" : "bad") + '">' +
          '<div class="fb-title">' + (ans.correct ? "✅ 答对了！" : "❌ 这次没接上，看看参考答案") + "</div>" +
          (refText ? '<div class="fb-reference">参考诗句：<b>' + refText + "</b>" + (refSrc ? '<span class="fb-source">—— ' + refSrc + "</span>" : "") + "</div>" : "") +
          (explain && explain !== refText ? '<div class="fb-explain">' + explain + "</div>" : "") +
          '<button class="btn primary" id="gameNext">' + (ans.finished ? "查看本局成绩" : "下一题 →") + "</button></div>";
      } else {
        feedback = '<div class="game-feedback ' + (ans.correct ? "ok" : "bad") + '">' +
          '<div class="fb-title">' + (ans.correct ? "✅ 答对了！" : "❌ 正确答案是 " + "ABCD".charAt(ans.answer)) + "</div>" +
          (explain ? '<div class="fb-explain">' + explain + "</div>" : "") +
          '<button class="btn primary" id="gameNext">' + (ans.finished ? "查看本局成绩" : "下一题 →") + "</button></div>";
      }
    }
    var dots = "";
    for (var i = 0; i < a.total; i++) {
      dots += '<i class="' + (i < a.index ? "done" : (i === a.index ? "now" : "")) + '"></i>';
    }
    view.innerHTML = '<div class="page games-page game-stage">' +
      '<div class="game-topbar"><button class="chip" id="gameBack">← 退出本局</button>' +
      '<span class="game-progress-text">' + esc(meta.icon) + " " + esc(meta.name) + " · 第 " + (a.index + 1) + " / " + a.total + ' 题</span>' +
      '<span class="game-score-pill">答对 <b>' + a.score + "</b> 题</span></div>" +
      '<div class="game-stage-row"><div class="game-dots">' + dots + "</div>" +
      (meta.stage_name ? '<span class="game-stage-badge">' + esc(meta.stage_name) + "</span>" : "") + "</div>" +
      '<div class="card game-card-play">' +
      '<div class="game-prompt">' + esc(q.prompt || "").replace(/\n/g, "<br>") + "</div>" +
      '<div class="game-ask">' + esc(q.ask || "") + "</div>" +
      opts + feedback + "</div>" +
      '<div class="game-foot-tip sub">每局 5 题，答题结果会计入玩法战绩和成就勋章。</div>' +
      "</div>";
    document.getElementById("gameBack").addEventListener("click", function () { exitGame(); });
    Array.prototype.forEach.call(document.querySelectorAll(".game-option"), function (b) {
      b.addEventListener("click", function () { answerGame(parseInt(b.dataset.opt, 10)); });
    });
    if (isText && !ans) {
      var input = document.getElementById("gameInput");
      var submitBtn = document.getElementById("gameSubmit");
      var doSubmit = function () {
        var val = (input && input.value || "").trim();
        if (!val) return toast("请先写出诗句");
        a.draftText = val;
        answerGame(null, val);
      };
      if (submitBtn) submitBtn.addEventListener("click", doSubmit);
      if (input) {
        input.addEventListener("input", function () { a.draftText = input.value; });
        input.addEventListener("keydown", function (e) { if (e.key === "Enter") doSubmit(); });
        setTimeout(function () { try { input.focus(); } catch (e) { /* ignore */ } }, 30);
      }
      var hintBtn = document.getElementById("gameHintBtn");
      if (hintBtn) hintBtn.addEventListener("click", function () {
        var lv = a.hintLevel || 0;
        if (lv >= 2) return toast("两次提示都已经用过啦");
        a.hintLevel = lv + 1;
        drawGameQuestion();
        var inp = document.getElementById("gameInput");
        if (inp) { inp.focus(); inp.setSelectionRange(inp.value.length, inp.value.length); }
        toast(a.hintLevel === 1 ? "已给出处提示" : "已给首字/字数提示");
      });
    }
    var next = document.getElementById("gameNext");
    if (next) next.addEventListener("click", nextGameQuestion);
  }

  function answerGame(choice, text) {
    var a = state.games.active;
    if (!a || a.answered || a.submitting) return;
    a.submitting = true;
    if (choice === null || choice === undefined) {
      a.selected = null;
      a.draftText = text || "";
    } else {
      a.selected = choice;
    }
    var body = { session_id: a.session_id };
    if (choice === null || choice === undefined) body.text = text || "";
    else body.choice = choice;
    api("/api/game/answer", { body: body }).then(function (res) {
      a.submitting = false;
      a.answered = res;
      a.score = res.score;
      if (res.finished) a.final = res;
      renderGames();
      if (res.finished && (res.new_achievements || []).length) {
        toast("🏅 解锁成就：" + res.new_achievements.map(function (x) { return x.name; }).join("、"));
      }
    }).catch(function (e) {
      a.submitting = false;
      a.selected = null;
      toast(e.message);
    });
  }

  function nextGameQuestion() {
    var a = state.games.active;
    if (!a || !a.answered) return;
    if (a.answered.finished) { a.final = a.answered; renderGames(); return; }
    a.index = a.answered.index;
    a.selected = null;
    a.answered = null;
    a.hintLevel = 0;
    a.draftText = "";
    renderGames();
  }

  function exitGame() {
    state.games.active = null;
    renderGames();
  }

  function drawGameResult() {
    var a = state.games.active;
    var f = a.final || { score: a.score, total: a.total, grade: "渐入佳境", new_achievements: [] };
    var meta = a.meta || { name: "小玩法", icon: "🎲" };
    var total = f.total || a.total || 5;
    var score = f.score || 0;
    var pct = Math.round(score * 100 / Math.max(1, total));
    var newly = f.new_achievements || [];
    view.innerHTML = '<div class="page games-page game-stage">' +
      '<div class="card game-result-card">' +
      '<div class="game-result-icon">' + esc(meta.icon) + "</div>" +
      '<div class="game-result-title">' + esc(meta.name) + (meta.stage_name && meta.stage_name !== "全部学段" ? "（" + esc(meta.stage_name) + "）" : "") + " · 本局成绩</div>" +
      '<div class="game-result-score"><b>' + score + "</b><span>/ " + total + " 题</span></div>" +
      '<div class="game-result-grade">' + esc(f.grade || "渐入佳境") + "</div>" +
      '<div class="game-result-bar"><i style="width:' + pct + '%"></i></div>' +
      '<div class="sub">正确率 ' + pct + "%" + (f.achievements ? " · 累计勋章 " + f.achievements.earned_count + " / " + f.achievements.total : "") + "</div>" +
      (newly.length ? '<div class="game-new-ach">' + newly.map(function (x) {
        return '<span class="new-ach-pill"><i>' + esc(x.icon || "🏅") + "</i>解锁成就 <b>" + esc(x.name) + "</b></span>";
      }).join("") + "</div>" : "") +
      '<div class="game-result-actions">' +
      '<button class="btn primary" id="gameAgain">再来一局</button>' +
      '<button class="btn" id="gameHome">换个玩法</button>' +
      '<a class="btn ghost" href="#mine">看勋章墙</a>' +
      "</div></div></div>";
    document.getElementById("gameAgain").addEventListener("click", function () {
      if (a.meta && typeof a.meta.stage === "string") state.games.grade = a.meta.stage;
      startGame(a.kind);
    });
    document.getElementById("gameHome").addEventListener("click", exitGame);
  }

  /* ------------------------------------------------------------ 启动 */
  function boot() {
    ensureOpenid();
    var bootBusy = false;
    function bootFailedView(err) {
      var origin = (location.origin || "").replace(/\/$/, "");
      view.innerHTML = '<div class="page"><div class="card boot-error-card">' +
        '<h2>暂时没连上本地服务</h2>' +
        '<p>页面已经打开，但接口请求超时或中断了。先点「重新连接」重试一次。</p>' +
        '<div class="boot-url">' + esc(origin) + "</div>" +
        '<ul class="boot-tips">' +
        "<li>电脑上的「诗诵小检」启动窗口要保持开着；</li>" +
        "<li>手机和电脑要连同一个 Wi-Fi，手机先关闭 VPN / 代理；</li>" +
        "<li>电脑换过 Wi-Fi 或热点后，局域网地址会变，请用电脑启动窗口最新显示的地址重新打开；</li>" +
        "<li>如果只是偶尔转圈，点「重新连接」或刷新页面即可。</li>" +
        "</ul>" +
        '<div class="boot-actions"><button class="btn primary" id="bootRetry">重新连接</button>' +
        '<button class="btn ghost" id="bootReload">刷新页面</button></div>' +
        '<p class="sub" style="margin-top:10px">' + esc(err && err.message ? err.message : "") + "</p>" +
        "</div></div>";
      var retryBtn = document.getElementById("bootRetry");
      if (retryBtn) retryBtn.addEventListener("click", loadBootData);
      var reloadBtn = document.getElementById("bootReload");
      if (reloadBtn) reloadBtn.addEventListener("click", function () { location.reload(); });
    }
    function loadBootData() {
      if (bootBusy) return;
      bootBusy = true;
      var tryLoad = function (attempt) {
        view.innerHTML = '<div class="page"><div class="loading">正在连接本地服务…</div></div>';
        api("/api/bootstrap", { timeout: 8000 }).then(function (res) {
          state.boot = res;
          state.quotes = res.quotes || [];
          state.quoteIndex = 0;
          var stat = document.getElementById("railStat");
          if (stat) stat.textContent = res.stats.poems + " 篇 · " + res.stats.authors + " 位作者";
          return api("/api/favorites", { timeout: 8000 });
        }).then(function (fav) {
          state.favorites = new Set(fav.ids || []);
          bootBusy = false;
          render();
        }).catch(function (e) {
          if (attempt < 2) {
            setTimeout(function () { tryLoad(attempt + 1); }, 650 * (attempt + 1));
            return;
          }
          bootBusy = false;
          bootFailedView(e);
        });
      };
      tryLoad(0);
    }
    loadBootData();
    window.addEventListener("hashchange", render);
    if (window.MutationObserver) {
      var mo = new MutationObserver(function () {
        if (state.paintScroll) setTimeout(state.paintScroll, 40);
      });
      mo.observe(view, { childList: true, subtree: true });
    }
    document.addEventListener("pointerdown", onWritePointerDown, true);
    document.addEventListener("pointerdown", onBlankPointerDown, true);
    document.addEventListener("pointerdown", function (e) {
      if (!fxTapOn()) return;
      var r = document.createElement("span");
      r.className = "tap-ripple";
      r.style.left = (e.clientX || 0) + "px";
      r.style.top = (e.clientY || 0) + "px";
      document.body.appendChild(r);
      setTimeout(function () { if (r && r.parentNode) r.parentNode.removeChild(r); }, 640);
    }, { passive: true });
    document.addEventListener("click", function (e) {
      if (!e.target || !e.target.closest || !e.target.closest(".tool-drop")) closeToolMenus();
    });
    // 菜单是 fixed 定位，滚动或改变窗口大小后位置会漂，直接收起更稳（菜单内部滚动不收起）
    window.addEventListener("scroll", function (e) {
      if (e.target === document || e.target === document.documentElement || e.target === document.body) closeToolMenus();
    }, true);
    window.addEventListener("resize", closeToolMenus);
    // 滑动轨迹：DOM 光点跟随鼠标悬停 / 手指触摸（GPU 合成），Canvas 只画移动时的拖尾，停止移动后自动停帧
    (function initFxTrail() {
      var canvas = document.getElementById("fxTrail");
      var glow = document.getElementById("fxHoverGlow");
      if (!canvas || !canvas.getContext) return;
      var ctx = canvas.getContext("2d");
      var dpr = Math.min(window.devicePixelRatio || 1, 2);
      var pts = [], sparks = [], running = false, lastPush = 0;
      var mouseActive = false, touchActive = false;
      var LIFE = 720, SPARK_LIFE = 620;
      function viewW() { return document.documentElement.clientWidth || window.innerWidth || 1; }
      function viewH() { return window.innerHeight || document.documentElement.clientHeight || 1; }
      function start() {
        if (!running) { running = true; requestAnimationFrame(draw); }
      }
      function resize() {
        var w = viewW(), h = viewH();
        canvas.width = Math.max(1, Math.floor(w * dpr));
        canvas.height = Math.max(1, Math.floor(h * dpr));
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      }
      resize();
      window.addEventListener("resize", resize);
      function setGlow(x, y, touch) {
        if (!glow) return;
        glow.classList.toggle("touch", !!touch);
        glow.style.transform = "translate3d(" + Math.round(x) + "px," + Math.round(y) + "px,0)";
        glow.classList.add("on");
      }
      function hideGlow() {
        if (glow) glow.classList.remove("on");
      }
      function clearTrail() {
        pts = []; sparks = []; running = false;
        mouseActive = false; touchActive = false;
        hideGlow();
        ctx.clearRect(0, 0, viewW(), viewH());
      }
      window.__fxTrailClear = clearTrail;
      window.__fxTrailInfo = function () { return { running: running, points: pts.length, sparks: sparks.length }; };
      function mixColor(life) {
        // 头部偏桃粉、尾部偏紫，随生命平滑过渡
        var t = Math.max(0, Math.min(1, life));
        var r = Math.round(124 + (236 - 124) * t);
        var g = Math.round(92 + (72 - 92) * t);
        var bl = Math.round(255 + (153 - 255) * t);
        return r + "," + g + "," + bl;
      }
      function spawnSparks(x, y, now) {
        for (var k = 0; k < 2; k++) {
          var ang = Math.random() * Math.PI * 2;
          var sp = 16 + Math.random() * (touchActive ? 54 : 42);
          sparks.push({
            x: x, y: y, t: now,
            vx: Math.cos(ang) * sp + (Math.random() - 0.5) * 18,
            vy: Math.sin(ang) * sp + 10 + Math.random() * 20,
            rad: 1.4 + Math.random() * 2.6,
            life: SPARK_LIFE * (0.55 + Math.random() * 0.45)
          });
        }
        if (sparks.length > 44) sparks.splice(0, sparks.length - 44);
      }
      function drawHead(x, y, alpha, scale) {
        scale = scale || 1;
        var hr = (8 + alpha * 12) * scale;
        var hg = ctx.createRadialGradient(x, y, 0, x, y, hr);
        hg.addColorStop(0, "rgba(255,255,255," + (alpha * 0.96).toFixed(3) + ")");
        hg.addColorStop(0.26, "rgba(255,214,240," + (alpha * 0.78).toFixed(3) + ")");
        hg.addColorStop(0.60, "rgba(236,72,153," + (alpha * 0.46).toFixed(3) + ")");
        hg.addColorStop(1, "rgba(124,92,255,0)");
        ctx.beginPath();
        ctx.fillStyle = hg;
        ctx.arc(x, y, hr, 0, Math.PI * 2);
        ctx.fill();
        ctx.beginPath();
        ctx.fillStyle = "rgba(255,255,255," + (alpha * 0.86).toFixed(3) + ")";
        ctx.arc(x, y, Math.max(2.2, 3.4 * scale), 0, Math.PI * 2);
        ctx.fill();
      }
      function draw(now) {
        if (!fxRailOn()) { clearTrail(); return; }
        var w = viewW(), h = viewH();
        ctx.clearRect(0, 0, w, h);
        var alive = pts.filter(function (p) { return now - p.t < LIFE; });
        pts = alive;
        sparks = sparks.filter(function (s) { return now - s.t < s.life; });
        if (!alive.length && !sparks.length) { running = false; return; }
        ctx.lineCap = "round";
        ctx.lineJoin = "round";
        if (alive.length > 1) {
          // 外发光底层
          for (var i = 1; i < alive.length; i++) {
            var a0 = alive[i - 1], b0 = alive[i];
            var lf0 = Math.max(0, 1 - (now - b0.t) / LIFE);
            ctx.beginPath();
            ctx.moveTo(a0.x, a0.y);
            ctx.lineTo(b0.x, b0.y);
            ctx.strokeStyle = "rgba(" + mixColor(lf0) + "," + (lf0 * 0.22).toFixed(3) + ")";
            ctx.lineWidth = 10 + lf0 * 16;
            ctx.shadowBlur = 24 * lf0;
            ctx.shadowColor = "rgba(236,72,153," + (lf0 * 0.55).toFixed(3) + ")";
            ctx.stroke();
          }
          // 主拖尾流光
          ctx.shadowBlur = 0;
          for (var i2 = 1; i2 < alive.length; i2++) {
            var a = alive[i2 - 1], b = alive[i2];
            var life = Math.max(0, 1 - (now - b.t) / LIFE);
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(b.x, b.y);
            ctx.strokeStyle = "rgba(" + mixColor(life) + "," + (0.18 + life * 0.74).toFixed(3) + ")";
            ctx.lineWidth = 1.2 + life * 4.8;
            ctx.shadowBlur = 14 * life;
            ctx.shadowColor = "rgba(236,72,153," + (life * 0.62).toFixed(3) + ")";
            ctx.stroke();
          }
          ctx.shadowBlur = 0;
        }
        if (alive.length) {
          var head = alive[alive.length - 1];
          var hlf = Math.max(0.2, 1 - (now - head.t) / LIFE);
          drawHead(head.x, head.y, hlf, touchActive ? 1.18 : 1);
        }
        // 星屑粒子
        for (var j = 0; j < sparks.length; j++) {
          var s = sparks[j];
          var age = (now - s.t) / s.life;
          var sa = Math.max(0, 1 - age);
          var sx = s.x + s.vx * (now - s.t) / 1000;
          var sy = s.y + s.vy * (now - s.t) / 1000 + 28 * age * age;
          var sr = s.rad * (0.5 + sa * 0.8);
          ctx.beginPath();
          ctx.fillStyle = "rgba(255," + Math.round(190 + 55 * sa) + ",246," + (sa * 0.9).toFixed(3) + ")";
          ctx.shadowBlur = 12 * sa;
          ctx.shadowColor = "rgba(236,72,153," + (sa * 0.6).toFixed(3) + ")";
          ctx.arc(sx, sy, sr, 0, Math.PI * 2);
          ctx.fill();
        }
        ctx.shadowBlur = 0;
        requestAnimationFrame(draw);
      }
      function pushPoint(x, y, immediate) {
        if (!fxRailOn()) return;
        x = Number(x) || 0; y = Number(y) || 0;
        var now = performance.now();
        if (!immediate && now - lastPush < 14) return;
        lastPush = now;
        pts.push({ x: x, y: y, t: now });
        if (pts.length > 40) pts.shift();
        spawnSparks(x, y, now);
        start();
      }
      document.addEventListener("pointermove", function (e) {
        if (e.pointerType && e.pointerType !== "mouse" && e.pointerType !== "pen") return;
        if (!fxRailOn()) return;
        mouseActive = true;
        setGlow(e.clientX, e.clientY, false);
        pushPoint(e.clientX, e.clientY);
      }, { passive: true });
      document.addEventListener("pointerdown", function (e) {
        if (e.pointerType && e.pointerType !== "mouse" && e.pointerType !== "pen") return;
        if (!fxRailOn()) return;
        mouseActive = true;
        setGlow(e.clientX, e.clientY, false);
        pushPoint(e.clientX, e.clientY, true);
      }, { passive: true });
      document.addEventListener("touchstart", function (e) {
        var t = (e.touches && e.touches[0]) || (e.changedTouches && e.changedTouches[0]);
        if (!t || !fxRailOn()) return;
        touchActive = true;
        setGlow(t.clientX, t.clientY, true);
        pushPoint(t.clientX, t.clientY, true);
      }, { passive: true });
      document.addEventListener("touchmove", function (e) {
        var t = (e.touches && e.touches[0]) || (e.changedTouches && e.changedTouches[0]);
        if (!t || !fxRailOn()) return;
        touchActive = true;
        setGlow(t.clientX, t.clientY, true);
        pushPoint(t.clientX, t.clientY);
      }, { passive: true });
      function endTouch() {
        touchActive = false;
        if (!mouseActive) hideGlow();
      }
      document.addEventListener("touchend", endTouch, { passive: true });
      document.addEventListener("touchcancel", endTouch, { passive: true });
      function onMouseLeave() {
        mouseActive = false;
        if (!touchActive) hideGlow();
      }
      document.addEventListener("mouseleave", onMouseLeave);
      window.addEventListener("mouseout", function (e) { if (!e.relatedTarget) onMouseLeave(); });
      window.addEventListener("blur", function () { mouseActive = false; touchActive = false; hideGlow(); });
      document.addEventListener("visibilitychange", function () {
        if (document.hidden) { mouseActive = false; touchActive = false; hideGlow(); }
      });
    })();
    var sp = document.getElementById("scrollProgress");
    var rail = document.getElementById("scrollRail");
    var thumb = document.getElementById("scrollThumb");
    var pctEl = document.getElementById("scrollPct");
    var paintScroll = function () {
      var h = document.documentElement;
      var max = (h.scrollHeight || 0) - (h.clientHeight || 0);
      var top = h.scrollTop || window.pageYOffset || 0;
      var pct = max > 0 ? Math.max(0, Math.min(1, top / max)) : 0;
      if (sp) sp.style.width = (pct * 100).toFixed(2) + "%";
      if (rail) {
        var showRail = fxRailOn() && max > 40;
        rail.style.display = showRail ? "" : "none";
        rail.classList.toggle("on", showRail);
        rail.classList.toggle("end", max > 0 && pct >= 0.995);
      }
      if (thumb) thumb.style.top = (pct * 78).toFixed(1) + "%";
      if (pctEl) pctEl.textContent = Math.round(pct * 100) + "%";
    };
    state.paintScroll = paintScroll;
    window.addEventListener("scroll", paintScroll, { passive: true });
    window.addEventListener("resize", paintScroll);
    window.addEventListener("hashchange", function () { setTimeout(paintScroll, 60); });
    setTimeout(paintScroll, 120);
    paintScroll();
  }

  boot();
})();