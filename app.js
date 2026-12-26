// The page: which file the link asks for, and that file kept in step with the disk.
// A link is  #folder/path/to/file.md  : `folder` is the name of a folder allowed once, by hand, in this browser.

import * as files from "./files.js";
import { sides } from "./level.js";

const $ = (id) => document.getElementById(id), both = $("both");
const hash = (parts) => "#" + parts.map(encodeURIComponent).join("/");
const make = (tag, props = {}, ...children) => { const e = Object.assign(document.createElement(tag), props); e.append(...children); return e; };
const button = (words, onclick) => make("button", { textContent: words, onclick });
const tell = (words) => { $("saved").textContent = words; };

let where = null;                // the open file's place, [folder, ...path]; null: a file opened by itself, or none
try { const parts = location.hash.slice(1).split("#")[0].split("/").filter(Boolean).map(decodeURIComponent); if (parts.length > 1) where = parts; } catch { /* not a link of ours */ }
let root = null, handle = null;

// ---- before a file is open

function start(...children) { $("start").replaceChildren(...children); $("start").hidden = false; both.hidden = true; }
const wrong = (words) => make("p", { className: "wrong", textContent: words });
const tried = (action) => async () => { try { await action(); } catch (error) { if (error.name !== "AbortError") $("start").append(wrong(error.message)); } }; // AbortError: the person closed the window

async function home() {
  const names = await files.names();
  start(
    make("h1", { textContent: "levelmd" }),
    make("p", { textContent: "Edits Markdown files on your disk. They stay on this computer." }),
    make("p", {}, button("Open a file", tried(async () => { handle = await files.chooseFile(); await open(); })), " ", button("Add a folder", tried(async () => { const dir = await files.chooseFolder(); await files.keep(await files.freeName(dir), dir); await home(); }))),
    make("h3", { textContent: "Folders that links can open" }),
    names.length ? make("ul", {}, ...names.map((name) => make("li", {}, make("code", { textContent: `${location.origin}${location.pathname}${hash([name])}/…` }), button("Forget", tried(async () => { await files.forget(name); await home(); })))))
      : make("p", { textContent: "None yet. Add one, and a link to any Markdown file in it opens here." }),
  );
}

async function follow() {        // the link's file
  const [name, ...path] = where;
  root = await files.folder(name);
  const title = make("h1", { textContent: path.at(-1) }), place = make("p", {}, "This link opens ", make("code", { textContent: path.join("/") }), " in the folder ", make("b", { textContent: name }), ".");
  if (!root) return start(title, place, make("p", { textContent: "Show the browser where that folder is, once. If it then offers “Allow on every visit”, links to it open by themselves." }),
    button(`Choose the folder “${name}”`, tried(async () => {
      const dir = await files.chooseFolder();
      try { await files.find(dir, path); } catch { throw new Error(`“${dir.name}” has no ${path.join("/")}: is it the right folder?`); }
      await files.keep(name, dir);
      await follow();
    })));
  if (!await files.allowed(root)) return start(title, place, button("Allow", tried(async () => { if (await files.ask(root)) await follow(); })));
  try { handle = await files.find(root, path); } catch { return start(title, place, wrong("There is no such file."), make("a", { href: "#", textContent: "All folders" })); }
  await open();
}

// ---- the two sides

// "textarea": with "contenteditable", an accent from dictation or the accent menu is lost when a key follows within 80 ms (seen 2026-12-26)
const text = CodeMirror($("source"), { lineWrapping: true, viewportMargin: Infinity, inputStyle: "textarea", tabSize: 2, extraKeys: { "Cmd-S": () => save(), "Ctrl-S": () => save() } });

function beside(href) {          // the place of what a file of a folder points at, or null
  if (!where || href.startsWith("#")) return null;
  try { const url = new URL(href, "http://folder/" + where.slice(1).map(encodeURIComponent).join("/")); return url.host === "folder" ? url.pathname.split("/").filter(Boolean).map(decodeURIComponent) : null; } catch { return null; }
}
const pictures = new Map();      // path -> its address in this page; "" while it is read, null when it is not there
function picture(href) {
  const path = beside(href), key = path?.join("/");
  if (!key) return null;
  if (!pictures.has(key)) {
    pictures.set(key, "");
    files.find(root, path).then((file) => file.getFile()).then((file) => (file.type.startsWith("image/") ? URL.createObjectURL(file) : null)).catch(() => null).then((src) => { pictures.set(key, src); shown.now(true); });
  }
  return pictures.get(key) || null;
}
const link = (href) => { const path = beside(href); return path && /\.(md|markdown)$/i.test(path.at(-1) ?? "") ? hash([where[0], ...path]) : null; };
const shown = sides({ text, source: $("source"), page: $("page"), both, picture, link });

// ---- with the disk

let base = null, dirty = false, late = 0, sending = false, theirs = null; // base: what the file held when this text was made from it; theirs: what it holds, when someone else changed it meanwhile
let form = { bom: "", eol: "\n" }; // what the text box does not keep
const plain = (raw) => raw.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
const raw = () => form.bom + text.getValue().replaceAll("\n", form.eol);

async function open() {
  let got;
  try { got = await files.read(handle); } catch (error) { if (error instanceof TypeError) throw new Error("This file is not UTF-8 text: it is not opened, so as not to damage it."); throw error; }
  $("path").textContent = where ? where.join("/") : handle.name; document.title = handle.name;
  $("start").hidden = true; both.hidden = false;
  take(got);
  text.clearHistory();
  setTimeout(look, 1000);
}
function take(got) {
  const at = text.listSelections(), top = both.scrollTop;
  base = got; dirty = false; theirs = null; $("clash").replaceChildren();
  form = { bom: got.startsWith("\uFEFF") ? "\uFEFF" : "", eol: got.includes("\r\n") ? "\r\n" : "\n" };
  if (text.getValue() !== plain(got)) { text.setValue(plain(got)); text.setSelections(at, 0, { scroll: false }); }
  shown.now(); both.scrollTop = top; tell("Saved");
}
function trouble(error) {
  if (error.name === "NotAllowedError") {
    tell("Not saved: the browser no longer lets this page in. Your text stays here");
    $("clash").replaceChildren(button("Allow", async () => { if (await files.ask(root ?? handle)) { $("clash").replaceChildren(); save(); } }));
  } else tell(error.name === "NotFoundError" ? "The file is gone from the disk. Your text stays here" : `Not saved: ${error.message} Your text stays here`);
}
async function look() {          // whether someone else changed the file
  const before = base;           // what was read before a save ended is out of date
  try {
    if (!dirty && !sending) {
      const got = await files.read(handle);
      if (base === before && !dirty && !sending) { if (got !== base) take(got); else tell("Saved"); }
    }
  } catch (error) { trouble(error); }
  setTimeout(look, 1000);
}
async function save() {
  clearTimeout(late); late = 0;
  if (sending || theirs !== null || !dirty) return;
  sending = true;
  const sent = raw();
  try {
    const other = await files.write(handle, sent, base);
    if (other === null || other === sent) { base = sent; dirty = raw() !== sent; if (!dirty) tell("Saved"); } else clash(other);
  } catch (error) { trouble(error); late = setTimeout(save, 3000); }
  sending = false;
  if (dirty && !late && theirs === null) late = setTimeout(save, 600);
}
function clash(other) {
  theirs = other; tell("Not saved");
  $("clash").replaceChildren("Someone changed the file meanwhile. ", button("Keep mine", () => { base = theirs; theirs = null; $("clash").replaceChildren(); save(); }), " ", button("Take theirs", () => take(theirs)));
}
text.on("change", (_, change) => {
  if (change.origin === "setValue") return;
  dirty = true; if (theirs === null) tell("…");
  clearTimeout(late); late = setTimeout(save, 600);
  shown.soon();
});
addEventListener("beforeunload", (event) => { if (dirty) event.preventDefault(); });
addEventListener("hashchange", async () => { await save(); location.reload(); }); // another link: a fresh page
$("home").onclick = async (event) => { event.preventDefault(); await save(); if (location.hash.length > 1) location.hash = ""; else location.reload(); };

globalThis.debug = { text, shown, get pairs() { return shown.pairs; } }; // for check/check.py
navigator.serviceWorker?.register("sw.js"); // works without a network
if (!globalThis.showDirectoryPicker) start(make("h1", { textContent: "levelmd" }), wrong("This browser does not let a page edit files on your disk. Open this link in Chrome, Edge or Chromium."));
else (where ? follow() : home()).catch((error) => start(make("h1", { textContent: "levelmd" }), wrong(error.message), make("a", { href: "#", textContent: "All folders" })));
