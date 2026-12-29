# levelmd: notes for coding agents

Read `README.md` first. This repository is **public**: nothing private in it, no real documents as test files, commits under a GitHub no-reply address.

- Two programs, one page. `page/` knows nothing of the disk: it talks to `keep.js` through messages (listed at its top), carried by `app/preload.js` in the app and by VS Code's own messages in the extension. A change of behaviour goes in `page/` or `keep.js`, so that both have it.
- Nothing comes from the network, and there is no automatic update: the owner's choice (2026-12-26). An online version existed for a few hours that day, on GitHub Pages: dropped, because code from a remote place could edit local files.
- Few parts: no npm, no bundler. `build.py` takes the official Electron, checks its sum and puts our files in it. Electron has a new major version every two months or so: move to it now and then, with its two sums, then run both checks.
- Run `pixi run check` before each commit, and `pixi run check-vscode` too when `page/`, `keep.js` or `vscode/` changed.
- Nothing may show on the owner's screen unasked: test with `--hidden`, give a link rather than open a window.

## Traps

- CodeMirror's `inputStyle: "contenteditable"` loses accents that come from dictation or the accent menu when a key follows within 80 ms. Hence `"textarea"`, without spell-check.
- `level.js` keeps the blocks and gaps that did not change: drawing everything again took 2.8 s a key on 3000 lines. The random edits in `check/check.py` compare what is kept with a fresh drawing. They also caught a missing picture: whatever changes a height after the drawing (a picture that comes, or does not) must call `level()`.
- One side can be alone (`look()` in `level.js`): then the gaps go, `level()` does nothing, and the hidden side has no heights to read. CodeMirror draws nothing while it is hidden, hence `text.refresh()` when it shows again. Finding needs the text, so it shows both until Escape.
- `addLineWidget` is given the `height`, or CodeMirror measures the whole page for each gap.
- On 3000 lines the two sides are up to 3.4 px apart; the 1.5 px of the checks is on short files. Not looked into.
- `marked` reads a long text very slowly in Apple's engine (681 ms for 3000 lines, 4 ms in Chrome). It matters only if a version is made on the system's own engine.
- Every text shown has a `version`, and the page says which one it typed in: otherwise a change from the disk that crosses a key on its way would be written over.
- A change from the disk goes in piece by piece (`pieces.js`): put in as one piece, from the first difference to the last, it carried the cursor to its end, and what was typed next landed there.
- The page holds no text the program does not know: a VS Code tab disappears without a word, so what was typed must already be on the other side.
- `window.close()` in the page skips the window's `close` event: `closed` saves too.
- VS Code hears the keys of a page after it: `page.js` stops those it used, or an undo would count twice.
- VS Code extension: the patterns of `package.json` name the `file:` scheme, so that git's old versions stay in the text editor, and `diffEditor: "explicit"` keeps diffs as they are.
- Claude Code's panel in VS Code (2.1.358, read in its code) opens a link to a file of the open folder with `vscode.open`, which respects this extension. With a line number, or outside that folder, it opens the plain text editor.
- Playwright drives the app through its debugging port (`connect_over_cdp`). Asking it to quit that way never answers: use a signal. In VS Code its pages forbid `eval`: poll with `evaluate`, not `wait_for_function`.
- macOS registers an app as soon as it runs, and opened `.md` files with the copy in `build/`: the checks take it off its list, and `install` moves it away rather than copying it.
- VS Code's web server starts programs that stay when it is stopped: `check/vscode.py` stops the whole group. It keeps 600 MB in `build/vscode`, which can be deleted.
- `app/icon.icns` is drawn from `app/icon.svg` (pictures of 16 to 1024 pixels, then `iconutil`).

## Next

1. Linux: the same Electron, in a folder with a `.desktop` file (`MimeType=text/markdown`). Recent Ubuntu versions block Electron's sandbox unless it is installed with rights of its own: look at that first, and do not turn the sandbox off.
2. Ready-made downloads. On a Mac they show a warning unless Apple is paid 99 USD a year.
3. Windows: never tried.
