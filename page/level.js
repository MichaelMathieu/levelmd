// Markdown as a page, and the two sides kept level: each paragraph, list item and table row beside its own text.

import { Marked } from "./vendor/marked.esm.js";

const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const lines = (s) => s.split("\n").length - 1;

/** `text`: the CodeMirror; `source`, `page`: the two sides; `both`: what scrolls. `picture(href)`: its address, or null; `goes(href)`: whether a click on that link leads somewhere. */
export function sides({ text, source, page, both, picture, goes }) {
  const md = new Marked({ gfm: true, renderer: {
    html: ({ text: raw }) => (/^<\/?(br|kbd|sub|sup|del)\s*\/?>$/.test(raw.trim()) ? raw : /^<!--/.test(raw.trim()) ? "" : esc(raw)), // files come from many hands: no HTML of theirs runs here
    image({ href, text: alt }) { const src = picture(href); return src === null ? `[${esc(alt || href)}]` : `<img alt="${esc(alt)}" src="${esc(src)}">`; },
    link({ href, tokens }) { return `<a title="${esc(href)}"${goes(href) ? ` href="#" data-to="${esc(href)}"` : ""}>${this.parser.parseInline(tokens)}</a>`; },
  } });
  const drawn = (token) => md.parser([token]).replace(/\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\]/, "<b>$1</b><br>");

  // One block per piece of the text: {raw, element, marks}. A mark stands level with a line: {line, element, right, left}, its line counted from the
  // block's first; `right` is the padding put above it in the page, `left` the gap put above its line in the text. What did not change is kept, gaps
  // and all: drawing 3000 lines again at each key took seconds.
  let blocks = [], pairs = [], links = "";
  function drawnBlock(token) {
    const element = document.createElement("div"), blank = lines(token.raw.match(/^\s*\n/)?.[0] ?? ""), marks = [];
    const mark = (line, of) => marks.push({ line, element: of, right: 0, left: null });
    element.className = "block";
    element.innerHTML = drawn(token);
    if (element.childNodes.length) {
      mark(blank, element);
      if (token.type === "list") { let at = 0; token.items.forEach((item, i) => { const li = element.firstElementChild?.children[i]; if (i && li) mark(at, li); at += lines(item.raw) + (item.raw.endsWith("\n") ? 0 : 1); }); }
      if (token.type === "table") element.querySelectorAll("tr").forEach((row, i) => { if (i) mark(blank + i + 1, row); });
    }
    return { raw: token.raw, element, marks };
  }
  function render(afresh) {
    const tokens = md.lexer(text.getValue()), refs = JSON.stringify(tokens.links);
    if (refs !== links) { links = refs; afresh = true; } // a [name]: address changed: any block may use it
    let head = 0, tail = 0;
    if (!afresh) {
      const most = Math.min(tokens.length, blocks.length);
      while (head < most && tokens[head].raw === blocks[head].raw) head++;
      while (tail < most - head && tokens.at(-1 - tail).raw === blocks.at(-1 - tail).raw) tail++;
    }
    const old = blocks.slice(head, blocks.length - tail), fresh = tokens.slice(head, tokens.length - tail).map(drawnBlock), after = blocks[blocks.length - tail]?.element ?? null;
    text.operation(() => { for (const { marks } of old) for (const mark of marks) mark.left?.clear(); });
    for (const { element } of old) element.remove();
    const added = document.createDocumentFragment();
    added.append(...fresh.map(({ element }) => element));
    page.insertBefore(added, after);
    blocks = [...blocks.slice(0, head), ...fresh, ...blocks.slice(blocks.length - tail)];
    pairs = [];
    let line = 0;
    for (const { raw, marks } of blocks) { for (const mark of marks) pairs.push({ line: line + mark.line, element: mark.element, mark }); line += lines(raw); }
  }

  const written = () => source.querySelectorAll("pre.CodeMirror-line"); // the text's lines, as they stand on the screen
  function gap(line, mark, height) { // its height is told to CodeMirror, which would otherwise measure the page for each one
    mark.left?.clear();
    mark.left = null;
    if (!height) return;
    const node = document.createElement("div");
    node.style.height = `${height}px`;
    mark.left = text.addLineWidget(line, node, { above: true, height, tall: height });
  }
  const stand = ({ element, mark }) => element.getBoundingClientRect().top + mark.right + inside(element); // the height of its text on the screen, without what was added
  function level() {
    if (view !== "both") return; // a side alone has nothing to be level with
    const cursor = text.getCursor().line, seen = () => written()[cursor]?.getBoundingClientRect().top ?? 0, was = seen(), typing = text.hasFocus();
    text.operation(() => { for (const { line, mark } of pairs) if (mark.left && mark.left.line !== text.getLineHandle(line)) gap(line, mark, 0); }); // its line was replaced by another
    for (let look = 0; look < 4; look++) { // what is added is not exactly what moves (the browser rounds): one looks again
      const rows = written(), tops = pairs.map((pair) => stand(pair) - (rows[pair.line]?.getBoundingClientRect().top ?? 0));
      let ahead = 0, changed = false; // how much lower the page's side is by what was just added above, less the text's
      text.operation(() => pairs.forEach(({ line, element, mark }, i) => {
        const apart = Math.round(tops[i] + ahead);
        if (!apart) return;
        changed = true; ahead -= apart;
        const left = mark.left?.tall ?? 0, back = Math.min(apart > 0 ? mark.right : left, Math.abs(apart)), more = Math.abs(apart) - back; // first take away what is too much on the other side
        const right = mark.right + (apart > 0 ? -back : more), wanted = left + (apart > 0 ? more : -back);
        if (right !== mark.right) { mark.right = right; pad(element, right); }
        if (wanted !== left) gap(line, mark, wanted);
      }));
      if (!changed) break;
    }
    if (typing) both.scrollTop += seen() - was; // the line one is writing does not move
  }
  function pad(element, by) { for (const e of element.tagName === "TR" ? element.children : [element]) e.style.paddingTop = by ? `${by + (element.tagName === "TR" ? 5 : 0)}px` : ""; }
  const inside = (element) => (element.className === "block" ? parseFloat(getComputedStyle(element.firstElementChild ?? element).marginTop) || 0 : 0); // a title's own space stays above it

  // Both sides, or one alone.
  let view = "both"; // or "text", or "page"
  function stands() { // [line, its height on the screen], on a side that shows
    const box = (view === "page" ? page : source).getBoundingClientRect();
    return [[0, box.top], ...(view === "page" ? pairs.map((pair) => [pair.line, stand(pair)]) : Array.from(written(), (row, line) => [line, row.getBoundingClientRect().top])), [text.lineCount(), box.bottom]];
  }
  function read(list, from, what) { // from a line (0) its height, or from a height (1) its line; between two of them, in proportion
    const past = list.findIndex((one) => one[from] > what), i = past < 0 ? list.length - 1 : Math.max(past, 1), a = list[i - 1], b = list[i], to = 1 - from;
    return a[to] + ((what - a[from]) * (b[to] - a[to])) / (b[from] - a[from] || 1);
  }
  /** Remembers what one sees: the line being written, then those in view from the top. What it gives puts the first of them that is still there back at its height, after a change. */
  function hold() {
    const { top, bottom } = both.getBoundingClientRect(), list = stands(), writing = view !== "page" && text.hasFocus() ? [list[text.getCursor().line + 1]] : [];
    const seen = [...writing, ...list.slice(1, -1)].filter(([, height]) => height >= top && height < bottom);
    if (!seen.length) seen.push([Math.max(0, read(list, 1, top)), top]); // one long paragraph fills the view
    const held = seen.map(([at, height]) => { const line = Math.min(Math.floor(at), text.lineCount() - 1); return { handle: text.getLineHandle(line), past: at - line, height }; });
    return () => { const one = held.find(({ handle }) => text.getLineNumber(handle) !== null); if (one) both.scrollTop += read(stands(), 0, text.getLineNumber(one.handle) + one.past) - one.height; };
  }
  function look(which) {
    if (which === view) return;
    render(); // with what was just typed
    const stay = hold();
    text.operation(() => { for (const { line, element, mark } of pairs) { gap(line, mark, 0); if (mark.right) { mark.right = 0; pad(element, 0); } } });
    both.dataset.view = view = which;
    if (view !== "page") text.refresh(); // its lines are wider or narrower; and CodeMirror draws none while it is hidden
    level();
    stay();
  }

  let drawing = 0;
  const now = (afresh = false) => { render(afresh); level(); };
  const soon = () => { if (!drawing) drawing = requestAnimationFrame(() => { drawing = 0; now(); }); };
  new ResizeObserver(() => { if (!drawing) level(); }).observe(both);
  page.addEventListener("load", () => { if (!drawing) level(); }, true); // a picture has come: it takes its height
  page.addEventListener("error", ({ target }) => { if (target.tagName === "IMG") { target.replaceWith(`[${target.alt || "no picture"}]`); if (!drawing) level(); } }, true); // or there is none: its words do
  return { now, soon, hold, look, get view() { return view; }, get pairs() { return pairs; } };
}
