# levelmd

Edit the Markdown files on your disk in the browser: the text on the left, the page it makes on the right, and **the two kept level**. Each paragraph, list item and table row stands beside its own text, under a single scrollbar.

**Open it: <https://michaelmathieu.github.io/levelmd/>** (Chrome, Edge or Chromium on a computer)

There is no server and no account. The page reads and writes your files itself, through the browser; they are not sent anywhere.

## Links to a file

1. On the start page, **Add a folder** and choose one, `notes` for instance.
2. This link now opens a file in it, on this computer:

   ```
   https://michaelmathieu.github.io/levelmd/#notes/path/to/file.md
   ```

If the browser asks again at the next visit, choose **Allow on every visit**: links then open with no question. A link to a folder that was never added asks for it.

The link starts with the folder's *name*, not its place on the disk. Spaces and accents are written as in any address (`%20`).

This suits a coding agent that wants you to review what it wrote. Tell it, in its instructions file: "To have me edit a Markdown file of this repository, give me the link `https://michaelmathieu.github.io/levelmd/#<repository folder>/<path of the file>`."

## Good to know

- **Saving** is by itself, about half a second after you stop typing.
- **When something else changes the file** (an agent, git), the page follows within a second or so. If you both changed it, nothing is written over: you choose *Keep mine* or *Take theirs*.
- **Some folders are refused** by the browser as a whole, such as your home folder or Documents. Add a folder inside it, or use **Open a file**.
- **Firefox and Safari** do not let a page edit files on the disk. Brave turns this off by default.
- **HTML inside a file** is shown as text, except `br`, `kbd`, `sub`, `sup` and `del`. Pictures from the web are not loaded; those in the folder are.
- **Not there yet**: opening from the Finder or another file manager, a VS Code extension, Mermaid diagrams, footnotes, front matter, the browser's spell-check.

## Working on it

Plain JavaScript, no build step. With [pixi](https://pixi.sh):

```bash
pixi run serve
pixi run check
```

`serve` gives <http://localhost:8140>; `check` drives the page in a headless Chrome, which must be installed.

| File | What it does |
|---|---|
| `app.js` | the page: the link, the start page, keeping in step with the disk |
| `files.js` | the folders the browser was allowed to open; reading and writing |
| `level.js` | Markdown to page, and the two sides kept level |
| `sw.js` | opens the page without a network |

## Licence

[MIT](LICENSE). It includes [CodeMirror 5](https://codemirror.net/5/) and [marked](https://marked.js.org), both MIT: their licences are in `vendor/`.
