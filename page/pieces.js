// What someone else changed in a text, piece by piece.

const lines = (text) => text.match(/[^\n]*\n|[^\n]+$/g) ?? [];
const once = (list) => { const at = new Map(); list.forEach((line, i) => at.set(line, at.has(line) ? -1 : i)); return at; }; // line -> its place, -1 when it is there several times

/** What to replace in `old` to make it `now`: [from, to, words], the last piece first, so that the places of the others stay true. */
export function pieces(old, now) {
  const was = lines(old), is = lines(now), there = once(is);
  // The lines found once in each text, and in the same order (the most of them that can be), have not changed: the pieces are what is between them.
  const ends = [], before = new Map(), same = [];
  for (const [line, i] of once(was)) {
    const j = there.get(line) ?? -1, one = [i, j];
    if (i < 0 || j < 0) continue;
    const at = !ends.length || ends.at(-1)[1] < j ? ends.length : ends.findIndex((end) => end[1] > j);
    before.set(one, ends[at - 1]);
    ends[at] = one;
  }
  for (let one = ends.at(-1); one; one = before.get(one)) same.push(one);

  const found = [];
  let end = old.length, wasEnd = was.length, isEnd = is.length;
  for (const [i, j] of [...same, [-1, -1]]) {
    const a = was.slice(i + 1, wasEnd).join(""), b = is.slice(j + 1, isEnd).join(""), from = end - a.length, most = Math.min(a.length, b.length);
    let head = 0, tail = 0;
    while (head < most && a[head] === b[head]) head++;
    while (tail < most - head && a.at(-1 - tail) === b.at(-1 - tail)) tail++;
    if (a !== b) found.push([from + head, end - tail, b.slice(head, b.length - tail)]);
    end = from - (was[i]?.length ?? 0); wasEnd = i; isEnd = j;
  }
  return found;
}
