"""levelmd in VS Code, driven in a throwaway one that shows nothing on the screen:  pixi run check-vscode [FOLDER for a picture of it]

It is the web server of the VS Code installed on this computer, kept in build/vscode (the first time, it downloads 600 MB). Yours is not touched.
Not covered: what only the desktop one does, as copying and pasting.
"""

import json
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import time
import zipfile

import check
from playwright.sync_api import Error, Frame, Page, sync_playwright

ROOT = check.ROOT
HOME = ROOT / "build/vscode"
TUNNEL = "/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code-tunnel"
# Another extension, that opens a file as the panel of Claude Code does for a link in its chat (version 2.1.358: "vscode.open").
LIKE_CLAUDE = {"package.json": json.dumps({"name": "like-claude", "publisher": "check", "version": "0.0.1", "engines": {"vscode": "^1.151.0"}, "main": "./main.js", "activationEvents": ["*"], "contributes": {"commands": [{"command": "check.link", "title": "Check: a link in a chat"}]}}),
               "main.js": 'const v = require("vscode"); exports.activate = (c) => c.subscriptions.push(v.commands.registerCommand("check.link", () => v.commands.executeCommand("vscode.open", v.Uri.joinPath(v.workspace.workspaceFolders[0].uri, "docs/linked.md"), {})));'}


class Web:
    def __init__(self, play, tmp: pathlib.Path) -> None:
        self.folder = tmp / "work"
        for name, text in {"docs/page.md": check.SAMPLE, "docs/other.md": "# Other\n", "docs/linked.md": "# Linked\n", "images/square.svg": check.SQUARE}.items():
            (self.folder / name).parent.mkdir(parents=True, exist_ok=True)
            (self.folder / name).write_text(text)
        for command in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "first"]):
            subprocess.run(["git", *command], cwd=self.folder, check=True, capture_output=True)
        with zipfile.ZipFile(tmp / "like-claude.vsix", "w") as out, zipfile.ZipFile(ROOT / "build/levelmd.vsix") as ours:
            out.writestr("[Content_Types].xml", ours.read("[Content_Types].xml"))
            out.writestr("extension.vsixmanifest", ours.read("extension.vsixmanifest").decode().replace('Id="levelmd"', 'Id="like-claude"').replace('Publisher="levelmd"', 'Publisher="check"'))
            for name, text in LIKE_CLAUDE.items():
                out.writestr(f"extension/{name}", text)
        HOME.mkdir(parents=True, exist_ok=True)
        self.env = {"HOME": str(HOME), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin"}
        self.log = (tmp / "log").open("w+")
        self.server = subprocess.Popen([TUNNEL, "serve-web", "--port", "8151", "--without-connection-token", "--accept-server-license-terms", "--disable-telemetry", "--server-data-dir", tmp / "data"], env=self.env, stdout=self.log, stderr=self.log, start_new_session=True)
        self.browser = play.chromium.launch_persistent_context(tmp / "profile", channel="chrome", headless=True, viewport={"width": 1500, "height": 950}, color_scheme="dark")
        self.page: Page = self.browser.new_page()

    def install(self, tmp: pathlib.Path) -> None:
        self.until(self.answers, "the server", 100)
        code = self.until(lambda: next(HOME.glob(".vscode/cli/serve-web/*/bin/code-server"), None), "its files, the first time", 60)  # it may answer before they are all there
        subprocess.run([code, "--server-data-dir", tmp / "data", "--accept-server-license-terms", "--force", "--install-extension", ROOT / "build/levelmd.vsix", "--install-extension", tmp / "like-claude.vsix"], env=self.env, check=True, capture_output=True)

    def answers(self) -> bool:
        try:
            return self.page.goto("http://127.0.0.1:8151/version", timeout=3000).ok
        except Error:
            return False

    def until(self, what, why: str, seconds: float = 20):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if got := what():
                return got
            self.page.wait_for_timeout(50)
        self.page.screenshot(path=str(ROOT / "build/stuck.png"))
        raise check.Bad(f"never came: {why} (see build/stuck.png)")

    def tab(self, name: str) -> Frame | None:
        for frame in self.page.frames:
            try:
                if frame.evaluate("globalThis.debug ? document.getElementById('path').textContent : ''").endswith(name) and frame.evaluate(check.DRAWN):
                    return frame
            except Error:
                pass  # another page, or one just opening
        return None

    def opened(self, name: str) -> Frame:
        return self.until(lambda: self.tab(name), f"levelmd's tab for {name}")

    def pick(self, key: str, words: str, row: str) -> None:
        """A row of VS Code's list of commands (F1), or of files (Meta+P). While it starts, it may shut the list again."""
        box, found = self.page.locator(".quick-input-widget input.input").first, self.page.locator(".quick-input-list .monaco-list-row", has_text=row).first
        for _ in range(6):
            try:
                self.page.keyboard.press(key)
                box.fill(words, timeout=2000)
                found.click(timeout=2500)
                return
            except Error:
                self.page.keyboard.press("Escape")
        raise check.Bad(f"no {row!r} in VS Code's list")

    def command(self, words: str) -> None:
        self.pick("F1", f">{words}", words.split(": ")[-1])

    def disk(self, name: str) -> str:
        return (self.folder / name).read_bytes().decode()


def main() -> None:
    signal.signal(signal.SIGALRM, check.late)
    signal.alarm(170)
    said = lambda what, got, wanted=True: (print("ok " if got == wanted else "BAD", what, "" if got == wanted else f": {got!r}, not {wanted!r}", flush=True), got == wanted or sys.exit(1))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp, sync_playwright() as play:
        it = None
        try:
            it = Web(play, pathlib.Path(tmp).resolve())
            it.install(pathlib.Path(tmp).resolve())
            page, name = it.page, "docs/page.md"
            page.goto(f"http://127.0.0.1:8151/?folder={it.folder}")
            page.wait_for_selector(".monaco-workbench", timeout=40000)
            page.wait_for_selector(".explorer-folders-view", timeout=20000)
            page.set_default_timeout(8000)
            it.command("Workspaces: Manage Workspace Trust")
            page.locator(".workspace-trust-editor .monaco-button", has_text="Trust").first.click()
            page.wait_for_selector("text=You trust this folder")
            page.keyboard.press("Escape")  # its page is a window over the others
            page.wait_for_selector("text=You trust this folder", state="detached")

            it.command("Check: a link in a chat")
            linked = it.opened("docs/linked.md")
            said("a link in a chat opens the file in levelmd", linked.evaluate("document.querySelector('#page h1').innerText"), "Linked")
            it.pick("Meta+P", "page.md", "page.md")
            frame = it.opened(name)
            said("both sides are level, to 1.5 px", frame.evaluate(check.LEVEL) < 1.5)
            said("the picture shows, no script of the file runs", frame.evaluate("[document.images.length, document.images[0].naturalWidth, globalThis.hacked ?? 0]"), [1, 120, 0])
            if len(sys.argv) > 1:
                page.screenshot(path=str(pathlib.Path(sys.argv[1]) / "vscode.png"))
            shown = []
            for view in ("Page", "Text", "Both"):
                frame.click(f"#views >> text={view}")
                shown.append(frame.evaluate(check.SHOWN)[:3])
            said("one side alone, or both again, level", [*shown, frame.evaluate(check.LEVEL) < 1.5], [["Page", False, True], ["Text", True, False], ["Both", True, True], True])

            frame.evaluate("debug.text.focus(); debug.text.setCursor(debug.text.lineCount(), 0)")
            page.keyboard.type("Typed hère.")
            it.until(lambda: it.disk(name) == check.SAMPLE + "Typed hère.", "what is typed is in the file")
            said("what is typed is in the file, and nothing else changed", True)
            frame.evaluate("debug.text.replaceRange('One. ', { line: 0, ch: 2 }, undefined, 'a'); debug.text.replaceRange('Two. ', { line: 0, ch: 2 }, undefined, 'b')")
            page.keyboard.press("Meta+Z")
            page.wait_for_timeout(300)
            said("Cmd+Z takes back one thing, not two", frame.evaluate("debug.text.getLine(0)"), "# One. A made-up page")
            page.keyboard.press("Meta+F")
            page.keyboard.type("nested")
            said("Cmd+F is levelmd's", frame.evaluate("[document.getElementById('count').textContent, debug.text.getSelection()]"), ["1 of 1", "nested"])
            page.keyboard.press("Escape")
            it.until(lambda: it.disk(name).startswith("# One. A"), "undo is saved")

            (it.folder / name).write_text(it.disk(name) + "\n\nFrom an agent.\n")
            it.until(lambda: frame.evaluate("debug.text.getValue().includes('From an agent.')"), "someone else's change")
            said("someone else's change shows by itself", True)
            check.insert(frame, "Mine. ")
            (it.folder / name).write_text(it.disk(name) + "\nTheirs.\n")
            it.until(lambda: frame.evaluate("document.querySelectorAll('#clash button').length === 2"), "the question")
            said("both changed: nothing is written over", ["Theirs." in it.disk(name), "Mine." in it.disk(name)], [True, False])
            frame.click("text=Keep mine")
            it.until(lambda: "Mine." in it.disk(name) and "Theirs." not in it.disk(name), "mine is kept")

            frame.click("#page a:text('the other')")
            other = it.opened("docs/other.md")
            check.insert(other, "Kept. ")
            page.locator(".tab", has_text="other.md").locator(".tab-actions a").first.click()
            it.until(lambda: it.disk("docs/other.md") == "# Kept. Other\n", "a tab that closes saves first")
            said("a link opens another file in a tab, and a tab that closes saves first", True)

            page.locator(".activitybar [aria-label^='Source Control']").first.click()
            page.locator(".scm-view .monaco-list-row", has_text="page.md").first.click()
            page.wait_for_selector(".monaco-diff-editor .view-line", timeout=15000)
            page.wait_for_timeout(800)
            said("a diff stays as VS Code shows it", [page.locator(".monaco-diff-editor").count(), page.locator(".monaco-diff-editor").first.is_visible()], [1, True])
        except (check.Bad, Error) as error:
            print("BAD", error)
            if it:
                it.page.screenshot(path=str(ROOT / "build/stuck.png"))
            raise SystemExit(1) from None
        finally:
            if it:
                os.killpg(it.server.pid, signal.SIGKILL)  # with the programs it started, which would stay


main()
