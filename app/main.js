// levelmd as an app: one window for each file. The page (../page) shows it, keep.js keeps it in step with the disk.
//
//   levelmd [file.md ...]      --hidden: nothing shows on the screen (for the checks)

"use strict";
const { app, BrowserWindow, Menu, dialog, nativeTheme, protocol, session, shell } = require("electron");
const fs = require("fs"), path = require("path"), { fileURLToPath, pathToFileURL } = require("url");
const { keep, linked } = require("../keep.js");

const PAGE = path.join(__dirname, "..", "page"), MARKDOWN = ["md", "markdown"];
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css" };
const PICTURES = { ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp", ".avif": "image/avif", ".bmp": "image/bmp", ".ico": "image/x-icon", ".svg": "image/svg+xml" };
const mac = process.platform === "darwin", hidden = process.argv.includes("--hidden");

// ---- a window for each file

const windows = new Map();               // path -> window
function open(file) {
  const name = path.basename(file), refuse = (words) => { if (hidden) console.log(`refused ${name}: ${words}`); else dialog.showErrorBox(name, words); };
  let keeper, win;
  try { file = fs.realpathSync(file); } catch { return refuse("There is no such file."); }
  if (windows.has(file)) return hidden || windows.get(file).show();
  const tell = (what) => { if (!win.isDestroyed()) win.webContents.send("host", what); };
  try { keeper = keep(file, tell); } catch (error) { return refuse(error.message); }

  win = new BrowserWindow({
    ...place(), show: false, title: name, backgroundColor: nativeTheme.shouldUseDarkColors ? "#14171c" : "#ffffff",
    webPreferences: { preload: path.join(__dirname, "preload.js"), sandbox: true, contextIsolation: true, nodeIntegration: false, spellcheck: false, backgroundThrottling: !hidden },
  });
  windows.set(file, win);
  if (mac) win.setRepresentedFilename(file);
  app.addRecentDocument(file);
  win.webContents.ipc.on("page", (_, what) => {
    if (what.ready) { tell({ path: file.replace(app.getPath("home") + path.sep, `~${path.sep}`), folder: pathToFileURL(path.dirname(file) + path.sep).href.replace(/^file:\/\//, "disk://local") }); keeper.start(); }
    if (what.typed) keeper.typed(what.typed);
    if (what.save) keeper.save();
    if (what.choose) keeper.choose(what.choose);
    if (what.open) { const to = linked(file, what.open); if (to?.web) shell.openExternal(to.web); if (to?.file) open(to.file); }
  });
  win.on("close", (event) => {
    fs.writeFileSync(sizes(), JSON.stringify(win.getNormalBounds()));
    if (keeper.save()) return;
    const leave = !hidden && dialog.showMessageBoxSync(win, { type: "warning", message: `${name} is not saved.`, detail: "Stay to see why at the top of its window.", buttons: ["Stay", "Close without saving"], defaultId: 0, cancelId: 0 }) === 1;
    if (!leave) event.preventDefault();
  });
  win.on("closed", () => { keeper.save(); keeper.close(); windows.delete(file); });
  win.once("ready-to-show", () => { if (!hidden) win.show(); });
  win.loadURL("page://levelmd/index.html");
}
const sizes = () => path.join(app.getPath("userData"), "window.json");
function place() {                       // as large as the last one closed, a little lower than the one in front
  let last = {};
  try { last = JSON.parse(fs.readFileSync(sizes(), "utf8")); } catch { /* the first time */ }
  const front = (BrowserWindow.getFocusedWindow() ?? [...windows.values()].at(-1))?.getBounds();
  return { width: last.width ?? 1400, height: last.height ?? 900, ...(front && { x: front.x + 28, y: front.y + 28 }) };
}
async function choose() {                // no file was given
  const { filePaths } = await dialog.showOpenDialog({ properties: ["openFile", "multiSelections"], filters: [{ name: "Markdown", extensions: MARKDOWN }] });
  filePaths.forEach(open);
  if (!windows.size) app.quit();
}

// ---- the menu

function menu() {
  const send = (what) => () => BrowserWindow.getFocusedWindow()?.webContents.send("host", { do: what }), line = { type: "separator" };
  return Menu.buildFromTemplate([
    ...(mac ? [{ role: "appMenu" }] : []),
    { label: "File", submenu: [
      { label: "Open…", accelerator: "CmdOrCtrl+O", click: choose },
      ...(mac ? [{ label: "Open Recent", role: "recentDocuments", submenu: [{ label: "Clear Menu", role: "clearRecentDocuments" }] }] : []),
      line, { role: mac ? "close" : "quit" },
    ] },
    { label: "Edit", submenu: [
      { label: "Undo", accelerator: "CmdOrCtrl+Z", click: send("undo") }, { label: "Redo", accelerator: mac ? "Shift+Cmd+Z" : "Ctrl+Y", click: send("redo") },
      line, { role: "cut" }, { role: "copy" }, { role: "paste" }, { label: "Select All", accelerator: "CmdOrCtrl+A", click: send("selectAll") },
      line, { label: "Find…", accelerator: "CmdOrCtrl+F", click: send("find") }, { label: "Find Next", accelerator: "CmdOrCtrl+G", click: send("next") }, { label: "Find Previous", accelerator: "Shift+CmdOrCtrl+G", click: send("previous") },
    ] },
    { label: "View", submenu: [
      { label: "Text Alone", accelerator: "CmdOrCtrl+1", click: send("text") }, { label: "Text and Page", accelerator: "CmdOrCtrl+2", click: send("both") }, { label: "Page Alone", accelerator: "CmdOrCtrl+3", click: send("page") },
      line, { role: "resetZoom" }, { role: "zoomIn" }, { role: "zoomOut" }, line, { role: "togglefullscreen" },
    ] },
    { role: "windowMenu" },
  ]);
}

// ---- nothing comes from the network, or goes to it

protocol.registerSchemesAsPrivileged([{ scheme: "page", privileges: { standard: true, secure: true } }, { scheme: "disk", privileges: { standard: true } }]);
const nothing = () => new Response(null, { status: 404 });
const give = async (file, type, more) => { try { return type ? new Response(await fs.promises.readFile(file), { headers: { "Content-Type": type, "Cache-Control": "no-store", ...more } }) : nothing(); } catch { return nothing(); } };
function serve() {
  protocol.handle("page", ({ url }) => { const file = path.join(PAGE, decodeURIComponent(new URL(url).pathname)); return file.startsWith(PAGE + path.sep) ? give(file, TYPES[path.extname(file)]) : nothing(); });
  protocol.handle("disk", ({ url }) => { const file = fileURLToPath("file://" + new URL(url).pathname); return give(file, PICTURES[path.extname(file).toLowerCase()], { "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'" }); }); // pictures only
  session.defaultSession.webRequest.onBeforeRequest(({ url }, answer) => answer({ cancel: !/^(page|disk|data|devtools):/.test(url) }));
  session.defaultSession.setPermissionRequestHandler((_, __, answer) => answer(false));
}
app.on("web-contents-created", (_, contents) => {
  contents.on("will-navigate", (event) => event.preventDefault());
  contents.setWindowOpenHandler(() => ({ action: "deny" }));
  contents.on("context-menu", (_, { editFlags, isEditable, selectionText }) => { if (!hidden && (isEditable || selectionText)) Menu.buildFromTemplate([{ role: "cut", enabled: editFlags.canCut }, { role: "copy", enabled: editFlags.canCopy }, { role: "paste", enabled: editFlags.canPaste }]).popup(); });
});

// ---- start: one levelmd at a time, which gets every file

if (hidden) app.setActivationPolicy?.("prohibited");
const asked = process.argv.slice(app.isPackaged ? 1 : 2).filter((arg) => !arg.startsWith("-")).map((arg) => path.resolve(arg)); // on the command line
app.on("open-file", (event, file) => { event.preventDefault(); if (app.isReady()) open(file); else asked.push(file); }); // from the Finder, perhaps before all is ready
app.on("window-all-closed", () => app.quit());
if (!app.requestSingleInstanceLock({ asked })) app.quit();
else {
  app.on("second-instance", (_, __, ___, { asked: more }) => more.forEach(open));
  app.whenReady().then(() => {
    serve();
    Menu.setApplicationMenu(menu());
    asked.forEach(open);
    if (!windows.size) { if (hidden) app.quit(); else choose(); }
  });
}
