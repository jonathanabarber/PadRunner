/* PadRunner Teams - Firebase (Auth + Firestore). Loaded only when someone opens Teams, so the free app stays light.
   Data model (see firestore.rules):
     users/{uid}                       { name, email, companyId }
     invites/{code}                    { companyId, companyName, role, createdBy, createdAt }
     companies/{cid}                   { name, ownerUid, createdAt }
     companies/{cid}/members/{uid}     { name, email, role: admin|dispatcher|driver, invite, onShift, status: off|driving|onsite,
                                         loc: {lat, lon, acc, at}, jobId, updatedAt }
     companies/{cid}/jobs/{jid}        { well: {sid, name, api, operator, county, state, lat, lon}, assignee, assigneeName,
                                         date: YYYY-MM-DD, arriveBy: HH:MM, notes, status: assigned|enroute|onsite|done|cancelled,
                                         createdBy, createdByName, createdAt, updatedAt, times: {enroute, onsite, done} }
   Location is only written while the member is ON SHIFT and the app is open. Going off shift clears it. */
const V = '10.12.2', B = `https://www.gstatic.com/firebasejs/${V}`;
const {initializeApp} = await import(`${B}/firebase-app.js`);
const A = await import(`${B}/firebase-auth.js`);
const F = await import(`${B}/firebase-firestore.js`);

const cfg = (window.NWF_CONFIG || {}).firebase;
const app = initializeApp(cfg);
const auth = A.getAuth(app);
const db = F.getFirestore(app);
const now = () => Date.now();
const today = (d = 0) => { const t = new Date(); t.setDate(t.getDate() + d); return t.toLocaleDateString('en-CA'); };   // YYYY-MM-DD local

const st = {ready: false, user: null, profile: null, company: null, member: null, members: [], jobs: [], error: null};
const subs = new Set(); let unsub = [];
const emit = () => subs.forEach(f => { try { f(st); } catch (e) { console.error(e); } });
const boss = () => st.member && (st.member.role === 'admin' || st.member.role === 'dispatcher');
const mref = (uid = st.user.uid) => F.doc(db, 'companies', st.company.id, 'members', uid);

function stopListeners() { unsub.forEach(u => u()); unsub = []; st.company = null; st.member = null; st.members = []; st.jobs = []; }
async function attachCompany(cid) {
  stopListeners();
  if (!cid) { emit(); return; }
  const c = await F.getDoc(F.doc(db, 'companies', cid));
  if (!c.exists()) { emit(); return; }
  st.company = {id: cid, ...c.data()};
  unsub.push(F.onSnapshot(F.doc(db, 'companies', cid, 'members', st.user.uid), s => {
    st.member = s.exists() ? {id: s.id, ...s.data()} : null;
    if (!st.member) { stopListeners(); emit(); return; }
    listenJobs(); emit();
  }));
  unsub.push(F.onSnapshot(F.collection(db, 'companies', cid, 'members'), s => { st.members = s.docs.map(d => ({id: d.id, ...d.data()})); emit(); }));
}
let jobsUnsub = null, jobsMode = '';
function listenJobs() {
  const mode = boss() ? 'all' : 'mine'; if (mode === jobsMode && jobsUnsub) return;
  if (jobsUnsub) jobsUnsub(); jobsMode = mode;
  const col = F.collection(db, 'companies', st.company.id, 'jobs');
  const q = mode === 'all' ? F.query(col, F.where('date', '>=', today(-2))) : F.query(col, F.where('assignee', '==', st.user.uid));
  jobsUnsub = F.onSnapshot(q, s => {
    st.jobs = s.docs.map(d => ({id: d.id, ...d.data()})).filter(j => j.status !== 'cancelled' || mode === 'all')
      .sort((a, b) => (a.date + (a.arriveBy || '')).localeCompare(b.date + (b.arriveBy || '')));
    emit();
  });
  unsub.push(() => { if (jobsUnsub) jobsUnsub(); jobsUnsub = null; jobsMode = ''; });
}

A.onAuthStateChanged(auth, async u => {
  st.user = u ? {uid: u.uid, email: u.email, name: u.displayName || ''} : null; st.profile = null;
  stopListeners();
  if (u) {
    try {
      const p = await F.getDoc(F.doc(db, 'users', u.uid));
      st.profile = p.exists() ? p.data() : null;
      await attachCompany(st.profile && st.profile.companyId);
    } catch (e) { st.error = e.message; console.error(e); }
  }
  st.ready = true; emit();
});

// ---------------------------------------------------------------- location while on shift
let watch = null, lastSent = null;
function shareLocation(on) {
  if (watch != null) { navigator.geolocation.clearWatch(watch); watch = null; }
  if (!on || !navigator.geolocation) return;
  watch = navigator.geolocation.watchPosition(p => {
    const c = {lat: +p.coords.latitude.toFixed(6), lon: +p.coords.longitude.toFixed(6), acc: Math.round(p.coords.accuracy || 0), at: now()};
    const moved = !lastSent || Math.hypot((c.lat - lastSent.lat) * 69, (c.lon - lastSent.lon) * 58) > 0.1;   // ~0.1 mi
    if (!lastSent || moved || c.at - lastSent.at > 60000) {
      lastSent = c;
      F.updateDoc(mref(), {loc: c, updatedAt: now(), ...(st.member && st.member.status === 'off' ? {status: 'driving'} : {})}).catch(e => console.warn('loc', e));
    }
  }, e => console.warn('geo', e), {enableHighAccuracy: true, maximumAge: 20000, timeout: 30000});
}

const Team = {
  get state() { return st; }, on(f) { subs.add(f); f(st); return () => subs.delete(f); }, isBoss: boss, today,
  async signUp(name, email, pw) {
    const c = await A.createUserWithEmailAndPassword(auth, email, pw);
    await A.updateProfile(c.user, {displayName: name});
    await F.setDoc(F.doc(db, 'users', c.user.uid), {name, email, companyId: null, createdAt: now()});
    st.user = {uid: c.user.uid, email, name}; st.profile = {name, email, companyId: null}; emit();
  },
  signIn: (email, pw) => A.signInWithEmailAndPassword(auth, email, pw),
  resetPassword: email => A.sendPasswordResetEmail(auth, email),
  async signOut() { if (st.member && st.member.onShift) await Team.setShift(false); await A.signOut(auth); },
  async createCompany(name) {
    const ref = F.doc(F.collection(db, 'companies'));
    await F.setDoc(ref, {name, ownerUid: st.user.uid, createdAt: now()});
    await F.setDoc(F.doc(db, 'companies', ref.id, 'members', st.user.uid),
      {name: st.profile?.name || st.user.name || st.user.email, email: st.user.email, role: 'admin', onShift: false, status: 'off', joinedAt: now(), updatedAt: now()});
    await F.updateDoc(F.doc(db, 'users', st.user.uid), {companyId: ref.id});
    st.profile = {...(st.profile || {}), companyId: ref.id}; await attachCompany(ref.id); return ref.id;
  },
  async makeInvite(role = 'driver') {
    const ABC = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'; let code = '';
    for (let i = 0; i < 6; i++) code += ABC[Math.floor(Math.random() * ABC.length)];
    await F.setDoc(F.doc(db, 'invites', code), {companyId: st.company.id, companyName: st.company.name, role, createdBy: st.user.uid, createdAt: now()});
    return code;
  },
  async join(code) {
    code = code.trim().toUpperCase().replace(/[^A-Z0-9]/g, '');
    const inv = await F.getDoc(F.doc(db, 'invites', code));
    if (!inv.exists()) throw new Error('That invite code was not found. Check it with your dispatcher.');
    const {companyId, role} = inv.data();
    await F.setDoc(F.doc(db, 'companies', companyId, 'members', st.user.uid),
      {name: st.profile?.name || st.user.name || st.user.email, email: st.user.email, role, invite: code, onShift: false, status: 'off', joinedAt: now(), updatedAt: now()});
    await F.updateDoc(F.doc(db, 'users', st.user.uid), {companyId});
    st.profile = {...(st.profile || {}), companyId}; await attachCompany(companyId);
  },
  async leave() {
    if (!st.company) return;
    await Team.setShift(false).catch(() => {});
    await F.deleteDoc(mref()); await F.updateDoc(F.doc(db, 'users', st.user.uid), {companyId: null});
    st.profile = {...(st.profile || {}), companyId: null}; stopListeners(); emit();
  },
  async setShift(on) {
    await F.updateDoc(mref(), on ? {onShift: true, status: 'driving', updatedAt: now()} : {onShift: false, status: 'off', loc: null, jobId: null, updatedAt: now()});
    lastSent = null; shareLocation(on);
  },
  resumeShift() { if (st.member && st.member.onShift && watch == null) shareLocation(true); },
  async setRole(uid, role) { await F.updateDoc(mref(uid), {role, updatedAt: now()}); },
  async removeMember(uid) { await F.deleteDoc(mref(uid)); },
  async assignJob({well, assignee, date, arriveBy, notes}) {
    const m = st.members.find(x => x.id === assignee);
    await F.addDoc(F.collection(db, 'companies', st.company.id, 'jobs'), {well, assignee, assigneeName: m ? m.name : '', date, arriveBy: arriveBy || '',
      notes: notes || '', status: 'assigned', createdBy: st.user.uid, createdByName: st.member.name, createdAt: now(), updatedAt: now(), times: {}});
  },
  async setJob(jid, patch) { await F.updateDoc(F.doc(db, 'companies', st.company.id, 'jobs', jid), {...patch, updatedAt: now()}); },
  async jobStatus(jid, status) {
    const j = st.jobs.find(x => x.id === jid); if (!j || j.status === status) return;
    await F.updateDoc(F.doc(db, 'companies', st.company.id, 'jobs', jid), {status, updatedAt: now(), times: {...(j.times || {}), [status]: now()}});
    if (st.member && st.member.onShift) await F.updateDoc(mref(), {status: status === 'onsite' ? 'onsite' : status === 'done' ? 'driving' : 'driving', jobId: status === 'done' ? null : jid, updatedAt: now()}).catch(() => {});
  },
  myActiveJobFor(sid) { return st.user && st.jobs.find(j => j.assignee === st.user.uid && j.well && j.well.sid === sid && !['done', 'cancelled'].includes(j.status)); },
};
window.Team = Team;
window.dispatchEvent(new Event('team-ready'));
export default Team;
