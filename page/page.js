// The page: one file's text and what it makes, side by side. The program around it keeps the file (keep.js); they talk through `host`.

import { sides } from "./level.js";

const $ = (id) => document.getElementById(id), both = $("both");
const tell = (words) => { $("saved").textContent = words; };
const host = globalThis.host ?? inVSCode(); // the app gives one
function inVSCode() { const api = acquireVsCodeApi(); return { send: (what) => api.postMessage(what), on: (hear) => addEventListener("message", (event) => hear(event.data)) }; }

// ---- the two sides

// "textarea": with "contenteditable", an accent from dictation or the accent menu is lost when a key follows within 80 ms (seen 2026-12-26)
const text = CodeMirror($("source"), { lineWrapping: true, viewportMargin: Infinity, inputStyle: "textarea", tabSize: 2 });
let folder = null;               // the address of the file's folder: pictures are looked for from there
function picture(href) { try { return /^(https?:|\/\/)/i.test(href) ? null : new URL(href, folder).href; } catch { return null; } }
const goes = (href) => /^(https?|mailto):/i.test(href) || /^[^:#?]+\.(md|markdown)([#?].*)?$/i.test(href);
const shown = sides({ text, source: $("source"), page: $("page"), both, picture, goes });
$("page").addEventListener("click", (event) => { const a = event.target.closest("a"); if (!a) return; event.preventDefault(); if (a.dataset.to) host.send({ open: a.dataset.to }); });

// ---- with the file

let version = 0, typed = 0, saved = 0; // the text this one was made from; how many changes were typed, and how many of them are in the file
text.on("change", (_, change) => {
  if (change.origin === "theirs") return;
  typed++; if (!$("clash").firstChild) tell("…");
  host.send({ typed: { text: text.getValue(), version, count: typed } });
  shown.soon();
});
/** The file's text. Only what differs is put in: the cursor, and what is on the screen, stay where they are. */
function take(got) {
  const first = !version, stay = shown.hold();
  const old = text.getValue(), now = got.text, most = Math.min(old.length, now.length);
  let head = 0, tail = 0;
  while (head < most && old[head] === now[head]) head++;
  while (tail < most - head && old[old.length - 1 - tail] === now[now.length - 1 - tail]) tail++;
  if (old !== now) text.replaceRange(now.slice(head, now.length - tail), text.posFromIndex(head), text.posFromIndex(old.length - tail), "theirs");
  if (first) { text.clearHistory(); text.setCursor(0, 0); }
  version = got.version; $("clash").replaceChildren(); tell("Saved");
  shown.now();
  if (!first) stay();
}
const button = (words, onclick) => Object.assign(document.createElement("button"), { textContent: words, onclick });
function ask(why) {
  const keep = (words) => button(words, () => { $("clash").replaceChildren(); host.send({ choose: "mine" }); }), leave = button("Take theirs", () => { saved = typed; host.send({ choose: "theirs" }); });
  tell("Not saved");
  $("clash").replaceChildren(...(why === "gone" ? ["The file is gone from the disk. ", keep("Write it again")] : ["Someone changed the file meanwhile. ", keep("Keep mine"), " ", leave]));
}
host.on((got) => {
  if (got.path) { $("path").firstChild.textContent = got.path; document.title = got.path.split(/[\\/]/).at(-1); folder = got.folder; }
  if (got.text !== undefined && typed <= saved) take(got); // else both changed it: the question comes when saving
  if (got.saved !== undefined) { saved = Math.max(saved, got.saved); if (typed <= saved) tell("Saved"); }
  if (got.clash) ask(got.clash);
  if (got.gone) tell("The file is gone from the disk. Your text stays here");
  if (got.trouble) tell(`Not saved: ${got.trouble} Your text stays here`);
  if (got.do) commands[got.do]();
});

// ---- both sides, or one alone

let back = null;                 // where to go back once the search is over
function look(view) {
  back = null;
  shown.look(view);
  for (const one of $("views").children) one.setAttribute("aria-pressed", one.dataset.view === view);
  if (view === "page") both.focus(); // the keys scroll it
}
$("views").addEventListener("mousedown", (event) => event.preventDefault()); // one goes on writing
$("views").addEventListener("click", ({ target }) => { if (target.dataset.view) look(target.dataset.view); });

// ---- find, and the keys

const find = $("find");
function seek(step) {            // 0: from the cursor, 1: the next one, -1: the one before
  if (shown.view === "page") { look("both"); back = "page"; } // it looks in the text
  const found = find.value ? [...text.getValue().matchAll(new RegExp(find.value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "gi"))].map((one) => one.index) : [];
  const here = text.indexFromPos(text.getCursor("from")), i = step < 0 ? found.findLastIndex((at) => at < here) : found.findIndex((at) => at > here || (!step && at === here));
  const which = i >= 0 ? i : step < 0 ? found.length - 1 : 0; // past the end: from the other one
  $("count").textContent = found.length ? `${which + 1} of ${found.length}` : find.value ? "not found" : "";
  if (!found.length) return;
  const from = text.posFromIndex(found[which]), view = both.getBoundingClientRect();
  text.setSelection(from, text.posFromIndex(found[which] + find.value.length), { scroll: false });
  const y = text.charCoords(from, "window").top;
  if (y < view.top + 40 || y > view.bottom - 60) both.scrollTop += y - view.top - view.height / 3;
}
const shut = () => { $("seek").hidden = true; text.focus(); if (back) look(back); };
const commands = {
  undo: () => text.undo(), redo: () => text.redo(), selectAll: () => { if (shown.view === "page") getSelection().selectAllChildren($("page")); else { text.focus(); text.execCommand("selectAll"); } },
  find: () => { $("seek").hidden = false; find.focus(); find.select(); seek(0); }, next: () => seek(1), previous: () => seek(-1),
  save: () => host.send({ save: true }),
  text: () => look("text"), both: () => look("both"), page: () => look("page"),
};
find.addEventListener("input", () => seek(0));
find.addEventListener("keydown", (event) => { if (event.key === "Enter") { event.preventDefault(); seek(event.shiftKey ? -1 : 1); } if (event.key === "Escape") { event.preventDefault(); shut(); } });
document.addEventListener("keydown", (event) => { // what CodeMirror left
  const key = event.key.toLowerCase(), does = (event.metaKey || event.ctrlKey) && !event.altKey && !event.defaultPrevented && { f: "find", g: event.shiftKey ? "previous" : "next", s: "save" }[key];
  if (does) { event.preventDefault(); commands[does](); }
  if (event.defaultPrevented) event.stopPropagation(); // VS Code would do it a second time
});

globalThis.debug = { text, shown, commands, get pairs() { return shown.pairs; } }; // for the checks
host.send({ ready: true });
