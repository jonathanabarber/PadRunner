/* PadRunner Teams - screens inside the app (uses app.js helpers: $, esc, S, save, openForm, toast, selectWell, wellById, title...).
   More tab: Team card (sign in, company, on-shift, invites, crew).  Saved tab: Jobs.  Well card: job banner + "Send to crew". */
(() => {
  const {$, esc, S, save, openForm, toast, selectWell, title, hasGPS, showView, MapView, share} = window.PR || {};
  const CFGF = (window.NWF_CONFIG || {}).firebase;
  if (!CFGF || !CFGF.apiKey) return;                 // Teams not configured on this build
  let T = null, loading = null;
  const ROLE = {admin: 'Admin', dispatcher: 'Dispatcher', driver: 'Driver'};
  const JST = {assigned: 'Assigned', enroute: 'En route', onsite: 'On location', done: 'Done', cancelled: 'Cancelled'};
  const dateLabel = d => { const t = T ? T.today() : '', tm = T ? T.today(1) : ''; return d === t ? 'Today' : d === tm ? 'Tomorrow' : new Date(d + 'T12:00').toLocaleDateString([], {weekday: 'short', month: 'short', day: 'numeric'}); };
  const hm12 = t => { if (!t) return ''; const [h, m] = t.split(':').map(Number); return new Date(2000, 0, 1, h, m).toLocaleTimeString([], {hour: 'numeric', minute: '2-digit'}); };
  const ago = t => { if (!t) return ''; const m = Math.round((Date.now() - t) / 60000); return m < 1 ? 'just now' : m < 60 ? m + ' min ago' : m < 1440 ? Math.round(m / 60) + ' h ago' : Math.round(m / 1440) + ' d ago'; };
  const err = e => toast((e && (e.message || e.code) || 'Something went wrong').replace(/^Firebase: /, '').replace(/\(auth\/[^)]+\)\.?/, '').trim());

  function load() {
    if (T) return Promise.resolve(T);
    if (!loading) loading = import('./team.js?v=' + (window.NWF_TEAM_V || 1)).then(m => { T = m.default || window.Team; T.on(render); S.teamOn = 1; save(); return T; })
      .catch(e => { loading = null; console.error(e); toast('Teams could not load (offline?)'); throw e; });
    return loading;
  }

  // ---------------------------------------------------------------- More tab card
  function render() {
    const card = $('#teamCard'); if (!card) return; card.classList.remove('hidden');
    const st = T ? T.state : null;
    let h = '<h3>PadRunner Teams</h3>';
    if (!T) h += `<p class="muted">For crews and dispatch: send wells to drivers, see who's on location, live crew map (only while on shift).</p>
      <button class="btn primary" id="tmOpen">Sign in or create a company</button>`;
    else if (!st.ready) h += '<p class="muted">Loading…</p>';
    else if (!st.user) h += `<p class="muted">Sign in to join your company's crew, or create a company to dispatch your own.</p>
      <div class="row"><button class="btn primary" id="tmIn">Sign in</button><button class="btn" id="tmUp">Create account</button></div>`;
    else if (!st.company || !st.member) h += `<p class="muted">Signed in as ${esc(st.user.email)}.</p>
      <div class="row"><button class="btn primary" id="tmJoin">Join with invite code</button><button class="btn" id="tmNew">Create a company</button></div>
      <div class="row"><button class="btn" id="tmOut">Sign out</button></div>`;
    else {
      const me = st.member, boss = T.isBoss();
      h += `<p class="tmco"><b>${esc(st.company.name)}</b> <span class="chip">${ROLE[me.role] || me.role}</span></p>
        <label class="switchrow"><span><b>On shift</b><br><small class="muted">Shares your location with ${esc(st.company.name)} only while on, and only while PadRunner is open.</small></span>
          <input type="checkbox" id="tmShift" ${me.onShift ? 'checked' : ''}></label>`;
      if (boss) {
        const crew = st.members.slice().sort((a, b) => (b.onShift - a.onShift) || a.name.localeCompare(b.name));
        h += `<div class="row"><button class="btn primary" id="tmInvD">Invite a driver</button>${me.role === 'admin' ? '<button class="btn" id="tmInvX">Invite a dispatcher</button>' : ''}</div>
          <a class="btn wide" href="dispatch.html" target="_blank" rel="noopener" style="margin-top:8px">Open dispatch board</a>
          <h4 class="tmh">Crew (${crew.length})</h4><div class="tmcrew">${crew.map(m => `<button class="tmmem" data-uid="${m.id}">
            <span class="dot ${m.onShift ? m.status || 'driving' : 'off'}"></span><span class="grow"><b>${esc(m.name)}</b> <small class="muted">${ROLE[m.role] || ''}</small><br>
            <small class="muted">${m.onShift ? (m.status === 'onsite' ? 'On location' : 'On shift') + (m.loc ? ' · seen ' + ago(m.loc.at) : '') : 'Off shift'}</small></span></button>`).join('')}</div>`;
      }
      h += `<div class="row" style="margin-top:10px"><button class="btn" id="tmOut">Sign out</button><button class="btn" id="tmLeave">Leave company</button></div>`;
    }
    card.innerHTML = h;
    const on = (id, f) => { const b = card.querySelector('#' + id); if (b) b.onclick = f; };
    on('tmOpen', () => load());
    on('tmIn', () => authForm(false)); on('tmUp', () => authForm(true));
    on('tmOut', () => T.signOut().catch(err));
    on('tmNew', () => openForm({title: 'Create a company', save: 'Create', html: `<label class="flabel" for="cName">Company name</label><input id="cName" class="text" placeholder="e.g. Red Dirt Well Service">
      <p class="muted">You'll be the admin. Then invite your drivers with a code.</p>`,
      onSave: b => { const n = b.querySelector('#cName').value.trim(); if (!n) return false; T.createCompany(n).then(() => toast('Company created')).catch(err); }}));
    on('tmJoin', () => openForm({title: 'Join your company', save: 'Join', html: `<label class="flabel" for="jCode">Invite code</label><input id="jCode" class="text" placeholder="6 letters, e.g. K7PQ2M" autocapitalize="characters">`,
      onSave: b => { T.join(b.querySelector('#jCode').value).then(() => toast('Joined ' + T.state.company.name)).catch(err); }}));
    on('tmLeave', () => { if (confirm('Leave ' + T.state.company.name + '? You can rejoin with a new invite code.')) T.leave().catch(err); });
    on('tmInvD', () => invite('driver')); on('tmInvX', () => invite('dispatcher'));
    const sh = card.querySelector('#tmShift'); if (sh) sh.onchange = () => T.setShift(sh.checked).then(() => toast(sh.checked ? 'On shift: sharing location' : 'Off shift: location sharing stopped')).catch(err);
    card.querySelectorAll('.tmmem').forEach(b => b.onclick = () => memberForm(b.dataset.uid));
    renderJobs();
    if (st && st.member && st.member.onShift) T.resumeShift();
  }
  function authForm(up) {
    openForm({title: up ? 'Create your account' : 'Sign in', save: up ? 'Create account' : 'Sign in', html: `
      ${up ? '<label class="flabel" for="aName">Your name</label><input id="aName" class="text" autocomplete="name">' : ''}
      <label class="flabel" for="aEmail">Email</label><input id="aEmail" class="text" type="email" autocomplete="email">
      <label class="flabel" for="aPw">Password</label><input id="aPw" class="text" type="password" autocomplete="${up ? 'new-password' : 'current-password'}" placeholder="${up ? 'at least 6 characters' : ''}">
      ${up ? '' : '<p><a href="#" id="aReset">Forgot password?</a></p>'}<p class="muted" id="aMsg"></p>`,
      onOpen: b => { const r = b.querySelector('#aReset'); if (r) r.onclick = ev => { ev.preventDefault(); const em = b.querySelector('#aEmail').value.trim(); if (!em) return toast('Type your email first');
        T.resetPassword(em).then(() => toast('Reset email sent')).catch(err); }; },
      onSave: b => {
        const em = b.querySelector('#aEmail').value.trim(), pw = b.querySelector('#aPw').value, nm = up ? b.querySelector('#aName').value.trim() : '';
        const msg = b.querySelector('#aMsg');
        if (!em || !pw || (up && !nm)) { msg.textContent = 'Fill in every field.'; return false; }
        msg.textContent = up ? 'Creating account…' : 'Signing in…';
        (up ? T.signUp(nm, em, pw) : T.signIn(em, pw)).then(() => { $('#form').classList.add('hidden'); toast(up ? 'Account created' : 'Signed in'); })
          .catch(e => { msg.textContent = (e.code || '').includes('password') || (e.code || '').includes('credential') ? 'Wrong email or password.' : (e.code || '').includes('email-already') ? 'That email already has an account. Sign in instead.' : (e.message || 'Could not sign in'); });
        return false;
      }});
  }
  function invite(role) {
    T.makeInvite(role).then(code => openForm({title: `Invite a ${role}`, save: 'Done', html: `
      <p class="muted">Have them install PadRunner, create an account (More → PadRunner Teams), tap <b>Join with invite code</b> and enter:</p>
      <p class="invcode">${code}</p>
      <button class="btn wide" id="invShare">Share code</button>`,
      onOpen: b => { b.querySelector('#invShare').onclick = () => share(`Join ${T.state.company.name} on PadRunner`, `Install PadRunner (${location.origin}${location.pathname}), go to More → PadRunner Teams → Join with invite code: ${code}`); },
      onSave: () => true})).catch(err);
  }
  function memberForm(uid) {
    const st = T.state, m = st.members.find(x => x.id === uid); if (!m) return;
    const admin = st.member.role === 'admin' && uid !== st.user.uid;
    openForm({title: m.name, save: admin ? 'Save' : 'Close', html: `<p class="muted">${esc(m.email || '')}</p>
      <p>${m.onShift ? (m.status === 'onsite' ? 'On location' : 'On shift') + (m.loc ? ` · last seen ${ago(m.loc.at)}` : '') : 'Off shift'}</p>
      ${m.loc && m.onShift ? `<button class="btn wide" id="mShow">Show on map</button>` : ''}
      ${admin ? `<label class="flabel" for="mRole">Role</label><select id="mRole" class="text">${['driver', 'dispatcher', 'admin'].map(r => `<option value="${r}"${r === m.role ? ' selected' : ''}>${ROLE[r]}</option>`).join('')}</select>` : ''}`,
      del: admin ? 'Remove from company' : '', onDelete: admin ? () => { if (confirm('Remove ' + m.name + '?')) T.removeMember(uid).catch(err); } : null,
      onOpen: b => { const s = b.querySelector('#mShow'); if (s) s.onclick = () => { $('#form').classList.add('hidden'); showView('map'); MapView.focus(m.loc.lat, m.loc.lon, 14); }; },
      onSave: b => { const r = b.querySelector('#mRole'); if (r && r.value !== m.role) T.setRole(uid, r.value).catch(err); }});
  }

  // ---------------------------------------------------------------- Saved > Jobs
  function renderJobs() {
    const st = T && T.state, segBtn = $('#jobsSegBtn'), el = $('#jobList'); if (!segBtn || !el) return;
    const inCo = !!(st && st.member); segBtn.classList.toggle('hidden', !inCo);
    if (!inCo) { el.innerHTML = ''; return; }
    const boss = T.isBoss(), mine = st.user.uid;
    const list = st.jobs.filter(j => j.status !== 'cancelled' && (boss || j.assignee === mine) && (j.status !== 'done' || j.date >= T.today(-1)));
    if (!list.length) { el.innerHTML = `<div class="empty">${boss ? 'No jobs yet. Open any well and tap <b>Send to crew</b>.' : 'No jobs assigned to you right now.'}</div>`; return; }
    let last = '';
    el.innerHTML = list.map(j => {
      const head = j.date !== last ? `<div class="sechead">${dateLabel(j.date)}</div>` : ''; last = j.date;
      return head + `<button class="item job" data-sid="${esc(j.well.sid)}"><span class="sw jobst ${j.status}"></span>
        <span class="main"><div class="t">${esc(j.well.name)}</div><div class="s">${esc(j.well.operator || '')} · ${esc(j.well.county || '')} Co.${j.well.state && j.well.state !== 'TX' ? ', ' + j.well.state : ''}${boss ? ' · ' + esc(j.assigneeName || '') : ''}</div>
        ${j.notes ? `<div class="s note1">${esc(j.notes)}</div>` : ''}</span>
        <span class="r">${j.arriveBy ? 'by ' + hm12(j.arriveBy) + '<br>' : ''}<small class="jchip ${j.status}">${JST[j.status]}</small></span></button>`;
    }).join('');
    el.querySelectorAll('.item.job').forEach(b => b.onclick = () => selectWell(b.dataset.sid, true));
  }

  // ---------------------------------------------------------------- well card: job banner + Send to crew
  window.onWellCard = (w, id) => {
    if (!T || !T.state.member) return;
    const st = T.state, body = $('#sheetBody'), job = T.myActiveJobFor(id);
    if (job) {
      const ban = document.createElement('div'); ban.className = 'jobban';
      ban.innerHTML = `<div><b>Job · ${dateLabel(job.date)}${job.arriveBy ? ' · arrive by ' + hm12(job.arriveBy) : ''}</b><br>
        <small>From ${esc(job.createdByName || 'dispatch')} · <span class="jchip ${job.status}">${JST[job.status]}</span></small>${job.notes ? `<p>${esc(job.notes)}</p>` : ''}</div>
        <div class="row">${job.status !== 'onsite' ? '<button class="btn" id="jOn">On location</button>' : ''}<button class="btn primary" id="jDone">Job done</button></div>`;
      body.querySelector('.big').before(ban);
      const a = ban.querySelector('#jOn'); if (a) a.onclick = () => T.jobStatus(job.id, 'onsite').then(() => selectWell(id)).catch(err);
      ban.querySelector('#jDone').onclick = () => T.jobStatus(job.id, 'done').then(() => { toast('Job done'); selectWell(id); }).catch(err);
      if (job.arriveBy) { S.arriveBy = job.arriveBy; const t = $('#arrTime'); if (t) { t.value = job.arriveBy; t.dispatchEvent(new Event('change')); } }
    }
    if (T.isBoss()) {
      const others = st.jobs.filter(j => j.well && j.well.sid === id && !['done', 'cancelled'].includes(j.status));
      if (others.length) { const p = document.createElement('p'); p.className = 'visits'; p.textContent = 'Crew: ' + others.map(j => `${j.assigneeName} (${JST[j.status].toLowerCase()}, ${dateLabel(j.date).toLowerCase()})`).join(', '); body.querySelector('.big').before(p); }
      if (hasGPS(w)) {
        const rows = body.querySelectorAll('.row'), row = rows[rows.length - 1]; const b = document.createElement('button'); b.className = 'btn primary'; b.id = 'bSend'; b.textContent = 'Send to crew';
        row.prepend(b); b.onclick = () => sendForm(w, id);
      }
    }
  };
  function sendForm(w, id) {
    const st = T.state, crew = st.members.slice().sort((a, b) => (b.onShift - a.onShift) || a.name.localeCompare(b.name));
    openForm({title: 'Send to crew', save: 'Send', html: `<p class="muted" style="margin-top:-4px">${esc(title(w))}</p>
      <label class="flabel" for="sWho">Driver</label><select id="sWho" class="text">${crew.map(m => `<option value="${m.id}">${esc(m.name)}${m.onShift ? ' · on shift' : ''}</option>`).join('')}</select>
      <div class="rprange"><label><small>Day</small><input id="sDay" type="date" value="${T.today(new Date().getHours() >= 12 ? 1 : 0)}"></label>
        <label><small>Arrive by</small><input id="sTime" type="time" value="${S.arriveBy || '06:00'}"></label></div>
      <label class="flabel" for="sNote">Notes for the driver</label><textarea id="sNote" class="text" rows="3" placeholder="Gate code, what to bring, who to call…"></textarea>`,
      onSave: b => {
        const well = {sid: id, name: title(w), lease: w.lease || '', well_no: w.well_no || '', api: w.api || '', operator: w.operator || '', county: w.county || '', state: w.state || 'TX', lat: w.lat, lon: w.lon};
        T.assignJob({well, assignee: b.querySelector('#sWho').value, date: b.querySelector('#sDay').value, arriveBy: b.querySelector('#sTime').value, notes: b.querySelector('#sNote').value.trim()})
          .then(() => { toast('Sent to ' + (crew.find(m => m.id === b.querySelector('#sWho').value) || {}).name); selectWell(id); }).catch(err);
      }});
  }
  window.onNavigateWell = id => { if (!T) return; const j = T.myActiveJobFor(id); if (j && j.status === 'assigned') T.jobStatus(j.id, 'enroute').catch(() => {}); };
  window.onArriveWell = id => { if (!T) return; const j = T.myActiveJobFor(id); if (j && ['assigned', 'enroute'].includes(j.status)) T.jobStatus(j.id, 'onsite').then(() => toast('Job: on location')).catch(() => {}); };

  // ---------------------------------------------------------------- start
  render();
  if (S.teamOn) load().catch(() => {});      // signed in before: reconnect so jobs + shift resume
  window.__team = {load, render};
})();
