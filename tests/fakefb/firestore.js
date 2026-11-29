// Fake Firestore for tests: whole database in localStorage so several tabs see the same data (storage events = realtime)
const load = () => JSON.parse(localStorage.getItem('fake_db') || '{}'), store = d => localStorage.setItem('fake_db', JSON.stringify(d));
const listeners = new Set();
const notify = () => listeners.forEach(l => l());
addEventListener('storage', e => { if (e.key === 'fake_db') notify(); });
const join = segs => segs.join('/');
const rid = () => Math.random().toString(36).slice(2, 12);
export function getFirestore() { return {}; }
export function doc(a, ...segs) {
  if (a && a.type === 'col') { const id = rid(); return {type: 'doc', path: a.path + '/' + id, id}; }
  const path = join(segs); return {type: 'doc', path, id: segs[segs.length - 1]};
}
export function collection(_, ...segs) { return {type: 'col', path: join(segs)}; }
export function where(f, op, v) { return {f, op, v}; }
export function query(col, ...filters) { return {type: 'query', path: col.path, filters}; }
export function serverTimestamp() { return Date.now(); }
const snapDoc = (path, d) => ({id: path.split('/').pop(), exists: () => d !== undefined, data: () => d === undefined ? undefined : JSON.parse(JSON.stringify(d))});
export async function getDoc(ref) { return snapDoc(ref.path, load()[ref.path]); }
export async function setDoc(ref, data, opt) { const d = load(); d[ref.path] = opt && opt.merge ? {...(d[ref.path] || {}), ...data} : data; store(d); notify(); }
export async function updateDoc(ref, patch) { const d = load(); if (!d[ref.path]) throw Object.assign(new Error('No document to update'), {code: 'not-found'}); d[ref.path] = {...d[ref.path], ...patch}; store(d); notify(); }
export async function addDoc(col, data) { const ref = doc(col); await setDoc(ref, data); return ref; }
export async function deleteDoc(ref) { const d = load(); delete d[ref.path]; store(d); notify(); }
const test = (v, op, x) => op === '==' ? v === x : op === '>=' ? v >= x : op === '<=' ? v <= x : op === '>' ? v > x : op === '<' ? v < x : false;
function run(t) {
  const d = load();
  if (t.type === 'doc') return snapDoc(t.path, d[t.path]);
  const pre = t.path + '/', docs = Object.keys(d).filter(k => k.startsWith(pre) && !k.slice(pre.length).includes('/'))
    .filter(k => (t.filters || []).every(f => test(d[k][f.f], f.op, f.v))).map(k => snapDoc(k, d[k]));
  return {docs, size: docs.length, empty: !docs.length};
}
export function onSnapshot(t, cb) {
  let last = null;
  const l = () => { const s = run(t), key = JSON.stringify(t.type === 'doc' ? s.data() ?? null : s.docs.map(x => [x.id, x.data()])); if (key !== last) { last = key; try { cb(s); } catch (e) { console.error(e); } } };
  listeners.add(l); setTimeout(l, 0); return () => listeners.delete(l);
}
