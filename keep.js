// One file, kept in step with the disk. The app and the VS Code extension both use it; the page never holds text this does not know.
//
//   page -> here:  typed({ text, version, count })   save()   choose("mine" | "theirs")
//   here -> page, through tell():  { text, version } a text to show   { saved: count }   { clash: "changed" | "gone" } a question   { gone: true }   { trouble: words }

"use strict";
const fs = require("fs"), path = require("path"), { fileURLToPath, pathToFileURL } = require("url");

/** Exactly what the file holds; null when there is no such file. */
function read(file) {
  let bytes;
  try { bytes = fs.readFileSync(file); } catch (error) { if (error.code === "ENOENT") return null; throw error; }
  try { return new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(bytes); } catch { throw new Error("It is not UTF-8 text: saving it would damage it."); }
}

/** Written aside, then renamed over the file: nobody ever reads half of it. */
function write(file, raw) {
  const aside = path.join(path.dirname(file), `.${path.basename(file)}.${process.pid}.levelmd`), mode = fs.statSync(file, { throwIfNoEntry: false })?.mode;
  try {
    fs.writeFileSync(aside, raw, { flag: "wx", flush: true });
    if (mode !== undefined) fs.chmodSync(aside, mode);
    fs.renameSync(aside, file);
  } catch (error) { if (error.code !== "EEXIST") fs.rmSync(aside, { force: true }); throw error; }
}

const plain = (raw) => raw.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n"); // as the page has it: no byte-order mark, no Windows line ends
const formOf = (raw) => ({ bom: raw.startsWith("\uFEFF") ? "\uFEFF" : "", eol: raw.includes("\r\n") ? "\r\n" : "\n" }); // what is put back when saving

exports.keep = function keep(file, tell) {
  let base = read(file);                 // what the file held when the page's text was made from it; null: it was gone
  if (base === null) throw new Error("There is no such file.");
  let form = formOf(base), last = 0, version = 0; // version: which of the texts shown is the file's; the page says which one it typed in
  let mine = null, saved = 0, late = null, asked = null; // mine: what was typed and is not in the file; asked: the question that waits for an answer

  const show = (raw) => { base = raw; form = formOf(raw); version = ++last; tell({ text: plain(raw), version }); };
  const ask = (why) => { asked = why; tell({ clash: why }); return false; };
  const trouble = (error) => { tell({ trouble: error.message }); return false; };

  function save() {                      // true: nothing is left to save
    clearTimeout(late);
    if (!mine) return true;
    if (asked) return false;
    if (mine.version !== version) return ask("changed"); // typed in a text that was no longer the file's
    try {
      const now = read(file), raw = form.bom + mine.text.replaceAll("\n", form.eol);
      if (now !== base && now !== raw) return ask(now === null ? "gone" : "changed");
      if (now !== null && plain(now) === mine.text) base = now;
      else { write(file, raw); base = raw; }
    } catch (error) { late = setTimeout(save, 3000); return trouble(error); }
    saved = mine.count; mine = null; tell({ saved });
    return true;
  }
  function look() {                      // someone touched the file
    if (mine) return;                    // saving will see it
    try {
      const now = read(file);
      if (now === null) tell({ gone: true });
      else if (now !== base) show(now);
      else tell({ saved });
    } catch (error) { trouble(error); }
  }
  fs.watchFile(file, { interval: 500 }, look);

  return {
    save,
    start() {                            // a page is there, or there again: it gets the text
      saved = 0;
      if (mine) mine.count = 0;
      if (!save()) { tell({ text: mine.text, version: mine.version }); if (asked) tell({ clash: asked }); return; }
      try { show(read(file) ?? base); } catch (error) { trouble(error); }
    },
    typed(what) { mine = what; clearTimeout(late); late = setTimeout(save, 600); },
    choose(whose) {
      asked = null;
      try {
        const now = read(file);
        if (whose === "theirs" && now !== null) { saved = mine?.count ?? saved; mine = null; show(now); }
        else if (mine) { base = now; version = mine.version; save(); }
      } catch (error) { trouble(error); }
    },
    close() { clearTimeout(late); fs.unwatchFile(file, look); },
  };
};

/** What a link in a file leads to: { web: address }, { file: path } for another Markdown file, or null. */
exports.linked = function linked(file, href) {
  if (/^(https?|mailto):/i.test(href)) return { web: href };
  try {
    const to = new URL(href, pathToFileURL(file));
    return to.protocol === "file:" && !to.host && /\.(md|markdown)$/i.test(to.pathname) ? { file: fileURLToPath(to) } : null;
  } catch { return null; }
};
