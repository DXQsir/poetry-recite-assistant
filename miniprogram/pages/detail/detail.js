const app = getApp();
const rail = require("../../utils/rail");
const fx = require("../../utils/fx");
const api = require("../../utils/api");
const { buildLines } = require("../../utils/poem");

Page({
  data: {
    fxTaps: [],
    fxTrail: [],
    railOn: false,
    railPct: 0,
    railEnd: false,
    loading: true,
    error: "",
    poem: null,
    viewLines: [],
    pinyin: true,
    notes: true,
    fav: false,
    lineFavs: [],
    notesList: []
  },

  onReady() {
    rail.init(this);
  },

  onPageScroll(e) {
    rail.onScroll(this, e);
  },

  onLoad(options) {
    const id = Number(options.id || 0);
    if (!id) {
      this.setData({ loading: false, error: "缺少诗文编号" });
      return;
    }
    this.poemId = id;
    this.load();
  },

  
  load() {
    Promise.all([api.get("/api/poem?id=" + this.poemId), api.get("/api/favorites")])
      .then(([res, favs]) => {
        const poem = res.poem;
        this.setData({
          loading: false,
          poem: poem,
          pinyin: true,
          notes: true,
          notesList: poem.notes || [],
          fav: (favs.ids || []).indexOf(poem.id) >= 0,
          lineFavs: poem.line_favs || (favs.line_items || [])
            .filter((x) => x.poem_id === poem.id)
            .map((x) => x.line_index)
        });
        this.render();
      })
      .catch((err) => this.setData({ loading: false, error: err.message }));
  },

  render() {
    if (!this.data.poem) return;
    const favs = this.data.lineFavs || [];
    const viewLines = buildLines(this.data.poem, { pinyin: this.data.pinyin }).map((line, i) =>
      Object.assign({}, line, { fav: favs.indexOf(i) >= 0 })
    );
    this.setData({ viewLines: viewLines });
  },

  toggleNotes() {
    // 字词赏析始终展示，不再折叠
  },

  toggleFav() {
    api
      .post("/api/favorites", { poem_id: this.poemId, action: "toggle" })
      .then((res) => {
        this.setData({ fav: !!res.favorite });
        app.toast(res.favorite ? "已收藏" : "已取消");
      })
      .catch((err) => app.toast(err.message));
  },

  toggleLineFav(e) {
    const li = Number(e.currentTarget.dataset.index);
    if (!this.data.poem || isNaN(li)) return;
    api
      .post("/api/favorites/line", {
        poem_id: this.data.poem.id,
        line_index: li,
        action: "toggle"
      })
      .then((res) => {
        let favs = (this.data.lineFavs || []).slice();
        if (res.favorite) {
          if (favs.indexOf(li) < 0) favs.push(li);
        } else {
          favs = favs.filter((x) => x !== li);
        }
        this.setData({ lineFavs: favs }, () => this.render());
        app.refreshProfile().catch(() => {});
        app.toast(res.favorite ? "已收藏这句" : "已取消收藏这句");
      })
      .catch((err) => app.toast(err.message));
  },

  recite() {
    app.globalData.pendingPoemId = this.poemId;
    wx.switchTab({ url: "/pages/recite/recite" });
  },

  openAuthor() {
    const name = this.data.poem && this.data.poem.author;
    if (name) wx.navigateTo({ url: "/pages/author/author?name=" + encodeURIComponent(name) });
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