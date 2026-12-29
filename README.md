# levelmd

Edit Markdown files with the text on the left, the page it makes on the right, and **the two kept level**: each paragraph, list item and table row stands beside its own text, under a single scrollbar.

It comes as a small program for the Mac, and as an extension for VS Code. Both show the same page and work on the files of your disk. There is no account, no server, and nothing goes to the network.

## Install

There is nothing to download ready-made yet: it is built on your Mac, in one step. You need [pixi](https://pixi.sh).

```bash
git clone https://github.com/MichaelMathieu/levelmd.git
cd levelmd
pixi run install
```

This puts **levelmd** in Applications and, when VS Code is there, its extension in VS Code. To have every `.md` file open in levelmd from the Finder: select one, *File > Get Info*, *Open with*, levelmd, *Change All*.

It never updates by itself. To update it: `git pull`, then `pixi run install` again.

## In VS Code

A `.md` file opens in levelmd: from the explorer, or by a click on a link to it, in a chat with a coding agent for instance. Diffs stay as VS Code shows them. For the plain text, right-click the tab and choose *Reopen Editor With*. It needs VS Code 1.151 or later.

## Good to know

- **One side alone**: choose *Text*, *Both* or *Page* at the top right. In the program they are in the *View* menu too: Cmd+1, 2 and 3. You stay where you were in the file. A file opens with both.
- **Saving** is by itself, about half a second after you stop typing, and when a window closes.
- **When something else changes the file** (an agent, git), the page follows at once, without moving your cursor or what you are reading. If you both changed it, nothing is written over: you choose *Keep mine* or *Take theirs*.
- **HTML inside a file** is shown as text, except `br`, `kbd`, `sub`, `sup` and `del`. Pictures of your disk show; pictures from the web are not loaded.
- **Not there yet**: Linux and Windows, Mermaid diagrams, footnotes, front matter, spell-check.

## Working on it

| File | What it does |
|---|---|
| `page/` | the page: `page.js` the text and the keys, `level.js` Markdown to page and the two sides kept level, `pieces.js` what someone else changed |
| `keep.js` | a file kept in step with the disk: reading, saving, and the question when both changed |
| `app/` | the program: [Electron](https://www.electronjs.org), one window for each file |
| `vscode/` | the extension |
| `build.py` | makes both. It downloads the official Electron, checks it, and nothing else |

`pixi run check` drives the built program, and `pixi run check-vscode` the extension in a VS Code of its own. Neither shows anything on the screen.

## Licence

[MIT](LICENSE). It includes [CodeMirror 5](https://codemirror.net/5/) and [marked](https://marked.js.org), both MIT: their licences are in `page/vendor/`.
