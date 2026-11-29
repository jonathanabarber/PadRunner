// Fake Firebase Auth for tests: accounts in localStorage (shared by tabs), signed-in user per tab (sessionStorage)
const acc = () => JSON.parse(localStorage.getItem('fake_auth') || '{}'), saveAcc = a => localStorage.setItem('fake_auth', JSON.stringify(a));
let cur = null; const subs = new Set();
const fire = () => setTimeout(() => subs.forEach(f => f(cur)), 0);
const restore = () => { const u = sessionStorage.getItem('fake_uid'); const a = Object.values(acc()).find(x => x.uid === u); cur = a ? {uid: a.uid, email: a.email, displayName: a.name} : null; };
restore();
export function getAuth() { return {get currentUser() { return cur; }}; }
export function onAuthStateChanged(_, cb) { subs.add(cb); setTimeout(() => cb(cur), 0); return () => subs.delete(cb); }
const err = code => Object.assign(new Error('Firebase: Error (' + code + ').'), {code});
export async function createUserWithEmailAndPassword(_, email, pw) {
  const a = acc(); if (a[email]) throw err('auth/email-already-in-use'); if (pw.length < 6) throw err('auth/weak-password');
  a[email] = {uid: 'u' + Math.random().toString(36).slice(2, 10), email, pw, name: ''}; saveAcc(a);
  cur = {uid: a[email].uid, email, displayName: ''}; sessionStorage.setItem('fake_uid', cur.uid); fire(); return {user: cur};
}
export async function signInWithEmailAndPassword(_, email, pw) {
  const a = acc()[email]; if (!a || a.pw !== pw) throw err('auth/invalid-credential');
  cur = {uid: a.uid, email, displayName: a.name}; sessionStorage.setItem('fake_uid', cur.uid); fire(); return {user: cur};
}
export async function signOut() { cur = null; sessionStorage.removeItem('fake_uid'); fire(); }
export async function updateProfile(u, p) { const a = acc(); const k = Object.keys(a).find(e => a[e].uid === u.uid); if (k) { a[k].name = p.displayName; saveAcc(a); } u.displayName = p.displayName; }
export async function sendPasswordResetEmail() {}
