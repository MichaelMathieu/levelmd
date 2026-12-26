# levelmd: notes for coding agents

Read `README.md` first. This repository is **public**: nothing private in it, no real documents as test files, commits under a GitHub no-reply address.

- No server, no build step, no dependency beyond `vendor/`. GitHub Pages serves `main` as it is: a push is a release. Run `pixi run check` before each one.
- Folder permissions belong to the web address: another address or port asks everyone again and breaks their links.
- Every page under the same `github.io` address can use the folders allowed there. Do not publish untrusted pages under that account.
- Links are `#folder/path.md`. Keep that form: people have them in their notes.

## Traps

- CodeMirror's `inputStyle: "contenteditable"` loses accents that come from dictation or the accent menu when a key follows within 80 ms. Hence `"textarea"`, without spell-check.
- `level.js` keeps the blocks and gaps that did not change. Drawing everything again took 2.8 s a key on 3000 lines. The random edits in `check/check.py` compare what is kept with a fresh drawing.
- `addLineWidget` is given the `height`, or CodeMirror measures the whole page for each gap.
- The text box drops Windows line ends and the byte-order mark: `form` in `app.js` puts them back.
- The security policy in `index.html` forbids `eval`, so Playwright's `wait_for_function` does not work: use `until` in the check.
- The check uses the browser's private file system, which has the same handles as the disk. The real folder window and permission question are only checked by hand (Chrome 157 on macOS, 2026-12-26: "Allow on every visit" covers writing).

## Next

1. Open from the Finder and other file managers: a web app manifest with `file_handlers`, installed from the browser. Then an optional script that installs Chrome or Chromium when there is none, asking first.
2. A VS Code extension on the same page (`files.js` is the part to replace).
3. Windows: never tried.
