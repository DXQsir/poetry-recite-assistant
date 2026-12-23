const EMPTY = "　"; // 全角空格，保证空行不塌陷

/**
 * 把整篇正文拆成逐字 / 逐句结构，用于逐字注音、挖字、挖句、隐藏与逐句朗读。
 * 关键：py_chars 与 content 等长，换行位置在 py_chars 中占 1 位（null），
 * 所以每行结束要额外跳过 1 位，否则注音会整体错位一格。
 *
 * opts:
 *   pinyin         是否显示拼音
 *   blanks         挖字位置（plain 下标）
 *   sentenceBlanks 挖句下标（对应 poem.sentences[].index）
 *   hide           { pick: "para" | "sent", isHidden(key) } 隐藏模式
 */
function buildLines(poem, opts) {
  opts = opts || {};
  const showPinyin = !!opts.pinyin;
  const blankSet = opts.blanks || [];
  const sentenceBlankSet = opts.sentenceBlanks || [];
  const hide = opts.hide || null;
  const lines = String(poem.content || "").split("\n");
  const sentList = Array.isArray(poem.sentences) ? poem.sentences : [];
  let idx = 0;
  let nonEmpty = 0;

  return lines.map((line, li) => {
    const empty = !line.trim();
    // 后端 sentences 只按非空行计数，这里用 nonEmpty 对应后端 line 字段
    const lineNo = nonEmpty;
    if (!empty) nonEmpty++;

    const lineSents = empty ? [] : sentList.filter((s) => Number(s.line) === lineNo);
    const segments = [];
    if (empty) {
      // 空行也占一个换行位（非最后一行）
    } else if (lineSents.length) {
      let cursor = 0;
      lineSents.forEach((s) => {
        const text = String(s.text || "");
        const at = text ? line.indexOf(text, cursor) : -1;
        if (at >= 0) {
          if (at > cursor) segments.push({ index: -1, text: line.slice(cursor, at) });
          segments.push({ index: Number(s.index), text: text });
          cursor = at + text.length;
        } else {
          segments.push({ index: -1, text: text });
        }
      });
      if (cursor < line.length) segments.push({ index: -1, text: line.slice(cursor) });
      // 兜底：找不到任何原文片段时按整行渲染
      if (!segments.length) segments.push({ index: -1, text: line });
    } else {
      segments.push({ index: -1, text: line });
    }

    const sentences = [];
    const allChars = [];
    segments.forEach((seg) => {
      const chars = [];
      // 用 Array.from 按 Unicode 码点遍历，避免生僻字代理对被拆成两个 ? 并导致后续拼音错位
      const segChars = Array.from(seg.text || "");
      for (let i = 0; i < segChars.length; i++) {
        const ch = segChars[i];
        const pyRaw = poem.py_chars && poem.py_chars[idx] ? poem.py_chars[idx] : "";
        // py_show 由后端按“生僻字 / 多音字”计算：只给较难的字标拼音，常用字不标
        const needPy = !poem.py_show || !!poem.py_show[idx];
        const c = {
          idx: idx,
          ch: ch,
          py: showPinyin && needPy ? pyRaw : "",
          blank: blankSet.indexOf(idx) >= 0
        };
        chars.push(c);
        allChars.push(c);
        idx++;
      }
      const sidx = seg.index;
      const hidden = !!(hide && hide.pick === "sent" && sidx >= 0 && hide.isHidden("s" + sidx));
      const blank = sidx >= 0 && sentenceBlankSet.indexOf(sidx) >= 0;
      sentences.push({
        index: sidx,
        ansKey: sidx >= 0 ? "s" + sidx : "",
        key: "seg" + sentences.length,
        text: seg.text,
        chars: chars,
        hidden: hidden,
        blank: blank
      });
    });

    if (li < lines.length - 1) idx++; // 跳过换行占位
    const trans = (poem.lines && poem.lines[li] && poem.lines[li].trans) || "";
    const paraHidden = !!(hide && hide.pick === "para" && hide.isHidden("p" + li));
    return {
      no: li,
      text: line,
      chars: allChars,
      sentences: sentences,
      trans: trans,
      empty: empty,
      hidden: paraHidden
    };
  });
}

function fmtTime(sec) {
  const s = Math.max(0, Math.round(sec || 0));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return m ? m + " 分 " + r + " 秒" : r + " 秒";
}

const MODE_NAME = { voice: "背诵", text: "默写", blank: "挖空填空" };

function modeName(mode) {
  return MODE_NAME[mode] || "背诵";
}

function star(score) {
  if (score >= 95) return "★★★★★";
  if (score >= 85) return "★★★★";
  if (score >= 70) return "★★★";
  if (score >= 55) return "★★";
  return "★";
}

module.exports = { buildLines, fmtTime, modeName, star, EMPTY };