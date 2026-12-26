// The only door between the page and the app: messages, both ways.

const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("host", { send: (what) => ipcRenderer.send("page", what), on: (hear) => ipcRenderer.on("host", (_, what) => hear(what)) });
