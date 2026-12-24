const cfg = require("../config");
const SERVER_KEY = "ss_server_url";
const URL_MIGRATION_KEY = "ss_url_migrated_v2";
const TCP_DEFAULT_PORT = 8848;

function normalize(url) {
  let u = String(url || "").trim();
  if (!u) return "";
  if (!/^https?:\/\//i.test(u)) u = "http://" + u;
  return u.replace(/\/+$/, "");
}

function hostOf(url) {
  const m = /^https?:\/\/([^/:]+)/i.exec(normalize(url));
  return m ? m[1] : "";
}

function isLoopback(url) {
  return /^(127\.0\.0\.1|localhost)$/i.test(hostOf(url));
}

function isDevtools() {
  try {
    if (typeof wx.getDeviceInfo === "function") {
      const d = wx.getDeviceInfo() || {};
      if (d.platform) return d.platform === "devtools";
    }
    if (typeof wx.getSystemInfoSync === "function") {
      const s = wx.getSystemInfoSync() || {};
      if (s.platform) return s.platform === "devtools";
    }
  } catch (e) {
    /* ignore */
  }
  return false;
}

let activeBase = "";

function validForDevice(url) {
  if (!url) return false;
  return isDevtools() ? isLoopback(url) : !isLoopback(url);
}

// 当前实际可用的服务地址（某个候选地址请求成功后会被记住，避免后续请求重复尝试失效地址）
function getBase() {
  if (activeBase && validForDevice(activeBase)) return normalize(activeBase);
  return configuredBase();
}

function configuredBase() {
  let saved = "";
  try {
    saved = wx.getStorageSync(SERVER_KEY) || "";
  } catch (e) {
    saved = "";
  }
  const rev = String(cfg.BASE_URL_REV || "1");
  let savedRev = "";
  try {
    savedRev = String(wx.getStorageSync("ss_base_rev") || "");
    if (savedRev !== rev) wx.setStorageSync("ss_base_rev", rev);
  } catch (e) {
    savedRev = rev;
  }
  // config.js 里的局域网地址更新（电脑换 Wi-Fi/IP）后，手机上旧地址不再有效，自动清掉
  if (saved && savedRev !== rev) {
    try {
      if (wx.removeStorageSync) wx.removeStorageSync(SERVER_KEY);
    } catch (e) {
      /* ignore */
    }
    saved = "";
  }
  const devtools = isDevtools();
  if (saved) {
    if (isLoopback(saved) && !devtools) {
      // 真机上 127.0.0.1 是手机自己，不可能是电脑后端：忽略并清掉这个旧值
      try {
        if (wx.removeStorageSync) wx.removeStorageSync(SERVER_KEY);
      } catch (e) {
        /* ignore */
      }
      saved = "";
    } else if (devtools && !isLoopback(saved)) {
      // 开发者工具模拟器和电脑同机，局域网 IP 换网后会失效；模拟器始终优先走 127.0.0.1
      try {
        wx.setStorageSync(URL_MIGRATION_KEY, "1");
        if (wx.removeStorageSync) wx.removeStorageSync(SERVER_KEY);
      } catch (e) {
        /* ignore */
      }
      saved = "";
    } else {
      return normalize(saved);
    }
  }
  // 开发者工具模拟器跑在电脑上，默认走本机回环；真机用配置里的局域网地址
  if (devtools) return normalize("http://127.0.0.1:8000");
  return normalize(cfg.BASE_URL || "http://127.0.0.1:8000");
}

function resetTcp() {
  tcpPreferred = false;
  tcpPreferredHost = "";
  try {
    if (wx.removeStorageSync) wx.removeStorageSync("ss_tcp_host");
  } catch (e) {
    /* ignore */
  }
  if (tcpState) closeTcp(new Error("服务地址已更新"));
}

function setBase(url) {
  const u = normalize(url);
  if (!u) return getBase();
  // 真机上不允许保存 127.0.0.1，否则一定连到手机自己
  if (isLoopback(u) && !isDevtools()) {
    try {
      if (wx.removeStorageSync) wx.removeStorageSync(SERVER_KEY);
    } catch (e) {
      /* ignore */
    }
    activeBase = "";
    resetTcp();
    return getBase();
  }
  activeBase = u;
  try {
    wx.setStorageSync(SERVER_KEY, u);
  } catch (e) {
    /* ignore */
  }
  resetTcp();
  return u;
}

function resetBase() {
  activeBase = "";
  try {
    if (wx.removeStorageSync) wx.removeStorageSync(SERVER_KEY);
  } catch (e) {
    /* ignore */
  }
  resetTcp();
  return getBase();
}

function openid() {
  let id = wx.getStorageSync("ss_openid");
  if (!id) {
    id = "mp_" + Math.random().toString(36).slice(2, 10);
    wx.setStorageSync("ss_openid", id);
  }
  return id;
}

/* ---------------- 正常 HTTP 请求 ---------------- */
function httpRequest(path, options, baseUrl) {
  options = options || {};
  const method = options.method || (options.data ? "POST" : "GET");
  const defaultTimeout = method === "GET" ? 8000 : 30000;
  return new Promise((resolve, reject) => {
    wx.request({
      url: (baseUrl || getBase()) + path,
      method: method,
      data: options.data || {},
      timeout: options.timeout || defaultTimeout,
      header: {
        "Content-Type": "application/json",
        "X-Openid": openid()
      },
      success(res) {
        const data = res.data || {};
        if (res.statusCode >= 200 && res.statusCode < 300 && data.ok !== false) {
          resolve(data);
        } else {
          reject(new Error(data.error || "请求失败（" + res.statusCode + "）"));
        }
      },
      fail(err) {
        const e = new Error((err && err.errMsg) || "网络异常，确认后端已启动");
        e.network = true;
        e.errno = err && err.errno;
        reject(e);
      }
    });
  });
}

/* ---------------- 局域网 TCP 直连（微信拦截局域网 HTTP 时自动启用） ---------------- */
let tcpState = null;
let tcpSeq = 0;
let tcpPreferred = false;
let tcpPreferredHost = "";
try {
  const savedHost = wx.getStorageSync("ss_tcp_host") || "";
  if (savedHost) {
    tcpPreferred = true;
    tcpPreferredHost = String(savedHost);
  }
} catch (e) {
  /* ignore */
}

function rememberTcpHost(host) {
  tcpPreferred = true;
  tcpPreferredHost = host || "";
  try {
    if (host) wx.setStorageSync("ss_tcp_host", host);
  } catch (e) {
    /* ignore */
  }
}

function baseHost() {
  return hostOf(getBase());
}

function tcpPort() {
  const p = Number(cfg.TCP_PORT || TCP_DEFAULT_PORT);
  return p > 1024 ? p : TCP_DEFAULT_PORT;
}

function bytesToString(buf) {
  if (typeof buf === "string") return buf;
  if (!buf) return "";
  const bytes = new Uint8Array(buf);
  let s = "";
  const CHUNK = 2048;
  for (let i = 0; i < bytes.length; i += CHUNK) {
    s += String.fromCharCode.apply(null, bytes.subarray(i, i + CHUNK));
  }
  return s;
}

// 请求与响应统一用纯 ASCII JSON，避免 TCP 分包切坏中文
function asciiJson(value) {
  return JSON.stringify(value).replace(/[\u007f-\uffff]/g, function (c) {
    const h = c.charCodeAt(0).toString(16);
    return "\\u" + "0000".slice(h.length) + h;
  });
}

function closeTcp(err) {
  const st = tcpState;
  tcpState = null;
  if (!st) return;
  if (st.timer) clearTimeout(st.timer);
  if (st.sock) {
    try {
      st.sock.close();
    } catch (e) {
      /* ignore */
    }
  }
  const error = err || new Error("局域网直连已断开");
  const waiters = st.waiters.splice(0);
  waiters.forEach(function (fn) {
    try {
      fn(error);
    } catch (e) {
      /* ignore */
    }
  });
  Object.keys(st.pending).forEach(function (id) {
    const p = st.pending[id];
    if (p && p.timer) clearTimeout(p.timer);
    if (p) p.reject(error);
  });
  st.pending = {};
}

function ensureTcp(cb, targetHost) {
  const host = targetHost || baseHost();
  const port = tcpPort();
  if (!host) {
    cb(new Error("服务地址无效"));
    return;
  }
  if (tcpState && tcpState.ready) {
    cb(null, tcpState);
    return;
  }
  if (tcpState && tcpState.connecting && tcpState.host === host && tcpState.port === port) {
    tcpState.waiters.push(cb);
    return;
  }
  if (tcpState) closeTcp(new Error("切换局域网直连地址"));

  const st = {
    host: host,
    port: port,
    ready: false,
    connecting: true,
    sock: null,
    pending: {},
    waiters: [cb],
    buf: "",
    timer: null
  };
  tcpState = st;

  let sock;
  try {
    sock = wx.createTCPSocket();
  } catch (e) {
    tcpState = null;
    cb(e);
    return;
  }
  st.sock = sock;

  const failAll = function (err) {
    if (tcpState === st) closeTcp(err);
  };

  st.timer = setTimeout(function () {
    failAll(new Error("局域网直连超时，确认手机和电脑在同一个 Wi-Fi"));
  }, 5000);

  sock.onConnect(function () {
    if (tcpState !== st) return;
    if (st.timer) clearTimeout(st.timer);
    st.timer = null;
    st.connecting = false;
    st.ready = true;
    const waiters = st.waiters.splice(0);
    waiters.forEach(function (fn) {
      try {
        fn(null, st);
      } catch (e) {
        /* ignore */
      }
    });
  });

  sock.onMessage(function (res) {
    if (tcpState !== st) return;
    let chunk = res && res.message;
    if (typeof chunk !== "string") chunk = bytesToString(chunk);
    st.buf += chunk;
    let idx;
    while ((idx = st.buf.indexOf("\n")) >= 0) {
      const line = st.buf.slice(0, idx);
      st.buf = st.buf.slice(idx + 1);
      if (!line) continue;
      let obj;
      try {
        obj = JSON.parse(line);
      } catch (e) {
        continue;
      }
      const p = st.pending[obj.id];
      if (!p) continue;
      delete st.pending[obj.id];
      if (p.timer) clearTimeout(p.timer);
      const status = Number(obj.status || 200);
      const data = obj.data || {};
      if (status >= 200 && status < 300 && data.ok !== false) p.resolve(data);
      else p.reject(new Error(data.error || "请求失败（" + status + "）"));
    }
  });

  sock.onError(function (e) {
    const msg = (e && (e.errMsg || e.errCode)) || "连接错误";
    failAll(new Error("局域网直连失败：" + msg));
  });

  sock.onClose(function () {
    if (tcpState === st) failAll(new Error("局域网直连已断开"));
  });

  try {
    sock.connect({ address: host, port: port, timeout: 4 });
  } catch (e) {
    failAll(e);
  }
}

// 语音 base64 可能较大，分块写入，避免单次 write 过大
function writeAll(sock, text) {
  const CHUNK = 16384;
  for (let i = 0; i < text.length; i += CHUNK) {
    sock.write(text.slice(i, i + CHUNK));
  }
}

function tcpRequest(path, options, targetHost) {
  options = options || {};
  return new Promise(function (resolve, reject) {
    ensureTcp(function (err, st) {
      if (err) {
        reject(err);
        return;
      }
      if (tcpState !== st) {
        reject(new Error("局域网直连已断开"));
        return;
      }
      const id = "t" + (++tcpSeq) + "_" + Date.now();
      const method = options.method || (options.data ? "POST" : "GET");
      const timeout = options.timeout || (method === "GET" ? 8000 : 30000);
      const timer = setTimeout(function () {
        if (st.pending[id]) {
          delete st.pending[id];
          reject(new Error("局域网直连超时"));
        }
      }, timeout);
      st.pending[id] = { resolve: resolve, reject: reject, timer: timer };
      const payload = asciiJson({
        id: id,
        method: method,
        path: path,
        headers: { "X-Openid": openid() },
        body: options.data === undefined ? null : options.data
      }) + "\n";
      try {
        writeAll(st.sock, payload);
      } catch (e) {
        delete st.pending[id];
        clearTimeout(timer);
        closeTcp(e);
        reject(e);
      }
    }, targetHost);
  });
}

function canUseTcp() {
  return typeof wx.createTCPSocket === "function";
}

function candidateBases() {
  const list = [];
  const dev = isDevtools();
  function add(u, allowLoopback) {
    u = normalize(u);
    if (!u) return;
    if (dev) {
      if (!isLoopback(u)) return;
    } else if (isLoopback(u) && !allowLoopback) {
      return;
    }
    if (list.indexOf(u) < 0) list.push(u);
  }
  // 配置里的主地址始终保留（含电脑开发者工具 / 冒烟测试的 127.0.0.1）
  add(configuredBase(), true);
  add(activeBase);
  if (Array.isArray(cfg.BASE_URLS)) cfg.BASE_URLS.forEach(add);
  if (!list.length) add(configuredBase(), true);
  return list;
}

function tryBase(base, path, options, noTcpFallback) {
  const host = hostOf(base);

  function httpThenTcp() {
    return httpRequest(path, options, base).catch(function (err) {
      const msg = (err && err.message) || "网络异常";
      // 任何网络层失败（域名校验、连接被拒、超时等）都尝试局域网 TCP 直连；
      // 127.0.0.1/localhost 不适用（真机上那是手机自己）。
      const networkFail = err && err.network;
      if (!noTcpFallback && canUseTcp() && networkFail && host && !isLoopback(host)) {
        return tcpRequest(path, options, host).then(function (res) {
          rememberTcpHost(host);
          return res;
        }).catch(function (tcpErr) {
          const e = new Error(msg + "；局域网直连：" + ((tcpErr && tcpErr.message) || "失败"));
          e.network = true;
          throw e;
        });
      }
      throw err;
    });
  }

  let p;
  if (tcpPreferred && host && host === tcpPreferredHost && canUseTcp() && !isLoopback(host)) {
    p = tcpRequest(path, options, host).catch(function () {
      // 上次可用的直连地址失效（电脑换网等），清掉偏好，尝试 HTTP 与其它候选地址
      tcpPreferred = false;
      tcpPreferredHost = "";
      try {
        if (wx.removeStorageSync) wx.removeStorageSync("ss_tcp_host");
      } catch (e) {
        /* ignore */
      }
      return httpThenTcp();
    });
  } else {
    p = httpThenTcp();
  }
  return p.then(function (res) {
    activeBase = base;
    return res;
  });
}

function request(path, options, noTcpFallback) {
  options = options || {};
  const bases = candidateBases();
  let lastErr = null;
  let idx = 0;
  function next() {
    if (idx >= bases.length) return Promise.reject(lastErr || new Error("网络异常"));
    const base = bases[idx++];
    return tryBase(base, path, options, noTcpFallback).catch(function (err) {
      lastErr = err;
      return next();
    });
  }
  return next();
}

module.exports = {
  get BASE() {
    return getBase();
  },
  getBase,
  setBase,
  resetBase,
  isLoopback,
  isDevtools,
  openid,
  get(path, timeout) {
    return request(path, { method: "GET", timeout: timeout });
  },
  post(path, data, timeout) {
    return request(path, { method: "POST", data: data || {}, timeout: timeout });
  },
  request
};