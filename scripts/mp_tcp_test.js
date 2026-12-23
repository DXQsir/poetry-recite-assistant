// 小程序 TCP 自动回退测试（模拟微信拦截局域网 HTTP：request:fail url not in domain list）
// 用法：先启动 app.py --no-browser --port 8125 --tcp-port 8849
//       node scripts/mp_tcp_test.js 8125 8849
const assert = require("assert");
const net = require("net");
const path = require("path");

const HTTP_PORT = Number(process.argv[2] || 8125);
const TCP_PORT = Number(process.argv[3] || 8849);

const cfgPath = require.resolve(path.join(__dirname, "..", "miniprogram", "config.js"));
require.cache[cfgPath] = {
  id: cfgPath,
  filename: cfgPath,
  loaded: true,
  exports: { BASE_URL: "http://10.191.96.245:8000", TCP_PORT: TCP_PORT }
};

const storage = {};
let created = 0;
let httpFails = 0;

function makeSocket() {
  return function () {
    created += 1;
    const handlers = {};
    let tcp = null;
    const socket = {
      onConnect(fn) { handlers.connect = fn; },
      onMessage(fn) { handlers.message = fn; },
      onError(fn) { handlers.error = fn; },
      onClose(fn) { handlers.close = fn; },
      connect(opts) {
        tcp = net.connect({ host: opts.address, port: opts.port }, () => {
          handlers.connect && handlers.connect();
        });
        tcp.on("data", (buf) => {
          const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
          handlers.message && handlers.message({ message: ab });
        });
        tcp.on("error", (e) => handlers.error && handlers.error({ errMsg: e.message }));
        tcp.on("close", () => handlers.close && handlers.close());
      },
      write(data) {
        if (!tcp) throw new Error("not connected");
        tcp.write(data);
      },
      close() {
        if (tcp) tcp.destroy();
      }
    };
    return socket;
  };
}

global.wx = {
  getStorageSync: (k) => storage[k] || "",
  setStorageSync: (k, v) => { storage[k] = v; },
  removeStorageSync: (k) => { delete storage[k]; },
  request(opts) {
    httpFails += 1;
    setTimeout(() => opts.fail({ errMsg: "request:fail url not in domain list" }), 5);
  },
  createTCPSocket: makeSocket()
};

const api = require(path.join(__dirname, "..", "miniprogram", "utils", "api.js"));

(async () => {
  api.setBase("http://127.0.0.1:" + HTTP_PORT);
  const health = await api.get("/api/health");
  assert.strictEqual(health.ok, true, "health ok");
  assert.strictEqual(health.stats.poems, 3200, "poems count");
  assert.ok(httpFails >= 1, "HTTP was attempted first");
  assert.strictEqual(created, 1, "one TCP socket created");

  // 并发请求复用同一 TCP 长连接（微信限制每 5 分钟 20 个 TCPSocket）
  const [lucky, poems, quotes] = await Promise.all([
    api.get("/api/lucky"),
    api.get("/api/poems?limit=3"),
    api.get("/api/quotes?limit=2")
  ]);
  assert.strictEqual(lucky.ok, true, "lucky ok");
  assert.strictEqual(lucky.lucky.title.length > 0, true, "lucky has title");
  assert.strictEqual(poems.ok, true, "poems ok");
  assert.strictEqual(poems.items.length, 3, "poems count 3");
  assert.strictEqual(quotes.ok, true, "quotes ok");
  assert.strictEqual(created, 1, "concurrent requests reuse one socket");

  // 中文 POST：/api/check 本地判分，不耗外部 API 额度
  const poemId = poems.items[0].id;
  const detail = await api.get("/api/poem?id=" + poemId);
  assert.strictEqual(detail.ok, true, "poem detail ok");
  const poemText = detail.poem.plain || detail.poem.text || "";
  assert.ok(poemText.length > 0, "poem text exists");
  const check = await api.post("/api/check", {
    poem_id: poemId,
    mode: "text",
    text: poemText,
    save: false
  });
  assert.strictEqual(check.ok, true, "check ok");
  assert.ok(check.result && check.result.score >= 90, "full text scores high, got " + (check.result && check.result.score));

  // 大请求（>16KB，模拟语音 base64）分块写入，服务端按行拼回
  const big = await api.post("/api/check", {
    poem_id: poemId,
    mode: "text",
    text: poemText,
    save: false,
    padding: "x".repeat(40000)
  });
  assert.strictEqual(big.ok, true, "large chunked request ok");
  assert.ok(big.result && big.result.score >= 90, "large request check score");
  assert.strictEqual(created, 1, "POST reuses socket");
  assert.strictEqual(httpFails, 1, "subsequent requests go straight to TCP");

  console.log("TCP fallback OK: health/lucky/poems/quotes/poem/check/large-post, 1 socket reused, HTTP fails=" + httpFails);
  process.exit(0);
})().catch((e) => {
  console.error("TCP fallback FAILED:", e && e.stack || e);
  process.exit(1);
});