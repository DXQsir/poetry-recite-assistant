const api = require("./utils/api");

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
    this.ensure().catch(() => {});
  },

  ensure() {
    if (this.globalData.boot) return Promise.resolve(this.globalData.boot);
    if (this._bootPromise) return this._bootPromise;
    this._bootPromise = api
      .get("/api/bootstrap")
      .then((res) => {
        this.globalData.boot = res;
        this._bootPromise = null;
        return res;
      })
      .catch((err) => {
        this._bootPromise = null;
        throw err;
      });
    return this._bootPromise;
  },

  resetBoot() {
    this.globalData.boot = null;
    this._bootPromise = null;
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