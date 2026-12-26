"""levelmd, driven in a headless Chrome on made-up files:  pixi run check [FOLDER for pictures of it]

The files are in the browser's own private file system, which gives the same handles as a folder of the disk.
Not covered, as no script can answer them: the browser's real folder window and its permission question.
"""

import functools
import http.server
import pathlib
import sys
import tempfile
import threading
import time

from playwright.sync_api import Error, sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[1]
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

See [the other](other.md), [the web](https://example.com) and [a trap](javascript:alert(1)).

```js
const a = 1;
```

The end.
"""
SQUARE = '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="90"><rect width="120" height="90" fill="teal"/></svg>'
HELPERS = """globalThis.disk = {
  async file(path, create) { let at = await navigator.storage.getDirectory(); const parts = ('demo/' + path).split('/'), name = parts.pop(); for (const p of parts) at = await at.getDirectoryHandle(p, { create }); return at.getFileHandle(name, { create }); },
  async put(path, text) { const out = await (await this.file(path, true)).createWritable(); await out.write(text); await out.close(); },
  async get(path) { return new TextDecoder('utf-8', { ignoreBOM: true }).decode(await (await (await this.file(path)).getFile()).arrayBuffer()); },
};
globalThis.showDirectoryPicker = async () => (await navigator.storage.getDirectory()).getDirectoryHandle('demo');"""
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
AFRESH = """() => { const look = () => ({ page: document.getElementById('page').innerHTML.replace(/ style="[^"]*"/g, ''), gaps: debug.text.lineInfo ? [...Array(debug.text.lineCount()).keys()].map(i => (debug.text.lineInfo(i).widgets ?? []).reduce((sum, w) => sum + w.node.offsetHeight, 0)) : [] });
  const kept = look(); debug.shown.now(true); const fresh = look();
  return (kept.page === fresh.page ? '' : 'page ') + (kept.gaps.every((g, i) => Math.abs(g - fresh.gaps[i]) <= 2) ? '' : 'gaps ' + JSON.stringify(kept.gaps.map((g, i) => [i, g, fresh.gaps[i]]).filter(([, g, f]) => Math.abs(g - f) > 2))); }"""


def expect(what: str, got: object, wanted: object) -> None:
    print("ok " if got == wanted else "BAD", what, got if got == wanted else f"{got!r}, not {wanted!r}", flush=True)
    if got != wanted:
        sys.exit(1)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_: object) -> None:
        pass


def main() -> None:
    pictures = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else None
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://localhost:{server.server_port}/"
    with tempfile.TemporaryDirectory() as profile, sync_playwright() as play:
        browser = play.chromium.launch_persistent_context(profile, channel="chrome", headless=True, viewport={"width": 1500, "height": 950})
        browser.set_default_timeout(8000)
        browser.add_init_script(HELPERS)
        page = browser.new_page()
        wrong: list[str] = []
        page.on("pageerror", lambda error: wrong.append(str(error)))
        page.on("console", lambda said: wrong.append(said.text) if said.type == "error" else None)

        def until(what: str, arg: object = None) -> None:
            """Wait for it. Playwright's own way needs eval, which the page's security policy forbids: the policy stays on here."""
            end = time.monotonic() + 8
            while time.monotonic() < end:
                try:
                    if page.evaluate(what, arg):
                        return
                except Error as error:  # between two pages
                    if "context was destroyed" not in str(error) and "null" not in str(error):
                        raise
                page.wait_for_timeout(40)
            raise SystemExit(f"BAD never came: {what}")

        def put(path: str, text: str) -> None:
            page.evaluate("([path, text]) => disk.put(path, text)", [path, text])

        def disk(path: str) -> str:
            return page.evaluate("(path) => disk.get(path)", path)

        def there(path: str, words: str) -> None:
            until("async ([path, words]) => (await disk.get(path)).includes(words)", arg=[path, words])

        def opened(path: str) -> None:
            page.goto(address + "?" + path.replace("/", "") + "#demo/" + path)
            until("!document.getElementById('both').hidden && document.getElementById('saved').textContent === 'Saved'")

        def insert(words: str, line: int = 0, ch: int = 2) -> None:
            page.evaluate("([w, line, ch]) => debug.text.replaceRange(w, { line, ch }, { line, ch }, '+input')", [words, line, ch])

        page.goto(address)
        expect("with no link: the start page", page.inner_text("#start h1"), "levelmd")
        put("docs/page.md", SAMPLE)
        put("docs/other.md", "# Other\n")
        put("docs/a b é.md", "# Spaces\n")
        put("docs/windows.md", "\ufeff# Windows\r\n\r\nTwo.\r\n")
        put("images/square.svg", SQUARE)

        page.goto(address + "?1#demo/docs/none.md")
        page.click("#start button")
        page.wait_for_selector("#start .wrong")
        expect("a folder without the link's file is refused", "has no docs/none.md" in page.inner_text("#start .wrong"), True)
        page.goto(address + "?2#demo/docs/page.md")
        page.click("text=Choose the folder")
        until("document.images.length && [...document.images].every(i => i.complete && i.naturalWidth)")
        opened("docs/page.md")
        expect("the folder is known the next time, with no click", page.inner_text("#path"), "demo/docs/page.md")
        until("document.images.length && [...document.images].every(i => i.complete && i.naturalWidth)")
        page.wait_for_timeout(200)
        expect("both sides are level, to 1.5 px", page.evaluate(LEVEL) < 1.5, True)
        expect("no HTML or script of the file runs", page.evaluate("[globalThis.hacked ?? 0, document.querySelectorAll('#page script, #page [onerror], #page a[href^=javascript]').length]"), [0, 0])
        if pictures:
            page.screenshot(path=str(pictures / "page.png"))

        page.evaluate("debug.text.focus(); debug.text.setCursor(debug.text.lineCount(), 0)")
        page.keyboard.type("Typed here.")
        there("docs/page.md", "Typed here.")
        expect("what is typed is in the file, and nothing else changed", disk("docs/page.md") == SAMPLE + "Typed here.", True)
        expect("it is on the page", page.inner_text("#page .block:last-child"), "The end. Typed here.")
        expect("still level", page.evaluate(LEVEL) < 1.5, True)
        put("docs/page.md", disk("docs/page.md").replace("Typed here", "Changed by an agent"))
        until("debug.text.getValue().includes('Changed by an agent')")
        expect("someone else's change shows by itself", page.inner_text("#saved"), "Saved")

        insert("A")
        put("docs/page.md", disk("docs/page.md") + "\n\nTheirs.\n")
        page.wait_for_selector("#clash button")
        expect("both changed: nothing is written over", [disk("docs/page.md").startswith("# A made"), "Theirs." in disk("docs/page.md")], [True, True])
        page.click("text=Take theirs")
        expect("theirs is taken", ["Theirs." in page.evaluate("debug.text.getValue()"), page.inner_text("#clash")], [True, ""])
        insert("B")
        put("docs/page.md", disk("docs/page.md") + "\nMore.\n")
        page.click("text=Keep mine")
        there("docs/page.md", "# BA made")
        expect("or mine is kept", "More." in disk("docs/page.md"), False)

        insert("C")
        page.click("#page a:text('the other')")
        until("document.getElementById('path').textContent === 'demo/docs/other.md'")
        expect("a link to another file opens it, the first one saved", disk("docs/page.md").startswith("# CBA made"), True)
        opened("docs/a%20b%20%C3%A9.md")
        expect("spaces and accents in a link", page.inner_text("#page h1"), "Spaces")
        opened("docs/windows.md")
        insert("X")
        there("docs/windows.md", "XWindows")
        expect("Windows line ends and the byte-order mark stay", disk("docs/windows.md"), "\ufeff# XWindows\r\n\r\nTwo.\r\n")
        page.evaluate("async () => { const out = await (await disk.file('latin.md', true)).createWritable(); await out.write(new Uint8Array([35, 32, 233])); await out.close(); }")
        page.goto(address + "?3#demo/latin.md")
        page.wait_for_selector("#start .wrong")
        expect("a file that is not UTF-8 is not opened", "not UTF-8" in page.inner_text("#start .wrong"), True)

        put("long.md", "\n".join(f"## Part {i}\n\nSome words for part {i}, enough of them to fill a line or more of the narrow side.\n\n- one\n- two\n" for i in range(430)))
        opened("long.md")
        insert("", 1290, 0)
        took = page.evaluate("""async () => { const frame = () => new Promise(requestAnimationFrame), took = [];
          for (let i = 0; i < 5; i++) { const from = performance.now(); debug.text.replaceRange('x', { line: 1290, ch: 0 }, { line: 1290, ch: 0 }, '+input'); await frame(); await frame(); took.push(performance.now() - from); } return Math.round(took.sort((a, b) => a - b)[2]); }""")
        print(f"    a key in a file of {page.evaluate('debug.text.lineCount()')} lines: {took} ms")

        expect("a key in it is drawn within 150 ms", took < 150, True)

        put("fuzz.md", SAMPLE * 3)
        opened("fuzz.md")
        until("document.images.length === 3 && [...document.images].every(i => i.complete)")
        worst = 0.0
        for seed in range(40):
            page.evaluate(FUZZ, seed)
            worst = max(worst, page.evaluate(LEVEL))
        expect("40 edits at random: still level", worst < 1.5, True)
        expect("and the same as drawn afresh", page.evaluate(AFRESH), "")

        opened("docs/other.md")
        page.evaluate("navigator.serviceWorker.ready")
        expect("no error in the page", wrong, [])
        server.shutdown()
        server.server_close()
        page.reload()
        until("document.getElementById('path').textContent === 'demo/docs/other.md'")
        expect("it opens with no network", page.inner_text("#page h1"), "Other")
        browser.close()


main()
