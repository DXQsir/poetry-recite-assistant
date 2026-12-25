# -*- coding: utf-8 -*-
"""网页端冒烟测试（当前版）：python scripts/web_smoke.py [port]

覆盖：滑动轨迹、名言上下首/原文/换一批、朗读/隐藏/挖空下拉自选、隐藏原文+下方挖空+计时+框外暂停3次、
默写计时、字词赏析默认展示、朝代筛选与诗库批量、计划多建与篇目、我的批量、多用户动态/诗友名片/批量删除、
飞花令文本题与两级提示。截图写入 shots/，测试数据自动清理。
"""
import json
import os
import re
import sqlite3
import sys
import urllib.request

from playwright.sync_api import sync_playwright

PORT = sys.argv[1] if len(sys.argv) > 1 else "8124"
BASE = "http://127.0.0.1:%s" % PORT
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOTS = os.path.join(ROOT, "shots")
OPENID = "smoke_web_final"

OLD_LABEL_RE = re.compile(
    "\u5927\u6a21\u578b|\u0045RNIE|\u6587\u5fc3|\u4eba\u5de5\u667a\u80fd|\u667a\u80fd|" + r"\bA\x49\b", re.I)

errors, logs = [], []

FAKE_MEDIA = """
(function () {
  var stream = { getTracks: function () { return [{ stop: function () {} }]; } };
  try {
    Object.defineProperty(navigator, 'mediaDevices', {
      configurable: true,
      value: { getUserMedia: function () { return Promise.resolve(stream); } }
    });
  } catch (e) {}
  window.Audio = function (url) {
    this.src = url;
    window.__lastAudioUrl = url;
    this.play = function () {
      if (url.indexOf('/api/tts') >= 0) window.__ttsCalls = (window.__ttsCalls || 0) + 1;
      return Promise.resolve();
    };
    this.pause = function () {};
  };
})();
"""


def api(path):
    with urllib.request.urlopen(BASE + path, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def wait_toast(page, text, timeout=6000):
    page.wait_for_function(
        "(t) => { const el = document.getElementById('toast'); return el && el.classList.contains('on') && el.textContent.indexOf(t) >= 0; }",
        arg=text, timeout=timeout)


def open_drop(page, btn_id, menu_selector):
    page.click("#" + btn_id)
    page.wait_for_selector("#" + btn_id.replace("Btn", "Drop") + ".open " + menu_selector + ", #" + btn_id.replace("Btn", "Drop") + " + .tool-menu " + menu_selector)


def cleanup(openid):
    db = os.environ.get("SHISONG_DB") or os.path.join(ROOT, "data", "app.db")
    if not openid or not os.path.exists(db):
        return
    con = sqlite3.connect(db)
    ids = [r[0] for r in con.execute("SELECT id FROM user_posts WHERE openid=?", (openid,))]
    for i in ids:
        pid = "u%d" % i
        for t in ("auto_replies", "likes", "replies"):
            try:
                con.execute("DELETE FROM %s WHERE post_id=?" % t, (pid,))
            except sqlite3.Error:
                pass
    tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    for table in ("user_posts", "replies", "likes", "favorites", "quote_favorites", "line_favorites", "records",
                  "user_quotes", "profile", "study_plans", "review_plan", "supervise_codes", "custom_poems",
                  "achievements", "game_sessions", "game_records"):
        if table in tables:
            try:
                con.execute("DELETE FROM %s WHERE openid=?" % table, (openid,))
            except sqlite3.Error:
                pass
    try:
        con.execute("DELETE FROM auto_replies WHERE post_id LIKE 'u%' AND CAST(substr(post_id,2) AS INTEGER) NOT IN (SELECT id FROM user_posts)")
    except sqlite3.Error:
        pass
    con.commit()
    con.close()


def main():
    os.makedirs(SHOTS, exist_ok=True)
    cleanup(OPENID)
    poem = api("/api/poem?id=1")["poem"]
    plain = poem["plain"]
    sents = [s["text"] for s in poem["sentences"]]

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        page = ctx.new_page()
        page.add_init_script(FAKE_MEDIA)
        page.on("dialog", lambda d: d.accept())
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else logs.append(m.text))
        page.on("pageerror", lambda e: errors.append(str(e)))

        # ---------------- 背诵页 ----------------
        page.goto(BASE + "/?openid=" + OPENID + "#recite/1", wait_until="networkidle")
        page.wait_for_function("document.querySelector('.poem-title') && document.querySelector('.poem-title').innerText.indexOf('静夜思') >= 0", timeout=8000)
        assert page.query_selector("#scrollRail"), "缺少滑动轨迹容器"
        assert page.query_selector("#scrollProgress"), "缺少顶部滚动进度条"
        assert page.query_selector("#fxTrail"), "缺少鼠标移动拖尾画布"
        page.mouse.move(260, 260)
        for step in range(14):
            page.mouse.move(280 + step * 26, 280 + step * 12)
            page.wait_for_timeout(16)
        page.wait_for_timeout(60)
        assert page.evaluate("() => document.getElementById('fxTrail').toDataURL().length") > 3000, "鼠标移动没有绘制拖尾光效"
        assert page.evaluate("() => { const g = document.getElementById('fxHoverGlow'); return !!g && g.classList.contains('on'); }"), "鼠标悬停未显示光点"
        page.wait_for_timeout(1300)
        assert page.evaluate("() => window.__fxTrailInfo && window.__fxTrailInfo().running === false"), "鼠标静止后拖尾画布仍在逐帧重绘"
        page.evaluate("window.scrollTo(0, 320)")
        page.wait_for_timeout(350)
        pct1 = page.inner_text("#scrollPct")
        top1 = page.evaluate("document.getElementById('scrollThumb').style.top")
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(300)
        assert page.query_selector("#scrollRail") and pct1 != "", "滑动轨迹未工作"
        # 语音面板文案与名称
        assert page.query_selector("#micBtn"), "缺少背诵麦克风按钮"
        assert page.get_attribute("#micBtn", "aria-label") == "开始背诵", "语音按钮名称未改为背诵"
        assert "自动隐藏原文与翻译并计时" in page.inner_text("#micLabel"), "背诵提示未说明自动隐藏与计时"
        tabs = page.inner_text(".mode-tabs")
        assert "背诵" in tabs and "语音背诵" not in tabs, "模式页签仍叫语音背诵"

        # 名言：上下首 / 换一批反馈 / 查看原文
        q1 = page.inner_text("#quoteText").strip()
        page.click("#quoteNext")
        page.wait_for_timeout(250)
        q2 = page.inner_text("#quoteText").strip()
        assert q2 != q1, "名言下一首没有切换"
        page.click("#quotePrev")
        page.wait_for_timeout(250)
        assert page.inner_text("#quoteText").strip() == q1, "名言上一首没有回到原句"
        page.click("#quoteShuffle")
        wait_toast(page, "换一批名言")
        assert page.query_selector("#quoteOrigin"), "缺少查看原文按钮"
        page.click("#quoteOrigin")
        page.wait_for_selector(".quote-origin-card", timeout=5000)
        assert "名言原文" in page.inner_text("#modalCard") and len(page.inner_text(".quote-origin-text").strip()) > 4, "名言原文弹窗内容异常"
        assert page.query_selector(".quote-origin-text .quote-hit"), "原文中未直接高亮名言"
        assert page.query_selector(".quote-origin-highlight") is None, "仍保留上方单独的名言引用块"
        page.click("#modalCard [data-close='1']")
        page.wait_for_function("document.getElementById('modal').hidden === true")

        # 添加两条名言（待「我的」批量删除）
        for i, qt in enumerate(["冒烟测试名言甲", "冒烟测试名言乙"]):
            page.click("#addQuote")
            page.wait_for_selector("#mqText")
            page.fill("#mqText", qt + str(i + 1))
            page.fill("#mqAuthor", "冒烟作者")
            page.fill("#mqFrom", "冒烟集")
            page.click("#mqSave")
            page.wait_for_function("document.getElementById('modal').hidden === true")
            page.wait_for_timeout(250)
            assert qt + str(i + 1) in page.inner_text("#quoteText"), "添加名言未显示：" + qt

        # 朗读下拉：4 个范围（整首 / 按段 / 按句 / 按字，已去掉按词自选）；按句自选朗读
        page.click("#ttsBtn")
        page.wait_for_selector("#ttsDrop.open")
        tts_opts = [b.inner_text() for b in page.query_selector_all("#ttsDrop .tool-menu [data-tts]")]
        assert len(tts_opts) == 4 and any("整首" in x for x in tts_opts) and any("按字" in x for x in tts_opts) and not any("按词" in x for x in tts_opts), tts_opts
        assert page.query_selector("#ttsDrop [data-tts='word']") is None, "朗读菜单仍保留按词自选"
        menu_box = page.evaluate("""() => {
            const m = document.querySelector('#ttsDrop .tool-menu');
            if (!m) return null;
            const r = m.getBoundingClientRect();
            return {left: r.left, right: r.right, top: r.top, bottom: r.bottom, height: r.height, vw: window.innerWidth, vh: window.innerHeight};
        }""")
        assert menu_box and menu_box["height"] > 200, "朗读下拉高度异常：%s" % menu_box
        assert menu_box["bottom"] <= menu_box["vh"] + 1, "朗读下拉超出视口底部：%s" % menu_box
        assert menu_box["left"] >= 7 and menu_box["right"] <= menu_box["vw"] - 7, "朗读下拉横向超出视口：%s" % menu_box
        page.click("#ttsDrop [data-tts='sent']")
        page.wait_for_selector(".span-pick-card")
        boxes = page.query_selector_all("#spanPickGrid [data-pick]")
        assert len(boxes) >= 2, "按句自选朗读没有句子可选"
        boxes[0].check()
        page.click("#spanPickOk")
        page.wait_for_function("!document.querySelector('.span-pick-card')")
        page.wait_for_timeout(250)
        assert page.evaluate("window.__ttsCalls || 0") >= 1, "自选朗读没有发起朗读请求"

        # 背诵页一键加入计划
        assert page.query_selector("#poemPlanBtn"), "背诵页缺少「加入计划」入口"
        page.click("#poemPlanBtn")
        page.wait_for_selector(".plan-pick-card", timeout=5000)
        assert "背诵计划" in page.inner_text(".plan-pick-card"), "加入计划弹窗内容异常"
        page.click(".plan-pick-card [data-close='1']")
        page.wait_for_function("!document.querySelector('.plan-pick-card')")

        # 隐藏下拉：整首 / 按段 / 按句 / 按字 / 全部显示（已去掉按词自选）
        page.click("#hideBtn")
        page.wait_for_selector("#hideDrop.open")
        hide_opts = [b.inner_text() for b in page.query_selector_all("#hideDrop .tool-menu [data-hide-act]")]
        assert len(hide_opts) == 5 and any("按字" in x for x in hide_opts) and not any("按词" in x for x in hide_opts), hide_opts
        assert page.query_selector("#hideDrop [data-hide-act='word']") is None, "隐藏菜单仍保留按词自选"
        page.click("#hideDrop [data-hide-act='all']")
        page.wait_for_timeout(200)
        assert len(page.query_selector_all("#poemBody .hide-mask")) >= 2, "整首隐藏未生效"
        page.click("#hideBtn")
        page.click("#hideDrop [data-hide-act='char']")
        page.wait_for_selector(".span-pick-card")
        cboxes = page.query_selector_all("#spanPickGrid [data-pick]")
        cboxes[0].check()
        assert "已选 1 字" in page.inner_text("#spanPickCount"), "按字自选事件委托计数异常"
        page.click("#spanPickAll")
        assert ("已选 %d 字" % len(cboxes)) in page.inner_text("#spanPickCount"), "按字自选全选计数异常"
        page.click("#spanPickNone")
        assert "已选 0 字" in page.inner_text("#spanPickCount"), "按字自选清空计数异常"
        cboxes[0].check()
        page.click("#spanPickOk")
        page.wait_for_function("!document.querySelector('.span-pick-card')")
        page.wait_for_timeout(200)
        assert page.query_selector("#poemBody .char-masked"), "按字隐藏未生效"
        cpos = page.get_attribute("#poemBody .char-masked", "data-pos")
        page.click("#poemBody .char-masked")
        page.wait_for_timeout(150)
        assert not page.query_selector("#poemBody .char-masked"), "点按被遮住字未恢复显示"
        page.click('#poemBody [data-pos="%s"]' % cpos)
        page.wait_for_timeout(150)
        assert page.query_selector("#poemBody .char-masked"), "点按汉字未重新隐藏"
        page.click("#hideBtn")
        page.click("#hideDrop [data-hide-act='show']")
        page.wait_for_timeout(200)
        assert not page.query_selector("#poemBody .hide-mask"), "全部显示后仍残留隐藏遮罩"

        # 按段 / 按句自选隐藏 + 点按显示与再次隐藏（局部更新不重绘整篇）
        page.click("#hideBtn")
        page.click("#hideDrop [data-hide-act='para']")
        page.wait_for_selector(".span-pick-card")
        page.query_selector_all("#spanPickGrid [data-pick]")[0].check()
        page.click("#spanPickOk")
        page.wait_for_function("!document.querySelector('.span-pick-card')")
        page.wait_for_timeout(150)
        assert len(page.query_selector_all("#poemBody .poem-line.hidden-para")) == 1, "按段自选隐藏未生效"
        page.click("#poemBody .poem-line.hidden-para .para-mask")
        page.wait_for_timeout(180)
        assert len(page.query_selector_all("#poemBody .poem-line.hidden-para")) == 0, "点按隐藏段未恢复"
        page.click('#poemBody .poem-line[data-para="0"]')
        page.wait_for_timeout(150)
        assert len(page.query_selector_all("#poemBody .poem-line.hidden-para")) == 1, "点按段落未重新隐藏"
        page.click("#poemBody .poem-line.hidden-para .para-mask")
        page.wait_for_timeout(150)
        assert len(page.query_selector_all("#poemBody .poem-line.hidden-para")) == 0 and "床前明月光" in page.inner_text("#poemBody"), "点按恢复段落内容异常"
        page.click("#hideBtn")
        page.click("#hideDrop [data-hide-act='sent']")
        page.wait_for_selector(".span-pick-card")
        page.query_selector_all("#spanPickGrid [data-pick]")[0].check()
        page.click("#spanPickOk")
        page.wait_for_function("!document.querySelector('.span-pick-card')")
        page.wait_for_timeout(150)
        assert len(page.query_selector_all("#poemBody .sentence.hidden-sent")) == 1, "按句自选隐藏未生效"
        page.click("#poemBody .sentence.hidden-sent .sent-mask")
        page.wait_for_timeout(180)
        assert len(page.query_selector_all("#poemBody .sentence.hidden-sent")) == 0, "点按隐藏句未恢复"
        page.click('#poemBody .sentence[data-sidx="0"]')
        page.wait_for_timeout(150)
        assert len(page.query_selector_all("#poemBody .sentence.hidden-sent")) == 1, "点按句子未重新隐藏"
        page.click("#poemBody .sentence.hidden-sent .sent-mask")
        page.wait_for_timeout(150)
        assert len(page.query_selector_all("#poemBody .sentence.hidden-sent")) == 0 and "床前明月光" in page.inner_text("#poemBody"), "点按恢复句子内容异常"
        page.click("#hideBtn")
        page.click("#hideDrop [data-hide-act='show']")
        page.wait_for_timeout(200)
        assert not page.query_selector("#poemBody .hide-mask"), "全部显示后仍残留隐藏遮罩"
        page.screenshot(path=os.path.join(SHOTS, "desktop_recite.png"), full_page=True)

        # 挖空入口只在下方练习区，原文工具区不再冗余放挖空下拉
        assert page.query_selector("#blankToolBtn") is None and page.query_selector("#blankDrop") is None, "原文工具区仍保留冗余的挖空下拉"
        page.click(".mode-tab[data-mode='blank']")
        page.wait_for_selector(".blank-type-grid")
        bopts = [b.inner_text() for b in page.query_selector_all(".blank-type-chip")]
        assert len(bopts) == 5 and any("按段" in x for x in bopts) and not any("按词" in x for x in bopts), bopts
        assert page.query_selector(".blank-type-chip[data-blank-type='pick_word']") is None, "挖空配置仍保留按词自选"
        page.click(".blank-type-chip[data-blank-type='random']")
        page.wait_for_selector(".blank-count-chips")
        assert page.inner_text("#blankMeta").find("已随机挖空") >= 0, "随机挖空提示缺失"
        cbtn = page.locator(".blank-count-chip[data-blank-count='12']")
        box = cbtn.bounding_box()
        assert box and box["height"] >= 24 and box["width"] >= 40, "挖空数量选项被压扁裁切：%s" % box
        cbtn.click()
        page.wait_for_function("document.getElementById('blankMeta') && document.getElementById('blankMeta').innerText.indexOf('12 处') >= 0", timeout=5000)
        page.click("#startBlankBtn")
        page.wait_for_selector("#blankSheet")
        assert "stealth" in page.get_attribute(".recite-scene", "class"), "开始挖空后未隐藏原文与翻译"
        assert page.query_selector_all("#poemBody input").__len__() == 0, "原文内不应有挖空输入框"
        inputs = page.query_selector_all("#blankSheet .sheet-input")
        assert len(inputs) == 12, "随机 12 空数量不对：%d" % len(inputs)
        assert len(page.query_selector_all("#blankSheet .blank-sheet, #blankSheet")) >= 1
        # 框外暂停 / 点输入框恢复
        page.click(".poem-title")
        page.wait_for_timeout(250)
        assert "剩余暂停 2 次" in page.inner_text("#blankRem"), "挖空框外点击未暂停：" + page.inner_text("#blankRem")
        inputs[0].click()
        page.wait_for_timeout(150)
        assert "正在计时挖空" in page.inner_text("#blankStateTip"), "点击填空框未恢复计时"
        # 填对全部并提交
        pos_by_key = {}
        for inp in page.query_selector_all("#blankSheet .sheet-input"):
            key = inp.get_attribute("data-key")
            pos_by_key[key] = inp.get_attribute("data-poslist")
        for key, plist in pos_by_key.items():
            vals = "".join(plain[int(i)] for i in plist.split(",") if i != "")
            page.fill('#blankSheet .sheet-input[data-key="%s"]' % key, vals)
        page.click("#submitBlank")
        page.wait_for_selector("#resultBox .practice.result", timeout=8000)
        rb = page.inner_text("#resultBox")
        assert "挖空用时" in rb and "100" in rb, "挖空结果未显示用时或满分：" + rb[:160]
        page.screenshot(path=os.path.join(SHOTS, "desktop_blank_result.png"), full_page=True)

        # 整首挖空：暂停 3 次后继续计时 + 结果回标
        page.click(".mode-tab[data-mode='text']")
        page.click(".mode-tab[data-mode='blank']")
        page.wait_for_selector(".blank-type-grid")
        page.click(".blank-type-chip[data-blank-type='whole']")
        page.wait_for_selector("#startBlankBtn")
        page.screenshot(path=os.path.join(SHOTS, "desktop_blank.png"), full_page=True)
        page.click("#startBlankBtn")
        page.wait_for_selector("#blankSheet")
        assert page.query_selector_all("#poemBody input").__len__() == 0, "整首挖空时原文内仍出现输入框"
        s_inputs = page.query_selector_all("#blankSheet .sheet-sent-input")
        assert len(s_inputs) == len(sents), "整首按句挖空数量不对"
        for _ in range(3):
            page.click(".poem-title")
            page.wait_for_timeout(180)
            s_inputs[0].click()
            page.wait_for_timeout(150)
        assert "3/3" in page.inner_text("#blankRem"), "3 次暂停后提示不对：" + page.inner_text("#blankRem")
        page.click(".poem-title")
        page.wait_for_timeout(250)
        assert "正在计时挖空" in page.inner_text("#blankStateTip"), "3 次暂停用完后仍在暂停：" + page.inner_text("#blankStateTip")
        for idx, inp in enumerate(page.query_selector_all("#blankSheet .sheet-sent-input")):
            inp.fill(sents[idx])
        page.click("#submitBlank")
        page.wait_for_selector("#resultBox .practice.result", timeout=8000)
        assert "挖空用时" in page.inner_text("#resultBox")

        # 默写：开始即隐藏原文与翻译并计时；框外暂停；提交显示用时
        page.click(".mode-tab[data-mode='text']")
        page.wait_for_selector("#startWriteBtn")
        page.click("#startWriteBtn")
        page.wait_for_selector("#writeBox")
        assert "stealth" in page.get_attribute(".recite-scene", "class"), "开始默写未隐藏原文与翻译"
        page.wait_for_timeout(1100)
        page.click(".poem-title")
        page.wait_for_timeout(220)
        assert "已暂停" in page.inner_text("#writeStateTip"), "默写框外点击未暂停：" + page.inner_text("#writeStateTip")
        assert "剩余暂停 2 次" in page.inner_text("#writeRem")
        page.click("#writeBox")
        page.wait_for_timeout(200)
        page.screenshot(path=os.path.join(SHOTS, "desktop_write.png"), full_page=True)
        page.fill("#writeBox", plain)
        page.click("#submitText")
        page.wait_for_selector("#resultBox .practice.result", timeout=8000)
        assert "默写用时" in page.inner_text("#resultBox"), "默写结果显示缺少用时"
        page.screenshot(path=os.path.join(SHOTS, "desktop_write_result.png"), full_page=True)

        # ---------------- 诗文详情：字词赏析默认展示、无收起 ----------------
        page.goto(BASE + "/?openid=" + OPENID + "#poem/1", wait_until="networkidle")
        page.wait_for_selector(".notes-card", timeout=6000)
        assert page.query_selector("#notesToggle") is None, "字词赏析仍存在收起/展开按钮"
        assert "字词赏析" in page.inner_text(".notes-card h2"), "字词赏析标题未更新"
        assert len(page.query_selector_all("#notesList .note-word, #notesList .note-item, #notesList li")) >= 1, "字词赏析默认未展示"
        assert page.query_selector("#dPy") is None, "详情页仍有注音按钮"
        assert page.query_selector("#detailReadBtn") is None and page.query_selector(".line-tts") is None, "详情页仍有朗读按钮"
        assert "pinyin" in (page.get_attribute("#detailBody", "class") or ""), "详情页未默认开启注音"
        title_box = page.locator(".detail-page .poem-title").bounding_box()
        acts_box = page.locator(".detail-head-acts").bounding_box()
        fav_box = page.locator("#detailFavBtn").bounding_box()
        go_box = page.locator(".detail-go").bounding_box()
        assert acts_box and title_box and fav_box and go_box
        assert fav_box["x"] > title_box["x"] + title_box["width"] * 0.6 and go_box["x"] > fav_box["x"], "收藏/去背诵未放在右上角"
        assert fav_box["y"] > title_box["y"] + 6 and go_box["y"] > title_box["y"] + 6, "收藏/去背诵没有比标题略低"
        page.wait_for_timeout(450)
        page.screenshot(path=os.path.join(SHOTS, "desktop_detail.png"), full_page=True)
        page.goto(BASE + "/?openid=" + OPENID + "#poem/6", wait_until="networkidle")
        page.wait_for_selector("#detailBody .ch i", timeout=6000)
        assert len(page.query_selector_all("#detailBody .ch i")) == 2, "详情页默认注音未显示江雪难字拼音"

        # ---------------- 诗友名片：不再作者不存在 ----------------
        page.goto(BASE + "/?openid=" + OPENID + "#author/%E8%AF%97%E5%8F%8B", wait_until="networkidle")
        page.wait_for_function("document.body.innerText.indexOf('诗友名片') >= 0", timeout=6000)
        assert "作者不存在" not in page.inner_text("#view"), "诗友主页仍显示作者不存在"

        # ---------------- 诗库：朝代规范 + 批量操作 + 换一批反馈 ----------------
        page.goto(BASE + "/?openid=" + OPENID + "#library", wait_until="networkidle")
        page.wait_for_selector("#libRows .row")
        dyn = page.eval_on_selector_all("#libDynasty option", "els => els.map(e => e.textContent.trim())")
        assert dyn == ["不限", "先秦", "汉", "魏晋", "南北朝", "唐", "五代", "宋", "元", "明", "清"], "朝代筛选选项异常：%s" % dyn
        stages = [b.inner_text() for b in page.query_selector_all("#libStageChips .stage-pill")]
        assert len(stages) == 5 and "拓展" in stages[4], "学段筛选异常：%s" % stages
        page.click("#libStageChips [data-stage='拓展']")
        page.wait_for_timeout(700)
        page.wait_for_function("document.getElementById('libCount').innerText.indexOf('共 3034 篇') >= 0", timeout=6000)
        page.click("#libFeatured")
        page.wait_for_function("document.getElementById('libCount').innerText.indexOf('精选 共 950 篇') >= 0", timeout=6000)
        assert page.query_selector_all("#libRows .row"), "拓展 + 精选筛选没有结果"
        page.click("#libFeatured")
        page.wait_for_function("document.getElementById('libCount').innerText.indexOf('共 3034 篇') >= 0", timeout=6000)
        page.click("#libStageChips [data-stage='']")
        page.wait_for_function("document.getElementById('libCount').innerText.indexOf('共 3340 篇') >= 0", timeout=6000)
        page.select_option("#libDynasty", "唐")
        page.wait_for_timeout(700)
        page.wait_for_function("document.querySelectorAll('#libRows .row').length > 0", timeout=6000)
        rows = page.query_selector_all("#libRows .row")
        assert all("唐" in r.inner_text() for r in rows[:8]), "筛选唐后仍混入其他朝代"
        page.click("#libBatchBtn")
        page.wait_for_selector("#libBatchBar:not([hidden])")
        page.click("#libBatchBar [data-lb='all']")
        page.wait_for_function("document.getElementById('libBatchBar').innerText.indexOf('已选 0 篇') < 0", timeout=6000)
        assert "已选 0 篇" not in page.inner_text("#libBatchBar"), "全选筛选结果失败"
        page.click("#libBatchBar [data-lb='none']")
        assert "已选 0 篇" in page.inner_text("#libBatchBar")
        rows = page.query_selector_all("#libRows .row")
        rows[0].query_selector(".row-check").check()
        page.wait_for_timeout(150)
        assert "已选 1 篇" in page.inner_text("#libBatchBar")
        page.click("#libBatchBar [data-lb='fav']")
        wait_toast(page, "收藏")
        page.wait_for_timeout(300)
        page.click("#libBatchBar [data-lb='unfav']")
        wait_toast(page, "取消收藏")
        page.wait_for_timeout(300)
        page.click("#libBatchBar [data-lb='fav']")
        wait_toast(page, "收藏")
        page.wait_for_timeout(300)
        page.click("#libBatchBar [data-lb='exit']")
        # 按当前筛选批量加入 / 移出诗单（先重置为空诗单）
        page.evaluate("localStorage.setItem('poemQueueV1', JSON.stringify({list: [], mode: 'random', index: 0, inited: true}))")
        page.reload(wait_until="networkidle")
        page.wait_for_selector("#libQueueAdd")
        page.select_option("#libDynasty", "先秦")
        page.wait_for_function("document.getElementById('libCount').innerText.indexOf('共 0 篇') < 0 && document.getElementById('libQueueTotal') && document.getElementById('libQueueTotal').innerText !== '0'", timeout=6000)
        page.wait_for_timeout(300)
        q_total = int(page.inner_text("#libQueueTotal"))
        assert q_total > 0, "先秦筛选结果数为 0"
        page.click("#libQueueAdd")
        wait_toast(page, "已按筛选加入")
        page.wait_for_timeout(250)
        assert int(page.inner_text("#libQueueCount")) == q_total, "按筛选加入后诗单数量异常"
        page.click("#libQueueRemove")
        wait_toast(page, "已按筛选移出")
        page.wait_for_timeout(250)
        assert int(page.inner_text("#libQueueCount")) == 0, "按筛选移出后诗单未清空"
        # 恢复默认：清空测试诗单初始化标记并重新载入页面
        page.evaluate("localStorage.removeItem('poemQueueV1'); location.reload()")
        page.wait_for_selector("#libQueueAdd")
        page.select_option("#libDynasty", "唐")
        page.wait_for_timeout(700)
        page.click("#libShuffle")
        wait_toast(page, "换一批")
        assert page.query_selector("#libRows .row"), "换一批后列表为空"
        page.screenshot(path=os.path.join(SHOTS, "desktop_library.png"), full_page=True)

        # ---------------- 玩法：飞花令文本输入 + 两级提示 ----------------
        page.goto(BASE + "/?openid=" + OPENID + "#games", wait_until="networkidle")
        page.wait_for_selector(".game-card, .g-card")
        cards = page.query_selector_all(".game-card, .g-card")
        assert len(cards) == 4, "玩法数量应为 4"
        assert page.query_selector_all(".grade-pills [data-grade]"), "玩法页缺少学段选择"
        page.click(".grade-pills [data-grade='小学']")
        page.wait_for_timeout(250)
        page.screenshot(path=os.path.join(SHOTS, "desktop_games.png"), full_page=True)
        feihua = page.locator(".game-card, .g-card", has_text="飞花令").first
        feihua.click()
        page.wait_for_selector("#gameInput", timeout=6000)
        assert "飞花令" in page.inner_text("#view")
        badge = page.inner_text(".game-stage-badge")
        assert "小学" in badge, "答题页未显示所选学段：" + badge
        page.click("#gameHintBtn")
        page.wait_for_selector(".game-hint-line")
        h1 = page.inner_text(".game-hint-box")
        assert "出自" in h1, "飞花令一级提示异常：" + h1
        page.click("#gameHintBtn")
        page.wait_for_function("document.querySelectorAll('.game-hint-line').length >= 2")
        assert "首字" in page.inner_text(".game-hint-box"), "飞花令二级提示异常"
        page.fill("#gameInput", "床前明月光")
        page.click("#gameSubmit")
        page.wait_for_selector(".fb-reference", timeout=6000)
        fb = page.inner_text(".game-feedback, .feedback, #practicePanel, .game-play")
        assert "参考诗句" in fb or "参考" in fb, "飞花令提交后缺少参考诗句反馈"
        page.screenshot(path=os.path.join(SHOTS, "desktop_game_result.png"), full_page=True)

        # ---------------- 动态：多用户 ID、不跳错作者页、本人批量删、换一批反馈 ----------------
        page.goto(BASE + "/?openid=" + OPENID + "#circle", wait_until="networkidle")
        page.wait_for_selector("#postList .post, #postList .post-card", timeout=8000)
        assert len(page.query_selector_all(".post-id-badge")) == 0, "动态列表不应再显示诗友号徽章"
        assert page.query_selector_all(".scope-tabs [data-scope]"), "动态页缺少筛选按钮"
        sub_all = page.inner_text("#circleSub")
        assert page.inner_text(".scope-tabs [data-scope='all']").find("全部动态") >= 0, "缺少全部动态筛选"
        page.click(".scope-tabs [data-scope='user']")
        page.wait_for_function("document.getElementById('circleSub').innerText.indexOf('诗友发布') >= 0", timeout=6000)
        assert page.query_selector_all("#postList .post"), "只看诗友发布后列表为空"
        assert page.eval_on_selector("#refreshPosts", "el => el.innerText").find("刷新") >= 0, "只看诗友发布时按钮应变为刷新"
        user_sub = page.inner_text("#circleSub")
        page.click(".scope-tabs [data-scope='all']")
        page.wait_for_function("document.getElementById('circleSub').innerText.indexOf('共 ') >= 0", timeout=6000)
        sub_all2 = page.inner_text("#circleSub")
        assert "共 " in sub_all2 and sub_all2 != user_sub, "切回全部动态总数异常：%s / %s" % (sub_all, sub_all2)
        links = page.eval_on_selector_all("#postList a[href^='#author/']", "els => els.map(e => e.getAttribute('href'))")
        assert all("诗友" not in (h or "") for h in links), "普通诗友动态仍错误跳到作者页：" + str(links)
        page.fill("#postText", "冒烟测试动态一")
        page.click("#postBtn")
        page.wait_for_selector(".post-check", timeout=6000)
        page.fill("#postText", "冒烟测试动态二")
        page.click("#postBtn")
        page.wait_for_function("document.querySelectorAll('.post-check').length >= 2", timeout=6000)
        assert not page.is_hidden("#postBatchBar"), "本人动态批量条未显示"
        page.click("#postBatchBar [data-pb='all']")
        page.wait_for_timeout(150)
        page.click("#postBatchBar [data-pb='del']")
        wait_toast(page, "已删除")
        page.wait_for_function("!document.querySelector('.post-check')", timeout=6000)
        assert "冒烟测试动态" not in page.inner_text("#postList"), "批量删除后动态仍存在"
        page.click("#refreshPosts")
        wait_toast(page, "换一批动态")
        assert page.query_selector("#postList .post, #postList .post-card"), "动态换一批后为空"
        page.screenshot(path=os.path.join(SHOTS, "desktop_circle.png"), full_page=True)

        # ---------------- 我的：多计划 + 计划篇目 + 收藏批量 + 我的名言批量删 ----------------
        page.goto(BASE + "/?openid=" + OPENID + "#mine", wait_until="networkidle")
        page.wait_for_selector("#addPlan")
        # 我的页新顺序与改名（含「我的诗单」）
        titles = page.eval_on_selector_all(".mine-page .section-title h2", "els => els.map(e => e.textContent.trim())")
        expected_titles = ["近 7 天背诵", "我创建的诗单", "我创建的计划", "我获得的成就", "我收藏的诗文", "我收藏的诗句",
                           "我添加的诗文", "我收藏的名言", "我添加的名言", "我发布的动态", "我背诵的记录", "互动设置", "系统评测"]
        assert titles == expected_titles, "我的页板块顺序/名称异常：%s" % titles
        page_order = page.evaluate("() => { const t = (s) => document.querySelector('.mine-page').innerText.indexOf(s); return [t('我背诵的记录'), t('互动设置'), t('系统评测')]; }")
        assert page_order[0] < page_order[1] < page_order[2], "互动设置位置异常：%s" % page_order
        fold_keys = page.evaluate("() => Array.from(document.querySelectorAll('[data-fold]')).map(x => x.dataset.fold)")
        assert all(k in fold_keys for k in ("queue", "plan", "ach", "poem", "line", "custom", "quote", "myquote", "post", "records", "fx", "metrics")), fold_keys
        page.click("[data-fold='queue']")
        assert page.evaluate("() => document.getElementById('fold-queue').hidden === true"), "我创建的诗单不能收起"
        page.click("[data-fold='queue']")
        assert page.evaluate("() => document.getElementById('fold-queue').hidden === false"), "我创建的诗单不能展开"
        assert page.query_selector("#fold-fx #fxRailSwitch"), "互动设置缺少滑动轨迹开关"
        page.click("[data-fold='fx']")
        assert page.evaluate("() => document.getElementById('fold-fx').hidden === true"), "互动设置不能收起"
        page.click("[data-fold='fx']")
        assert page.evaluate("() => document.getElementById('fold-fx').hidden === false"), "互动设置不能展开"
        assert page.query_selector(".mine-page .act-foot"), "近 7 天背诵缺少底部小结"
        assert page.query_selector("#favBatchBar") and page.query_selector("#favRows .mine-fav-check"), "我收藏的诗文缺少批量自选"
        assert page.query_selector("[data-fold='custom']") and page.query_selector("[data-fold='post']"), "缺少我添加的诗文/我发布的动态板块"
        for name in ["冒烟计划甲", "冒烟计划乙"]:
            page.click("#addPlan")
            page.wait_for_selector("#planTitle")
            page.fill("#planTitle", name)
            page.fill("#planTarget", "3")
            page.click("#planSave")
            page.wait_for_function("document.getElementById('modal').hidden === true")
            page.wait_for_timeout(450)
        assert len(page.query_selector_all(".plan-card")) == 2, "应能创建多个背诵计划"
        cards = page.query_selector_all(".plan-card")
        cards[0].query_selector("[data-plan-add-poem]").click()
        page.wait_for_selector(".plan-poem-cand", timeout=6000)
        page.click("[data-cand-add]")
        wait_toast(page, "已加入计划")
        page.wait_for_timeout(350)
        close_btns = page.query_selector_all("#modalCard [data-close='1']")
        if close_btns:
            close_btns[-1].click()
        page.wait_for_function("document.getElementById('modal').hidden === true")
        page.wait_for_timeout(350)
        assert page.query_selector(".plan-poem-row"), "计划篇目未显示"
        assert "1 / 3 篇" in page.inner_text(".plan-card") or "已完成 0 / 1 篇" in page.inner_text(".plan-card") or "0 / 1 篇" in page.inner_text(".plan-card"), "计划篇数统计未更新：" + page.inner_text(".plan-card")[:120]
        # 收藏批量加入/移除计划、取消收藏
        page.wait_for_selector("#favRows .mine-fav-check", timeout=5000)
        page.check("#favRows .mine-fav-check")
        page.wait_for_timeout(150)
        page.click("#favBatchBar [data-favb='plan']")
        page.wait_for_selector(".plan-pick-row")
        page.click(".plan-pick-row")
        wait_toast(page, "已加入计划")
        page.wait_for_timeout(400)
        page.check("#favRows .mine-fav-check")
        page.click("#favBatchBar [data-favb='unplan']")
        page.wait_for_selector(".plan-pick-row")
        page.click(".plan-pick-row")
        wait_toast(page, "移除")
        page.wait_for_timeout(400)
        page.check("#favRows .mine-fav-check")
        page.click("#favBatchBar [data-favb='unfav']")
        wait_toast(page, "取消")
        page.wait_for_timeout(400)
        # 我的名言批量删除
        page.wait_for_selector("#myQuoteRows .my-quote-row", timeout=5000)
        assert len(page.query_selector_all("#myQuoteRows .my-quote-row")) >= 2, "我的名言未展示两条"
        page.click("#myQuoteBar [data-mq-act='all']")
        page.click("#myQuoteBar [data-mq-act='del']")
        wait_toast(page, "已删除")
        page.wait_for_function("!document.querySelector('#myQuoteRows .my-quote-row')", timeout=6000)
        # 成就勋章 / 系统评测 / 最近背诵：可收起展开；最近背诵可自选批量删除
        page.wait_for_selector("[data-fold='records']", timeout=8000)
        fold_keys = page.evaluate("() => Array.from(document.querySelectorAll('[data-fold]')).map(x => x.dataset.fold)")
        assert all(k in fold_keys for k in ("plan", "ach", "metrics", "records")), fold_keys
        for key in ("plan", "ach", "metrics", "records"):
            btn = page.locator("[data-fold='%s']" % key)
            btn.click()
            assert page.evaluate("document.getElementById('fold-%s').hidden === true" % key), key + " 未收起"
            btn.click()
            assert page.evaluate("document.getElementById('fold-%s').hidden === false" % key), key + " 未展开"
        page.wait_for_selector("#recRows .record", timeout=5000)
        rec_n = len(page.query_selector_all("#recRows .record"))
        assert rec_n >= 2, "最近背诵记录不足：%d" % rec_n
        page.check("#recRows .rec-check >> nth=0")
        page.wait_for_timeout(150)
        assert "已选 1 条" in page.inner_text("#recSelCount"), page.inner_text("#recSelCount")
        page.click("#recBatchBar [data-recb='del']")
        page.wait_for_selector("#doRecDel", timeout=4000)
        page.click("#doRecDel")
        page.wait_for_function("document.getElementById('modal').hidden === true", timeout=5000)
        page.wait_for_timeout(500)
        assert len(page.query_selector_all("#recRows .record")) == rec_n - 1, "批量删除所选记录后数量不对"
        page.screenshot(path=os.path.join(SHOTS, "desktop_mine.png"), full_page=True)

        # 问答页：界面文案中性、提问滚动后左侧栏固定不滚走
        page.set_viewport_size({"width": 1280, "height": 720})
        page.goto(BASE + "/?openid=" + OPENID + "#qa", wait_until="networkidle")
        page.wait_for_selector("#qaInput")
        qa_text = page.inner_text(".qa-wrap")
        assert not OLD_LABEL_RE.search(qa_text), "问答页仍出现禁用标识：" + qa_text[:200]
        page.fill("#qaInput", "《静夜思》表达了什么情感")
        page.click("#qaSend")
        page.wait_for_function("() => { const bs = document.querySelectorAll('.qa-msg.bot'); return bs.length >= 2 && Array.from(bs).some(b => b.innerText.indexOf('思乡') >= 0) && !document.getElementById('qaSend').disabled; }", timeout=15000)
        page.wait_for_timeout(350)
        qa_text2 = page.inner_text(".qa-wrap")
        assert not OLD_LABEL_RE.search(qa_text2), "问答回答气泡仍出现禁用标识：" + qa_text2[:300]
        layout = page.evaluate("""() => {
            const h = document.documentElement;
            if (h.scrollHeight <= h.clientHeight + 40) window.scrollTo(0, h.scrollHeight);
            const r = document.querySelector('.rail');
            const nav = document.querySelector('.rail-nav');
            const rr = r ? r.getBoundingClientRect() : null;
            const nr = nav ? nav.getBoundingClientRect() : null;
            return {scrollY: window.scrollY, max: h.scrollHeight - h.clientHeight,
                    railTop: rr ? rr.top : null, railBottom: rr ? rr.bottom : null,
                    navTop: nr ? nr.top : null, navBottom: nr ? nr.bottom : null,
                    railPos: r ? getComputedStyle(r).position : '', vh: window.innerHeight};
        }""")
        assert layout["railPos"] == "sticky", "左侧栏失去 sticky 定位：%s" % layout
        assert abs(layout["railTop"]) <= 1 and layout["navTop"] is not None and layout["navTop"] >= 0 and layout["navBottom"] <= layout["vh"] + 1, "滚动后左侧标签栏移出视线：%s" % layout
        page.screenshot(path=os.path.join(SHOTS, "desktop_qa_sticky.png"))

        # ---------------- 手机视口 ----------------
        mobile = ctx.new_page()
        mobile.set_viewport_size({"width": 390, "height": 844})
        mobile.on("dialog", lambda d: d.accept())
        mobile.on("console", lambda m: errors.append(m.text) if m.type == "error" else logs.append(m.text))
        mobile.on("pageerror", lambda e: errors.append(str(e)))
        mobile.goto(BASE + "/?openid=" + OPENID + "#recite/1", wait_until="networkidle")
        mobile.wait_for_selector(".poem-title")
        assert mobile.query_selector(".tabbar")
        mv = mobile.evaluate("({iw: window.innerWidth, cw: document.documentElement.clientWidth, sw: document.documentElement.scrollWidth})")
        assert mv["iw"] == 390 and mv["sw"] <= mv["cw"] + 1, "移动端页面存在横向溢出，浏览器会缩小页面：%s" % mv
        mobile.click("#hideBtn")
        mobile.wait_for_selector("#hideDrop.open")
        hb = mobile.evaluate("""() => {
            const r = document.querySelector('#hideDrop .tool-menu').getBoundingClientRect();
            return {left: r.left, right: r.right, top: r.top, bottom: r.bottom, vw: window.innerWidth, vh: window.innerHeight};
        }""")
        assert hb["left"] >= 0 and hb["right"] <= hb["vw"] and hb["bottom"] <= hb["vh"], "移动端隐藏菜单超出视口：%s" % hb
        mobile.click("#hideBtn")
        mobile.wait_for_timeout(200)
        mobile.screenshot(path=os.path.join(SHOTS, "mobile_recite.png"), full_page=True)
        mobile.goto(BASE + "/?openid=" + OPENID + "#library", wait_until="networkidle")
        mobile.wait_for_selector("#libRows .row")
        mobile.screenshot(path=os.path.join(SHOTS, "mobile_library.png"))
        mobile.goto(BASE + "/?openid=" + OPENID + "#qa", wait_until="networkidle")
        mobile.wait_for_selector("#qaSuggest .suggest-chip")
        assert not OLD_LABEL_RE.search(mobile.inner_text(".qa-wrap")), "移动端问答页仍出现禁用标识"
        mobile.screenshot(path=os.path.join(SHOTS, "mobile_qa.png"))

        # 手机触摸：手指按住/滑动就显示拖尾，并检查页面缩放视口
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
        mpage = mctx.new_page()
        mpage.on("pageerror", lambda e: errors.append(str(e)))
        mpage.goto(BASE + "/?openid=" + OPENID + "#recite/1", wait_until="networkidle")
        mpage.wait_for_selector(".poem-title")
        tv = mpage.evaluate("({iw: window.innerWidth, cw: document.documentElement.clientWidth, sw: document.documentElement.scrollWidth})")
        assert tv["iw"] == 390 and tv["sw"] <= tv["cw"] + 1, "手机触摸视口宽度异常：%s" % tv
        cdp = mctx.new_cdp_session(mpage)
        cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": 120, "y": 320, "radiusX": 2, "radiusY": 2, "force": 1}]})
        mpage.wait_for_timeout(140)
        assert mpage.evaluate("() => document.getElementById('fxTrail').toDataURL().length") > 3000, "手指触摸屏幕没有显示滑动轨迹"
        for i in range(7):
            cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": 120 + i * 18, "y": 320 + i * 10, "radiusX": 2, "radiusY": 2, "force": 1}]})
            mpage.wait_for_timeout(16)
        assert mpage.evaluate("() => document.getElementById('fxTrail').toDataURL().length") > 3000, "手指滑动时拖尾轨迹消失"
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        mctx.close()
        browser.close()

    cleanup(OPENID)
    print("网页冒烟测试通过；控制台错误：%d" % len(errors))
    for e in errors[:10]:
        print("  !", e)
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())