// levelmd in VS Code: the same page, in a tab. A click on a .md file, or on a link to one, opens it there; diffs stay as they are (package.json).

"use strict";
const vscode = require("vscode"), fs = require("fs"), path = require("path");
const { keep, linked } = require("../keep.js");

const keepers = new Set();

function show(file, panel, page) {
  const { webview } = panel, name = path.basename(file), address = (uri) => webview.asWebviewUri(uri).toString();
  const keeper = keep(fs.realpathSync(file), (what) => webview.postMessage(what));
  keepers.add(keeper);
  webview.options = { enableScripts: true, localResourceRoots: [page, vscode.Uri.file(path.dirname(file)), ...(vscode.workspace.workspaceFolders ?? []).map(({ uri }) => uri)] };
  webview.onDidReceiveMessage((what) => {
    if (what.ready) { webview.postMessage({ path: vscode.workspace.asRelativePath(file), folder: address(vscode.Uri.file(path.dirname(file))) + "/" }); keeper.start(); }
    if (what.typed) keeper.typed(what.typed);
    if (what.save) keeper.save();
    if (what.choose) keeper.choose(what.choose);
    if (what.open) { const to = linked(file, what.open); if (to?.web) vscode.env.openExternal(vscode.Uri.parse(to.web)); if (to?.file) vscode.commands.executeCommand("vscode.open", vscode.Uri.file(to.file)); }
  });
  panel.onDidDispose(async () => {
    if (!keeper.save() && await vscode.window.showWarningMessage(`${name} was closed with changes that are not saved.`, { modal: true, detail: "The file changed on the disk meanwhile, or it could not be written." }, "Save mine")) keeper.choose("mine");
    keeper.close(); keepers.delete(keeper);
  });
  webview.html = fs.readFileSync(path.join(page.fsPath, "index.html"), "utf8")
    .replace(/(href|src)="([^":]+)"/g, (_, kind, to) => `${kind}="${address(vscode.Uri.joinPath(page, to))}"`)
    .replaceAll("'self'", webview.cspSource).replace("disk:", webview.cspSource);
}

exports.activate = (context) => {
  const page = vscode.Uri.joinPath(context.extensionUri, "page"), nothing = async () => {};
  context.subscriptions.push(vscode.window.registerCustomEditorProvider("levelmd", {
    openCustomDocument: (uri) => ({ uri, dispose() {} }),
    resolveCustomEditor: (document, panel) => show(document.uri.fsPath, panel, page),
    onDidChangeCustomDocument: new vscode.EventEmitter().event, // never: VS Code has nothing to save, keep.js does it as in the app
    saveCustomDocument: nothing, revertCustomDocument: nothing, backupCustomDocument: async () => ({ id: "", delete() {} }),
    saveCustomDocumentAs: (document, to) => vscode.workspace.fs.copy(document.uri, to, { overwrite: true }),
  }, { webviewOptions: { retainContextWhenHidden: true } }));
};
exports.deactivate = () => { for (const keeper of keepers) keeper.save(); };
