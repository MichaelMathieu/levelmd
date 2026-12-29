"""levelmd's app as it is built, driven on made-up files, with nothing on the screen:  pixi run check [FOLDER for a picture of it]

Its parts run at the same time, each with an app of its own. Not covered, as they show on the screen: the menu, the windows that ask for a file.
"""

import concurrent.futures
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import time

from playwright.sync_api import Error, Page, sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "build/levelmd.app/Contents/MacOS/levelmd"
SAMPLE = """# A made-up page

A paragraph long enough to wrap on both sides, so that the two of them do not have the same height by chance: one is in a narrow fixed font, the other is not.

![a square](../images/square.svg)

> [!NOTE]
> A note, `with code`.

- one
- two, **bold**
  - nested
- three

| a | b |
|---|---|
| 1 | a cell with a good deal of text in it, to be more than one line high on the page, or so one hopes |
| 2 | <kbd>x</kbd> <script>globalThis.hacked = 1</script> <img src=x onerror="globalThis.hacked=1"> |

## Part two

See [the other](other.md#part), [the web](https://example.com) and [a trap](javascript:alert(1)). ![not there](none.png) ![web](https://example.com/x.png)

```js
const a = 1;
```

The end.
"""
SQUARE = '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="90"><rect width="120" height="90" fill="teal"/></svg>'
FORGET = "/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister"
# How far apart the text of each paragraph, item or row and its place on the page are, in pixels of height.
LEVEL = """() => Math.max(...debug.pairs.map(({ line, element }) => { const cell = element.tagName === 'TR' ? element.children[0] : element, pad = parseFloat(getComputedStyle(cell).paddingTop) - (cell === element ? 0 : 5);
  const own = element.className === 'block' ? parseFloat(getComputedStyle(element.firstElementChild ?? element).marginTop) : 0;
  return Math.abs(document.querySelectorAll('#source pre.CodeMirror-line')[line].getBoundingClientRect().top - element.getBoundingClientRect().top - own - pad); }))"""
# One edit at random, the same for the same seed: words, new blocks, lines taken out or moved, undo, a narrower window.
FUZZ = """async (seed) => { let n = seed * 7919 + 13; const any = (most) => { n = (n * 1103515245 + 12345) % 2147483648; return Math.floor(n / 65536) % most; }, t = debug.text;
  const at = () => { const line = any(t.lineCount()); return { line, ch: any(t.getLine(line).length + 1) }; }, whole = (line) => ({ line, ch: 0 }), a = any(t.lineCount()), b = Math.min(t.lineCount() - 1, a + any(6));
  const bits = ['x', 'some words ', '\\n', '\\n\\n', '\\n\\n- a\\n- b\\n\\n', '\\n\\n| a | b |\\n|---|---|\\n| 1 | 2 |\\n\\n', '```\\n', '\\n[web]: https://example.com\\n'];
  [() => t.replaceRange(bits[any(bits.length)], at(), undefined, '+input'), () => t.replaceRange('', whole(a), whole(b), '+delete'), () => { const cut = t.getRange(whole(a), whole(b)); t.operation(() => { t.replaceRange('', whole(a), whole(b), '+x'); t.replaceRange(cut, whole(any(t.lineCount())), undefined, '+x'); }); },
   () => t.undo(), () => { document.body.style.width = 900 + any(600) + 'px'; }][[0, 0, 0, 1, 2, 3, 4][any(7)]]();
  for (let i = 0; i < 3; i++) await new Promise(requestAnimationFrame); }"""
# The page kept up edit by edit, against the same text drawn from nothing: what differs, or "".
AFRESH = """async () => { const look = () => ({ page: document.getElementById('page').innerHTML.replace(/ style="[^"]*"/g, ''), gaps: [...Array(debug.text.lineCount()).keys()].map(i => (debug.text.lineInfo(i).widgets ?? []).reduce((sum, w) => sum + w.node.offsetHeight, 0)) });
  const kept = look(); debug.shown.now(true); await new Promise((ok) => setTimeout(ok, 400)); const fresh = look();
  return (kept.page === fresh.page ? '' : 'page ') + (kept.gaps.every((g, i) => Math.abs(g - fresh.gaps[i]) <= 2) ? '' : 'gaps ' + JSON.stringify(kept.gaps.map((g, i) => [i, g, fresh.gaps[i]]).filter(([, g, f]) => Math.abs(g - f) > 2))); }"""
# What shows: the view, whether each side does, and how many gaps are left to keep them level.
SHOWN = """() => { const shows = (id) => document.getElementById(id).getBoundingClientRect().width > 0, padded = ({ element }) => [element, ...element.children].some((e) => e.style.paddingTop);
  return [document.querySelector('#views [aria-pressed=true]').textContent, shows('source'), shows('page'), [...Array(debug.text.lineCount()).keys()].filter((i) => debug.text.lineInfo(i).widgets?.length).length + debug.pairs.filter(padded).length]; }"""
# From one view to another and back, at four places: by how many pixels at most the paragraph at the top moves.
MOVED = """() => { const both = document.getElementById('both'), edge = both.getBoundingClientRect().top; let worst = 0;
  const own = (e) => e.className === 'block' ? parseFloat(getComputedStyle(e.firstElementChild ?? e).marginTop) : 0;
  const at = ({ line, element }) => debug.shown.view === 'page' ? element.getBoundingClientRect().top + own(element) : document.querySelectorAll('#source pre.CodeMirror-line')[line].getBoundingClientRect().top;
  for (const part of [.1, .3, .5, .7]) { const i = Math.floor(debug.pairs.length * part); both.scrollTop += at(debug.pairs[i]) - edge - 5; const was = at(debug.pairs[i]);
    for (const view of ['text', 'both', 'page', 'both', 'page', 'text', 'both']) { debug.commands[view](); worst = Math.max(worst, Math.abs(at(debug.pairs[i]) - was)); } }
  return worst; }"""
# What differs between two texts, piece by piece, on made-up pairs of them: how many of the second ones do not come out right.
PIECES = """async () => { const { pieces } = await import('./pieces.js'); let n = 12345, wrong = 0; const any = (most) => { n = (n * 1103515245 + 12345) % 2147483648; return Math.floor(n / 65536) % most; };
  const some = () => ['', '- one', '- two', 'word ' + any(12), 'a longer line ' + any(400), 'é\\u2028 \\u{1F600} ' + any(5), '```'][any(7)];
  for (let round = 0; round < 5000; round++) { const is = Array.from({ length: any(14) }, some), old = is.join('\\n') + (any(2) ? '\\n' : '');
    for (let e = any(5); e >= 0; e--) { const at = any(is.length + 1); [() => is.splice(at, 0, some(), some()), () => is.splice(at, any(4)), () => { if (is[at]) is[at] = is[at].slice(0, any(5)) + some(); }, () => is.push(...is.splice(at, 2))][any(4)](); }
    const now = is.join('\\n') + (any(2) ? '\\n' : ''); let made = old;
    for (const [from, to, words] of pieces(old, now)) made = made.slice(0, from) + words + made.slice(to);
    if (made !== now) wrong++; }
  return wrong; }"""
# The text as it is drawn, line by line, is the text.
WRITTEN = "[...document.querySelectorAll('#source pre.CodeMirror-line')].map((row) => row.textContent.replace(/\\u200b/g, '')).join('\\n') === debug.text.getValue()"
SAVED = "document.getElementById('saved').textContent === 'Saved'"
DRAWN = "debug.text.getValue() && [...document.images].every(i => i.complete) && " + SAVED


class Bad(Exception):
    pass


class Levelmd:
    """An app of its own, with a folder of made-up files."""

    def __init__(self, play, folder: pathlib.Path) -> None:
        self.folder, self.profile, self.said = folder, folder / "profile", []
        for name, text in {"docs/page.md": SAMPLE, "docs/other.md": "# Other\n", "docs/a b é.md": "# Spaces\n", "images/square.svg": SQUARE}.items():
            (folder / name).parent.mkdir(exist_ok=True)
            (folder / name).write_text(text)
        self.log = (folder / "log").open("w+")
        self.running = self.start("docs/page.md", "--remote-debugging-port=0")
        port = self.until(lambda: (self.profile / "DevToolsActivePort").read_text().split("\n")[0] if (self.profile / "DevToolsActivePort").exists() else "", "the app starts")
        self.browser = play.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
        self.errors: list[str] = []

    def start(self, name: str, *more: str) -> subprocess.Popen:
        return subprocess.Popen([APP, self.folder / name, "--hidden", f"--user-data-dir={self.profile}", *more], stdout=self.log, stderr=subprocess.DEVNULL, env={k: v for k, v in os.environ.items() if k != "ELECTRON_RUN_AS_NODE"})

    def pages(self) -> list[Page]:
        return [page for context in self.browser.contexts for page in context.pages]

    def page(self, name: str) -> Page:
        """The window of a file, once it is drawn."""
        def there() -> Page | None:
            for page in self.pages():
                try:
                    if page.evaluate("document.getElementById('path')?.textContent ?? ''").endswith(name) and page.evaluate(DRAWN):
                        return page
                except Error:
                    pass  # just opening
            return None
        page = self.until(there, f"a window for {name}")
        page.on("pageerror", lambda error: self.errors.append(str(error)))
        return page

    def open(self, name: str) -> Page:
        """As a second `levelmd file.md` does."""
        self.start(name).wait(10)
        return self.page(name)

    def until(self, what, why: str, seconds: float = 8):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if got := what():
                return got
            if self.browser_alive():
                self.pages()[0].wait_for_timeout(25) if self.pages() else time.sleep(0.025)
            else:
                time.sleep(0.025)
        raise Bad(f"never came: {why}")

    def browser_alive(self) -> bool:
        return hasattr(self, "browser") and self.running.poll() is None

    def expect(self, what: str, got: object, wanted: object = True) -> None:
        if got != wanted:
            raise Bad(f"{what}: {got!r}, not {wanted!r}")
        self.said.append(what)

    def disk(self, name: str) -> str:
        return (self.folder / name).read_bytes().decode()

    def shows(self, page: Page, what: str) -> None:
        self.until(lambda: page.evaluate(what), what)


def insert(page: Page, words: str, line: int = 0, ch: int = 2) -> None:
    page.evaluate("([w, line, ch]) => debug.text.replaceRange(w, { line, ch }, { line, ch }, '+input')", [words, line, ch])


def writing(it: Levelmd, pictures: pathlib.Path | None) -> None:
    name, file = "docs/page.md", it.folder / "docs/page.md"
    file.chmod(0o640)
    page = it.page(name)
    it.expect("both sides are level, to 1.5 px", page.evaluate(LEVEL) < 1.5)
    it.expect("the picture shows, the missing one and the web's do not", page.evaluate("[document.images.length, document.images[0].naturalWidth, /\\[not there\\] \\[web\\]/.test(document.getElementById('page').innerText)]"), [1, 120, True])
    it.expect("no HTML or script of the file runs", page.evaluate("[globalThis.hacked ?? 0, document.querySelectorAll('#page script, #page [onerror], #page a[href^=javascript]').length]"), [0, 0])
    it.expect("the page cannot reach the network, nor read the disk", page.evaluate("async () => { const no = async (to) => { try { await fetch(to); return 'yes'; } catch { return 'no'; } }; return [await no('https://example.com'), await no('disk://local/etc/hosts'), typeof require, typeof process]; }"), ["no", "no", "undefined", "undefined"])
    if pictures:
        page.screenshot(path=str(pictures / "app.png"))

    page.evaluate("debug.text.focus(); debug.text.setCursor(debug.text.lineCount(), 0)")
    page.keyboard.type("Typed hère.")
    it.until(lambda: "Typed hère." in it.disk(name), "what is typed is in the file")
    it.expect("what is typed is in the file, and nothing else changed", it.disk(name), SAMPLE + "Typed hère.")
    it.expect("the file keeps its rights, and nothing is left beside it", [oct(file.stat().st_mode & 0o777), sorted(p.name for p in file.parent.iterdir())], ["0o640", ["a b é.md", "other.md", "page.md"]])
    it.expect("it is on the page, still level", [page.inner_text("#page .block:last-child"), page.evaluate(LEVEL) < 1.5], ["The end. Typed hère.", True])

    file.write_text(it.disk(name).replace("Typed hère", "Changed by an agent"))
    it.shows(page, "debug.text.getValue().includes('Changed by an agent') && " + SAVED)
    it.expect("someone else's change shows by itself", True)
    insert(page, "A")
    file.write_text(it.disk(name) + "\n\nTheirs.\n")
    it.shows(page, "document.querySelectorAll('#clash button').length === 2")
    it.expect("both changed: nothing is written over", [it.disk(name).startswith("# A made"), "Theirs." in it.disk(name)], [True, True])
    page.click("text=Take theirs")
    it.shows(page, "debug.text.getValue().includes('Theirs.') && !document.getElementById('clash').firstChild && " + SAVED)
    insert(page, "B")
    file.write_text(it.disk(name) + "\nMore.\n")
    it.shows(page, "document.querySelectorAll('#clash button').length === 2")
    page.click("text=Keep mine")
    it.until(lambda: it.disk(name).startswith("# BA made"), "mine is kept")
    it.expect("theirs is taken, or mine is kept", "More." in it.disk(name), False)
    insert(page, "C")
    it.until(lambda: it.disk(name).startswith("# CBA made"), "one goes on writing after the question")
    file.write_text(it.disk(name) + "\nAgain.\n")
    it.shows(page, "debug.text.getValue().includes('Again.')")
    it.expect("and the next change of someone else still shows", True)
    page.evaluate("debug.commands.undo()")
    it.until(lambda: "Again." not in it.disk(name) and it.disk(name) == page.evaluate("debug.text.getValue()"), "undo is saved too")
    it.expect("undo is saved too", True)
    insert(page, "Last. ")
    it.expect("no error in the page", it.errors, [])
    it.running.terminate()
    it.running.wait(10)
    it.expect("quitting saves first", it.disk(name).startswith("# Last. "))


def opening(it: Levelmd, _) -> None:
    page = it.page("docs/page.md")
    page.click("#page a:text('the other')")
    other = it.page("docs/other.md")
    page.click("#page a:text('the other')")
    page.click("#page a:text('a trap')")
    it.open("docs/a b é.md")
    it.expect("a link opens another file in a window of its own, once; spaces and accents in a name", len(it.pages()), 3)

    (it.folder / "docs/windows.md").write_bytes("\ufeff# Windows\r\n\r\nTwo.\r\n".encode())
    windows = it.open("docs/windows.md")
    insert(windows, "X")
    it.until(lambda: "XWindows" in it.disk("docs/windows.md"), "typed in a Windows file")
    it.expect("Windows line ends and the byte-order mark stay", it.disk("docs/windows.md"), "\ufeff# XWindows\r\n\r\nTwo.\r\n")
    (it.folder / "latin.md").write_bytes(b"# \xe9")
    it.start("latin.md").wait(10)
    it.until(lambda: "refused latin.md: It is not UTF-8" in (it.folder / "log").read_text(), "a file that is not UTF-8 is refused")
    it.expect("a file that is not UTF-8 is not opened", len(it.pages()), 4)

    (it.folder / "docs/other.md").unlink()
    it.shows(other, "document.getElementById('saved').textContent.startsWith('The file is gone')")
    insert(other, "Not lost: ")
    it.shows(other, "document.querySelectorAll('#clash button').length === 1")
    it.expect("a file that is gone does not come back by itself", (it.folder / "docs/other.md").exists(), False)
    other.click("text=Write it again")
    it.until(lambda: (it.folder / "docs/other.md").exists(), "it is written again")
    it.expect("and is written again when asked", it.disk("docs/other.md"), "# Not lost: Other\n")

    insert(other, "Kept. ")
    other.evaluate("window.close()")
    it.until(lambda: len(it.pages()) == 3, "the window closes")
    it.expect("a window that closes saves first", it.disk("docs/other.md"), "# Kept. Not lost: Other\n")
    insert(windows, "Mine ")
    (it.folder / "docs/windows.md").write_text("# Theirs\n")
    it.running.terminate()  # as when the computer shuts down: it is asked to quit
    it.shows(windows, "document.querySelectorAll('#clash button').length === 2")
    it.expect("quitting waits when both changed", [it.disk("docs/windows.md"), it.running.poll()], ["# Theirs\n", None])


def long(it: Levelmd, _) -> None:
    (it.folder / "long.md").write_text("\n".join(f"## Part {i}\n\nSome words for part {i}, enough of them to fill a line or more of the narrow side.\n\n- one\n- two\n" for i in range(430)))
    page = it.open("long.md")
    took = page.evaluate("""async () => { const frame = () => new Promise(requestAnimationFrame), took = [];
      for (let i = 0; i < 7; i++) { const from = performance.now(); debug.text.replaceRange('x', { line: 1290, ch: 0 }, { line: 1290, ch: 0 }, '+input'); await frame(); await frame(); took.push(performance.now() - from); } return Math.round(took.sort((a, b) => a - b)[3]); }""")
    it.expect(f"a key in a file of {page.evaluate('debug.text.lineCount()')} lines is drawn within 150 ms ({took} ms)", took < 150)
    it.shows(page, SAVED)

    page.evaluate("debug.text.setCursor(0, 0); document.getElementById('both').scrollTop = 20000")
    seen = "(() => { const edge = document.getElementById('both').getBoundingClientRect().top, row = [...document.querySelectorAll('#source pre.CodeMirror-line')].find(r => r.getBoundingClientRect().bottom > edge); return [row.textContent, Math.round(row.getBoundingClientRect().top)]; })()"
    before = page.evaluate(seen)
    (it.folder / "long.md").write_text("Ten lines more, from an agent.\n\n" * 10 + it.disk("long.md"))
    it.shows(page, "debug.text.getValue().startsWith('Ten lines') && " + SAVED)
    after = page.evaluate(seen)
    it.expect("someone else's lines above do not move what one reads", [after[0], abs(after[1] - before[1]) <= 2], [before[0], True])

    page.evaluate("debug.commands.find()")
    page.keyboard.type("PART 200")
    it.expect("find: the first one from the cursor, in view", page.evaluate("[document.getElementById('count').textContent, debug.text.getSelection(), debug.text.charCoords(debug.text.getCursor(), 'window').top > 40 && debug.text.charCoords(debug.text.getCursor(), 'window').top < innerHeight]"), ["1 of 2", "Part 200", True])
    page.keyboard.press("Enter")
    page.keyboard.press("Enter")
    page.keyboard.press("Shift+Enter")
    it.expect("the next ones, around the end, and back", page.evaluate("[document.getElementById('count').textContent, debug.text.getSelection()]"), ["2 of 2", "part 200"])
    page.keyboard.press("Escape")
    it.expect("Escape goes back to the text", page.evaluate("[document.getElementById('seek').hidden, debug.text.hasFocus()]"), [True, True])

    page.evaluate("(() => { const line = debug.text.getValue().split('\\n').findIndex((words) => words.startsWith('Some words for part 185')); debug.text.setCursor(line, 4); debug.text.scrollIntoView({ line, ch: 0 }, 300); })()")
    here = "(() => { const c = debug.text.getCursor(); return [debug.text.getLine(c.line), c.ch, Math.round(debug.text.charCoords(c, 'window').top)]; })()"
    before, text = page.evaluate(here), it.disk("long.md")
    (it.folder / "long.md").write_text("Above.\n\nAnd above.\n\n" + text + "\nBelow.\n")
    it.shows(page, "debug.text.getValue().endsWith('Below.\\n') && " + SAVED)
    after = page.evaluate(here)
    it.expect("someone else's changes, above and below, move neither the cursor nor what one sees", [after[:2], abs(after[2] - before[2]) <= 2], [before[:2], True])
    page.keyboard.type("Here")
    it.expect("and what is typed next goes there", page.evaluate(here)[:2], [before[0][:4] + "Here" + before[0][4:], 8])
    page.evaluate("debug.commands.undo(); debug.commands.undo()")
    it.expect("one undo takes back all of theirs", page.evaluate("debug.text.getValue()") == text)
    it.expect("5000 made-up changes are found piece by piece", page.evaluate(PIECES), 0)

    (it.folder / "docs/fuzz.md").write_text(SAMPLE * 3)
    page = it.open("docs/fuzz.md")
    worst = 0.0
    for seed in range(40):
        page.evaluate(FUZZ, seed)
        worst = max(worst, page.evaluate(LEVEL))
    it.expect("40 edits at random: still level", worst < 1.5)
    it.expect("and the same as drawn afresh", page.evaluate(AFRESH), "")
    it.shows(page, SAVED)
    it.expect("and the same on the disk", it.disk("docs/fuzz.md"), page.evaluate("debug.text.getValue()"))


def alone(it: Levelmd, pictures: pathlib.Path | None) -> None:
    name = "docs/varied.md"
    (it.folder / name).write_text(SAMPLE * 12)
    page = it.open(name)
    row = "(line) => document.querySelectorAll('#source pre.CodeMirror-line')[line].getBoundingClientRect().top"
    page.evaluate("debug.text.focus(); debug.text.setCursor(160, 0); debug.text.scrollIntoView({ line: 160, ch: 0 }, 300)")
    before = page.evaluate(row, 160)
    page.click("#views >> text=Text")
    it.expect("the text alone, without the gaps", page.evaluate(SHOWN), ["Text", True, False, 0])
    it.expect("the line being written does not move", abs(page.evaluate(row, 160) - before) <= 2)
    page.keyboard.type("Typed alone. ")
    it.until(lambda: it.disk(name).split("\n")[160].startswith("Typed alone. "), "one goes on typing, and it is saved")
    if pictures:
        page.screenshot(path=str(pictures / "text.png"))
    page.click("#views >> text=Both")
    it.expect("both again: what was typed is on the page, level", [page.evaluate(SHOWN)[:3], "Typed alone." in page.inner_text("#page"), page.evaluate(LEVEL) < 1.5], [["Both", True, True], True, True])

    page.click("#views >> text=Page")
    it.expect("the page alone, without the gaps", page.evaluate(SHOWN), ["Page", False, True, 0])
    if pictures:
        page.screenshot(path=str(pictures / "page.png"))
    text, was = it.disk(name), page.evaluate("document.getElementById('both').scrollTop")
    page.keyboard.press("PageDown")
    it.shows(page, f"document.getElementById('both').scrollTop > {was} + 100")
    page.keyboard.press("Space")
    page.wait_for_timeout(700)
    it.expect("there the keys scroll, and write nothing", [page.evaluate("debug.text.getValue()") == text, it.disk(name) == text], [True, True])
    first = "() => { const edge = document.getElementById('both').getBoundingClientRect().top, one = debug.pairs.find(({ element }) => element.getBoundingClientRect().top >= edge); globalThis.seen ??= one.element; return seen.isConnected && Math.round(seen.getBoundingClientRect().top); }"
    before = page.evaluate(first)
    (it.folder / name).write_text("Ten lines more, from an agent.\n\n" * 10 + it.disk(name))
    it.shows(page, "document.getElementById('page').innerText.startsWith('Ten lines') && " + SAVED)
    it.expect("someone else's lines above show, and do not move what one reads", abs(page.evaluate(first) - before) <= 2)

    page.evaluate("debug.commands.find()")
    page.keyboard.type("typed alone")
    it.expect("to find, the text shows", [page.evaluate(SHOWN)[:3], page.evaluate("debug.text.getSelection()"), page.evaluate(LEVEL) < 1.5, page.evaluate(WRITTEN)], [["Both", True, True], "Typed alone", True, True])
    page.keyboard.press("Escape")
    it.expect("and then the page alone again, where it was found", [page.evaluate(SHOWN), page.evaluate("(() => { const p = [...document.querySelectorAll('#page .block')].find((b) => b.textContent.includes('Typed alone')).getBoundingClientRect(); return p.top > 0 && p.bottom < innerHeight; })()")], [["Page", False, True, 0], True])
    page.evaluate("debug.commands.selectAll()")
    it.expect("there Select All is the page's", page.evaluate("getSelection().toString().includes('A made-up page') && !getSelection().toString().includes('# A made-up page')"))
    page.evaluate("debug.commands.both()")
    it.expect("from a view to another, one stays where one was", page.evaluate(MOVED) <= 2)
    at_once = page.evaluate("""() => { const both = document.getElementById('both'), rows = () => document.querySelectorAll('#source pre.CodeMirror-line'), { line, element } = debug.pairs[90]; debug.commands.text();
      debug.text.replaceRange('\\n\\n\\n\\n\\n', { line: 1, ch: 0 }, undefined, '+input'); both.scrollTop += rows()[line + 5].getBoundingClientRect().top - both.getBoundingClientRect().top - 5; const was = rows()[line + 5].getBoundingClientRect().top;
      debug.commands.page(); return Math.abs(element.getBoundingClientRect().top + (element.className === 'block' ? parseFloat(getComputedStyle(element.firstElementChild).marginTop) : 0) - was); }""")
    it.expect("even in the same instant as one types", at_once <= 2)

    (it.folder / "docs/fuzz.md").write_text(SAMPLE * 3)
    page, worst = it.open("docs/fuzz.md"), 0.0
    for seed in range(60):
        view = ("text", "both", "page")[seed * 7 % 11 % 3]
        page.evaluate("(view) => debug.commands[view]()", view)
        page.evaluate(FUZZ, seed)
        worst = max(worst, page.evaluate(LEVEL) if view == "both" else 0)
    page.evaluate("debug.commands.both()")
    it.expect("60 edits at random in one view or another: still level", max(worst, page.evaluate(LEVEL)) < 1.5)
    it.expect("and the same as drawn afresh", [page.evaluate(WRITTEN), page.evaluate(AFRESH)], [True, ""])
    it.shows(page, SAVED)
    it.expect("and the same on the disk", it.disk("docs/fuzz.md"), page.evaluate("debug.text.getValue()"))


def late(*_: object) -> None:
    raise Bad("a minute has gone by")


def part(of, pictures: pathlib.Path | None) -> tuple[list[str], str]:
    signal.signal(signal.SIGALRM, late)
    signal.alarm(60)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, sync_playwright() as play:
        it = None
        try:
            it = Levelmd(play, pathlib.Path(tmp).resolve())
            of(it, pictures)
            it.expect("no error in the page", it.errors, [])
            return it.said, ""
        except (Bad, Error) as error:
            return it.said if it else [], f"{of.__name__}: {error}"
        finally:
            if it:
                it.running.kill()


def main() -> None:
    pictures = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if not APP.exists():
        raise SystemExit("there is no app yet: pixi run build")
    with concurrent.futures.ProcessPoolExecutor() as pool:
        results = list(pool.map(part, (writing, opening, long, alone), (pictures,) * 4))
    subprocess.run([FORGET, "-u", ROOT / "build/levelmd.app"], check=False, capture_output=True)  # macOS notes every app that runs, and would open .md files with this one
    for said, wrong in results:
        print("\n".join(f"ok  {what}" for what in said) + (f"\nBAD {wrong}" if wrong else ""))
    if any(wrong for _, wrong in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
