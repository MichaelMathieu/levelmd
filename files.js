// The folders the browser was allowed to open, and the files in them. Nothing here touches the page.

const RW = { mode: "readwrite" };
const done = (request) => new Promise((ok, no) => { request.onsuccess = () => ok(request.result); request.onerror = () => no(request.error); });
const opening = indexedDB.open("levelmd", 1);
opening.onupgradeneeded = () => opening.result.createObjectStore("folders"); // name in the links -> the browser's handle on the folder
const db = done(opening);
const store = async (mode) => (await db).transaction("folders", mode).objectStore("folders");

export const names = async () => done((await store("readonly")).getAllKeys());
export const folder = async (name) => done((await store("readonly")).get(name));
export const keep = async (name, handle) => done((await store("readwrite")).put(handle, name));
export const forget = async (name) => done((await store("readwrite")).delete(name));

export const allowed = async (handle) => (await handle.queryPermission(RW)) === "granted";
export const ask = async (handle) => (await handle.requestPermission(RW)) === "granted"; // only from a click
export const chooseFolder = () => showDirectoryPicker(RW);
export const chooseFile = async () => (await showOpenFilePicker({ types: [{ description: "Markdown", accept: { "text/markdown": [".md", ".markdown"] } }] }))[0];

/** The name a new folder gets in links: its own, or with a number when another folder has it already. */
export async function freeName(handle) {
  for (let i = 1; ; i++) {
    const name = i === 1 ? handle.name : `${handle.name}-${i}`, other = await folder(name);
    if (!other || await other.isSameEntry(handle)) return name;
  }
}

/** The file at `path` (a list of names) in a folder. */
export async function find(root, path) {
  let at = root;
  for (const part of path.slice(0, -1)) at = await at.getDirectoryHandle(part);
  return at.getFileHandle(path.at(-1));
}

/** What a file holds, exactly. A file that is not UTF-8 throws: saving it would damage it. */
export async function read(handle) {
  return new TextDecoder("utf-8", { fatal: true, ignoreBOM: true }).decode(await (await handle.getFile()).arrayBuffer());
}

/** Write `raw` if the file still holds `base`. Gives back null, or what the file holds instead. The browser writes aside, then renames. */
export async function write(handle, raw, base) {
  let now = await read(handle);
  if (now !== base) return now;
  const out = await handle.createWritable();
  try {
    await out.write(raw);
    now = await read(handle);    // again, at the last moment
    if (now !== base) { await out.abort(); return now; }
    await out.close();
  } catch (error) { await out.abort().catch(() => {}); throw error; }
  return null;
}
