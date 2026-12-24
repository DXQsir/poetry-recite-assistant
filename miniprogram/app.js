const api = require("./utils/api");
const BOOT_CACHE_KEY = "ss_boot_cache_v1";

function readBootCache() {
  try {
    const c = wx.getStorageSync(BOOT_CACHE_KEY);
    if (c && c.stats && c.filters && Array.isArray(c.featured)) return c;
  } catch (e) {
    /* ignore */
  }
  return null;
}

App({
  globalData: {
    openid: "",
    boot: null,
    profile: null,
    favorites: [],
    pendingPoemId: 0
  },

  onLaunch() {
    let openid = wx.getStorageSync("ss_openid");
    if (!openid) {
      openid = "mp_" + Math.random().toString(36).slice(2, 10);
      wx.setStorageSync("ss_openid", openid);
    }
    this.globalData.openid = openid;
    // 先用上次缓存的启动数据秒开首屏，同时后台静默刷新
    const cached = readBootCache();
    if (cached) {
      this.globalData.boot = cached;
      this.ensure(true).catch(() => {});
    } else {
      this.ensure().catch(() => {});
    }
  },

  ensure(force) {
    if (!force && this.globalData.boot) return Promise.resolve(this.globalData.boot);
    if (this._bootPromise) return this._bootPromise;
    this._bootPromise = api
      .get("/api/bootstrap")
      .then((res) => {
        this.globalData.boot = res;
        this._bootPromise = null;
        try {
          wx.setStorageSync(BOOT_CACHE_KEY, res);
        } catch (e) {
          /* ignore */
        }
        return res;
      })
      .catch((err) => {
        this._bootPromise = null;
        if (this.globalData.boot) return this.globalData.boot;
        throw err;
      });
    return this._bootPromise;
  },

  resetBoot() {
    this.globalData.boot = null;
    this._bootPromise = null;
    try {
      if (wx.removeStorageSync) wx.removeStorageSync(BOOT_CACHE_KEY);
    } catch (e) {
      /* ignore */
    }
  },

  refreshProfile() {
    return api.get("/api/profile").then((res) => {
      this.globalData.profile = res;
      this.globalData.favorites = res.favorites || [];
      return res;
    });
  },

  toast(text) {
    wx.showToast({ title: text, icon: "none" });
  }
});