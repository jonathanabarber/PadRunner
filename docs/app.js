/* PadRunner: Texas wells on a map, visit history and a tax drive log.
   Plain JavaScript, no build step. Data: data/wells.json (made daily by ingest/rrc_ingest.py). */
(() => {
'use strict';
const CFG = window.NWF_CONFIG || {};
const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
const DAY = 864e5, HOUR = 36e5;
const COLORS = {well: '#ffffff', swd: '#66bb6a', ws: '#4fc3f7', orphan: '#ef5350', oth: '#90a4ae', plug: '#6b7785', gold: '#fbc02d', pin: '#ba68c8', sel: '#ff9800'};
const KIND_LABEL = {well: 'Well', swd: 'SWD / injection', ws: 'Water supply', orphan: 'Orphan well', oth: 'Other', plug: 'Plugged / dry hole'};

// ------------------------------------------------------------ saved state (this phone only)
const KEY = 'nwf.v1';
const S = Object.assign({saved: {}, notes: {}, pins: [], navApp: 'google', history: [], drives: [], profile: {}, showLateral: false,
  rateOverride: null, reportRange: 'month', autoArrive: true, driveAuto: 'ask', driveAskAfter: 0, places: [], leaveFrom: 'here', arriveBy: '06:00', entrances: {},
  filters: {days: 0, hide: {oth: true, plug: true, orphan: true}, horiz: false, op: '', county: ''}}, load());
if (!S.filters.hide) { S.filters.hide = {}; delete S.filters.type; delete S.filters.spud; }   // older saves
if (!S.othDefault) { S.filters.hide.oth = true; S.othDefault = 1; }
if (!S.orphDefault) { S.filters.hide.orphan = true; delete S.filters.hide.swd; S.orphDefault = 1; }   // first open: Well, SWD and Water on; orphan (red) off
if (!S.plugDefault) { S.filters.hide.plug = true; S.plugDefault = 1; }   // plugged / dry holes start hidden   // "Other" (cathodic etc.) starts hidden
function load() { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; } }
S.showLateral = false;   // wellbore drawing retired (kept simple)
function save() { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch {} }

// ------------------------------------------------------------ my states (only these load; first-run picks them from GPS)
const APP_VER = 93;
let DATA = (window.PR_DATA || '').replace('https://jonathanabarber.github.io/PadRunner/', 'https://padrunner.com/');   // store app: well data comes from the website   // store app: well data comes from the website (keeps the app download small)
// Store app: load data with the phone's own HTTP (no browser cross-site rules, follows redirects). Website: normal fetch.
async function dfetch(url, opt) {
  const H = NATIVE && capP('CapacitorHttp');
  if (!H) return fetch(url, opt);
  const r = await H.get({url, responseType: 'json', headers: {'Cache-Control': 'no-cache'}, connectTimeout: 20000, readTimeout: 60000});
  let d = r.data; if (typeof d === 'string') { try { d = JSON.parse(d); } catch {} }
  return {ok: r.status >= 200 && r.status < 300, status: r.status, json: async () => d};
}
const NATIVE = !!(window.Capacitor && window.Capacitor.isNativePlatform && window.Capacitor.isNativePlatform());
const SHARE_BASE = 'https://padrunner.com/';
const STATES = {TX: 'Texas', NM: 'New Mexico', OK: 'Oklahoma', LA: 'Louisiana', ND: 'North Dakota', MT: 'Montana', CA: 'California', PA: 'Pennsylvania', WV: 'West Virginia', OH: 'Ohio', KS: 'Kansas', UT: 'Utah', AK: 'Alaska', IL: 'Illinois', NY: 'New York', MI: 'Michigan', KY: 'Kentucky', FL: 'Florida', SD: 'South Dakota', CO: 'Colorado', WY: 'Wyoming', AB: 'Alberta', SK: 'Saskatchewan', BC: 'British Columbia', MB: 'Manitoba'};
const CA = new Set(['AB', 'SK', 'BC', 'MB']);                                      // Canadian provinces: UWI instead of API, areas instead of counties
const ID_LABEL = {AB: 'UWI', SK: 'UWI', BC: 'WA #', MB: 'Licence #'};                 // each province's own well id
const idLbl = st => ID_LABEL[st] || 'API';
const coName = (c, st) => `${c || ''}${CA.has(st) ? '' : ' Co.'}${st && st !== 'TX' ? ', ' + st : ''}`;
const NEAR = {TX: ['NM', 'OK', 'LA'], NM: ['TX', 'OK', 'CO'], OK: ['TX', 'NM', 'KS'], LA: ['TX'], ND: ['MT', 'SD', 'SK', 'MB'], MT: ['ND', 'SD', 'WY', 'SK', 'AB'], CA: [], PA: ['WV', 'OH', 'NY'], WV: ['PA', 'OH', 'KY'], OH: ['PA', 'WV', 'KY', 'MI'], KS: ['OK', 'CO'], UT: ['CO', 'WY'], AK: [], IL: ['KY'], NY: ['PA'], MI: ['OH'], KY: ['IL', 'OH', 'WV'], FL: [], CO: ['WY', 'NM', 'KS', 'UT', 'OK'], WY: ['CO', 'MT', 'SD', 'UT'], SD: ['ND', 'MT', 'WY'], AB: ['SK', 'BC'], SK: ['AB', 'MB', 'ND', 'MT'], BC: ['AB'], MB: ['SK', 'ND']};
const ST_LIST = Object.keys(STATES);
// Rough outlines [lat, lon] - good to a few miles, plenty for "which state" and "within 200 mi of the line"
const POLY = {
  TX: [[31.78,-106.63],[32,-106.62],[32,-103.06],[36.5,-103.04],[36.5,-100],[34.56,-100],[34.2,-99.2],[33.9,-97.9],[33.75,-96.6],[33.85,-95.5],[33.64,-94.48],[33.55,-94.04],[31.99,-94.04],[31,-93.55],[29.7,-93.84],[29.35,-94.7],[28.5,-96.5],[27.8,-97.2],[26.9,-97.4],[25.95,-97.15],[26.06,-97.6],[26.2,-98.3],[26.6,-99.1],[27.5,-99.5],[28.3,-100.3],[29.1,-100.8],[29.77,-101.4],[29.75,-102.4],[29,-103.1],[29.3,-103.9],[29.6,-104.5],[30.4,-104.7],[30.75,-105],[31.4,-106.2]],
  NM: [[37,-109.05],[37,-103],[36.5,-103.04],[32,-103.06],[32,-106.62],[31.78,-106.53],[31.78,-108.21],[31.33,-108.21],[31.33,-109.05]],
  OK: [[37,-103],[37,-94.62],[36.5,-94.62],[35.4,-94.43],[34.5,-94.45],[33.64,-94.48],[33.85,-95.5],[33.75,-96.6],[33.9,-97.9],[34.2,-99.2],[34.56,-100],[36.5,-100],[36.5,-103.04]],
  LA: [[33.02,-94.04],[33,-91.17],[32.3,-90.95],[31,-91.6],[31,-89.73],[30.18,-89.6],[29.2,-89],[29.1,-90.3],[29.5,-92],[29.7,-93.84],[31,-93.55],[31.99,-94.04]],
  ND: [[49,-104.05],[49,-97.23],[47.9,-97],[45.94,-96.56],[45.94,-104.05]],
  MT: [[49,-116.05],[49,-104.05],[45,-104.04],[45,-111.05],[44.5,-111.05],[44.47,-112.8],[44.4,-113.3],[45.6,-114],[46.6,-114.5],[47.6,-115.7],[48,-116.05]],
  CA: [[42,-124.45],[42,-120],[39,-120],[35,-114.63],[34.87,-114.63],[34.3,-114.14],[33.4,-114.72],[32.72,-114.72],[32.53,-117.25],[33.2,-117.55],[33.55,-118.1],[33.65,-118.45],[34,-118.9],[34.3,-119.5],[34.3,-120],[34.4,-120.6],[34.9,-120.75],[35.6,-121.35],[36.3,-122],[36.9,-122.15],[37.5,-122.65],[37.9,-123.15],[38.6,-123.55],[39.5,-123.95],[40.4,-124.55],[41,-124.3]],
  PA: [[42,-80.52],[42.27,-79.76],[42,-79.76],[42,-75.36],[41.82,-75.07],[41.6,-75.04],[41.45,-74.73],[41.33,-74.69],[41,-75.13],[40.85,-75.08],[40.6,-75.2],[40.45,-75.06],[40.2,-74.85],[40,-74.73],[39.85,-75.15],[39.83,-75.42],[39.72,-75.79],[39.72,-80.52]],
  WV: [[40.64,-80.52],[39.72,-80.52],[39.72,-79.48],[39.21,-79.48],[39.47,-78.96],[39.69,-78.77],[39.52,-78.35],[39.72,-77.83],[39.32,-77.72],[39.13,-78.03],[39,-78.4],[38.63,-78.96],[38.32,-79.3],[38,-79.95],[37.4,-80.3],[37.37,-81],[37.2,-81.68],[37.54,-82.35],[38,-82.6],[38.42,-82.6],[38.6,-82.2],[39,-81.8],[39.38,-81.36],[39.6,-80.95],[40,-80.73],[40.64,-80.6]],
  OH: [[41.98,-80.52],[40.64,-80.52],[40.6,-80.62],[40,-80.73],[39.6,-80.95],[39.38,-81.36],[39,-81.8],[38.6,-82.2],[38.42,-82.6],[38.6,-83.1],[38.7,-83.7],[39.1,-84.82],[41.7,-84.81],[41.73,-83.45],[41.6,-83],[41.48,-82.5],[41.5,-81.7],[41.98,-80.52]],
  KS: [[40,-102.05],[40,-95.31],[39.85,-94.93],[39.55,-95.1],[39.2,-94.6],[37,-94.62],[37,-102.04]],
  CO: [[41,-109.05],[41,-102.05],[37,-102.05],[37,-109.05]],
  WY: [[45,-111.05],[45,-104.05],[41,-104.05],[41,-111.05]],
  UT: [[42,-114.05],[42,-111.05],[41,-111.05],[41,-109.05],[37,-109.05],[37,-114.05]],
  AK: [[71.5,-157],[70.2,-141],[60.2,-141],[59.6,-139.6],[54.6,-130.6],[54.4,-133.4],[57,-136.5],[59,-141.5],[59.8,-147],[59.2,-151.5],[57,-154.5],[55,-159.5],[54.5,-165],[57.5,-158],[58.6,-162],[60,-165.5],[62,-166],[64.4,-168.2],[66,-168.2],[68.9,-166.3],[70.3,-162]],
  IL: [[42.5,-90.64],[42.5,-87.8],[41.76,-87.52],[39.35,-87.53],[38.78,-87.5],[38.4,-87.95],[37.98,-88.03],[37.75,-88.07],[37.47,-88.07],[37,-89.13],[37.3,-89.5],[38.25,-90.37],[38.88,-90.11],[39.25,-90.73],[40,-91.5],[40.63,-91.12],[41.5,-90.6],[41.8,-90.18]],
  NY: [[42,-79.76],[42.27,-79.76],[42.85,-78.9],[43.25,-79.07],[43.4,-78],[43.3,-76.5],[44.1,-76.4],[45,-74.7],[45,-73.34],[42.75,-73.27],[42.05,-73.5],[41.3,-73.5],[40.9,-72],[40.55,-74.05],[41,-73.9],[41.36,-74.69],[41.45,-74.73],[41.6,-75.04],[42,-75.36]],
  FL: [[31.0,-87.6],[31.0,-85.0],[30.7,-84.86],[30.7,-82.2],[30.57,-81.45],[29.9,-81.25],[28.8,-80.6],[27.2,-80.1],[26.0,-80.05],[25.2,-80.3],[24.45,-81.8],[25.2,-81.2],[25.9,-81.75],[26.7,-82.3],[27.9,-82.85],[28.9,-82.8],[29.75,-83.65],[30.1,-84.3],[29.6,-85.1],[30.2,-86.0],[30.25,-87.5]],
  SD: [[45.94,-104.05],[45.94,-96.56],[45.3,-96.45],[43.5,-96.45],[42.98,-96.48],[42.49,-96.48],[42.83,-97.2],[42.85,-97.97],[43.0,-98.5],[43.0,-104.05]],
  AB: [[49,-110.005],[60,-110.005],[60,-120],[53.8,-120],[52.9,-118.6],[52.2,-117.3],[51.4,-116.3],[50.6,-115.2],[49.6,-114.6],[49,-114.06]],
  SK: [[49,-110.005],[49,-101.36],[60,-102],[60,-110.005]],
  MB: [[49,-101.36],[49,-95.15],[52.85,-95.15],[56.9,-89],[60,-94.8],[60,-102]],
  BC: [[49,-123.3],[49,-114.06],[49.6,-114.6],[50.6,-115.2],[51.4,-116.3],[52.2,-117.3],[52.9,-118.6],[53.8,-120],[60,-120],[60,-139],[59.3,-135.5],[56,-130],[54.6,-130.6],[52,-131.2],[50,-128.5],[48.3,-123.5]],
  MI: [[41.7,-86.82],[41.7,-84.81],[41.73,-83.45],[42.3,-83.1],[42.6,-82.5],[43,-82.42],[44,-82.6],[45,-83.4],[45.75,-84.4],[46,-83.9],[46.5,-84.1],[46.6,-85.5],[46.7,-87],[47.5,-87.8],[47.4,-88.4],[46.9,-89.6],[46.5,-90.4],[46.1,-89.8],[45.9,-88.1],[45.1,-87.6],[45.8,-86.5],[45.9,-85],[45.75,-84.9],[45,-85.9],[44,-86.5],[43,-86.3],[42,-86.6]],   // both peninsulas, joined at the Straits
  KY: [[39.15,-84.82],[38.75,-83.7],[38.6,-83.1],[38.42,-82.6],[38,-82.6],[37.54,-82.35],[37.2,-81.97],[36.6,-83.67],[36.6,-88.07],[36.5,-88.05],[36.5,-89.55],[37,-89.13],[37.47,-88.07],[37.75,-88.07],[37.98,-88.03],[37.9,-87.6],[38,-87.13],[37.8,-86.5],[38.2,-85.9],[38.7,-85.4],[38.8,-84.8]]};   // mainland only (rough)   // coast pushed ~5 mi offshore for state-waters wells
function inPoly(la, lo, P) { let c = false; for (let i = 0, j = P.length - 1; i < P.length; j = i++) { const [ya, xa] = P[i], [yb, xb] = P[j]; if ((ya > la) !== (yb > la) && lo < (xb - xa) * (la - ya) / (yb - ya) + xa) c = !c; } return c; }
function stateAt(la, lo) { for (const k of ST_LIST) if (inPoly(la, lo, POLY[k])) return k; return null; }
function milesToState(la, lo, st) {          // 0 if inside, else miles to the nearest edge
  const P = POLY[st]; if (inPoly(la, lo, P)) return 0;
  const kx = 69 * Math.cos(la * Math.PI / 180), ky = 69; let best = 1e9;
  for (let i = 0, j = P.length - 1; i < P.length; j = i++) {
    const ax = (P[j][1] - lo) * kx, ay = (P[j][0] - la) * ky, bx = (P[i][1] - lo) * kx, by = (P[i][0] - la) * ky;
    const dx = bx - ax, dy = by - ay, t = Math.max(0, Math.min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy || 1)));
    best = Math.min(best, Math.hypot(ax + t * dx, ay + t * dy));
  }
  return best;
}
const hasData = st => AW.sources ? !!AW.sources[st] : ['TX', 'OK', 'ND', 'CA', 'MT', 'NM', 'LA', 'PA', 'WV', 'OH', 'KS', 'UT', 'AK', 'IL', 'NY', 'MI', 'KY', 'FL', 'SD', 'CO', 'WY', 'AB', 'SK', 'BC', 'MB'].includes(st);
const stateOn = st => !S.states || !STATES[st] || S.states.includes(st);

let wells = [], permitWells = [], byId = new Map(), generated = null;
let myPos = null, selectedId = null, histRange = 30, savedTab = 'wells';

// ------------------------------------------------------------ utils
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const today = () => new Date(new Date().toDateString());
const parseD = s => s ? new Date(s + 'T00:00:00') : null;
const ageDays = s => s ? Math.floor((today() - parseD(s)) / DAY) : Infinity;
const isoDay = ms => { const d = new Date(ms); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
function fmtD(s) { if (!s) return '—'; const d = parseD(s); return d.toLocaleDateString(undefined, {month: 'short', day: 'numeric', year: d.getFullYear() !== new Date().getFullYear() ? 'numeric' : undefined}); }
const fmtT = ms => new Date(ms).toLocaleTimeString(undefined, {hour: 'numeric', minute: '2-digit'});
function dayLabel(ms) { const a = Math.round((today() - new Date(new Date(ms).toDateString())) / DAY); return a === 0 ? 'Today' : a === 1 ? 'Yesterday' : new Date(ms).toLocaleDateString(undefined, {weekday: 'short', month: 'short', day: 'numeric', year: new Date(ms).getFullYear() !== new Date().getFullYear() ? 'numeric' : undefined}); }
function rel(s) { const a = ageDays(s); if (!isFinite(a)) return ''; if (a <= 0) return 'today'; if (a === 1) return 'yesterday'; if (a < 60) return a + 'd ago'; return Math.round(a / 30) + 'mo ago'; }
function miles(a, b, c, d) { const R = 3958.8, r = Math.PI / 180, x = Math.sin((c - a) * r / 2) ** 2 + Math.cos(a * r) * Math.cos(c * r) * Math.sin((d - b) * r / 2) ** 2; return 2 * R * Math.asin(Math.sqrt(x)); }
const hasGPS = w => w.lat != null && w.lon != null;
const distTo = w => myPos && hasGPS(w) ? miles(myPos.lat, myPos.lon, w.lat, w.lon) : null;
const fmtMi = m => m == null ? '' : m < 10 ? m.toFixed(1) + ' mi' : Math.round(m) + ' mi';
const fmtLL = (a, b) => `${a.toFixed(6)}, ${b.toFixed(6)}`;
const money = v => '$' + v.toLocaleString(undefined, {minimumFractionDigits: 0, maximumFractionDigits: 0});
function toast(t, ms) { const el = $('#toast'); el.textContent = t; el.classList.add('show'); clearTimeout(toast.t); toast.t = setTimeout(() => el.classList.remove('show'), ms || 2400); }
async function copy(t, label) { try { await navigator.clipboard.writeText(t); toast((label || 'Copied') + ' ✓'); } catch { toast('Copy not allowed here'); } }
const title = w => w.lease ? `${w.lease}${w.well_no ? ' #' + w.well_no : ''}` : w.api ? `${idLbl(w.state)} ${w.api}${w.well_no ? ' · #' + w.well_no : ''}` : 'Unnamed lease';
function kindOf(w) {
  if (w.orphan) return 'orphan';
  if (w.ak) { if (w.ak === 'well' && /\bSWD\b|DISPOSAL/.test(`${w.lease || ''} ${w.well_no || ''}`.toUpperCase())) return 'swd'; return w.ak; }
  const t = (w.type || '').toLowerCase(), name = `${w.lease || ''} ${w.well_no || ''}`.toUpperCase();
  if (/\bSWD\b|DISPOSAL/.test(name) || t === 'injection') return 'swd';
  if (t === 'water supply') return 'ws';
  if (t === 'cathodic' || t === 'service' || t === 'storage') return 'oth';
  return 'well';
}
const colorOf = w => COLORS[kindOf(w)];
function lateralLabel(w) {
  const ft = miles(w.lat, w.lon, w.blat, w.blon) * 5280;
  const len = ft >= 5280 ? (ft / 5280).toFixed(1) + ' mi' : Math.round(ft).toLocaleString() + ' ft';
  return `${w.td ? 'TD ' + w.td.toLocaleString() + ' ft · ' : ''}lateral ~${len}`;
}
function bearing(a, b, c, d) { const r = Math.PI / 180, y = Math.sin((d - b) * r) * Math.cos(c * r), x = Math.cos(a * r) * Math.sin(c * r) - Math.sin(a * r) * Math.cos(c * r) * Math.cos((d - b) * r); return (Math.atan2(y, x) / r + 360) % 360; }
const CARD = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
function placeName(lat, lon) {
  let bw = null, bd = 0.5;
  for (const w of wells) if (hasGPS(w)) { const d = miles(lat, lon, w.lat, w.lon); if (d < bd) { bd = d; bw = w; } }
  if (bw) return title(bw);
  let bt = null; bd = 1e9;
  for (const t of CanvasMapView.towns) { const d = miles(lat, lon, t[1], t[2]); if (d < bd) { bd = d; bt = t; } }
  if (!bt) return fmtLL(lat, lon);
  if (bd < 2) return bt[0];
  return `${Math.round(bd)} mi ${CARD[Math.round(bearing(bt[1], bt[2], lat, lon) / 45) % 8]} of ${bt[0]}`;
}

// ------------------------------------------------------------ data
async function loadData(manual) {
  try {
    let r;
    try { r = await dfetch(DATA + 'data/wells.json', {cache: 'no-cache'}); if (!r.ok) throw new Error(r.status); }
    catch (e1) {   // site unreachable (new domain not visible to this phone's DNS yet, etc.): try the same files straight from GitHub
      if (!DATA) throw e1;
      let ok = false;
      for (const alt of ['https://raw.githubusercontent.com/jonathanabarber/PadRunner/main/docs/', 'https://jonathanabarber.github.io/PadRunner/']) {
        if (alt === DATA) continue;
        try { r = await dfetch(alt + 'data/wells.json', {cache: 'no-cache'}); if (r.ok) { DATA = alt; ok = true; break; } } catch {}
      }
      if (!ok) throw e1;
    }
    const d = await r.json();
    generated = d.generated;
    permitWells = d.rows.map(row => { const w = {}; d.fields.forEach((f, i) => w[f] = row[i]); w.sid = String(w.status_no || w.id); return w; });
    AW.permitApis = new Set(permitWells.map(w => apiKey(w.api)).filter(Boolean));
    AW.loaded.forEach((ws, key) => AW.loaded.set(key, ws.filter(w => !AW.permitApis.has(apiKey(w.api)))));
    wells = (stateOn('TX') ? permitWells : []).concat(...AW.loaded.values());
    byId = new Map(wells.map(w => [w.sid, w]));
    if (!AW.idx) awInit();
    fillFilterOptions();
    renderAll();
    MapView.setWells(wells);
    resumePending();
    if (manual) toast(`${permitWells.length.toLocaleString()} recent permits loaded`);
    openFromHash();
  } catch (e) {
    console.error(e);
    toast('Could not load well data' + (navigator.onLine ? ' (' + String((e && e.message) || e).slice(0, 80) + ')' : ' (offline)'), 6000);
  }
}
// Lease-road entrance: where the dirt road leaves the highway. Navigate / drive times go there instead of the pad.
// Saved per well; other wells on the same pad (within ~250 yd) share it.
function entranceOf(w) {
  if (!w || !S.entrances) return null;
  const e = S.entrances[w.sid]; if (e) return e;
  if (!hasGPS(w)) return null;
  for (const k in S.entrances) { const x = S.entrances[k]; if (x.wlat != null && miles(w.lat, w.lon, x.wlat, x.wlon) < 0.15) return x; }
  return null;
}
const navTarget = w => { const e = entranceOf(w); return e ? {lat: e.lat, lon: e.lon, sid: w.sid} : w; };
const wellById = id => byId.get(id) || wells.find(w => w.sid === id)
  || (/^A\d{10}$/.test(id) && AW.loaded.get(cKey(id.slice(1)))?.find(w => w.sid === id))   // county just loaded, map list not merged yet
  || S.saved[id]?.snap || S.history.find(h => h.sid === id)?.snap
  || (window.Team && Team.state.jobs.find(j => j.well && j.well.sid === id)?.well);

function passesFilters(w) {
  const f = S.filters;
  if (f.hide[kindOf(w)]) return false;
  if (f.days > 0 && (w.src === 'all' || ageDays(w.issued || w.first_seen) > f.days)) return false;
  if (f.horiz && !w.horiz) return false;
  if (f.op && !(w.operator || '').toLowerCase().includes(f.op.toLowerCase())) return false;
  if (f.county && w.county !== f.county) return false;
  return true;
}
const filtersActive = () => { const f = S.filters; return f.days !== 0 || Object.values(f.hide).some(Boolean) || f.horiz || f.op || f.county; };


// ------------------------------------------------------------ all Texas wells (older wells, loaded by area)
// docs/data/c/###.json per county (built monthly from RRC well layers + Statewide API data).
// Recent permits (wells.json) stay fully loaded; older wells come in by county as the map moves there.
const fmtYM = v => { const y = Math.floor(v / 100), m = v % 100; return m ? new Date(y, m - 1, 1).toLocaleDateString([], {month: 'short', year: 'numeric'}) : String(y); };
const CNAME = {'001':'Anderson','003':'Andrews','005':'Angelina','007':'Aransas','009':'Archer','011':'Armstrong','013':'Atascosa','015':'Austin','017':'Bailey','019':'Bandera','021':'Bastrop','023':'Baylor','025':'Bee','027':'Bell','029':'Bexar','031':'Blanco','033':'Borden','035':'Bosque','037':'Bowie','039':'Brazoria','041':'Brazos','043':'Brewster','045':'Briscoe','047':'Brooks','049':'Brown','051':'Burleson','053':'Burnet','055':'Caldwell','057':'Calhoun','059':'Callahan','061':'Cameron','063':'Camp','065':'Carson','067':'Cass','069':'Castro','071':'Chambers','073':'Cherokee','075':'Childress','077':'Clay','079':'Cochran','081':'Coke','083':'Coleman','085':'Collin','087':'Collingsworth','089':'Colorado','091':'Comal','093':'Comanche','095':'Concho','097':'Cooke','099':'Coryell','101':'Cottle','103':'Crane','105':'Crockett','107':'Crosby','109':'Culberson','111':'Dallam','113':'Dallas','115':'Dawson','117':'Deaf Smith','119':'Delta','121':'Denton','123':'DeWitt','125':'Dickens','127':'Dimmit','129':'Donley','131':'Duval','133':'Eastland','135':'Ector','137':'Edwards','139':'Ellis','141':'El Paso','143':'Erath','145':'Falls','147':'Fannin','149':'Fayette','151':'Fisher','153':'Floyd','155':'Foard','157':'Fort Bend','159':'Franklin','161':'Freestone','163':'Frio','165':'Gaines','167':'Galveston','169':'Garza','171':'Gillespie','173':'Glasscock','175':'Goliad','177':'Gonzales','179':'Gray','181':'Grayson','183':'Gregg','185':'Grimes','187':'Guadalupe','189':'Hale','191':'Hall','193':'Hamilton','195':'Hansford','197':'Hardeman','199':'Hardin','201':'Harris','203':'Harrison','205':'Hartley','207':'Haskell','209':'Hays','211':'Hemphill','213':'Henderson','215':'Hidalgo','217':'Hill','219':'Hockley','221':'Hood','223':'Hopkins','225':'Houston','227':'Howard','229':'Hudspeth','231':'Hunt','233':'Hutchinson','235':'Irion','237':'Jack','239':'Jackson','241':'Jasper','243':'Jeff Davis','245':'Jefferson','247':'Jim Hogg','249':'Jim Wells','251':'Johnson','253':'Jones','255':'Karnes','257':'Kaufman','259':'Kendall','261':'Kenedy','263':'Kent','265':'Kerr','267':'Kimble','269':'King','271':'Kinney','273':'Kleberg','275':'Knox','277':'Lamar','279':'Lamb','281':'Lampasas','283':'La Salle','285':'Lavaca','287':'Lee','289':'Leon','291':'Liberty','293':'Limestone','295':'Lipscomb','297':'Live Oak','299':'Llano','301':'Loving','303':'Lubbock','305':'Lynn','307':'McCulloch','309':'McLennan','311':'McMullen','313':'Madison','315':'Marion','317':'Martin','319':'Mason','321':'Matagorda','323':'Maverick','325':'Medina','327':'Menard','329':'Midland','331':'Milam','333':'Mills','335':'Mitchell','337':'Montague','339':'Montgomery','341':'Moore','343':'Morris','345':'Motley','347':'Nacogdoches','349':'Navarro','351':'Newton','353':'Nolan','355':'Nueces','357':'Ochiltree','359':'Oldham','361':'Orange','363':'Palo Pinto','365':'Panola','367':'Parker','369':'Parmer','371':'Pecos','373':'Polk','375':'Potter','377':'Presidio','379':'Rains','381':'Randall','383':'Reagan','385':'Real','387':'Red River','389':'Reeves','391':'Refugio','393':'Roberts','395':'Robertson','397':'Rockwall','399':'Runnels','401':'Rusk','403':'Sabine','405':'San Augustine','407':'San Jacinto','409':'San Patricio','411':'San Saba','413':'Schleicher','415':'Scurry','417':'Shackelford','419':'Shelby','421':'Sherman','423':'Smith','425':'Somervell','427':'Starr','429':'Stephens','431':'Sterling','433':'Stonewall','435':'Sutton','437':'Swisher','439':'Tarrant','441':'Taylor','443':'Terrell','445':'Terry','447':'Throckmorton','449':'Titus','451':'Tom Green','453':'Travis','455':'Trinity','457':'Tyler','459':'Upshur','461':'Upton','463':'Uvalde','465':'Val Verde','467':'Van Zandt','469':'Victoria','471':'Walker','473':'Waller','475':'Ward','477':'Washington','479':'Webb','481':'Wharton','483':'Wheeler','485':'Wichita','487':'Wilbarger','489':'Willacy','491':'Williamson','493':'Wilson','495':'Winkler','497':'Wise','499':'Wood','501':'Yoakum','503':'Young','505':'Zapata','507':'Zavala'};
const AW = {idx: null, ov: null, loaded: new Map(), pending: new Map(), permitApis: new Set(), sIdx: new Map(), used: []};
const AW_ZOOM = 10;                 // load county files at this zoom and closer; overview dots when further out
const FILE_LABEL = {ND: 'NDIC file #', LA: 'Serial #', AK: 'AOGCC permit #', AB: 'Licence #', SK: 'Licence #', BC: 'Location', MB: 'Location'};     // state's own well number, shown instead of Well #
const ST_OF = {'42': 'TX', '33': 'ND', '35': 'OK', '04': 'CA', '25': 'MT', '30': 'NM', '17': 'LA', '37': 'PA', '47': 'WV', '34': 'OH', '15': 'KS', '43': 'UT', '50': 'AK', '12': 'IL', '31': 'NY', '21': 'MI', '16': 'KY', '09': 'FL', '40': 'SD', '05': 'CO', '49': 'WY'}, SC_OF = {TX: '42', ND: '33', OK: '35', CA: '04', MT: '25', NM: '30', LA: '17', PA: '37', WV: '47', OH: '34', KS: '15', UT: '43', AK: '50', IL: '12', NY: '31', MI: '21', KY: '16', FL: '09', SD: '40', CO: '05', WY: '49'};
const apiKey = a => { const d = (a || '').replace(/\D/g, ''); return d.length >= 10 ? d.slice(0, 10) : d.length === 8 ? '42' + d : d; };   // SS CCC UUUUU
const api8 = a => apiKey(a).slice(2);
const cKey = k10 => (ST_OF[k10.slice(0, 2)] || 'TX') + k10.slice(2, 5);     // '4232948193' -> 'TX329'
const STATUS_TXT = {permit: 'Permitted (not drilled yet)', drilling: 'Drilling / being completed', active: 'Active', shut_in: 'Shut-in', inactive: 'Inactive',
  temp_abandoned: 'Temporarily abandoned', plugged: 'Plugged', dry: 'Dry hole', confidential: 'Confidential (new well)', unknown: ''};
const TYPE_TXT = {oil: 'Oil', gas: 'Gas', oil_gas: 'Oil & gas', injection: 'Injection', swd: 'Salt water disposal', water_supply: 'Water supply', cathodic: 'Cathodic',
  storage: 'Storage', service: 'Service', test: 'Test well', other: 'Other', unknown: ''};
async function awInit() {
  try { const r = await dfetch(DATA + 'data/c/index.json', {cache: 'no-cache'}); if (r.ok) AW.idx = await r.json(); } catch {}
  try { const r = await dfetch(DATA + 'data/ov.json', {cache: 'no-cache'}); if (r.ok) { AW.ov = await r.json(); ovPts = null; MapView.refresh(); } } catch {}
  try { const r = await dfetch(DATA + 'data/sources.json', {cache: 'no-cache'}); if (r.ok) AW.sources = await r.json(); } catch {}
  renderMeta();
  awUpdate();
}
const AK = {w: 'well', s: 'swd', v: 'ws', o: 'oth', p: 'plug', x: 'orphan'};
const ymNum = v => v ? String(Math.floor(v / 100)) + '-' + String(v % 100).padStart(2, '0') : '';
function awDecode(d) {
  const sc = d.sc || '42', st = d.st || 'TX', cc = d.c, out = [];
  for (const r of d.r) {
    const k10 = d.id ? st + r[0] : sc + cc + r[0]; if (!d.id && AW.permitApis.has(k10)) continue;      // the permit layer already has this well (newer, richer)
    out.push({sid: 'A' + k10, api: d.id ? r[0] : `${sc}-${cc}-${r[0]}`, lease: d.L[r[4]] || '', well_no: r[5], operator: d.O[r[6]], field: d.F[r[7]],
      county: d.n || CNAME[cc] || cc, state: st, td: r[8] || null, plugged: r[9], completed: r[10], horiz: r[11], lat: r[1] / 1e5, lon: r[2] / 1e5,
      blat: r[12] ? r[12] / 1e5 : null, blon: r[13] ? r[13] / 1e5 : null, spudYM: r[14] || 0, status: d.S ? d.S[r[15]] : '', wtype: d.T ? d.T[r[16]] : '',
      permitYM: r[17] || 0, fileNo: r[18] || '', ak: AK[r[3]] || 'oth', src: 'all'});
  }
  return out;
}
function awLoad(key) {
  if (/^\d{3}$/.test(key)) key = 'TX' + key;
  if (AW.loaded.has(key)) return Promise.resolve(AW.loaded.get(key));
  if (AW.pending.has(key)) return AW.pending.get(key);
  const pr = dfetch(`${DATA}data/c/${key}.json`).then(r => r.ok ? r.json() : null).then(d => {
    AW.pending.delete(key); if (!d) return [];
    const ws = awDecode(d); AW.loaded.set(key, ws); awMerge(); return ws;
  }).catch(() => { AW.pending.delete(key); return []; });
  AW.pending.set(key, pr); return pr;
}
let awTimer = 0, awMoveT = 0;
let entLastC = '';
function onMapMoved() {
  if (entW && entPts.length) { const c = mapCenter().join(); if (c !== entLastC) { entLastC = c; requestAnimationFrame(() => MapView.refresh()); } }   // keep the rubber band on the pin
  renderMeta(); clearTimeout(awMoveT); awMoveT = setTimeout(awUpdate, 250); }
// zoomed-out overview: one faint dot per ~2.5 mi cell that has active wells (precomputed world coords)
let ovPts = null, ovSt = null;
function ovWorld() {
  if (ovPts || !AW.ov) return ovPts; const c = AW.ov.cell, g = AW.ov.g; ovPts = new Float32Array(g.length * 3);
  ovSt = new Uint8Array(g.length);
  g.forEach(([i, j, n], k) => { const la = i * c, lo = j * c, sn = Math.sin(la * Math.PI / 180); ovPts[k * 3] = (lo + 180) / 360 * 256; ovPts[k * 3 + 1] = (0.5 - Math.log((1 + sn) / (1 - sn)) / (4 * Math.PI)) * 256; ovPts[k * 3 + 2] = n; ovSt[k] = ST_LIST.indexOf(stateAt(la, lo)) + 1; });
  return ovPts;
}
function drawOverview(cx, sc, ox, oy, cw, ch) {
  const P = ovWorld(); if (!P || S.filters.hide.well) return;
  const r = sc > 1500 ? 1.6 : 1.1, paths = [new Path2D(), new Path2D(), new Path2D()];
  const off = S.states ? ST_LIST.map(st => !stateOn(st)) : null;
  for (let k = 0; k < P.length; k += 3) {
    if (off && ovSt[k / 3] && off[ovSt[k / 3] - 1]) continue;
    const x = P[k] * sc - ox, y = P[k + 1] * sc - oy; if (x < -4 || y < -4 || x > cw + 4 || y > ch + 4) continue;
    const b = P[k + 2] > 40 ? 2 : P[k + 2] > 8 ? 1 : 0; paths[b].moveTo(x + r, y); paths[b].arc(x, y, r, 0, 6.2832);
  }
  ['rgba(255,255,255,.22)', 'rgba(255,255,255,.38)', 'rgba(255,255,255,.55)'].forEach((f, i) => { cx.fillStyle = f; cx.fill(paths[i]); });
}
function awMerge() {   // permits + loaded counties -> one list the map, search and cards use
  clearTimeout(awTimer);
  awTimer = setTimeout(() => {
    wells = (stateOn('TX') ? permitWells : []).concat(...AW.loaded.values());
    byId = new Map(wells.map(w => [w.sid, w]));
    MapView.setWells(wells);
  }, 60);
}
function awUpdate() {
  if (!AW.idx || !MapView.bounds) return;
  const v = MapView.bounds(); if (!v || v.z < AW_ZOOM) return;
  const pad = 0.15, want = [];
  for (const [key, b] of Object.entries(AW.idx)) if (stateOn(b[7]) && b[0] - pad < v.n && b[2] + pad > v.s && b[1] - pad < v.e && b[3] + pad > v.w) want.push(key);
  if (want.length > 14) return;     // still too wide; wait for a closer zoom
  want.forEach(cc => { AW.used = AW.used.filter(x => x !== cc); AW.used.push(cc); awLoad(cc); });
  while (AW.used.length > 12) { const old = AW.used.shift(); if (!want.includes(old)) { AW.loaded.delete(old); awMerge(); } }
}
// Search every Texas lease by name (index split by the first two letters of each word)
async function awSearchIdx(prefix) {
  if (AW.sIdx.has(prefix)) return AW.sIdx.get(prefix);
  const pr = dfetch(`${DATA}data/s/${encodeURIComponent(prefix)}.json`).then(r => r.ok ? r.json() : []).catch(() => []);
  AW.sIdx.set(prefix, pr); return pr;
}
const wnHint = q => { const m = q.match(/#\s*([A-Za-z0-9-]+)\s*$/); return m ? m[1] : ''; };
async function awSearch(q) {
  q = q.replace(/#\s*[A-Za-z0-9-]+\s*$/, ' ');                     // "#2H" is a well number, not part of the lease name
  const toks = q.toUpperCase().match(/[A-Z0-9]+/g) || []; const main = toks.filter(t => t.length >= 2 && /^[A-Z]/.test(t)).sort((a, b) => b.length - a.length)[0];
  if (!main) return [];
  const [raw, ops] = await Promise.all([awSearchIdx(main.slice(0, 2)), awSearchIdx('_ops')]);   // entries carry an operator id; names live in _ops
  const list = raw.filter(e => stateOn(e[1].slice(0, 2))).map(e => typeof e[5] === 'number' ? Object.assign(e.slice(), {5: ops[e[5]] || ''}) : e);
  const words = n => n.toUpperCase().match(/[A-Z0-9]+/g) || [];
  const hits = n => { const ws = words(n); return toks.filter(t => ws.some(x => x.startsWith(t))).length; };
  const exact = list.filter(e => hits(e[0]) === toks.length);
  if (exact.length || toks.length < 3) return exact;
  // Nothing exact: allow one word off (e.g. "PP" vs "AP") as long as the main word matches
  const close = list.filter(e => words(e[0]).some(x => x.startsWith(main)) && hits(e[0]) >= toks.length - 1);
  close.close = true; return close;
}
async function openLease(name, key, wn) {
  const ws = (await awLoad(key)).filter(w => w.lease === name);
  const sc = SC_OF[key.slice(0, 2)] || '42', cc = key.slice(2);
  const pw = permitWells.filter(w => w.lease === name && apiKey(w.api).startsWith(sc + cc));
  const all = pw.concat(ws);
  if (!all.length) return toast('No wells found for that name');
  if (all.length === 1) return selectWell(all[0].sid, true);
  const nz = x => String(x || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
  const one = wn && all.filter(w => nz(w.well_no) === nz(wn));
  if (one && one.length === 1) return selectWell(one[0].sid, true);
  const b = AW.idx && AW.idx[key];
  showWellList(`${name}`, `${all.length} wells · ${coName(b ? b[6] : cc, key.slice(0, 2))} · tap the one you want`, all, true);
}
const API_RE = /^(?:(42|33|35|04|25|30|17|37|47|34|15|43|50|12|31|21|16|09|40|05|49)-?)?(\d{3})-?(\d{5})(?:-?\d{2,4})?$/;     // 42-329-12345, 33-053-10741, 35-037-12345, 04-029-12345, 25-083-21234, 30-025-41234, 17-031-27657, 37-083-02072, 47-103-02760, 34-013-21234, 15-007-20013, 43-047-51234, 50-029-21234, 329-12345
function apiQuery(q) { const m = q.replace(/\s/g, '').match(API_RE); return m ? {k10: (m[1] || '42') + m[2] + m[3], key: (ST_OF[m[1]] || 'TX') + m[2]} : null; }
async function findApi(q) {
  const a = apiQuery(q); if (!a) return false;
  const hit = wells.find(w => apiKey(w.api) === a.k10);
  if (hit) { selectWell(hit.sid, true); return true; }
  const w = (await awLoad(a.key)).find(x => apiKey(x.api) === a.k10);
  if (w) { selectWell(w.sid, true); return true; }
  return false;
}

// ------------------------------------------------------------ visit history
const snapOf = w => ({state: w.state, status: w.status, wtype: w.wtype, spudYM: w.spudYM, sid: w.sid, id: w.id, api: w.api, lease: w.lease, well_no: w.well_no, operator: w.operator, county: w.county, type: w.type, lat: w.lat, lon: w.lon, src: w.src, ak: w.ak, field: w.field, td: w.td, completed: w.completed, plugged: w.plugged});
function logVisit(sid, kind) {
  if (kind !== 'nav' && window.onArriveWell) onArriveWell(sid);   // Teams: job -> on location
  const w = wellById(sid); if (!w) return;
  const now = Date.now(), recent = S.history.find(h => h.sid === sid && now - h.at < 12 * HOUR);
  if (recent) {
    if (kind !== 'nav' && recent.kind !== 'here') { recent.kind = 'here'; recent.arrived = now; save(); renderHistory(); toast('On location: ' + title(w)); }
    return;
  }
  S.history.unshift({id: 'h' + now.toString(36), sid, at: now, kind: kind === 'nav' ? 'nav' : 'here', snap: snapOf(w)});
  if (S.history.length > 3000) S.history.length = 3000;
  save(); renderHistory();
  if (kind !== 'nav') toast('Logged visit: ' + title(w));
}
const visitsOf = sid => S.history.filter(h => h.sid === sid);

// ------------------------------------------------------------ rendering
function itemHTML(w, right) {
  const k = kindOf(w);
  const tags = (k === 'swd' ? '<span class="tag swd">SWD</span>' : '') + (k === 'orphan' ? '<span class="tag orphan">ORPHAN</span>' : '') + (hasGPS(w) ? '' : '<span class="tag nogps">NO GPS YET</span>');
  const d = distTo(w);
  return `<button class="item" data-id="${esc(w.sid)}"><span class="sw" style="background:${colorOf(w)}"></span>
    <span class="main"><div class="t">${esc(title(w))}${tags}</div>
    <div class="s">${esc(w.operator || '')} · ${esc(coName(w.county, w.state))}</div></span>
    <span class="r">${right ?? (w.issued ? fmtD(w.issued) : w.api ? idLbl(w.state) + ' ' + esc(w.api.replace(/^42-/, '')) : '')}${d != null ? '<br>' + fmtMi(d) : ''}</span></button>`;
}
function bindItems(root) { root.querySelectorAll('.item[data-id]').forEach(b => b.onclick = () => selectWell(b.dataset.id, true)); }

function renderHistory() {
  const el = $('#histList'); if (!el) return;
  const cut = histRange ? Date.now() - histRange * DAY : 0;
  const list = S.history.filter(h => h.at >= cut);
  if (!list.length) { el.innerHTML = `<div class="empty">${S.history.length ? 'No visits in this range.' : 'No visits yet. Wells you navigate to or check in at show up here.'}</div>`; return; }
  let html = '', last = '';
  for (const h of list) {
    const lab = dayLabel(h.at);
    if (lab !== last) { html += `<div class="daysep">${esc(lab)}</div>`; last = lab; }
    const w = byId.get(h.sid) || h.snap;
    html += `<div class="item" style="padding-right:4px"><button class="main item" data-id="${esc(h.sid)}" style="padding:0;border:0">
      <span class="sw" style="background:${colorOf(w)}"></span><span class="main"><div class="t">${esc(title(w))}</div>
      <div class="s">${esc(w.operator || '')} · ${esc(coName(w.county, w.state))}</div></span>
      <span class="r">${fmtT(h.at)}<br><span class="kind ${h.kind === 'here' ? 'on' : ''}">${h.kind === 'here' ? 'On location' : 'Navigated'}</span></span></button>
      <button class="del" data-del="${h.id}" aria-label="Remove">×</button></div>`;
  }
  el.innerHTML = html;
  bindItems(el);
  el.querySelectorAll('[data-del]').forEach(b => b.onclick = () => { S.history = S.history.filter(h => h.id !== b.dataset.del); save(); renderHistory(); });
}
function renderSaved() {
  const near = S.savedSort === 'near' && myPos, far = w => { const d = distTo(w); return d == null ? 1e9 : d; };
  const list = Object.keys(S.saved).map(id => byId.get(id) || S.saved[id].snap).filter(Boolean)
    .sort(near ? (a, b) => far(a) - far(b) : (a, b) => (S.saved[b.sid]?.at || 0) - (S.saved[a.sid]?.at || 0));
  const el = $('#savedList');
  const bar = list.length > 1 ? `<div class="sortbar"><span class="muted">Sort</span><div class="seg sm" id="savedSort"><button data-v="new"${S.savedSort !== 'near' ? ' class="on"' : ''}>Newest</button><button data-v="near"${S.savedSort === 'near' ? ' class="on"' : ''}>Nearest</button></div></div>` : '';
  el.innerHTML = list.length ? bar + list.map(w => itemHTML(w)).join('') : '<div class="empty">Tap the star on a well to keep it here.</div>';
  el.querySelectorAll('#savedSort button').forEach(b => b.onclick = async () => {
    S.savedSort = b.dataset.v; save();
    if (S.savedSort === 'near' && !myPos) { toast('Finding your location…'); await getOrigin(); }
    renderSaved(); });
  bindItems(el);
}
function renderPins() {
  const el = $('#pinList');
  el.innerHTML = S.pins.length ? S.pins.slice().reverse().map(p => {
    const d = myPos ? fmtMi(miles(myPos.lat, myPos.lon, p.lat, p.lon)) : '';
    return `<button class="item" data-pin="${p.id}"><span class="sw" style="background:${COLORS.pin}"></span>
      <span class="main"><div class="t">${esc(p.name || 'Pin')}</div><div class="s">${esc(p.note || fmtLL(p.lat, p.lon))}</div></span>
      <span class="r">${new Date(p.at).toLocaleDateString(undefined, {month: 'short', day: 'numeric'})}<br>${d}</span></button>`;
  }).join('') : '<div class="empty">No pins yet.</div>';
  el.querySelectorAll('[data-pin]').forEach(b => b.onclick = () => selectPin(b.dataset.pin, true));
}
function renderSavedTab() {
  $('#savedList').classList.toggle('hidden', savedTab !== 'wells');
  $('#pinList').classList.toggle('hidden', savedTab !== 'pins');
  $('#pinHint').classList.toggle('hidden', savedTab !== 'pins');
  const jl = $('#jobList'); if (jl) jl.classList.toggle('hidden', savedTab !== 'jobs');
}
// "updated" bubble: shows how fresh the data is for the ONE state you're looking at (its own agency's file).
// Hidden when the view spans several states.
const agoTxt = t => { const hrs = Math.round((Date.now() - new Date(t)) / HOUR); return hrs < 1 ? 'just now' : hrs < 48 ? hrs + ' h ago' : Math.round(hrs / 24) + ' days ago'; };
function viewStates() {
  if (!AW.idx || !MapView.bounds) return null;
  const v = MapView.bounds(); if (!v) return null;
  const st = new Set();
  for (const b of Object.values(AW.idx)) if (b[0] < v.n && b[2] > v.s && b[1] < v.e && b[3] > v.w) st.add(b[7]);
  return [...st];
}
function renderMeta() {
  stateBanner();
  const el = $('#updated'), vs = viewStates();
  let src = null;
  if (!vs) src = generated ? {name: 'TX RRC', updated: generated} : null;           // before the county index loads
  else if (vs.length === 1) src = vs[0] === 'TX' && generated ? {name: 'TX RRC', updated: generated} : AW.sources && AW.sources[vs[0]];
  el.classList.toggle('hidden', !src);
  if (src) el.textContent = `${src.name} · updated ${agoTxt(src.updated)}`;
  if (generated) { paintSources(); paintFolds(); }
}
function renderAll() { renderHistory(); renderDrives(); renderSaved(); renderPins(); renderSavedTab(); renderMeta(); $('#filterDot').classList.toggle('hidden', !filtersActive()); }

// ------------------------------------------------------------ fuel receipt photos (IndexedDB on this phone)
const Photos = (() => {
  const mem = new Map(); let dbp = null;
  function db() {
    if (!dbp) dbp = new Promise(res => {
      try { const r = indexedDB.open('nwf-photos', 1); r.onupgradeneeded = () => r.result.createObjectStore('p');
        r.onsuccess = () => res(r.result); r.onerror = () => res(null); } catch { res(null); }
    });
    return dbp;
  }
  const tx = async (mode, fn) => { const d = await db(); if (!d) return null;
    return new Promise(res => { try { const t = d.transaction('p', mode); const q = fn(t.objectStore('p')); t.oncomplete = () => res(q && q.result); t.onerror = () => res(null); } catch { res(null); } }); };
  return {
    async put(id, blob) { mem.set(id, blob); await tx('readwrite', st => st.put(blob, id)); },
    async get(id) { return mem.get(id) || await tx('readonly', st => st.get(id)); },
    async del(id) { mem.delete(id); await tx('readwrite', st => st.delete(id)); }
  };
})();
async function shrinkPhoto(file) {           // phone photos are 3-8 MB; keep receipts readable at ~150-300 KB
  try {
    const url = URL.createObjectURL(file), img = new Image();
    await new Promise((ok, bad) => { img.onload = ok; img.onerror = bad; img.src = url; });
    const k = Math.min(1, 1600 / Math.max(img.width, img.height)), c = document.createElement('canvas');
    c.width = Math.round(img.width * k); c.height = Math.round(img.height * k);
    c.getContext('2d').drawImage(img, 0, 0, c.width, c.height); URL.revokeObjectURL(url);
    return await new Promise(res => c.toBlob(b => res(b || file), 'image/jpeg', 0.72));
  } catch { return file; }
}
async function showPhoto(id) {
  const b = await Photos.get(id); if (!b) return toast('Photo not found on this phone');
  $('#viewerImg').src = URL.createObjectURL(b); $('#viewer').classList.remove('hidden');
}
// Receipt list editor. list: [{id, amount, gallons, at}]; onChange() is called after every edit.
const CAM = '<svg viewBox="0 0 24 24" class="ico" style="width:18px;height:18px"><path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.5"/></svg>';
async function addPhoto(file) {
  const id = 'r' + Date.now().toString(36) + Math.random().toString(36).slice(2, 5);
  await Photos.put(id, await shrinkPhoto(file));
  return {id, amount: null, gallons: null, at: Date.now()};
}
function receiptEditor(root, list, onChange) {
  const changed = () => { if (onChange) onChange(); };
  const draw = () => {
    root.innerHTML = list.map((r, i) => `<div class="rc"><img data-i="${i}" alt="Fuel receipt">
      <input class="text" data-amt="${i}" type="number" inputmode="decimal" step="0.01" placeholder="$ total" value="${r.amount ?? ''}">
      <input class="text" data-gal="${i}" type="number" inputmode="decimal" step="0.001" placeholder="gal" value="${r.gallons ?? ''}" style="max-width:100px">
      <button type="button" class="del" data-rm="${i}" aria-label="Remove receipt">×</button></div>`).join('') +
      `<label class="btn rcadd">${CAM} Add fuel receipt<input type="file" accept="image/*" capture="environment" hidden></label>`;
    root.querySelectorAll('img[data-i]').forEach(async im => { const b = await Photos.get(list[+im.dataset.i].id); if (b) im.src = URL.createObjectURL(b); im.onclick = () => showPhoto(list[+im.dataset.i].id); });
    root.querySelectorAll('[data-amt]').forEach(x => x.onchange = () => { list[+x.dataset.amt].amount = parseFloat(x.value) || null; changed(); });
    root.querySelectorAll('[data-gal]').forEach(x => x.onchange = () => { list[+x.dataset.gal].gallons = parseFloat(x.value) || null; changed(); });
    root.querySelectorAll('[data-rm]').forEach(x => x.onclick = () => { const [r] = list.splice(+x.dataset.rm, 1); if (r) Photos.del(r.id); draw(); changed(); });
    root.querySelector('input[type=file]').onchange = async e => {
      const f = e.target.files[0]; if (!f) return;
      list.push(await addPhoto(f)); draw(); changed();
      const last = root.querySelector(`[data-amt="${list.length - 1}"]`); if (last) last.focus();
    };
  };
  draw();
}
const fuelTotal = d => (d.receipts || []).reduce((t, r) => t + (r.amount || 0), 0);

// ------------------------------------------------------------ drive log (taxes)
// IRS business standard mileage rates ($/mile) by start date. 2026 changed mid-year (IR-2025-128, IR-2026-29).
const IRS_RATES = [['2026-07-01', 0.76], ['2026-01-01', 0.725], ['2025-01-01', 0.70], ['2024-01-01', 0.67], ['2023-01-01', 0.655]];
function rateFor(ms) {
  if (S.rateOverride > 0) return S.rateOverride / 100;
  const d = isoDay(ms); for (const [from, r] of IRS_RATES) if (d >= from) return r;
  return IRS_RATES[IRS_RATES.length - 1][1];
}
// Log entry: {id, date, sid, well, operator, api, county, from, toMiles, backMiles, round, purpose, note, receipts, src}
const tripMiles = e => (e.toMiles || 0) + (e.backMiles || 0);
const tripValue = e => e.purpose === 'work' ? tripMiles(e) * rateFor(e.date) : 0;
S.drives = (S.drives || []).filter(d => !d.ret).map(d => d.date ? d : {   // entries from the earlier GPS-tracking version
  id: d.id, date: d.start, sid: null, well: d.to || '', operator: '', api: '', county: '', from: d.from || '', toMiles: d.miles, backMiles: 0,
  round: false, purpose: d.purpose || 'work', note: d.note || '', receipts: d.receipts || [], src: d.manual ? 'manual' : 'gps'});
delete S.activeDrive; delete S.keepAwake;
let paintAuto = null;
const openLogs = new Set(), openMonths = new Set();

function getOrigin() {
  if (myPos && Date.now() - (myPos.t || 0) < 2 * 60000) return Promise.resolve(myPos);
  return new Promise(res => {
    if (!navigator.geolocation) return res(null);
    navigator.geolocation.getCurrentPosition(p => { myPos = {lat: p.coords.latitude, lon: p.coords.longitude, acc: p.coords.accuracy, t: Date.now()}; MapView.setMe(myPos); res(myPos); },
      () => res(null), {enableHighAccuracy: true, timeout: 10000, maximumAge: 120000});
  });
}
// Driving distance: Google's route when the Maps key is set, otherwise straight line x 1.3 (typical for county + lease roads).
// Google Routes API (the newer service enabled on the key). Falls back to the old Directions service, then a straight-line estimate.
async function googleRoute(o, w, depart) {
  if (!hasKey) return null;
  try {
    const body = {origin: {location: {latLng: {latitude: o.lat, longitude: o.lon}}}, destination: {location: {latLng: {latitude: w.lat, longitude: w.lon}}},
      travelMode: 'DRIVE', routingPreference: depart && depart > Date.now() + 60000 ? 'TRAFFIC_AWARE' : 'TRAFFIC_UNAWARE'};
    if (body.routingPreference === 'TRAFFIC_AWARE') body.departureTime = new Date(depart).toISOString();
    const r = await fetch('https://routes.googleapis.com/directions/v2:computeRoutes', {method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-Goog-Api-Key': CFG.googleMapsApiKey, 'X-Goog-FieldMask': 'routes.duration,routes.distanceMeters'}, body: JSON.stringify(body)});
    const j = await r.json(); const rt = j.routes && j.routes[0];
    if (!r.ok || !rt) { console.warn('routes', r.status, j.error && j.error.message); throw 0; }
    return {min: Math.max(1, Math.ceil(parseInt(rt.duration) / 60)), mi: +((rt.distanceMeters || 0) / 1609.344).toFixed(1), src: 'google'};
  } catch {}
  if (window.google && google.maps && google.maps.DirectionsService) {
    try {
      const req = {origin: {lat: o.lat, lng: o.lon}, destination: {lat: w.lat, lng: w.lon}, travelMode: 'DRIVING'};
      if (depart && depart > Date.now()) req.drivingOptions = {departureTime: new Date(depart), trafficModel: 'pessimistic'};
      const leg = (await new google.maps.DirectionsService().route(req)).routes[0].legs[0];
      return {min: Math.ceil((leg.duration_in_traffic || leg.duration).value / 60), mi: +(leg.distance.value / 1609.344).toFixed(1), src: 'google'};
    } catch (e) { console.warn('directions', e); }
  }
  return null;
}
async function routeMiles(o, w) {
  const g = await googleRoute(o, w);
  return g ? {mi: g.mi, src: 'google'} : {mi: +(miles(o.lat, o.lon, w.lat, w.lon) * 1.3).toFixed(1), src: 'est'};
}
// Drive time for "Leave by": Google (traffic-aware when a departure time is given), else ~1.3x straight line at 50 mph.
async function routeTime(o, w, depart) {
  const g = await googleRoute(o, w, depart); if (g) return g;
  const mi = miles(o.lat, o.lon, w.lat, w.lon) * 1.3;
  return {min: Math.ceil(mi / 50 * 60), mi: +mi.toFixed(1), src: 'est'};
}
// Alarm hand-off works on Android. Chrome's "Desktop site" hides Android from the user agent, so: any touch device that isn't iOS.
const isIOS = /iPhone|iPad|iPod/i.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
const ICO = {
  copy: '<svg viewBox="0 0 24 24" class="ico"><rect x="8.5" y="8.5" width="12" height="12" rx="2"/><path d="M15.5 8.5V5.5a2 2 0 0 0-2-2h-8a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h3"/></svg>',
  flag: '<svg viewBox="0 0 24 24" class="ico"><path d="M6 21V4M6 4.5h11l-2.5 3.5L17 11.5H6"/></svg>',
  doc: '<svg viewBox="0 0 24 24" class="ico"><path d="M6 2.5h8l4.5 4.5v14.5H6z"/><path d="M14 2.5V7h4.5M9 12h6M9 15.5h6M9 9h2.5"/></svg>',
  sheet: '<svg viewBox="0 0 24 24" class="ico"><rect x="3.5" y="4" width="17" height="16" rx="2"/><path d="M3.5 9h17M3.5 14.5h17M9.5 4v16"/></svg>',
  cam2: '<svg viewBox="0 0 24 24" class="ico"><path d="M3.5 8h4l1.7-2.5h5.6L16.5 8h4v11h-17z"/><circle cx="12" cy="13.3" r="3.4"/></svg>',
  alarm: '<svg viewBox="0 0 24 24" class="ico"><circle cx="12" cy="13" r="7.5"/><path d="M12 9.5V13l2.5 1.8M4.5 4.5l2.5-2M19.5 4.5l-2.5-2M6.5 19.5L5 21M17.5 19.5L19 21"/></svg>',
  cal: '<svg viewBox="0 0 24 24" class="ico"><rect x="3.5" y="5" width="17" height="15.5" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4M12 13.5v4M10 15.5h4"/></svg>',
  pin: '<svg viewBox="0 0 24 24" class="ico"><path d="M12 21s-6.5-6.3-6.5-11a6.5 6.5 0 1113 0C18.5 14.7 12 21 12 21z"/><circle cx="12" cy="10" r="2.3"/></svg>',
  star: '<svg viewBox="0 0 24 24" class="ico"><path d="M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.8L12 16.8 6.8 19.6l1-5.8-4.3-4.1 5.9-.8z"/></svg>'
};
const isAndroid = /Android/i.test(navigator.userAgent) || (!isIOS && navigator.maxTouchPoints > 0);
const hm = t => new Date(t).toLocaleTimeString([], {hour: 'numeric', minute: '2-digit'});
const durTxt = m => m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`;
function alarmURL(t, msg) {   // Android: opens the Clock app with the alarm filled in
  const d = new Date(t);
  return `intent:#Intent;action=android.intent.action.SET_ALARM;i.android.intent.extra.alarm.HOUR=${d.getHours()};i.android.intent.extra.alarm.MINUTES=${d.getMinutes()};S.android.intent.extra.alarm.MESSAGE=${encodeURIComponent(msg)};B.android.intent.extra.alarm.SKIP_UI=false;end`;
}
const hasNativeAlarm = () => NATIVE && !!(window.Capacitor.isPluginAvailable && window.Capacitor.isPluginAvailable('PadAlarm'));   // iPhone store app (AlarmKit)
// Store app: Android blocks intent: links inside the app, so the alarm goes through PadRunner's own native helper
// Alarms you've set from PadRunner (time, ms). The alarm button glows neon blue while one is set for this Leave-by time.
const nextClock = (h, mi) => { const d = new Date(); d.setHours(h, mi, 0, 0); if (d.getTime() <= Date.now()) d.setDate(d.getDate() + 1); return d.getTime(); };
function markAlarm(at) {
  S.alarms = (S.alarms || []).filter(t => t > Date.now()).concat(at); save();
  const a = $('#arrAlarm'); if (a) { a.classList.add('alarmon'); a.title = 'Alarm set for ' + hm(at); }
}
async function syncAlarmGlow(leave) {
  const a = $('#arrAlarm'); if (!a) return;
  let list = (S.alarms || []).filter(t => t > Date.now());
  const P = hasNativeAlarm() && window.Capacitor.Plugins.PadAlarm;
  if (P && P.list) {   // iPhone: ask the phone which PadRunner alarms really exist (catches ones you turned off)
    try { const r = await P.list(); if (r && Array.isArray(r.at)) { list = r.at; S.alarms = list; save(); } } catch { }
  }
  const on = list.some(t => Math.abs(t - leave) < 3 * 60000);
  a.classList.toggle('alarmon', on);
  if (on) a.title = 'Alarm set for ' + hm(leave);
}
function nativeAlarm() {
  const a = $('#arrAlarm'), P = NATIVE && window.Capacitor.Plugins && window.Capacitor.Plugins.PadAlarm;
  if (!a || !P || a.dataset.nat) return;
  a.dataset.nat = 1;
  a.addEventListener('click', e => {
    const m = a.getAttribute('href').match(/HOUR=(\d+);.*MINUTES=(\d+);S\.android\.intent\.extra\.alarm\.MESSAGE=([^;]*)/);
    if (!m) return;
    e.preventDefault();
    const h = +m[1], mi = +m[2], msg = decodeURIComponent(m[3]), leaveAt = nextClock(h, mi), buf = isPro() ? S.wakeBuf || 0 : 0;
    const fail = e => toast(/denied/.test(String(e && e.message)) ? 'Allow alarms for PadRunner in Settings' : 'Could not set the alarm');
    const ring = (at, text) => { const d = new Date(at); return P.set({hour: d.getHours(), minute: d.getMinutes(), message: text, quiet: !!buf}); };
    (async () => {
      try {
        let up = null;
        if (buf) {   // "Get up" first, then "Get gone" at the Leave-by time
          const upAt = leaveAt - buf * 60000;
          if (upAt > Date.now() + 60000) { const r = await ring(upAt, `Get up · leave in ${buf >= 60 ? buf / 60 + ' hr' : buf + ' min'}`); up = (r && r.at) || upAt; markAlarm(up); }
        }
        const r = await ring(leaveAt, 'Get gone · ' + msg.replace(/^Leave for /, ''));
        const at = (r && r.at) || leaveAt; markAlarm(at);
        toast(up ? `Alarms set: up at ${hm(up)}, gone at ${hm(at)}` : 'Alarm set for ' + hm(at));
      } catch (e) { fail(e); }
    })();
  });
}
function calURL(leave, arrive, w) {
  const f = t => new Date(t).toISOString().replace(/[-:]/g, '').replace(/\.\d+/, '');
  const q = new URLSearchParams({action: 'TEMPLATE', text: `Leave for ${title(w)}`, dates: `${f(leave)}/${f(arrive)}`,
    details: `Arrive by ${hm(arrive)} · ${w.operator || ''}\n${idLbl(w.state)} ${w.api || '—'}\nNavigate: https://www.google.com/maps/dir/?api=1&destination=${w.lat},${w.lon}`, location: `${w.lat},${w.lon}`});
  return 'https://calendar.google.com/calendar/render?' + q;
}
// ---- Arrive by / Leave by on the well card
const routeCache = new Map();
function placeOpts(sel) {
  return `<option value="here"${sel === 'here' ? ' selected' : ''}>My location</option>` +
    S.places.map(p => `<option value="${p.id}"${sel === p.id ? ' selected' : ''}>${esc(p.name)}</option>`).join('') +
    '<option value="__add">＋ Add a spot…</option>';
}
function nextArrival(hhmm) {   // next time the clock hits hh:mm (today, or tomorrow if it's already past)
  const [h, m] = (hhmm || '06:00').split(':').map(Number), a = new Date(); a.setHours(h, m, 0, 0);
  if (a.getTime() <= Date.now()) a.setDate(a.getDate() + 1);
  return a.getTime();
}
function dayWord(t) { const t0 = new Date(); t0.setHours(0, 0, 0, 0); const n = Math.round((new Date(t).setHours(0, 0, 0, 0) - t0) / DAY); return n === 0 ? 'today' : n === 1 ? 'tomorrow' : new Date(t).toLocaleDateString([], {weekday: 'short'}); }
let arrSeq = 0;
async function calcArrive(w) {
  const box = $('#arrBox'); if (!box) return;
  const my = ++arrSeq, out = $('#arrOut');
  if (S.leaveFrom !== 'here' && !S.places.some(p => p.id === S.leaveFrom)) S.leaveFrom = 'here';
  const arrive = nextArrival(S.arriveBy);
  const o = S.leaveFrom === 'here' ? await getOrigin() : S.places.find(p => p.id === S.leaveFrom);
  if (my !== arrSeq) return;
  if (!o) { out.innerHTML = '<span class="muted">Turn on location or pick a saved spot</span>'; return; }
  const dst = navTarget(w);
  const key = `${o.lat.toFixed(3)},${o.lon.toFixed(3)}|${dst.lat.toFixed(4)},${dst.lon.toFixed(4)}|${new Date(arrive).getHours()}`;
  let r = routeCache.get(key);
  if (!r) {
    const mi = miles(o.lat, o.lon, dst.lat, dst.lon) * 1.3; paintLeave(w, arrive, {min: Math.ceil(mi / 50 * 60), mi: +mi.toFixed(1), src: 'est'}, true);
    r = await routeTime(o, dst, arrive - 2 * HOUR); if (my !== arrSeq) return;
    if (r.src === 'google') routeCache.set(key, r);
  }
  paintLeave(w, arrive, r, false);
}
function paintLeave(w, arrive, r, loading) {
  const out = $('#arrOut'); if (!out) return;
  const leave = arrive - r.min * 60000, late = leave < Date.now(), soon = leave - Date.now() < 24 * HOUR;
  out.innerHTML = `<div class="lv${late ? ' late' : ''}"><small>${late ? 'Should have left' : 'Leave by'}</small><b>${hm(leave)}</b><small>${dayWord(leave)}</small></div>
    <div class="lvinfo"><b class="nw">${loading ? '~' : ''}${durTxt(r.min)}</b><small>away</small><span class="muted nw">${Math.round(r.mi) >= 10 ? Math.round(r.mi) : r.mi} mi by road${r.src === 'google' || loading ? '' : ' · est.'}</span></div>
    <div class="lvbtns">${!late && (isAndroid || hasNativeAlarm()) && soon ? `<a class="btn sm" id="arrAlarm"${isPro() ? '' : ' data-pro="1"'} href="${alarmURL(leave, 'Leave for ' + title(w))}" title="Set alarm" aria-label="Set alarm">${ICO.alarm}</a>` : ''}
      ${late ? '' : `<a class="btn sm" id="arrCal"${isPro() ? '' : ' data-pro="1"'} href="${calURL(leave, arrive, w)}" target="_blank" rel="noopener" title="Add to calendar" aria-label="Add to calendar">${ICO.cal}</a>`}</div>`;
  nativeAlarm();
  syncAlarmGlow(leave - leave % 60000);
}
function bindArrive(w) {
  const t = $('#arrTime'), f = $('#arrFrom'); if (!t) return;
  t.onchange = () => { if (t.value) { S.arriveBy = t.value; save(); calcArrive(w); } };
  f.onchange = async () => {
    if (f.value === '__add') { f.value = S.leaveFrom; const p = await addPlaceFlow(); if (p) { S.leaveFrom = p.id; save(); } f.innerHTML = placeOpts(S.leaveFrom); }
    else { S.leaveFrom = f.value; save(); }
    calcArrive(w);
  };
  calcArrive(w);
}
// ---- saved leave-from spots (Home, Man camp…)
async function geocode(q) {
  const m = q.match(/^\s*(-?\d{1,2}\.\d+)\s*[, ]\s*(-?\d{2,3}\.\d+)\s*$/);
  if (m) return {lat: +m[1], lon: Math.abs(+m[2]) > 90 && +m[2] > 0 ? -m[2] : +m[2]};
  if (!(hasKey && window.google && google.maps && google.maps.Geocoder)) return null;
  try { const r = await new google.maps.Geocoder().geocode({address: q, region: 'us'}); const l = r.results[0].geometry.location; return {lat: l.lat(), lon: l.lng(), label: r.results[0].formatted_address}; }
  catch (e) { console.warn('geocode', e); return null; }
}
function addPlaceFlow() {
  return new Promise(res => {
    let done = false; const fin = v => { if (!done) { done = true; res(v); } };
    openForm({title: 'Add a leave-from spot', save: 'Save', html: `
      <label class="flabel" for="plName">Name</label><input id="plName" class="text" placeholder="Man camp, Home, Yard…">
      <label class="flabel" for="plAddr">Address or coordinates</label><input id="plAddr" class="text" placeholder="123 Main St, Midland TX — or 31.99, -102.08">
      <button class="btn wide" id="plHere" style="margin-top:10px">${ICO.pin} Use where I am right now</button><p class="muted" id="plMsg"></p>`,
      onOpen: body => { body.querySelector('#plHere').onclick = async () => { const o = await getOrigin(); if (!o) return toast("Couldn't get your location");
        body.querySelector('#plAddr').value = `${o.lat.toFixed(6)}, ${o.lon.toFixed(6)}`; body.querySelector('#plMsg').textContent = 'Using your current location'; }; },
      onSave: body => {
        const name = body.querySelector('#plName').value.trim() || 'My spot', q = body.querySelector('#plAddr').value.trim(), msg = body.querySelector('#plMsg');
        if (!q) { msg.textContent = 'Type an address, or tap “Use where I am right now”.'; return false; }
        msg.textContent = 'Looking up…';
        geocode(q).then(g => {
          if (!g) { msg.textContent = "Couldn't find that address. Try adding the town and TX, or use where you are right now."; return; }
          const p = {id: 'pl' + Date.now().toString(36), name, lat: g.lat, lon: g.lon, addr: g.label || q};
          S.places.push(p); save(); renderPlaces(); $('#form').classList.add('hidden'); toast(`Saved “${name}”`); fin(p);
        });
        return false;   // close only after the lookup works
      }});
    $('#formCancel').addEventListener('click', () => fin(null), {once: true});
  });
}
function renderPlaces() {
  const el = $('#placeList'); if (!el) return;
  el.innerHTML = S.places.length ? S.places.map(p => `<div class="placerow"><span><b>${esc(p.name)}</b><br><small class="muted">${esc(p.addr || fmtLL(p.lat, p.lon))}</small></span>
    <button class="btn sm" data-delplace="${p.id}" aria-label="Delete">✕</button></div>`).join('') : '<p class="muted">None yet. Add your home or man camp to plan drives from there.</p>';
  el.querySelectorAll('[data-delplace]').forEach(b => b.onclick = () => { S.places = S.places.filter(p => p.id !== b.dataset.delplace); if (S.leaveFrom === b.dataset.delplace) S.leaveFrom = 'here'; save(); renderPlaces(); });
}
async function logTrip(id, round) {
  const w = wellById(id); if (!w) return;
  if (S.drives.some(e => e.sid === id && Date.now() - e.date < 3 * HOUR)) return toast('Already in your drive log');
  const e = {id: 'd' + Date.now().toString(36), date: Date.now(), sid: id, well: title(w), operator: w.operator || '', api: w.api || '', county: w.county || '',
    from: '', toMiles: null, backMiles: null, round, purpose: 'work', note: '', receipts: [], src: 'pending'};
  S.drives.unshift(e); save(); renderDrives();
  toast(round ? 'Round trip added to your drive log' : 'Drive added to your drive log');
  const o = await getOrigin();
  if (!o || !hasGPS(w)) { e.src = 'manual'; save(); renderDrives(); toast("Couldn't get your location. Enter the miles under Drives"); return; }
  e.from = placeName(o.lat, o.lon); e.o = {lat: o.lat, lon: o.lon}; save();   // start spot saved before the phone may pause us
  await finishMiles(e);
}
const finishing = new Set();
async function finishMiles(e) {
  const w = wellById(e.sid); if (!w || !e.o || finishing.has(e.id)) return;
  finishing.add(e.id); const r = await routeMiles(e.o, w); finishing.delete(e.id);
  if (e.src !== 'pending') return;                    // user typed miles meanwhile
  e.toMiles = r.mi; e.backMiles = e.round ? r.mi : 0; e.src = r.src;
  save(); renderDrives();
}
// Drives left at "getting route…" (phone paused the app while Google Maps opened): finish them now.
function resumePending() {
  (S.drives || []).filter(e => e.src === 'pending').forEach(e => {
    if (e.o) finishMiles(e);
    else if (Date.now() - e.date > 10 * 60 * 1000) { e.src = 'manual'; save(); renderDrives(); }
  });
}
document.addEventListener('visibilitychange', () => { if (!document.hidden && wells.length) resumePending(); });
// Navigate tapped: log per the saved choice, or ask once.
// Store app: turn-by-turn runs inside PadRunner (Google Navigation SDK), then the lease road takes over
const inAppNav = () => NATIVE && S.navApp === 'padrunner' && !!(window.Capacitor.Plugins && window.Capacitor.Plugins.PadNav) && isPro();
function startInAppNav(id) {   // slide the tab to its closed spot first, then the map takes over (tab becomes the turn banner)
  const sh = $('#sheet');
  // map (only the map) frosts over during the second half of the slide, then nav opens behind a matching frost
  const blur = () => document.body.classList.add('navblur');
  if (sh && sh.classList.contains('open') && !sh.classList.contains('peek')) { sheetPeek(sh, true); setTimeout(blur, 500); setTimeout(() => launchInAppNav(id), 1500); }
  else { blur(); setTimeout(() => launchInAppNav(id), 1000); }
}
const unblurMap = () => setTimeout(() => document.body.classList.remove('navblur'), 120);   // back from nav: map clears over 1s
// Safety net: if the nav screen was closed by Android (mini card swiped away), we never hear back, so un-blur on return
document.addEventListener('visibilitychange', () => { if (!document.hidden && document.body.classList.contains('navblur')) setTimeout(unblurMap, 1500); });
function launchInAppNav(id) {
  const w = wellById(id); if (!w || !hasGPS(w)) return unblurMap();
  const t = navTarget(w), ent = entranceOf(w);
  const road = ent ? (ent.path || [[ent.lat, ent.lon]]).concat([[w.lat, w.lon]]) : null;
  window.Capacitor.Plugins.PadNav.start({lat: t.lat, lon: t.lon, title: ent ? title(w) + ' (lease road)' : title(w),
      well: title(w), operator: w.operator || '', note: S.notes[w.sid] || '', arriveAt: nextArrival(S.arriveBy),
      wlat: w.lat, wlon: w.lon, road: road ? JSON.stringify(road) : '', lang: window.prLang || 'en'})
    .then(r => {
      unblurMap();
      const res = (r && r.result) || '';
      if (res === 'atwell') { clearTrip(); selectWell(id, false); toast("You've arrived", 3000); }
      else if (res === 'arrived') {
        if (ent) { S.lastNav = {id, at: Date.now(), shown: 0}; save(); selectWell(id, false); leaseRoadHandoff(); }
        else { clearTrip(); toast("You've arrived", 3000); }
      } else if (/^(error|route)/.test(res)) {
        if (activeTrip() && (!navigator.onLine || /^route/.test(res))) startOffNav('No signal for Google navigation · following your saved route');
        else toast('Navigation could not start (' + res + ')', 5000);
      }
    })
    .catch(() => { unblurMap(); if (activeTrip() && !navigator.onLine) startOffNav('No signal · following your saved route'); else toast('Navigation could not start', 4000); });
}
function onNavigate(id, url, e) {
  if (NATIVE && S.navApp === 'padrunner' && capP('PadNav') && !isPro()) {   // free: offer Pro, or go with Google Maps
    e.preventDefault();
    return openPro('nav', () => onNavigate(id, url, {preventDefault() {}}), {label: 'Use Google Maps instead', run: () => {
      S.navApp = 'google'; save(); if (paintNavApp) paintNavApp(); paintFolds();
      logVisit(id, 'nav'); saveTrip(id); window.open(url, '_blank'); toast('Navigating with Google Maps. Change it anytime in More.', 3500);
    }});
  }
  logVisit(id, 'nav');
  saveTrip(id);   // one saved trip, replaced each time: resume after a crash / dead phone, offline route if no signal
  if (entranceOf(wellById(id))) { S.lastNav = {id, at: Date.now(), shown: 0}; save(); }   // lease-road hand-off when they come back
  if (window.onNavigateWell) onNavigateWell(id);   // Teams: job -> en route
  const inApp = inAppNav(); if (inApp) e.preventDefault();
  const go = ev => { if (inApp) { if (ev) ev.preventDefault(); startInAppNav(id); } };
  if (S.driveAuto === 'always' || S.driveAuto === 'round') { logTrip(id, S.driveAuto === 'round'); go(); return; }
  if (S.driveAuto === 'off' || Date.now() < (S.driveAskAfter || 0)) { go(); return; }
  e.preventDefault();
  const yes = $('#askYes'), rnd = $('#askRound'), no = $('#askNo'), close = () => $('#ask').classList.add('hidden');
  yes.href = rnd.href = no.href = url;                       // every answer still opens navigation
  yes.onclick = ev => { S.driveAuto = 'always'; save(); if (paintAuto) paintAuto(); logTrip(id, false); close(); go(ev); };
  rnd.onclick = ev => { S.driveAuto = 'round'; save(); if (paintAuto) paintAuto(); logTrip(id, true); close(); go(ev); };
  no.onclick = ev => { S.driveAskAfter = Date.now() + 7 * DAY; save(); close(); go(ev); };
  $('#ask').onclick = ev => { if (ev.target.id === 'ask') close(); };
  $('#ask').classList.remove('hidden');
}

const mKey = ms => isoDay(ms).slice(0, 7);
const mLabel = k => new Date(k + '-15T12:00').toLocaleDateString(undefined, {month: 'long', year: 'numeric'});
function logCard(e) {
  const open = openLogs.has(e.id), d = new Date(e.date), P = S.profile || {};
  const mi = v => v == null ? '<span class="need">—</span>' : v.toFixed(1);
  const srcNote = e.src === 'pending' ? 'getting route…' : e.src === 'est' ? 'estimated' : e.src === 'google' ? 'Google route' : '';
  const ft = fuelTotal(e);
  return `<div class="log${open ? ' open' : ''}" data-log="${e.id}">
    <button class="lhead" data-tog="${e.id}" aria-expanded="${open}">
      <span class="ldate"><b>${d.getMonth() + 1}/${d.getDate()}</b><small>${d.toLocaleDateString(undefined, {weekday: 'short'})}</small></span>
      <span class="lmain"><span class="t">${esc(e.well || 'Drive')}</span>
        <span class="s">${e.toMiles == null && e.src !== 'pending' ? '<span class="tag needmi">Enter miles</span> ' : ''}To wellsite <b>${mi(e.toMiles)}</b> · Return <b>${e.backMiles ? mi(e.backMiles) : e.round ? mi(null) : '0.0'}</b>${e.purpose === 'personal' ? ' · <span class="ptag personal">Personal</span>' : ''}</span></span>
      <span class="ltot"><b>${tripMiles(e).toFixed(1)}</b><small>mi</small></span>
      <svg viewBox="0 0 24 24" class="ico chev"><path d="M6 9l6 6 6-6"/></svg>
    </button>
    <div class="lact"><label class="btn small">${CAM} Add fuel receipt<input type="file" accept="image/*" capture="environment" hidden data-rcadd="${e.id}"></label>
      ${ft ? `<span class="fueltag">Fuel $${ft.toFixed(2)}</span>` : ''}${e.receipts && e.receipts.length && !ft ? `<span class="fueltag">${e.receipts.length} receipt${e.receipts.length > 1 ? 's' : ''}</span>` : ''}
</div>
    ${open ? `<div class="lbody">
      <div class="grid">
        ${e.operator ? `<div><span>Operator</span><b>${esc(e.operator)}</b></div>` : ''}
        ${e.api ? `<div><span>API</span><b>${esc(e.api)}</b></div>` : ''}
        ${e.county ? `<div><span>County</span><b>${esc(e.county)}</b></div>` : ''}
        <div><span>From</span><b>${esc(e.from || '—')}</b></div>
        ${P.name ? `<div><span>Driver</span><b>${esc(P.name)}</b></div>` : ''}
        ${P.company ? `<div><span>Company</span><b>${esc(P.company)}</b></div>` : ''}
        ${P.vehicle ? `<div><span>Vehicle</span><b>${esc(P.vehicle)}</b></div>` : ''}
        <div><span>${S.rateOverride > 0 ? 'Your rate' : 'IRS rate'}</span><b>${(rateFor(e.date) * 100).toFixed(1)}¢/mi</b></div>
      </div>
      <div class="row"><label class="grow">To wellsite (mi)<input class="text" type="text" inputmode="decimal" autocomplete="off" data-mi data-f="toMiles" value="${e.toMiles ?? ''}"></label>
        <label class="grow">Return (mi)<input class="text" type="text" inputmode="decimal" autocomplete="off" data-mi data-f="backMiles" value="${e.backMiles ?? ''}"></label></div>
      ${srcNote ? `<p class="muted" style="margin:2px 0 0;font-size:12px">Miles: ${srcNote}. Edit if your odometer says otherwise.</p>` : ''}
      <div class="row"><label class="grow">Date<input class="text" type="date" data-f="date" max="${isoDay(Date.now())}" value="${isoDay(e.date)}"></label>
        <label class="grow">Purpose<select class="text" data-f="purpose"><option value="work"${e.purpose === 'work' ? ' selected' : ''}>Work</option><option value="personal"${e.purpose === 'personal' ? ' selected' : ''}>Personal</option></select></label></div>
      <label>Wellsite / destination<input class="text" data-f="well" value="${esc(e.well)}"></label>
      <label>Notes / business purpose<input class="text" data-f="note" value="${esc(e.note)}" placeholder="e.g. Cleanout, ticket #"></label>
      <label>Fuel receipts</label><div class="rcpts" data-rc="${e.id}"></div>
      <div class="row end"><button class="btn danger" data-delog="${e.id}">Delete entry</button></div>
    </div>` : ''}
  </div>`;
}
function renderDrives() {
  const el = $('#driveList'); if (!el) return;
  const now = Date.now(), cur = mKey(now), y = new Date().getFullYear();
  const work = S.drives.filter(d => d.purpose === 'work');
  const inYear = work.filter(d => new Date(d.date).getFullYear() === y), inMonth = work.filter(d => mKey(d.date) === cur);
  const sum = a => a.reduce((t, d) => t + tripMiles(d), 0), val = a => a.reduce((t, d) => t + tripValue(d), 0);
  const fuelY = inYear.reduce((t, d) => t + fuelTotal(d), 0), nRc = inYear.reduce((t, d) => t + (d.receipts || []).length, 0);
  const rateTxt = `${(rateFor(now) * 100).toFixed(1)}¢/mi ${S.rateOverride > 0 ? 'your rate' : 'IRS rate'}`;
  $('#driveSum').innerHTML = `<div class="hero"><span>${y} mileage / fuel</span>
      <div class="herorow"><div><b>${money(val(inYear))}</b><small>Mileage · ${rateTxt}</small></div>
      <div><b>${money(fuelY)}</b><small>Fuel · ${nRc} receipt${nRc === 1 ? '' : 's'}</small></div></div></div>
    <div><span>This month</span><b>${Math.round(sum(inMonth)).toLocaleString()}</b> <small>mi</small></div>
    <div><span>${y} work</span><b>${Math.round(sum(inYear)).toLocaleString()}</b> <small>mi</small></div>`;
  if (!S.drives.length) { el.innerHTML = '<div class="empty">No drives yet. When you tap Navigate on a well, the trip is logged here. Missed one? Tap <b>+ Missed drive</b>.</div>'; return; }
  const all = S.drives.slice().sort((a, b) => b.date - a.date);
  const sorted = isPro() ? all : all.slice(0, FREE_DRIVES), hidden = all.slice(sorted.length);
  const thisMonth = sorted.filter(e => mKey(e.date) === cur);
  const months = [...new Set(sorted.filter(e => mKey(e.date) !== cur).map(e => mKey(e.date)))];
  let html = thisMonth.length ? `<div class="daysep">${esc(mLabel(cur))}</div>` + thisMonth.map(logCard).join('') : `<div class="daysep">${esc(mLabel(cur))}</div><div class="empty" style="padding:16px">No drives yet this month.</div>`;
  for (const k of months) {
    const list = sorted.filter(e => mKey(e.date) === k), w = list.filter(e => e.purpose === 'work'), open = openMonths.has(k);
    const fuel = list.reduce((t, e) => t + fuelTotal(e), 0);
    html += `<div class="month${open ? ' open' : ''}"><button class="mhead" data-month="${k}" aria-expanded="${open}">
      <span class="lmain"><span class="t">${esc(mLabel(k))}</span><span class="s">${list.length} trip${list.length > 1 ? 's' : ''}${fuel ? ` · fuel $${fuel.toFixed(2)}` : ''}</span></span>
      <span class="mtot"><b>${Math.round(sum(w)).toLocaleString()} mi</b><small>work</small></span>
      <svg viewBox="0 0 24 24" class="ico chev"><path d="M6 9l6 6 6-6"/></svg></button>
      ${open ? `<div class="mbody">${list.map(logCard).join('')}</div>` : ''}</div>`;
  }
  if (!isPro()) {   // free: the whole log keeps counting up top; Pro opens all of it and the export
    const w = all.filter(d => d.purpose === 'work'), fuel = all.reduce((t, d) => t + fuelTotal(d), 0), nRc = all.reduce((t, d) => t + (d.receipts || []).length, 0);
    html += `<div class="procta prolog"><span class="pl-k">Your drive log so far</span>
      <b class="pl-big">${money(val(w))}</b><span class="pl-s">${Math.round(sum(w)).toLocaleString()} work miles at the IRS rate${fuel ? ` · ${money(fuel)} fuel` : ''}</span>
      <span>${hidden.length ? `<b>${hidden.length} older drive${hidden.length > 1 ? 's' : ''}</b> hidden. ` : ''}Free shows your last ${FREE_DRIVES} drives. Go Pro to see your full log and export mileage reports with ${nRc ? nRc + ' ' : ''}fuel receipt${nRc === 1 ? '' : 's'}.</span>
      <button class="btn primary" data-prolog>See full log with Pro</button></div>`;
  }
  el.innerHTML = html;
  const pl = el.querySelector('[data-prolog]'); if (pl) pl.onclick = () => openPro('log', renderDrives);
  el.querySelectorAll('[data-tog]').forEach(b => b.onclick = () => { const id = b.dataset.tog; openLogs.has(id) ? openLogs.delete(id) : openLogs.add(id); renderDrives(); });
  el.querySelectorAll('[data-month]').forEach(b => b.onclick = () => { const k = b.dataset.month; openMonths.has(k) ? openMonths.delete(k) : openMonths.add(k); renderDrives(); });
  el.querySelectorAll('[data-rcadd]').forEach(inp => inp.onchange = async () => {
    const e = S.drives.find(x => x.id === inp.dataset.rcadd), f = inp.files[0]; if (!e || !f) return;
    (e.receipts = e.receipts || []).push(await addPhoto(f)); save();
    openLogs.add(e.id); openMonths.add(mKey(e.date)); renderDrives();
    const box = el.querySelector(`[data-rc="${e.id}"] [data-amt="${e.receipts.length - 1}"]`); if (box) { box.focus(); box.scrollIntoView({block: 'center'}); }
    toast('Receipt added, enter the total');
  });
  el.querySelectorAll('[data-rc]').forEach(box => { const e = S.drives.find(x => x.id === box.dataset.rc); if (e) receiptEditor(box, (e.receipts = e.receipts || []), () => { save(); renderDrivesSoft(); }); });
  el.querySelectorAll('.lbody [data-f]').forEach(inp => inp.onchange = () => {
    const e = S.drives.find(x => x.id === inp.closest('[data-log]').dataset.log); if (!e) return;
    const f = inp.dataset.f, v = inp.value;
    if (f === 'toMiles' || f === 'backMiles') { const n = v === '' ? null : Math.max(0, parseFloat(v) || 0);
      if (n > BIG_MI && n !== e[f] && !confirmBig(inp, n)) { inp.value = e[f] ?? ''; return; }
      e[f] = n; if (e.src !== 'manual') e.src = 'edited'; }
    else if (f === 'date') { if (v > isoDay(Date.now())) { inp.value = isoDay(e.date); toast("Drives can't be dated in the future"); return; } if (v) { const t = new Date(e.date); e.date = new Date(`${v}T${String(t.getHours()).padStart(2, '0')}:${String(t.getMinutes()).padStart(2, '0')}`).getTime(); openMonths.add(mKey(e.date)); } }
    else e[f] = f === 'purpose' ? v : v.trim();
    save(); renderDrives();
  });
  el.querySelectorAll('[data-delog]').forEach(b => b.onclick = () => {
    const e = S.drives.find(x => x.id === b.dataset.delog); if (!e) return;
    openForm({title: 'Delete this entry?', save: 'Delete', html: `<p class="muted">${esc(e.well || 'Drive')} · ${tripMiles(e).toFixed(1)} mi on ${new Date(e.date).toLocaleDateString()}${(e.receipts || []).length ? ' and its fuel receipts' : ''}.</p>`,
      onSave: () => { (e.receipts || []).forEach(r => Photos.del(r.id)); S.drives = S.drives.filter(x => x !== e); save(); renderDrives(); toast('Entry deleted'); }});
  });
}
// After a receipt amount changes: refresh totals/tags without rebuilding the open editor.
function renderDrivesSoft() { clearTimeout(renderDrivesSoft.t); renderDrivesSoft.t = setTimeout(() => { if (!document.activeElement || !document.activeElement.closest('.rcpts')) renderDrives(); }, 400); }

// Mile boxes: numbers and one decimal point only (no minus sign).
document.addEventListener('input', ev => { const i = ev.target; if (!i.matches || !i.matches('[data-mi]')) return;
  let v = i.value.replace(/[^0-9.]/g, ''); const k = v.indexOf('.'); if (k >= 0) v = v.slice(0, k + 1) + v.slice(k + 1).replace(/\./g, '');
  if (v !== i.value) i.value = v; }, true);
// Big number typed into a saved drive: first change asks, typing the same number again keeps it.
function confirmBig(inp, n) { if (inp._big === n) return true; inp._big = n; toast(`${n.toLocaleString()} miles one way? Type it again to keep it`); return false; }
const BIG_MI = 500;   // miles one way: above this, ask the user to confirm
function missedDrive() {
  const known = [...new Map([...S.history.map(h => h.snap), ...Object.values(S.saved).map(s => s.snap)].filter(Boolean).map(w => [title(w), w])).values()];
  const rc = [];
  openForm({title: 'Add missed drive', html: `
    <div class="row"><label class="grow">Date<input id="mDate" class="text" type="date" max="${isoDay(Date.now())}" value="${isoDay(Date.now())}"></label>
      <label class="grow">Purpose<select id="mPurpose" class="text"><option value="work">Work</option><option value="personal">Personal</option></select></label></div>
    <label>Wellsite / destination<input id="mWell" class="text" list="mWells" placeholder="Lease and well #, or a place"></label>
    <datalist id="mWells">${known.map(w => `<option value="${esc(title(w))}">`).join('')}</datalist>
    <label>From<input id="mFrom" class="text" placeholder="House, man camp, yard"></label>
    <div class="row"><label class="grow">To wellsite (mi)<input id="mTo" class="text" type="text" inputmode="decimal" autocomplete="off" data-mi placeholder="0.0"></label>
      <label class="grow">Return (mi)<input id="mBack" class="text" type="text" inputmode="decimal" autocomplete="off" data-mi placeholder="0.0"></label></div>
    <label class="check" style="margin-top:6px"><input type="checkbox" id="mRound" checked> Return = same as to wellsite</label>
    <p class="ferr hidden" id="mErr"></p>
    <label>Notes<input id="mNote" class="text" placeholder="e.g. Cleanout, ticket #"></label>
    <label>Fuel receipts</label><div class="rcpts" id="mRc"></div>`,
    onOpen: body => {
      receiptEditor(body.querySelector('#mRc'), rc);
      const to = body.querySelector('#mTo'), back = body.querySelector('#mBack'), rd = body.querySelector('#mRound');
      const sync = () => { if (rd.checked) back.value = to.value; back.disabled = rd.checked; };
      to.addEventListener('input', sync); rd.onchange = sync; sync();
      body.querySelectorAll('[data-mi], #mDate').forEach(i => i.addEventListener('input', () => { body.querySelector('#mErr').classList.add('hidden'); body._big = 0; }));
    },
    onSave: body => {
      const err = m => { const x = body.querySelector('#mErr'); x.innerHTML = m; x.classList.remove('hidden'); x.scrollIntoView({block: 'nearest'}); return false; };
      const toS = body.querySelector('#mTo').value.trim(), to = parseFloat(toS), day = body.querySelector('#mDate').value;
      if (toS === '') return err('Enter the miles to the wellsite.');
      if (!(to > 0)) return err('Miles must be more than 0.');
      if (!day) return err('Pick the date of the drive.');
      if (day > isoDay(Date.now())) return err("A missed drive can't be in the future. Pick today or an earlier day.");
      const round = body.querySelector('#mRound').checked, back = round ? to : (parseFloat(body.querySelector('#mBack').value) || 0);
      if ((to > BIG_MI || back > BIG_MI) && body._big !== to + '/' + back) { body._big = to + '/' + back;
        return err(`That's <b>${Math.round(to + back).toLocaleString()} miles</b> for one drive (${money((to + back) * rateFor(new Date(day + 'T12:00').getTime()))}). Check the number, or tap Save again to keep it.`); }
      const name = body.querySelector('#mWell').value.trim(), w = known.find(k => title(k) === name);
      S.drives.unshift({id: 'd' + Date.now().toString(36), date: new Date(body.querySelector('#mDate').value + 'T12:00').getTime(), sid: w ? w.sid : null,
        well: name, operator: w ? w.operator || '' : '', api: w ? w.api || '' : '', county: w ? w.county || '' : '', from: body.querySelector('#mFrom').value.trim(),
        toMiles: to, backMiles: back, round, purpose: body.querySelector('#mPurpose').value, note: body.querySelector('#mNote').value.trim(), receipts: rc, src: 'manual'});
      save(); renderDrives(); toast(`Added ${(to + back).toFixed(1)} mi`);
    }});
}
function drivesCSV(list = S.drives) {
  const q = v => `"${String(v ?? '').replace(/"/g, '""')}"`, P = S.profile || {};
  const rows = [['Date', 'Wellsite', 'Operator', 'API / UWI', 'County / area', 'From', 'To wellsite (mi)', 'Return (mi)', 'Total (mi)', 'Purpose', 'Rate ($/mi)', 'Value ($)', 'Fuel ($)', 'Fuel (gal)', 'Receipts', 'Notes', 'Driver', 'Company', 'Vehicle'].join(',')];
  list.slice().sort((a, b) => a.date - b.date).forEach(d => {
    const gal = (d.receipts || []).reduce((t, x) => t + (x.gallons || 0), 0);
    rows.push([isoDay(d.date), q(d.well), q(d.operator), q(d.api), q(d.county), q(d.from), (d.toMiles || 0).toFixed(1), (d.backMiles || 0).toFixed(1), tripMiles(d).toFixed(1),
      d.purpose, rateFor(d.date).toFixed(3), tripValue(d).toFixed(2), fuelTotal(d) ? fuelTotal(d).toFixed(2) : '', gal ? gal.toFixed(3) : '', (d.receipts || []).length || '', q(d.note),
      q(P.name), q(P.company), q(P.vehicle)].join(','));
  });
  return rows.join('\n');
}
// ---- Report: pick dates, see totals, export CSV / printable PDF with receipts
function rangeFor(kind) {
  const d0 = new Date(); d0.setHours(0, 0, 0, 0);
  const day = n => { const d = new Date(d0); d.setDate(d.getDate() + n); return d; };
  const wk = d0.getDay();   // weeks run Sunday–Saturday
  switch (kind) {
    case 'week': return [day(-wk), d0];
    case 'lastweek': return [day(-wk - 7), day(-wk - 1)];
    case 'month': return [new Date(d0.getFullYear(), d0.getMonth(), 1), d0];
    case 'lastmonth': return [new Date(d0.getFullYear(), d0.getMonth() - 1, 1), new Date(d0.getFullYear(), d0.getMonth(), 0)];
    case 'year': return [new Date(d0.getFullYear(), 0, 1), d0];
    case 'lastyear': return [new Date(d0.getFullYear() - 1, 0, 1), new Date(d0.getFullYear() - 1, 11, 31)];
  }
  return null;
}
function drivesIn(from, to) {   // from/to = 'YYYY-MM-DD', inclusive
  return S.drives.filter(d => { const k = isoDay(d.date); return k >= from && k <= to; }).sort((a, b) => a.date - b.date);
}
function rangeTotals(list) {
  const w = list.filter(d => d.purpose === 'work'), rc = list.flatMap(d => d.receipts || []);
  return {trips: list.length, work: w.reduce((t, d) => t + tripMiles(d), 0), other: list.filter(d => d.purpose !== 'work').reduce((t, d) => t + tripMiles(d), 0),
    value: w.reduce((t, d) => t + tripValue(d), 0), fuel: rc.reduce((t, r) => t + (r.amount || 0), 0), gal: rc.reduce((t, r) => t + (r.gallons || 0), 0), nRc: rc.length};
}
const fmtDay = k => new Date(k + 'T12:00').toLocaleDateString([], {month: 'short', day: 'numeric', year: 'numeric'});
function exportDrives() {
  const KINDS = [['week', 'This week'], ['lastweek', 'Last week'], ['month', 'This month'], ['lastmonth', 'Last month'], ['year', 'This year'], ['lastyear', 'Last year']];
  let kind = S.reportRange || 'month', [f0, t0] = (rangeFor(kind) || rangeFor('month')).map(isoDay);
  if (kind === 'custom' && S.reportFrom) { f0 = S.reportFrom; t0 = S.reportTo || isoDay(Date.now()); }
  openForm({title: 'Drive report', save: 'Done', html: `
    <div class="chips" id="rpKinds">${KINDS.map(([k, l]) => `<button type="button" data-k="${k}">${l}</button>`).join('')}</div>
    <div class="rprange"><label><small>From</small><input id="rpFrom" type="date" value="${f0}"></label><label><small>To</small><input id="rpTo" type="date" value="${t0}"></label></div>
    <div id="rpSum" class="rpsum"></div>
    <button class="btn primary wide" id="rpPdf">${ICO.doc} Report with receipts (PDF / print)</button>
    <button class="btn wide" id="rpCsv" style="margin-top:8px">${ICO.sheet} Spreadsheet (.csv)</button>
    <button class="btn wide" id="rpPhotos" style="margin-top:8px">${ICO.cam2} Receipt photos only</button>`,
    onOpen: body => {
      const from = body.querySelector('#rpFrom'), to = body.querySelector('#rpTo');
      const cur = () => { let a = from.value, b = to.value; if (a > b) [a, b] = [b, a]; return [a, b, drivesIn(a, b)]; };
      const paint = () => {
        body.querySelectorAll('#rpKinds button').forEach(x => x.classList.toggle('on', x.dataset.k === kind));
        const [a, b, list] = cur(), T = rangeTotals(list);
        body.querySelector('#rpSum').innerHTML = `<div class="rpbig"><b>${Math.round(T.work).toLocaleString()}</b><small>work miles</small></div>
          <div class="rpgrid"><div><b>${T.trips}</b><small>trip${T.trips === 1 ? '' : 's'}</small></div><div><b>${money(T.value)}</b><small>mileage value</small></div>
          <div><b>$${T.fuel.toFixed(2)}</b><small>fuel · ${T.nRc} receipt${T.nRc === 1 ? '' : 's'}</small></div>${T.other ? `<div><b>${Math.round(T.other)}</b><small>other miles</small></div>` : ''}</div>
          <p class="muted center" style="margin:6px 0 0">${fmtDay(a)} – ${fmtDay(b)}</p>`;
        ['#rpPdf', '#rpCsv', '#rpPhotos'].forEach(id => body.querySelector(id).disabled = !list.length);
        body.querySelector('#rpPhotos').disabled = !T.nRc;
      };
      body.querySelector('#rpKinds').onclick = e => { const x = e.target.closest('button'); if (!x) return; kind = x.dataset.k; const [a, b] = rangeFor(kind).map(isoDay); from.value = a; to.value = b; S.reportRange = kind; save(); paint(); };
      from.onchange = to.onchange = () => { kind = 'custom'; S.reportRange = 'custom'; S.reportFrom = from.value; S.reportTo = to.value; save(); paint(); };
      const fname = ext => { const [a, b] = cur(); return `PadRunner-drives-${a}_to_${b}.${ext}`; };
      body.querySelector('#rpCsv').onclick = () => { const [, , list] = cur(); shareOrDownload(new Blob([drivesCSV(list)], {type: 'text/csv'}), fname('csv')); };
      body.querySelector('#rpPdf').onclick = () => { const [a, b, list] = cur(); printReport(a, b, list); };
      body.querySelector('#rpPhotos').onclick = async () => {
        const [, , list] = cur(); let n = 0;
        for (const d of list) for (const r of (d.receipts || [])) {
          const bl = await Photos.get(r.id); if (!bl) continue;
          try { const x = document.createElement('a'); x.href = URL.createObjectURL(bl); x.download = `fuel-${isoDay(r.at || d.date)}${r.amount ? '-$' + r.amount.toFixed(2) : ''}-${r.id}.jpg`; x.click(); n++; await new Promise(z => setTimeout(z, 250)); } catch {}
        }
        toast(n ? `${n} photos downloaded` : 'No receipt photos in these dates');
      };
      paint();
    },
    onSave: () => true});
}
// Store app: WebView can't download or open pop-ups, so files go through Android's share sheet / print dialog
const capP = n => NATIVE && window.Capacitor.Plugins && window.Capacitor.Plugins[n];
async function nativeShareFile(blob, name) {
  const FS = capP('Filesystem'), SH = capP('Share'); if (!FS || !SH) return false;
  const data = (await blobURL64(blob)).split(',')[1] || '';
  const r = await FS.writeFile({path: name, data, directory: 'CACHE'});
  try { await SH.share({title: name, files: [r.uri], dialogTitle: 'Send or save ' + name}); }
  catch (e) { if (!/cancel/i.test(String(e && e.message))) throw e; }
  return true;
}
async function shareOrDownload(blob, name) {
  if (NATIVE) { try { if (await nativeShareFile(blob, name)) return; } catch (e) { toast('Could not share the file'); return; } }
  try { const file = new File([blob], name, {type: blob.type}); if (navigator.canShare && navigator.canShare({files: [file]})) { await navigator.share({files: [file], title: name}); return; } } catch (e) { if (e && e.name === 'AbortError') return; }
  try { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; a.click(); toast('Saved to Downloads'); } catch { toast('Download not allowed here'); }
}
const blobURL64 = b => new Promise(r => { const fr = new FileReader(); fr.onload = () => r(fr.result); fr.onerror = () => r(''); fr.readAsDataURL(b); });
async function printReport(from, to, list) {
  const PP = capP('PadPrint');
  const w = PP ? null : window.open('', '_blank'); if (!PP && !w) return toast('Allow pop-ups to open the report');
  if (w) w.document.write('<p style="font:16px system-ui;padding:20px">Building report…</p>'); else toast('Building report…');
  const P = S.profile || {}, T = rangeTotals(list), e = esc, rc = [];
  for (const d of list) for (const r of (d.receipts || [])) { const b = await Photos.get(r.id); rc.push({d, r, src: b ? await blobURL64(b) : ''}); }
  const rows = list.map((d, i) => `<tr><td>${new Date(d.date).toLocaleDateString()}</td><td>${e(d.well || '')}${d.api ? '<div class="s">API ' + e(d.api) + '</div>' : ''}</td>
    <td>${e(d.operator || '')}</td><td>${e(d.from || '')}</td><td class="n">${(d.toMiles || 0).toFixed(1)}</td><td class="n">${(d.backMiles || 0).toFixed(1)}</td><td class="n">${tripMiles(d).toFixed(1)}</td>
    <td>${d.purpose === 'work' ? 'Business' : e(d.purpose || 'Personal')}</td><td class="n">${fuelTotal(d) ? '$' + fuelTotal(d).toFixed(2) : ''}</td></tr>`).join('');
  const rate = list.length ? rateFor(list[list.length - 1].date) : rateFor(Date.now());
  const org = P.company || P.name || '', who = P.company && P.name ? P.name : '';
  const info = [['Period', fmtDay(from) + ' – ' + fmtDay(to)], who || (!P.company && P.name) ? ['Driver', e(who || P.name)] : null, P.vehicle ? ['Vehicle', e(P.vehicle)] : null,
    ['Rate', (rate * 100).toFixed(1) + '¢ per mile' + (S.rateOverride > 0 ? '' : ' (IRS standard)')]].filter(Boolean);
  let html = `<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light only">
<title>Mileage log ${from} to ${to}</title>
<style>@page{size:letter landscape;margin:0.5in}
html,body{background:#fff!important;color:#000!important;-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{font:10pt/1.35 Arial,Helvetica,sans-serif;margin:24px auto;max-width:1000px;padding:0 16px}
.hd{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:2px solid #000;padding-bottom:6px;margin-bottom:12px}
.hd .org{font-size:16pt;font-weight:bold}.hd .ttl{font-size:13pt;font-weight:bold;text-align:right}
.meta{display:flex;justify-content:space-between;gap:20px;margin-bottom:14px}
.meta table{width:auto;border:0}.meta td{border:0;padding:1px 12px 1px 0}.meta td:first-child{color:#444}
.sum{border-collapse:collapse;border:1px solid #888}.sum td{border:1px solid #bbb;padding:3px 10px}.sum td:last-child{text-align:right;font-weight:bold}
table.log{width:100%;border-collapse:collapse;border:1px solid #888}
.log th,.log td{border:1px solid #bbb;padding:4px 6px;text-align:left;vertical-align:top}
.log th{background:#e6e6e6;font-weight:bold;font-size:9pt}.log tbody tr:nth-child(even) td{background:#f5f5f5}
td.n,th.n{text-align:right;white-space:nowrap}.s{color:#555;font-size:8pt}
.log tfoot td{font-weight:bold;background:#e6e6e6;border-top:2px solid #000}
thead{display:table-header-group}tr{break-inside:avoid}
.sig{display:flex;gap:40px;margin-top:36px}.sig div{flex:1;border-top:1px solid #000;padding-top:3px;font-size:9pt;color:#444}
h2{font-size:12pt;margin:24px 0 8px;border-bottom:1px solid #000;padding-bottom:3px;break-before:page}
.rc{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}.rc figure{margin:0;border:1px solid #bbb;padding:6px;break-inside:avoid}
.rc img{width:100%;max-height:300px;object-fit:contain}.rc figcaption{font-size:9pt;margin-top:4px}
.ft{margin-top:18px;font-size:8pt;color:#666}
.bar{position:sticky;top:0;background:#fff;padding:8px 0 12px;display:flex;gap:8px}.bar button{font:bold 14px Arial;padding:10px 16px;border-radius:6px;border:0;background:#1b3149;color:#fff}
@media print{.bar{display:none}body{margin:0;padding:0;max-width:none}}</style></head><body>
<div class="bar"><button onclick="print()">Save as PDF / Print</button><button onclick="close()" style="background:#889">Close</button></div>
<div class="hd"><div class="org">${e(org) || 'Mileage Log'}</div><div class="ttl">Vehicle Mileage &amp; Fuel Log</div></div>
<div class="meta"><table>${info.map(([k, v]) => `<tr><td>${k}:</td><td>${v}</td></tr>`).join('')}</table>
<table class="sum"><tr><td>Business miles</td><td>${T.work.toFixed(1)}</td></tr><tr><td>Trips</td><td>${T.trips}</td></tr>
<tr><td>Mileage amount</td><td>$${T.value.toFixed(2)}</td></tr><tr><td>Fuel (${T.nRc} receipt${T.nRc === 1 ? '' : 's'}${T.gal ? ', ' + T.gal.toFixed(1) + ' gal' : ''})</td><td>$${T.fuel.toFixed(2)}</td></tr></table></div>
<table class="log"><thead><tr><th>Date</th><th>Wellsite</th><th>Operator</th><th>Start</th><th class="n">Out (mi)</th><th class="n">Return (mi)</th><th class="n">Total (mi)</th><th>Purpose</th><th class="n">Fuel</th></tr></thead>
<tbody>${rows || '<tr><td colspan="9">No drives in this period.</td></tr>'}</tbody>
<tfoot><tr><td colspan="6">Totals</td><td class="n">${(T.work + T.other).toFixed(1)}</td><td></td><td class="n">${T.fuel ? '$' + T.fuel.toFixed(2) : ''}</td></tr></tfoot></table>
<div class="sig"><div>Employee signature / date</div><div>Approved by / date</div></div>
${rc.length ? `<h2>Fuel receipts</h2><div class="rc">${rc.map(x => `<figure>${x.src ? `<img src="${x.src}">` : ''}<figcaption><b>${x.r.amount ? '$' + x.r.amount.toFixed(2) : '—'}</b>${x.r.gallons ? ' · ' + x.r.gallons + ' gal' : ''} · ${new Date(x.d.date).toLocaleDateString()} · ${e(x.d.well || '')}</figcaption></figure>`).join('')}</div>` : ''}
<div class="ft">Generated ${new Date().toLocaleString()} with PadRunner</div></body></html>`;
  if (window.prTrHTML) html = window.prTrHTML(html);
  if (PP) {   // store app: Android print dialog -> "Save as PDF" (or a printer)
    return PP.print({html: html.replace('<div class="bar">', '<div class="bar" style="display:none">'), name: `PadRunner drive report ${from} to ${to}`})
      .catch(() => toast('Could not open the print dialog'));
  }
  w.document.open(); w.document.write(html); w.document.close();
}

// ------------------------------------------------------------ well / pin detail sheet
function navURL(lat, lon) {
  const ll = `${lat},${lon}`;
  if (S.navApp === 'waze') return `https://waze.com/ul?ll=${ll}&navigate=yes`;
  if (S.navApp === 'apple') return `https://maps.apple.com/?daddr=${ll}&dirflg=d`;
  return `https://www.google.com/maps/dir/?api=1&destination=${ll}&travelmode=driving&dir_action=navigate`;
}
const satURL = (lat, lon) => `https://www.google.com/maps/@?api=1&map_action=map&center=${lat},${lon}&zoom=18&basemap=satellite`;

function selectWell(id, fly) {
  if (/^A\d{10}$/.test(id) && !byId.has(id) && AW.idx && !AW.loaded.has(cKey(id.slice(1)))) { awLoad(cKey(id.slice(1))).then(() => setTimeout(() => selectWell(id, fly), 80)); }
  const w = wellById(id); if (!w) return;
  selectedId = id; showView('map');
  if (fly && hasGPS(w)) MapView.focus(w.lat, w.lon, 14, !cardTucked());
  MapView.refresh();
  const saved = !!S.saved[id], note = S.notes[id], d = distTo(w), k = kindOf(w), vis = visitsOf(id), ent = entranceOf(w);
  let lateral = '';
  if (w.horiz && w.blat != null) { const ft = miles(w.lat, w.lon, w.blat, w.blon) * 5280; lateral = ` · lateral ~${ft >= 5280 ? (ft / 5280).toFixed(1) + ' mi' : Math.round(ft).toLocaleString() + ' ft'}`; }
  $('#sheetBody').innerHTML = `
    <p class="wtitle"><span class="sw" style="display:inline-block;width:12px;height:12px;border-radius:50%;background:${colorOf(w)};border:2px solid #0d1b2a;box-shadow:0 0 0 1px #8fa7bd;margin-right:8px;vertical-align:1px"></span><span class="wname">${esc(title(w))}</span><button class="cpy" id="bCopyName" data-copy="${esc(title(w))}" aria-label="Copy well name" title="Copy well name">${ICO.copy}</button></p>
    <p class="wsub">${esc(w.operator || '')}${d != null ? ' · ' + fmtMi(d) + ' away <small class="dlab">straight line</small>' : ''}</p>
    ${k === 'orphan' ? '<p class="orphannote">Orphan well: operator has been delinquent with the RRC for 12+ months. May be unmaintained; use caution on location.</p>' : ''}
    ${vis.length ? `<p class="visits">Visited ${vis.length}× · last ${dayLabel(vis[0].at).toLowerCase()}</p>` : ''}
    <div class="big">
      ${hasGPS(w) ? `<a class="btn primary nav" id="bNav" href="${navURL(navTarget(w).lat, navTarget(w).lon)}" target="_blank" rel="noopener">➤ Navigate</a>` : '<button class="btn nav" disabled>No GPS yet</button>'}
      <button class="btn icoon${saved ? ' saved' : ''}" id="bSave" aria-label="${saved ? 'Saved' : 'Save'}">${ICO.star}</button>
    </div>
    ${hasGPS(w) ? `<div class="arrive" id="arrBox">
      <div class="arrin"><label><small>Arrive by</small><input id="arrTime" type="time" value="${S.arriveBy || '06:00'}"></label>
        <label><small>Leaving from</small><select id="arrFrom">${placeOpts(S.leaveFrom)}</select></label></div>
      <div class="arrout" id="arrOut"><span class="muted">Figuring drive time…</span></div></div>` : ''}
    ${note ? `<div class="note">${esc(note)}</div>` : ''}
    <div class="row">
      <button class="btn" id="bNote">${note ? 'Edit note' : '✎ Add note'}</button>
      <button class="btn" id="bShare">Share</button>
    </div>
    <details class="winfo" id="wInfo"${S.infoOpen ? ' open' : ''}><summary>Well info</summary>
    ${ent ? `<div class="entinfo">${ICO.flag}<span>Lease road${ent.path ? ` ${roadMi(ent, w)} mi, ${ent.path.length - 1} turn${ent.path.length === 2 ? '' : 's'}` : ' entrance set'} · Navigate goes to the entrance</span><button class="lnk" id="bEntX">Remove</button></div>` : ''}
    <div class="grid">
      <div><span>${idLbl(w.state)}</span><b class="copy" data-copy="${esc(w.api || '')}">${esc(w.api || '—')}</b></div>
      <div><span>Well type</span><b>${esc(KIND_LABEL[k])}${w.type && KIND_LABEL[k] !== w.type ? ` <small class="muted">${esc(w.type)}</small>` : ''}${w.wtype && TYPE_TXT[w.wtype] && TYPE_TXT[w.wtype] !== KIND_LABEL[k] ? ` <small class="muted">${esc(TYPE_TXT[w.wtype])}</small>` : ''}${w.horiz ? ' · Horiz.' : ''}</b></div>
      <div><span>${CA.has(w.state) ? 'Area' : 'County'}</span><b>${esc(w.county || '—')}${w.state && w.state !== 'TX' ? ', ' + esc(w.state) : ''}</b></div>
      ${w.src === 'all' ? '' : `<div><span>RRC district</span><b>${esc(w.district || '—')}</b></div>`}
      ${w.town ? `<div class="full"><span>Location</span><b>${esc(w.town)}</b></div>` : ''}
      ${w.survey ? `<div class="full"><span>Survey</span><b>${esc(w.survey)}</b></div>` : ''}
      ${hasGPS(w) ? `<div class="full"><span>Surface (GPS)</span><b class="copy" data-copy="${fmtLL(w.lat, w.lon)}">${fmtLL(w.lat, w.lon)}</b></div>`
        : `<div class="full nogpsnote">The RRC hasn't published coordinates for this permit yet. The daily update keeps checking the RRC well map and adds it as soon as it appears. Meanwhile use the survey above, or look up the API in the <a href="https://gis.rrc.texas.gov/GISViewer/" target="_blank" rel="noopener">RRC GIS Viewer</a>.</div>`}
      ${w.blat != null ? `<div class="full"><span>Bottom hole${lateral}</span><b class="copy" data-copy="${fmtLL(w.blat, w.blon)}">${fmtLL(w.blat, w.blon)}</b></div>` : ''}
      ${w.src === 'all' ? `
      <div class="full"><span>Field</span><b>${esc(w.field || '—')}</b></div>
      <div><span>Status</span><b>${(STATUS_TXT[w.status] || (k === 'plug' ? 'Plugged' : k === 'swd' ? 'Injection / disposal' : k === 'oth' ? 'Other / service' : 'Active')) + (w.plugged && (w.status === 'plugged' || k === 'plug') ? ' ' + fmtYM(w.plugged) : '')}</b></div>
      <div><span>${w.completed ? 'Completed' : 'Spud'}</span><b>${w.completed ? fmtYM(w.completed) : w.spudYM ? fmtYM(w.spudYM) : '—'}</b></div>
      ${FILE_LABEL[w.state] ? `<div><span>${FILE_LABEL[w.state]}</span><b class="copy" data-copy="${esc(w.fileNo || '')}">${esc(w.fileNo || '—')}</b></div>` : `<div><span>Well #</span><b>${esc(w.well_no || '—')}</b></div>`}
      <div><span>Total depth</span><b>${w.td ? w.td.toLocaleString() + ' ft' : '—'}</b></div>` : `
      <div><span>Permit #</span><b>${esc(w.id ?? '—')}</b></div>
      <div><span>Permit issued</span><b>${fmtD(w.issued)}</b></div>
      <div><span>Spud</span><b>${w.spud ? fmtD(w.spud) : '—'}</b></div>
      <div><span>Total depth</span><b>${w.td ? w.td.toLocaleString() + ' ft' : '—'}</b></div>`}
    </div></details>`;
  $('#wInfo').ontoggle = e => { S.infoOpen = e.target.open; save(); };
  const nav = $('#bNav'); if (nav) nav.addEventListener('click', e => onNavigate(id, nav.href, e));
  if (hasGPS(w)) bindArrive(w);
  if ($('#bEntX')) $('#bEntX').onclick = () => { for (const k in S.entrances) if (S.entrances[k] === ent) delete S.entrances[k]; save(); selectWell(id); toast('Entrance removed · Navigate goes to the pad'); };
  $('#bSave').onclick = () => { if (S.saved[id]) delete S.saved[id]; else S.saved[id] = {at: Date.now(), snap: snapOf(w)}; save(); renderSaved(); selectWell(id); toast(S.saved[id] ? 'Saved' : 'Removed from saved'); };
  $('#bShare').onclick = () => {
    const send = withNote => share(`${title(w)} (${w.operator})`, `${title(w)}\n${w.operator}\n${idLbl(w.state)} ${w.api || '—'}${withNote ? `\nNote: ${note}` : ''}${hasGPS(w) ? `\n${fmtLL(w.lat, w.lon)}\n${ent ? `Directions to lease road: https://www.google.com/maps/dir/?api=1&destination=${ent.lat},${ent.lon}` : `Directions: https://www.google.com/maps/search/?api=1&query=${w.lat},${w.lon}`}` : ''}\n\nOpen in PadRunner: ${SHARE_BASE}#w=${encodeURIComponent(id)}`);
    if (!note) return send(false);
    openForm({title: 'Share your note too?', html: `<p class="muted" style="margin:0">Your note on this well:</p><p style="white-space:pre-wrap;margin:8px 0 0">${esc(note)}</p>`,
      save: 'With note', onSave: () => { send(true); }, del: 'Share without', onDelete: () => send(false)});
  };
  $('#bNote').onclick = () => openDialog({title: 'Note for ' + title(w), name: null, note: note || '', del: !!note,
    onSave: (_, n) => { if (n.trim()) S.notes[id] = n.trim(); else delete S.notes[id]; save(); selectWell(id); },
    onDelete: () => { delete S.notes[id]; save(); selectWell(id); }});
  bindCopy();
  if (window.onWellCard) onWellCard(w, id);   // Teams: job banner / Send to crew
  openSheet('#sheet', true);
  history.replaceState(null, '', '#w=' + encodeURIComponent(id));
}
// Pads hold several wells a few feet apart: tapping the stack lists them.
function padMates(w) {
  if (!hasGPS(w)) return [w];
  return wells.filter(x => hasGPS(x) && Math.abs(x.lat - w.lat) < 0.0006 && passesFilters(x) && miles(w.lat, w.lon, x.lat, x.lon) < 0.025)
    .sort((a, b) => title(a).localeCompare(title(b), undefined, {numeric: true}));
}
function pickWell(id) {
  if (entW) return;   // drawing a lease road: map taps don't switch wells
  const w = wellById(id); if (!w) return;
  // Only list the pad when the dots overlap on screen at this zoom. Zoomed in far enough to tell them apart = open the one tapped.
  const ppm = MapView.pxPerMile ? MapView.pxPerMile() : 0;
  const mates = padMates(w).filter(x => x === w || !ppm || miles(w.lat, w.lon, x.lat, x.lon) * ppm < 14);
  if (mates.length < 2) return selectWell(id);
  showWellList(`${mates.length} wells on this pad`, `${w.operator || ''} · ${coName(w.county, w.state)} · tap the one you want`, mates);
}
function showWellList(head, sub, list, fly) {
  selectedId = null; MapView.refresh(); showView('map');
  list = list.slice().sort((a, b) => (kindOf(a) === 'plug') - (kindOf(b) === 'plug') || String(a.well_no).localeCompare(String(b.well_no), undefined, {numeric: true}));
  $('#sheetBody').innerHTML = `<p class="wtitle">${esc(head)}</p><p class="wsub">${esc(sub)}</p>
    <div class="list">${list.map(m => itemHTML(m, m.api ? esc(CA.has(m.state) ? m.api : m.api.slice(3)) : '')).join('')}</div>`;
  bindItems($('#sheetBody'), fly);
  openSheet('#sheet');
  if (fly) { const g = list.filter(hasGPS); if (g.length) { const la = g.map(x => x.lat), lo = g.map(x => x.lon);
    if (g.length > 1) MapView.fit(Math.min(...la), Math.min(...lo), Math.max(...la), Math.max(...lo)); else MapView.focus(la[0], lo[0], 14, true); } }
}
function selectPin(pid, fly) {
  const p = S.pins.find(x => x.id === pid); if (!p) return;
  selectedId = null; showView('map');
  if (fly) MapView.focus(p.lat, p.lon, 16, true);
  const d = myPos ? fmtMi(miles(myPos.lat, myPos.lon, p.lat, p.lon)) : '';
  $('#sheetBody').innerHTML = `
    <p class="wtitle">${esc(p.name || 'Pin')}</p><p class="wsub">${d ? d + ' away · ' : ''}dropped ${new Date(p.at).toLocaleDateString()}</p>
    <div class="big"><a class="btn primary nav" href="${navURL(p.lat, p.lon)}" target="_blank" rel="noopener">➤ Navigate</a>
      <button class="btn" id="pEdit">Edit</button><button class="btn" id="pShare">Share</button></div>
    ${p.note ? `<div class="note">${esc(p.note)}</div>` : ''}
    <div class="grid"><div class="full"><span>GPS</span><b class="copy" data-copy="${fmtLL(p.lat, p.lon)}">${fmtLL(p.lat, p.lon)}</b></div></div>`;
  $('#pEdit').onclick = () => openDialog({title: 'Edit pin', name: p.name, note: p.note, del: true,
    onSave: (n, t) => { p.name = n; p.note = t; save(); renderPins(); MapView.setPins(S.pins); selectPin(pid); },
    onDelete: () => { S.pins = S.pins.filter(x => x !== p); save(); renderPins(); MapView.setPins(S.pins); closeSheets(); }});
  $('#pShare').onclick = () => share(p.name || 'Pin', `${p.note ? p.note + '\n' : ''}${fmtLL(p.lat, p.lon)}\nDirections: https://www.google.com/maps/search/?api=1&query=${p.lat},${p.lon}\n\nSent from PadRunner: ${SHARE_BASE}`);
  bindCopy(); openSheet('#sheet', true);
}
function newPin(lat, lon) {
  openDialog({title: 'New pin', name: '', note: '', onSave: (n, t) => {
    const p = {id: 'p' + Date.now().toString(36), name: n || 'Pin', note: t, lat: +lat.toFixed(6), lon: +lon.toFixed(6), at: Date.now()};
    S.pins.push(p); save(); renderPins(); MapView.setPins(S.pins); selectPin(p.id); toast('Pin saved');
  }});
}
async function share(t, text) {
  // Store app: Android's share sheet (Messages, WhatsApp, Viber, email…); the web view has no navigator.share
  const SH = NATIVE && window.Capacitor.Plugins && window.Capacitor.Plugins.Share;
  if (SH) { try { await SH.share({title: t, text, dialogTitle: (window.prT ? window.prT('Share') : 'Share') + ' ' + t}); return; } catch (e) { if (/cancel/i.test(String(e && e.message))) return; } }
  if (navigator.share) { try { await navigator.share({title: t, text}); return; } catch (e) { if (e.name === 'AbortError') return; } }
  copy(text.startsWith(t.split(' (')[0]) ? text : t + '\n' + text, 'Copied');
}
function bindCopy() { $$('#sheetBody [data-copy]').forEach(b => b.onclick = () => b.dataset.copy && copy(b.dataset.copy)); }

// ------------------------------------------------------------ sheets, dialogs, views
// keepPeek: if the card is already tucked down, leave it tucked (user is clicking through wells). Open stays open.
function openSheet(sel, keepPeek) {
  const el = $(sel), wasPeek = el.classList.contains('open') && el.classList.contains('peek');
  closeSheets(sel); el.classList.toggle('peek', !!(keepPeek && wasPeek)); el.scrollTop = 0; el.classList.add('open'); el.setAttribute('aria-hidden', 'false');
}
const cardTucked = () => { const el = $('#sheet'); return el.classList.contains('open') && el.classList.contains('peek'); };
// Card can be tucked down to a small tab (tap the handle or swipe down on it), and pulled back up the same way.
// Tapping empty map keeps the selected well: the card just tucks down. Only picking another well (or swiping the tab away) clears it.
function mapTapEmpty() { if (entW) return; const sh = $('#sheet'); if (selectedId && sh.classList.contains('open')) sheetPeek(sh, true); else closeSheets(); }
function sheetPeek(el, on) {   // stay unscrollable until the slide ends: switching mid-slide made Android repaint (map flashed through)
  el.classList.add('sliding'); clearTimeout(el._sl); el._sl = setTimeout(() => el.classList.remove('sliding'), 1020);
  el.classList.toggle('peek', on); if (on) el.scrollTop = 0;
}
[$('#sheet')].forEach(el => {
  const g = el.querySelector('.grab'); if (!g) return;
  g.addEventListener('click', () => sheetPeek(el, !el.classList.contains('peek')));
  let y0 = null;
  el.addEventListener('touchstart', e => { y0 = (el.scrollTop <= 0 || el.classList.contains('peek')) ? e.touches[0].clientY : null; }, {passive: true});
  el.addEventListener('touchend', e => { if (y0 == null) return; const dy = e.changedTouches[0].clientY - y0; y0 = null;
    if (dy > 50) { if (!el.classList.contains('peek')) sheetPeek(el, true); else closeSheets(); } else if (dy < -40 && el.classList.contains('peek')) sheetPeek(el, false); }, {passive: true});
  el.addEventListener('click', e => { if (el.classList.contains('peek') && !e.target.closest('.grab')) { e.preventDefault(); e.stopPropagation(); sheetPeek(el, false); } }, true);
});
function closeSheets(except) {
  $$('.sheet').forEach(s => { if ('#' + s.id !== except) { s.classList.remove('open'); s.setAttribute('aria-hidden', 'true'); } });
  if (except !== '#sheet' && selectedId) { selectedId = null; MapView.refresh(); history.replaceState(null, '', location.pathname); }
}
function openDialog({title: t, name, note, del, onSave, onDelete}) {
  $('#dlgTitle').textContent = t;
  $('#dlgName').classList.toggle('hidden', name === null);
  $('#dlgName').value = name || ''; $('#dlgNote').value = note || '';
  $('#dlgDelete').classList.toggle('hidden', !del);
  $('#dialog').classList.remove('hidden');
  const close = () => $('#dialog').classList.add('hidden');
  $('#dlgSave').onclick = () => { close(); onSave($('#dlgName').value.trim(), $('#dlgNote').value); };
  $('#dlgCancel').onclick = close;
  $('#dlgDelete').onclick = () => { close(); onDelete && onDelete(); };
  setTimeout(() => (name === null ? $('#dlgNote') : $('#dlgName')).focus(), 50);
}
function openForm({title: t, html, onOpen, onSave, onDelete, del, save: saveLabel}) {
  const body = $('#formBody');
  $('#formTitle').textContent = t; body.innerHTML = html;
  $('#formSave').textContent = saveLabel || 'Save';
  $('#formDelete').textContent = del || 'Delete';
  $('#formDelete').classList.toggle('hidden', !(del && onDelete));
  $('#formDelete').classList.toggle('danger', !/^Share/.test(del || ''));   // "Share without note" is a normal choice, not a delete
  $('#form').classList.remove('hidden');
  const close = () => $('#form').classList.add('hidden');
  if (onOpen) onOpen(body);
  $('#formSave').onclick = () => { if (onSave(body) !== false) close(); };
  $('#formCancel').onclick = close;
  $('#formDelete').onclick = () => { close(); onDelete && onDelete(); };
}
function showView(v) {
  $$('.view').forEach(s => s.classList.toggle('active', s.id === 'view-' + v));
  $$('.tabs button').forEach(b => b.classList.toggle('on', b.dataset.view === v));
  if (v !== 'map') closeSheets();
  if (v === 'map') MapView.resize();
  if (v === 'drives') renderDrives();
  if (v === 'history') renderHistory();
  if (v === 'settings') { paintSources(); paintFolds(); }
}

// ------------------------------------------------------------ search
let searchAll = false, lastQ = '';
function search(q) {
  if (q.trim() !== lastQ) { lastQ = q.trim(); searchAll = false; }
  q = q.trim(); const out = $('#results');
  if (!q) { out.classList.add('hidden'); return; }
  const m = q.match(/^\s*(-?\d{1,2}\.\d+)\s*[, ]\s*(-?\d{2,3}\.\d+)\s*$/);
  let html = '';
  if (m) {
    const lat = +m[1], lon = Math.abs(+m[2]) > 90 && +m[2] > 0 ? -m[2] : +m[2];
    html += `<button class="item" id="goLL"><span class="sw" style="background:${COLORS.pin}"></span><span class="main"><div class="t">Go to ${fmtLL(lat, lon)}</div><div class="s">Tap to center map · long-press map to pin</div></span></button>`;
    setTimeout(() => { const b = $('#goLL'); if (b) b.onclick = () => { out.classList.add('hidden'); showView('map'); MapView.focus(lat, lon, 16); }; });
  }
  const digits = q.replace(/[\s-]/g, '');
  let hits;
  if (/^\d{4,}$/.test(digits)) {
    const d = digits.startsWith('42') && digits.length >= 10 ? digits.slice(2) : digits;
    hits = wells.filter(w => (w.api || '').replace(/-/g, '').slice(2).includes(d) || (w.api || '').replace(/-/g, '').startsWith(digits) || String(w.id) === digits || String(w.status_no).replace(/^0+/, '') === digits.replace(/^0+/, ''));
  } else {
    const toks = q.toLowerCase().split(/\s+/);
    hits = (AW.idx ? permitWells : wells).filter(w => { /* older wells are listed grouped by lease, below */ const h = `${w.lease} ${w.well_no} ${w.operator} ${w.county} ${w.town} ${w.survey} ${kindOf(w) === 'swd' ? 'swd disposal' : ''} ${w.orphan ? 'orphan' : ''}`.toLowerCase(); return toks.every(t => h.includes(t)); });
    const ql = q.toLowerCase();
    hits.sort((a, b) => ((b.lease || '').toLowerCase().startsWith(ql) - (a.lease || '').toLowerCase().startsWith(ql)) || (distTo(a) ?? 1e9) - (distTo(b) ?? 1e9));
  }
  // Respect the map's type toggles (Orphan/SWD/Water/Well off = left out), unless the search names that type.
  // Area/county/date filters are NOT applied: search always covers the whole state.
  const named = {orphan: /orphan/i, swd: /swd|disposal/i, ws: /water/i, oth: /cathodic|other/i, plug: /plug/i}, hid = {};
  if (!searchAll) hits = hits.filter(w => { const k = kindOf(w); if (!S.filters.hide[k] || named[k]?.test(q)) return true; hid[k] = (hid[k] || 0) + 1; return false; });
  const nHid = Object.values(hid).reduce((a, b) => a + b, 0);
  const KN = {well: 'Well', swd: 'SWD', orphan: 'Orphan', ws: 'Water', oth: 'Other', plug: 'Plugged'};
  html += hits.slice(0, 60).map(w => itemHTML(w)).join('');
  if (!m && !hits.length && !nHid) html = '<div class="empty">No matching wells.</div>';
  else if (!hits.length && nHid) html += '<div class="empty">No matches with your current filters.</div>';
  else if (hits.length > 60) html += `<div class="empty">${hits.length - 60} more · keep typing to narrow it down</div>`;
  if (nHid) html += `<button class="item showhid" id="showHid"><span class="main"><div class="s">${nHid.toLocaleString()} hidden by your filters (${Object.keys(hid).map(k => KN[k]).join(', ')}) · <b>Show them</b></div></span></button>`;
  out.innerHTML = html; out.classList.remove('hidden');
  const sh = $('#showHid'); if (sh) sh.onclick = ev => { ev.stopPropagation(); searchAll = true; search(lastQ); };
  bindItems(out); out.querySelectorAll('.item[data-id]').forEach(b => b.addEventListener('click', () => { out.classList.add('hidden'); $('#q').blur(); }));
  // Full API typed but that county isn't loaded yet: load it, then search again
  const aq = apiQuery(q);
  if (aq && !hits.length && AW.idx && AW.idx[aq.key] && !AW.loaded.has(aq.key)) { const keep = q; awLoad(aq.key).then(() => { if (lastQ === keep) search(keep); }); }
  // Every Texas lease (older wells), from the statewide index
  if (!/^\d/.test(q) && q.replace(/[^A-Za-z0-9]/g, '').length >= 2 && AW.idx) {
    const keep = q;
    awSearch(q).then(list => {
      if (lastQ !== keep) return;
      const shown = new Set();
      const cn = k => { const b = AW.idx[k]; return b ? coName(b[6], b[7]) : k; };
      let hidPlug = 0;
      let L = list.filter(e => !shown.has(`${e[0]}|${e[1]}`)).filter(e => { if (e[6] === 0 && S.filters.hide.plug && !searchAll && !/plug/i.test(keep)) { hidPlug++; return false; } return true; });
      const dist = e => myPos ? miles(myPos.lat, myPos.lon, e[3], e[4]) : 0;
      L.sort((a, b) => (dist(a) - dist(b)) || (b[6] - a[6]));
      const box = document.createElement('div'); box.className = 'awres';
      if (L.length) box.innerHTML = `<div class="sechead">${list.close ? 'Close matches' : 'All leases'}</div>` + L.slice(0, 30).map(e => `<button class="item lease" data-lease="${esc(e[0])}" data-key="${e[1]}"><span class="sw" style="background:${e[6] ? '#fff' : COLORS.plug}"></span>
        <span class="main"><div class="t">${esc(e[0])}</div><div class="s">${esc(e[5] || '')} · ${esc(cn(e[1]))}</div></span>
        <span class="r">${e[2]} well${e[2] === 1 ? '' : 's'}${e[6] !== e[2] ? `<br><small>${e[6]} active</small>` : ''}${myPos ? '<br>' + fmtMi(dist(e)) : ''}</span></button>`).join('')
        + (L.length > 30 ? `<div class="empty">${L.length - 30} more leases · keep typing</div>` : '');
      if (hidPlug && !L.length) box.innerHTML = `<div class="empty">${hidPlug} fully plugged lease${hidPlug === 1 ? '' : 's'} hidden · turn on Plugged to see</div>`;
      if (!box.innerHTML) return;
      const emp = out.querySelector('.empty'); if (emp && /No matching|No matches/.test(emp.textContent)) emp.remove();
      out.appendChild(box);
      box.querySelectorAll('.item.lease').forEach(b => b.onclick = () => { out.classList.add('hidden'); $('#q').blur(); openLease(b.dataset.lease, b.dataset.key, wnHint(keep)); });
    });
  }
}

// ------------------------------------------------------------ filters UI
function segBind(sel, get, set) {
  const el = $(sel);
  const paint = () => el.querySelectorAll('button').forEach(b => b.classList.toggle('on', b.dataset.v === String(get())));
  el.onclick = e => { const b = e.target.closest('button'); if (!b) return; set(b.dataset.v); paint(); };
  paint(); return paint;
}
let paintDays, paintType;
function fillFilterOptions() {
  const counties = [...new Set(wells.map(w => w.county).filter(Boolean))].sort();
  $('#fCounty').innerHTML = '<option value="">All counties</option>' + counties.map(c => `<option${c === S.filters.county ? ' selected' : ''}>${esc(c)}</option>`).join('');
  const ops = {}; wells.forEach(w => { if (w.operator) ops[w.operator] = (ops[w.operator] || 0) + 1; });
  $('#opList').innerHTML = Object.entries(ops).sort((a, b) => b[1] - a[1]).slice(0, 200).map(([o]) => `<option value="${esc(o)}">`).join('');
}
function filtersChanged() {
  save(); MapView.refresh();
  $('#fCount').textContent = wells.filter(w => hasGPS(w) && passesFilters(w)).length.toLocaleString();
  $('#filterDot').classList.toggle('hidden', !filtersActive());
}
function syncFilterInputs() { $('#fHoriz').checked = S.filters.horiz; $('#fOp').value = S.filters.op; $('#fCounty').value = S.filters.county; paintDays(); paintType(); }

// ------------------------------------------------------------ location (one shared GPS watch)
let watchId = null, centerNext = false;
function onPosition(p) {
  const c = p.coords;
  myPos = {lat: c.latitude, lon: c.longitude, acc: c.accuracy, t: Date.now()};
  MapView.setMe(myPos);
  leaseRoadHandoff();
  paintHome();
  if (offNav) offNavFix(c);
  else tripArrivedCheck();
  if (centerNext) { centerNext = false; MapView.focus(myPos.lat, myPos.lon, 13); }
  if (S.autoArrive && (c.accuracy || 0) < 80 && (c.speed == null || c.speed < 4)) {
    let best = null, bd = 0.12;                           // ~200 m from the wellhead, stopped or crawling
    for (const w of wells) if (hasGPS(w) && Math.abs(w.lat - myPos.lat) < 0.01) { const d = miles(myPos.lat, myPos.lon, w.lat, w.lon); if (d < bd) { bd = d; best = w; } }
    if (best) logVisit(best.sid, 'auto');
  }
}
function startWatch() {
  if (!navigator.geolocation || watchId != null) return;
  watchId = navigator.geolocation.watchPosition(onPosition,
    e => { toast(e.code === 1 ? 'Allow location access to use this' : 'Could not get your location'); if (e.code === 1) { navigator.geolocation.clearWatch(watchId); watchId = null; } },
    {enableHighAccuracy: true, maximumAge: 5000, timeout: 30000});
}
function locate(center) {
  if (!navigator.geolocation) return toast('Location not available');
  if (center && myPos) MapView.focus(myPos.lat, myPos.lon, 13); else centerNext = !!center;
  startWatch();
}

// ------------------------------------------------------------ map (Google Maps)
const GoogleMapView = (() => {
  // Wells are painted on ONE canvas over the satellite (fast with 20k+ wells); Google only draws pins + "me".
  let map, g, pinsLayer, meLayer, ov, cv, cx, ready = false, pending = null, types = ['hybrid', 'satellite', 'roadmap'], ti = 0, raf = 0;
  let pts = [];   // [{w, x, y}] world coords at zoom 0 (256px), only wells passing filters
  const M = 200;  // extra canvas margin so dragging doesn't show blank edges
  const world = (la, lo) => { const sn = Math.sin(la * Math.PI / 180); return [(lo + 180) / 360 * 256, (0.5 - Math.log((1 + sn) / (1 - sn)) / (4 * Math.PI)) * 256]; };
  function load() {
    const key = CFG.googleMapsApiKey;
    window.__nwfMapsReady = init;
    const s = document.createElement('script');
    s.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(key)}&v=weekly&callback=__nwfMapsReady`;
    s.async = true; s.onerror = () => {
      // No signal at launch: switch to PadRunner's built-in map so wells, the saved route and your GPS dot still draw
      try {
        MapView = CanvasMapView; MapView.load(); if (wells.length) MapView.setWells(wells); MapView.setPins(S.pins || []);
        if (myPos) MapView.setMe(myPos); MapView.refresh(); toast('No signal · showing the offline map', 4000);
      } catch (e) { $('#nomap').classList.remove('hidden'); toast('Google Maps failed to load'); }
    };
    document.head.appendChild(s);
  }
  function init() {
    g = window.google.maps;
    const c = CFG.startCenter || {lat: 31.95, lng: -102.1};
    map = new g.Map($('#map'), {center: c, zoom: CFG.startZoom || 9, mapTypeId: 'hybrid', disableDefaultUI: true,
      gestureHandling: 'greedy', clickableIcons: false, tilt: 0, maxZoom: 21});
    cv = document.createElement('canvas'); cv.style.cssText = 'position:absolute;pointer-events:none'; cx = cv.getContext('2d');
    ov = new g.OverlayView();
    ov.onAdd = () => ov.getPanes().overlayLayer.appendChild(cv);
    ov.draw = paint; ov.onRemove = () => cv.remove();
    ov.setMap(map);
    pinsLayer = new g.Data({map});
    pinsLayer.setStyle(() => ({icon: {path: 'M12 22s-7-7.2-7-12.5a7 7 0 1114 0C19 14.8 12 22 12 22z', fillColor: COLORS.pin, fillOpacity: 1, strokeColor: '#fff', strokeWeight: 2, scale: 1.4, anchor: new g.Point(12, 22)}, zIndex: 900}));
    pinsLayer.addListener('click', e => selectPin(e.feature.getId()));
    meLayer = new g.Data({map});
    meLayer.setStyle(() => ({icon: {path: g.SymbolPath.CIRCLE, scale: 8, fillColor: '#4fc3f7', fillOpacity: 1, strokeColor: '#fff', strokeWeight: 3}, zIndex: 1000, clickable: false}));
    map.addListener('contextmenu', e => newPin(e.latLng.lat(), e.latLng.lng()));   // long-press on phones
    map.addListener('click', e => { const id = e && e.latLng ? hit(e.latLng.lat(), e.latLng.lng()) : null; id ? pickWell(id) : mapTapEmpty(); });
    map.addListener('bounds_changed', schedule);
    map.addListener('idle', onMapMoved);
    ready = true;
    if (wells.length) setWells(wells);
    setPins(S.pins);
    if (myPos) setMe(myPos);
    if (pending) { focus(...pending); pending = null; }
  }
  function schedule() { cancelAnimationFrame(raf); raf = requestAnimationFrame(paint); }
  function rebuild() {
    pts = [];
    for (const w of wells) {
      if (!hasGPS(w)) continue;
      if (!(w.sid === selectedId || S.saved[w.sid] || passesFilters(w))) continue;
      if (w._x === undefined) { const [x, y] = world(w.lat, w.lon); w._x = x; w._y = y; }   // world coords cached on the well
      const k = kindOf(w), r = w.sid === selectedId ? 5 : S.saved[w.sid] ? 4 : k === 'orphan' ? 3 : k === 'swd' ? 2 : k === 'plug' ? 0 : 1;
      pts.push({w, x: w._x, y: w._y, r, c: COLORS[k]});
    }
    pts.sort((a, b) => a.r - b.r);   // important dots drawn last (on top); plugged at the bottom
    schedule();
  }
  // view geometry: canvas top-left in div pixels, and world->canvas transform
  function view() {
    const proj = ov.getProjection && ov.getProjection(); if (!proj) return null;
    const d = $('#map'), W = d.clientWidth, H = d.clientHeight, ctr = map.getCenter(); if (!ctr || !W) return null;
    // Scale comes from the live projection, not getZoom(): during a pinch Google reports the target zoom early,
    // which made dots drift until the animation ended.
    const cp = proj.fromLatLngToDivPixel(ctr), ep = proj.fromLatLngToDivPixel(new g.LatLng(ctr.lat(), ctr.lng() + 1));
    let sc = (ep.x - cp.x) / (256 / 360); if (!(sc > 0)) sc = 2 ** map.getZoom();
    const z = Math.log2(sc), [wx, wy] = world(ctr.lat(), ctr.lng());
    return {W, H, z, sc, left: cp.x - W / 2 - M, top: cp.y - H / 2 - M, ox: wx * sc - (W / 2 + M), oy: wy * sc - (H / 2 + M)};
  }
  function paint() {
    const v = view(); if (!v) return;
    const dpr = devicePixelRatio || 1, cw = v.W + 2 * M, ch = v.H + 2 * M;
    if (cv.width !== Math.round(cw * dpr) || cv.height !== Math.round(ch * dpr)) { cv.width = Math.round(cw * dpr); cv.height = Math.round(ch * dpr); cv.style.width = cw + 'px'; cv.style.height = ch + 'px'; }
    cv.style.left = v.left + 'px'; cv.style.top = v.top + 'px';
    cx.setTransform(dpr, 0, 0, dpr, 0, 0); cx.clearRect(0, 0, cw, ch);
    const z = v.z, r0 = z >= 18 ? 6.5 : z >= 15 ? 6 : z >= 12 ? 5.5 : z >= 10 ? 4.5 : z >= 8 ? 3.5 : z >= 6 ? 2.6 : 2;
    // lateral of the selected well (optional, dashed)
    const lw = S.showLateral && selectedId && byId.get(selectedId);
    if (lw && lw.horiz && lw.blat != null && hasGPS(lw)) {
      const [ax, ay] = world(lw.lat, lw.lon), [bx, by] = world(lw.blat, lw.blon);
      const a = [ax * v.sc - v.ox, ay * v.sc - v.oy], b = [bx * v.sc - v.ox, by * v.sc - v.oy];
      cx.setLineDash([8, 6]); cx.lineWidth = 3; cx.strokeStyle = COLORS.sel; cx.beginPath(); cx.moveTo(...a); cx.lineTo(...b); cx.stroke(); cx.setLineDash([]);
      cx.beginPath(); cx.arc(b[0], b[1], 5, 0, 7); cx.fillStyle = COLORS.sel; cx.fill();
      const lab = lateralLabel(lw); cx.font = '600 12px system-ui'; const tw = cx.measureText(lab).width, lx = b[0] + 10, ly = b[1] + 4;
      cx.fillStyle = 'rgba(13,27,42,.9)'; cx.fillRect(lx - 6, ly - 14, tw + 12, 20); cx.fillStyle = '#fff'; cx.fillText(lab, lx, ly);
    }
    drawTrip(cx, (la, lo) => { const [x, y] = world(la, lo); return [x * v.sc - v.ox, y * v.sc - v.oy]; });
    drawEntrance(cx, (la, lo) => { const [x, y] = world(la, lo); return [x * v.sc - v.ox, y * v.sc - v.oy]; });
    if (v.z < AW_ZOOM) drawOverview(cx, v.sc, v.ox, v.oy, cw, ch);
    // plain dots batched by colour (one path per colour = fast); selected/saved drawn individually on top
    let nVis = 0;
    for (const p of pts) { const x = p.x * v.sc - v.ox, y = p.y * v.sc - v.oy; if (x >= M && y >= M && x <= cw - M && y <= ch - M) nVis++; }   // on screen only
    const busy = z < 13.5 && nVis > 1200;
    const rD = busy ? Math.min(r0, nVis > 6000 ? 2.2 : 3) : r0;      // dot radius (smaller when busy)
    const batches = new Map(), special = [];
    for (const p of pts) {
      const x = p.x * v.sc - v.ox, y = p.y * v.sc - v.oy;
      if (x < -10 || y < -10 || x > cw + 10 || y > ch + 10) continue;
      if (p.w.sid === selectedId || S.saved[p.w.sid]) { special.push([p.w, x, y]); continue; }
      const col = p.c; let path = batches.get(col); if (!path) batches.set(col, path = new Path2D());
      path.moveTo(x + rD, y); path.arc(x, y, rD, 0, 6.2832);
    }
    // Busy view (lots of dots, zoomed out): small see-through dots with no outline, so Google's roads and
    // town names underneath stay readable. Full outlined dots come back as you zoom in / the area thins out.
    const haze = busy;
    if (haze) {
      cx.globalAlpha = nVis > 6000 ? 0.42 : 0.55;
      batches.forEach((path, col) => { cx.fillStyle = col; cx.fill(path); });
      cx.globalAlpha = 1;
    } else {
      cx.lineWidth = z >= 10 ? 1.5 : z >= 8 ? 1 : 0.6; cx.strokeStyle = z >= 8 ? '#0d1b2a' : 'rgba(13,27,42,.55)';
      batches.forEach((path, col) => { cx.fillStyle = col; cx.fill(path); cx.stroke(path); });
    }
    for (const [w, x, y] of special) {
      const sel = w.sid === selectedId; cx.beginPath(); cx.arc(x, y, sel ? r0 + 5 : r0 + 2, 0, 7); cx.fillStyle = colorOf(w); cx.fill();
      cx.lineWidth = sel ? 4 : 3; cx.strokeStyle = sel ? COLORS.sel : COLORS.gold; cx.stroke();
    }
  }
  function hit(la, lo) {   // nearest visible well within ~20px of a tap
    const v = view(); if (!v) return null;
    const [tx, ty] = world(la, lo), sx = tx * v.sc - v.ox, sy = ty * v.sc - v.oy;
    let best = null, bd = 20 * 20;
    for (const p of pts) { const d = (p.x * v.sc - v.ox - sx) ** 2 + (p.y * v.sc - v.oy - sy) ** 2; if (d < bd) { bd = d; best = p.w.sid; } }
    return best;
  }
  function setWells() { if (ready) rebuild(); }
  function setPins(pins) {
    if (!ready) return; pinsLayer.forEach(f => pinsLayer.remove(f));
    pins.forEach(p => pinsLayer.add({id: p.id, geometry: new g.Data.Point({lat: p.lat, lng: p.lon})}));
  }
  function setMe(p) { if (!ready) return; meLayer.forEach(f => meLayer.remove(f)); meLayer.add({id: 'me', geometry: new g.Data.Point({lat: p.lat, lng: p.lon})}); }
  function refresh() { if (ready) rebuild(); }
  function focus(la, lo, z, mark) {
    if (!ready) { pending = [la, lo, z, mark]; return; }
    if (z && map.getZoom() < z) map.setZoom(z);
    map.panTo({lat: la, lng: lo});
    if (mark === true && map.panBy) map.panBy(0, Math.round($('#map').clientHeight * 0.3));
  }
  function fit(a, b, c2, d) {
    if (!ready) return; const h = $('#map').clientHeight;
    const bnd = new g.LatLngBounds(); bnd.extend({lat: a, lng: b}); bnd.extend({lat: c2, lng: d});
    map.fitBounds(bnd, {top: 140, left: 60, right: 90, bottom: Math.round(Math.min(innerHeight * 0.6, h - 200) + 24)});
  }
  function nextType() { if (!ready) return; ti = (ti + 1) % types.length; map.setMapTypeId(types[ti]); toast({hybrid: 'Satellite + roads', satellite: 'Satellite only', roadmap: 'Road map'}[types[ti]]); }
  function resize() { schedule(); }
  function pxPerMile() { const v = view(); if (!v) return 0; const la = map.getCenter().lat(); return v.sc * 256 / (24901 * Math.cos(la * Math.PI / 180)); }
  function bounds() { const b = map && map.getBounds && map.getBounds(); if (!b) return null; const ne = b.getNorthEast(), sw = b.getSouthWest(); return {n: ne.lat(), e: ne.lng(), s: sw.lat(), w: sw.lng(), z: map.getZoom()}; }
  let dropped = null;   // one temporary pin (easter eggs)
  function drop(la, lo, title) {
    if (!map || !g) return;
    if (dropped) dropped.setMap(null);
    dropped = new g.Marker({position: {lat: la, lng: lo}, map, title, animation: g.Animation && g.Animation.DROP});
  }
  return {load, setWells, setPins, setMe, refresh, focus, fit, nextType, resize, pxPerMile, bounds, drop, _hit: hit, _count: () => pts.length, _paint: paint};
})();


// ------------------------------------------------------------ built-in map (no Google key): wells on a plain grid
const CanvasMapView = (() => {
  const TOWNS = [['Midland', 31.997, -102.078], ['Odessa', 31.846, -102.368], ['Big Spring', 32.250, -101.479], ['Stanton', 32.129, -101.788],
    ['Andrews', 32.319, -102.546], ['Pecos', 31.423, -103.493], ['Monahans', 31.594, -102.893], ['Kermit', 31.858, -103.093], ['Mentone', 31.705, -103.599],
    ['Crane', 31.397, -102.350], ['Rankin', 31.223, -101.938], ['Big Lake', 31.192, -101.460], ['Garden City', 31.864, -101.481], ['Lamesa', 32.738, -101.951],
    ['Seminole', 32.719, -102.645], ['Fort Stockton', 30.894, -102.879], ['Orla', 31.827, -103.912], ['San Angelo', 31.464, -100.437],
    ['Lubbock', 33.578, -101.855], ['Amarillo', 35.222, -101.831], ['Pampa', 35.536, -100.960], ['Abilene', 32.449, -99.733], ['Wichita Falls', 33.914, -98.493],
    ['Fort Worth', 32.755, -97.331], ['Dallas', 32.777, -96.797], ['Decatur', 33.234, -97.586], ['Tyler', 32.351, -95.301], ['Longview', 32.501, -94.740],
    ['Carthage', 32.157, -94.337], ['Austin', 30.267, -97.743], ['Houston', 29.760, -95.370], ['San Antonio', 29.424, -98.494], ['Victoria', 28.805, -97.003],
    ['Corpus Christi', 27.801, -97.396], ['Laredo', 27.506, -99.507], ['Cotulla', 28.437, -99.235], ['Carrizo Springs', 28.522, -99.861], ['Pleasanton', 28.967, -98.479],
    ['Karnes City', 28.885, -97.901], ['Kenedy', 28.819, -97.849], ['Del Rio', 29.362, -100.897], ['El Paso', 31.762, -106.485], ['Pearsall', 28.892, -99.095]];
  const MAJOR = new Set(['Midland', 'Lubbock', 'Amarillo', 'Fort Worth', 'Austin', 'Houston', 'San Antonio', 'Corpus Christi', 'Laredo', 'El Paso', 'Tyler', 'Abilene', 'San Angelo', 'Pecos', 'Karnes City']);
  // Approximate Texas outline (reference only)
  const TX = [[36.5,-103.04],[36.5,-100.0],[34.56,-100.0],[34.37,-99.6],[34.2,-98.6],[33.84,-97.95],[33.88,-97.4],[33.72,-96.6],[33.88,-96.0],[33.6,-95.5],[33.88,-95.0],[33.6,-94.5],[33.55,-94.04],[33.0,-94.04],[32.0,-94.04],[31.5,-93.6],[31.0,-93.55],[30.5,-93.7],[30.05,-93.72],[29.68,-93.84],[29.5,-94.5],[29.2,-95.0],[28.8,-95.6],[28.4,-96.4],[28.0,-97.0],[27.6,-97.25],[26.9,-97.4],[26.4,-97.3],[26.0,-97.15],[25.95,-97.5],[26.1,-98.2],[26.4,-98.9],[27.0,-99.45],[27.5,-99.5],[28.2,-100.3],[28.7,-100.5],[29.4,-101.0],[29.8,-101.4],[29.77,-102.3],[29.2,-102.85],[29.0,-103.15],[29.2,-103.7],[29.5,-104.2],[30.0,-104.6],[30.6,-104.95],[31.0,-105.5],[31.4,-106.2],[31.78,-106.53],[32.0,-106.62],[32.0,-103.06]];
  let cv, cx, W = 0, H = 0, dpr = 1, c = {lat: 31.95, lon: -102.1}, z = 9, pins = [], me = null, raf = 0;
  const T = 256;
  const px = (la, lo) => { const s = T * 2 ** z, sn = Math.sin(la * Math.PI / 180); return [(lo + 180) / 360 * s, (0.5 - Math.log((1 + sn) / (1 - sn)) / (4 * Math.PI)) * s]; };
  const unpx = (x, y) => { const s = T * 2 ** z, n = Math.PI - 2 * Math.PI * y / s; return {lon: x / s * 360 - 180, lat: 180 / Math.PI * Math.atan(Math.sinh(n))}; };
  function scr(la, lo) { const [x, y] = px(la, lo), [cx0, cy0] = px(c.lat, c.lon); return [x - cx0 + W / 2, y - cy0 + H / 2]; }
  function fromScr(sx, sy) { const [cx0, cy0] = px(c.lat, c.lon); return unpx(cx0 + sx - W / 2, cy0 + sy - H / 2); }
  function load() {
    const host = $('#map'); cv = document.createElement('canvas'); cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;touch-action:none';
    host.appendChild(cv); cx = cv.getContext('2d');
    const st = CFG.startCenter; if (st) c = {lat: st.lat, lon: st.lng}; z = CFG.startZoom || 9;
    new ResizeObserver(() => { const r = host.getBoundingClientRect(); dpr = devicePixelRatio || 1; W = r.width; H = r.height; cv.width = W * dpr; cv.height = H * dpr; draw(); }).observe(host);
    gestures();
  }
  function draw() { cancelAnimationFrame(raf); raf = requestAnimationFrame(paint); onMapMoved(); }
  function paint() {
    if (!W) return;
    cx.setTransform(dpr, 0, 0, dpr, 0, 0); cx.fillStyle = '#1b3149'; cx.fillRect(0, 0, W, H);
    cx.beginPath(); TX.forEach(([la, lo], i) => { const [x, y] = scr(la, lo); i ? cx.lineTo(x, y) : cx.moveTo(x, y); }); cx.closePath();
    cx.fillStyle = '#244263'; cx.fill(); cx.strokeStyle = 'rgba(79,195,247,.5)'; cx.lineWidth = 1.5; cx.stroke();
    const tl = fromScr(0, 0), br = fromScr(W, H), step = z >= 11 ? 0.05 : z >= 9 ? 0.25 : 1;
    cx.strokeStyle = 'rgba(143,167,189,.08)'; cx.lineWidth = 1; cx.beginPath();
    for (let lo = Math.ceil(tl.lon / step) * step; lo < br.lon; lo += step) { const x = scr(0, lo)[0]; cx.moveTo(x, 0); cx.lineTo(x, H); }
    for (let la = Math.ceil(br.lat / step) * step; la < tl.lat; la += step) { const y = scr(la, 0)[1]; cx.moveTo(0, y); cx.lineTo(W, y); }
    cx.stroke();
    cx.font = '600 13px system-ui'; cx.textAlign = 'left';
    TOWNS.forEach(([n, la, lo]) => { if (z < 7.5 && !MAJOR.has(n)) return; const [x, y] = scr(la, lo); if (x < -80 || y < -20 || x > W + 20 || y > H + 20) return;
      cx.fillStyle = '#8fa7bd'; cx.fillRect(x - 2.5, y - 2.5, 5, 5); cx.fillStyle = 'rgba(200,215,228,.8)'; cx.fillText(n, x + 7, y + 4); });
    if (z < AW_ZOOM) { const [cx0, cy0] = px(c.lat, c.lon); drawOverview(cx, 2 ** z, cx0 - W / 2, cy0 - H / 2, W, H); }
    const vis = wells.filter(w => hasGPS(w) && (w.sid === selectedId || S.saved[w.sid] || passesFilters(w)));
    const lw = S.showLateral && selectedId && byId.get(selectedId);
    if (lw && lw.horiz && lw.blat != null && hasGPS(lw)) {
      const a = scr(lw.lat, lw.lon), b = scr(lw.blat, lw.blon);
      cx.setLineDash([8, 6]); cx.lineWidth = 3; cx.strokeStyle = COLORS.sel; cx.beginPath(); cx.moveTo(...a); cx.lineTo(...b); cx.stroke(); cx.setLineDash([]);
      cx.beginPath(); cx.arc(b[0], b[1], 5, 0, 7); cx.fillStyle = COLORS.sel; cx.fill();
      const lab = lateralLabel(lw);
      cx.font = '600 12px system-ui'; const tw = cx.measureText(lab).width, lx = b[0] + 10, ly = b[1] + 4;
      cx.fillStyle = 'rgba(13,27,42,.9)'; cx.fillRect(lx - 6, ly - 14, tw + 12, 20); cx.fillStyle = '#fff'; cx.fillText(lab, lx, ly);
    }
    drawTrip(cx, scr);
    drawEntrance(cx, scr);
    const r0 = z >= 18 ? 6 : z >= 12 ? 7 : z >= 10 ? 5.5 : z >= 7 ? 4.5 : 3.6;
    vis.slice().sort((a, b) => (a.sid === selectedId) - (b.sid === selectedId) || !!S.saved[a.sid] - !!S.saved[b.sid]).forEach(w => {
      const [x, y] = scr(w.lat, w.lon); if (x < -10 || y < -10 || x > W + 10 || y > H + 10) return;
      const sel = w.sid === selectedId, sv = S.saved[w.sid];
      cx.beginPath(); cx.arc(x, y, sel ? r0 + 5 : sv ? r0 + 2 : r0, 0, 7); cx.fillStyle = colorOf(w); cx.fill();
      cx.lineWidth = sel ? 4 : sv ? 3 : 1.2; cx.strokeStyle = sel ? COLORS.sel : sv ? COLORS.gold : '#0d1b2a'; cx.stroke(); });
    pins.forEach(p => { const [x, y] = scr(p.lat, p.lon); cx.fillStyle = COLORS.pin; cx.strokeStyle = '#fff'; cx.lineWidth = 2;
      cx.beginPath(); cx.moveTo(x, y); cx.bezierCurveTo(x - 12, y - 16, x - 9, y - 30, x, y - 30); cx.bezierCurveTo(x + 9, y - 30, x + 12, y - 16, x, y); cx.fill(); cx.stroke();
      cx.fillStyle = '#fff'; cx.beginPath(); cx.arc(x, y - 20, 3.5, 0, 7); cx.fill(); });
    if (me) { const [x, y] = scr(me.lat, me.lon); cx.beginPath(); cx.arc(x, y, 8, 0, 7); cx.fillStyle = '#4fc3f7'; cx.fill(); cx.lineWidth = 3; cx.strokeStyle = '#fff'; cx.stroke(); }
    // scale bar
    const mpp = 156543.03 * Math.cos(c.lat * Math.PI / 180) / 2 ** z, mi = [0.25, 0.5, 1, 2, 5, 10, 20, 50].find(m => m * 1609 / mpp > 70) || 50, len = mi * 1609 / mpp;
    cx.fillStyle = 'rgba(15,18,22,.8)'; cx.fillRect(10, H - 74, len + 16, 24); cx.strokeStyle = '#fff'; cx.lineWidth = 2;
    cx.beginPath(); cx.moveTo(18, H - 58); cx.lineTo(18 + len, H - 58); cx.stroke(); cx.fillStyle = '#fff'; cx.font = '11px system-ui'; cx.fillText(mi + ' mi', 20, H - 62);
  }
  function hit(sx, sy) {
    let best = null, bd = 18 * 18;
    pins.forEach(p => { const [x, y] = scr(p.lat, p.lon); const d = (x - sx) ** 2 + (y - 20 - sy) ** 2; if (d < bd) { bd = d; best = {pin: p.id}; } });
    wells.forEach(w => { if (!hasGPS(w) || !(w.sid === selectedId || S.saved[w.sid] || passesFilters(w))) return; const [x, y] = scr(w.lat, w.lon); const d = (x - sx) ** 2 + (y - sy) ** 2; if (d < bd) { bd = d; best = {well: w.sid}; } });
    return best;
  }
  function zoomAt(nz, sx, sy) { nz = Math.max(5, Math.min(21, nz)); const before = fromScr(sx, sy); z = nz; const after = fromScr(sx, sy); c = {lat: c.lat + before.lat - after.lat, lon: c.lon + before.lon - after.lon}; draw(); }
  function gestures() {
    const P = new Map(); let start = null, lp = 0, moved = false, pinch = null;
    const pos = e => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    cv.addEventListener('pointerdown', e => { cv.setPointerCapture(e.pointerId); P.set(e.pointerId, pos(e));
      if (P.size === 1) { start = {p: pos(e), c: {...c}, t: Date.now()}; moved = false; clearTimeout(lp);
        lp = setTimeout(() => { if (!moved && P.size === 1) { moved = true; const ll = fromScr(...start.p); newPin(ll.lat, ll.lon); } }, 650); }
      if (P.size === 2) { clearTimeout(lp); moved = true; const [a, b] = [...P.values()]; pinch = {d: Math.hypot(a[0] - b[0], a[1] - b[1]), z, m: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]}; } });
    cv.addEventListener('pointermove', e => { if (!P.has(e.pointerId)) return; P.set(e.pointerId, pos(e));
      if (P.size === 2 && pinch) { const [a, b] = [...P.values()]; zoomAt(pinch.z + Math.log2(Math.hypot(a[0] - b[0], a[1] - b[1]) / pinch.d), ...pinch.m); return; }
      if (P.size === 1 && start && !pinch) { const p = pos(e), dx = p[0] - start.p[0], dy = p[1] - start.p[1]; if (Math.hypot(dx, dy) > 8) { moved = true; clearTimeout(lp); }
        if (moved) { const [x0, y0] = px(start.c.lat, start.c.lon); c = unpx(x0 - dx, y0 - dy); draw(); } } });
    const up = e => { P.delete(e.pointerId); clearTimeout(lp);
      if (!P.size) { if (!moved && start) { const h = hit(...start.p); if (h?.well) pickWell(h.well); else if (h?.pin) selectPin(h.pin); else mapTapEmpty(); } start = null; pinch = null; } };
    cv.addEventListener('pointerup', up); cv.addEventListener('pointercancel', e => { P.delete(e.pointerId); clearTimeout(lp); start = null; pinch = null; });
    cv.addEventListener('wheel', e => { e.preventDefault(); zoomAt(z - Math.sign(e.deltaY) * 0.5, ...pos(e)); }, {passive: false});
    cv.addEventListener('dblclick', e => zoomAt(z + 1, ...pos(e)));
    cv.addEventListener('contextmenu', e => e.preventDefault());
  }
  return {
    load, setWells: draw, setPins: p => { pins = p; draw(); }, setMe: p => { me = p; draw(); }, refresh: draw,
    focus: (la, lo, nz, card) => { if (nz && z < nz) z = nz; c = {lat: la, lon: lo}; if (card && H) { const [x, y] = px(la, lo); c = unpx(x, y + H * 0.3); } draw(); },
    fit: (a, b, c2, d) => {             // fit two points into the area above the card
      const top = 130, bottom = H - Math.min(innerHeight * 0.6, H - 200) - 24, avail = Math.max(90, bottom - top), wpx = W - 150;
      for (z = 17; z > 5; z -= 0.25) { const [x1, y1] = px(a, b), [x2, y2] = px(c2, d); if (Math.abs(y2 - y1) <= avail && Math.abs(x2 - x1) <= wpx) break; }
      const [x1, y1] = px(a, b), [x2, y2] = px(c2, d), mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
      c = unpx(mx, my + (H / 2 - (top + avail / 2))); draw();
    },
    nextType: () => toast('Satellite view needs a Google Maps key (see README)'), resize: draw,
    zoomBy: d => zoomAt(z + d, W / 2, H / 2), _state: () => ({c, z}), towns: TOWNS,
    bounds: () => { if (!W) return null; const tl = fromScr(0, 0), br = fromScr(W, H); return {n: tl.lat, w: tl.lon, s: br.lat, e: br.lon, z}; },
    pxPerMile: () => T * 2 ** z / (24901 * Math.cos(c.lat * Math.PI / 180))
  };
})();
const hasKey = !!CFG.googleMapsApiKey && !CFG.googleMapsApiKey.startsWith('PASTE');
let MapView = hasKey ? GoogleMapView : CanvasMapView;

// ------------------------------------------------------------ lease-road entrance: pan the map under a fixed pin
let entW = null, entPts = [];
const ENT_MSG = ['Move the map so the pin sits at <b>either end</b> of the lease road (where it leaves the highway, or at the pad), then tap <b>Set point</b>',
  'Follow the road: move the pin to each <b>turn</b> and tap <b>Set point</b>. Tap <b>Finish</b> at the other end.'];
function entPaintUI() {
  $('#entMsg').innerHTML = ENT_MSG[entPts.length ? 1 : 0];
  $('#entUndo').disabled = !entPts.length;
  $('#roadBtn').classList.toggle('on', !!entW); roadHint();
  MapView.refresh();
}
function mapCenter() { const v = MapView.bounds(); return [+((v.n + v.s) / 2).toFixed(6), +((v.e + v.w) / 2).toFixed(6)]; }
function entranceMode(w) {
  entW = w; entPts = []; const e = entranceOf(w);
  $$('.sheet').forEach(sh => { sh.classList.remove('open'); sh.setAttribute('aria-hidden', 'true'); });   // hide the card but keep the well highlighted
  $('#entMode').classList.remove('hidden'); document.body.classList.add('ent-on');
  MapView.focus(e ? e.lat : w.lat, e ? e.lon : w.lon, 16, false);
  entPaintUI();
  if ((S.entTips || 0) < 3) {   // first few times: either direction works
    S.entTips = (S.entTips || 0) + 1; save();
    setTimeout(() => entTip('Start at the highway and work toward the pad, or start at the pad and work out. Either way works.'), 400);
  }
}
// Tip card in the middle of the screen (clear of the Undo / Set point / Finish buttons). Fades after 4 s, or tap ✕.
function entTip(html) {
  let el = $('#entTip');
  if (!el) { el = document.createElement('div'); el.id = 'entTip'; el.className = 'enttip'; document.body.appendChild(el); }
  el.innerHTML = `<button class="x" aria-label="Close">✕</button><b>Tip</b><p>${html}</p>`;
  const hide = () => { el.classList.remove('show'); clearTimeout(el._t); };
  el.querySelector('.x').onclick = hide; el.onclick = hide;
  requestAnimationFrame(() => el.classList.add('show')); clearTimeout(el._t); el._t = setTimeout(hide, 4000);
}
// Lease-road button glows orange when it's the obvious next step: a well is picked, its card is tucked down, and it has no lease road yet.
function roadHint() {
  const w = selectedId && wellById(selectedId);
  $('#roadBtn').classList.toggle('hint', !!(w && hasGPS(w) && !entW && cardTucked() && !entranceOf(w)));
}
new MutationObserver(roadHint).observe($('#sheet'), {attributes: true, attributeFilter: ['class']});
function entDrop() {
  const c = mapCenter(), last = entPts[entPts.length - 1];
  if (last && miles(last[0], last[1], c[0], c[1]) < 0.005) return toast('Move the map to the next turn first');
  if (!entPts.length && miles(entW.lat, entW.lon, c[0], c[1]) > 15) return toast('That spot is ' + Math.round(miles(entW.lat, entW.lon, c[0], c[1])) + ' mi from the well. Move closer.');
  entPts.push(c); entPaintUI();
}
function entranceDone(ok) {
  const w = entW;
  if (ok && !entPts.length) { entDrop(); if (!entPts.length) return; }   // single tap: center is the entrance
  entW = null; $('#entMode').classList.add('hidden'); document.body.classList.remove('ent-on'); $('#roadBtn').classList.remove('on');
  setTimeout(roadHint, 0); const eh = $('#entTip'); if (eh) eh.classList.remove('show');
  if (!w) return;
  if (ok) {
    for (const k in S.entrances) if (S.entrances[k] === entranceOf(w)) delete S.entrances[k];
    // Drawn from the pad outward? Flip it so the line always runs highway -> pad
    if (entPts.length > 1) {
      const a = entPts[0], b = entPts[entPts.length - 1];
      if (miles(a[0], a[1], w.lat, w.lon) < miles(b[0], b[1], w.lat, w.lon)) entPts.reverse();
    }
    const [lat, lon] = entPts[0];
    S.entrances[w.sid] = {lat, lon, wlat: w.lat, wlon: w.lon, at: Date.now(), ...(entPts.length > 1 ? {path: entPts.slice()} : {})}; save();
    toast(entPts.length > 1 ? `Lease road saved (${roadMi(S.entrances[w.sid], w)} mi) · Navigate goes to the entrance` : 'Entrance saved · Navigate now goes to the lease road');
  }
  entPts = []; selectWell(w.sid, true);
}
function roadMi(e, w) {   // entrance -> turns -> pad
  const pts = (e.path || [[e.lat, e.lon]]).concat([[w.lat, w.lon]]); let m = 0;
  for (let i = 1; i < pts.length; i++) m += miles(pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1]);
  return m.toFixed(1);
}
function drawEntrance(cx, scr) {
  let pts, w, dotted = true;
  if (entW) {                                  // drawing: dropped pins + rubber band to the center pin
    if (!entPts.length) return; w = entW; pts = entPts.concat([mapCenter()]);
  } else {
    w = selectedId && wellById(selectedId); const e = w && hasGPS(w) && entranceOf(w); if (!e) return;
    pts = (e.path || [[e.lat, e.lon]]).concat([[w.lat, w.lon]]); dotted = !e.path;
  }
  const xy = pts.map(p => scr(p[0], p[1]));
  cx.lineCap = cx.lineJoin = 'round';
  cx.setLineDash(dotted ? [3, 6] : []); cx.lineWidth = dotted ? 3 : 7; cx.strokeStyle = dotted ? 'rgba(255,255,255,.9)' : 'rgba(13,27,42,.75)';
  cx.beginPath(); xy.forEach((p, i) => i ? cx.lineTo(...p) : cx.moveTo(...p)); cx.stroke();
  if (!dotted) { cx.lineWidth = 4; cx.strokeStyle = COLORS.sel; cx.stroke(); }
  cx.setLineDash([]); cx.lineCap = 'butt'; cx.lineJoin = 'miter';
  xy.slice(1, entW ? xy.length - 1 : -1).forEach(p => { cx.beginPath(); cx.arc(p[0], p[1], 4.5, 0, 7); cx.fillStyle = '#fff'; cx.fill(); cx.lineWidth = 2; cx.strokeStyle = '#0d1b2a'; cx.stroke(); });
  const a = xy[0];
  cx.beginPath(); cx.arc(a[0], a[1], 8, 0, 7); cx.fillStyle = COLORS.sel; cx.fill(); cx.lineWidth = 2.5; cx.strokeStyle = '#fff'; cx.stroke();
  cx.beginPath(); cx.moveTo(a[0] - 2, a[1] + 4); cx.lineTo(a[0] - 2, a[1] - 4); cx.lineTo(a[0] + 3.5, a[1] - 2); cx.lineTo(a[0] - 2, a[1]); cx.lineWidth = 1.6; cx.strokeStyle = '#0d1b2a'; cx.stroke();
}

// Back from Google/Apple Maps near the entrance: show the lease road with the blue dot
function leaseRoadHandoff() {
  const n = S.lastNav; if (!n || n.shown || !myPos || Date.now() - n.at > 8 * HOUR || entW) return;
  const w = wellById(n.id), e = w && entranceOf(w); if (!e) return;
  const pts = (e.path || [[e.lat, e.lon]]).concat([[w.lat, w.lon]]);
  const near = pts.some(p => miles(myPos.lat, myPos.lon, p[0], p[1]) < 0.3);
  if (!near) return;
  n.shown = 1; save();
  selectWell(w.sid, false); sheetPeek($('#sheet'), true);
  let la0 = myPos.lat, la1 = myPos.lat, lo0 = myPos.lon, lo1 = myPos.lon;
  pts.forEach(p => { la0 = Math.min(la0, p[0]); la1 = Math.max(la1, p[0]); lo0 = Math.min(lo0, p[1]); lo1 = Math.max(lo1, p[1]); });
  const span = Math.max(la1 - la0, (lo1 - lo0) * Math.cos(la0 * Math.PI / 180), 0.002);
  MapView.focus((la0 + la1) / 2, (lo0 + lo1) / 2, Math.max(13, Math.min(18, Math.floor(Math.log2(300 / span)))), false);
  toast(e.path ? 'Follow the orange road to the pad' : "You're at the lease road entrance · the pad is up the dotted line", 6000);
}

// ------------------------------------------------------------ saved trip: the one drive in progress, kept on the phone
// Saved when you tap Navigate (replacing the last one): the well, your notes, the lease road and Google's route with its turns.
// Cleared when you reach the well or after 12 h. If the app closes or the phone dies, "Resume drive" brings it back;
// with no signal, PadRunner follows the saved route itself (GPS works without signal).
const TRIP_TTL = 12 * HOUR;
let offNav = null;
function activeTrip() { const t = S.trip; return t && Date.now() - t.at < TRIP_TTL ? t : null; }
function clearTrip() { if (S.trip) { S.trip = null; save(); paintTrip(); MapView.refresh(); } }
function decodePoly(str) {   // Google encoded polyline -> [[lat, lon]]
  const out = []; let i = 0, la = 0, lo = 0;
  while (i < str.length) {
    for (const k of [0, 1]) {
      let b, sh = 0, r = 0;
      do { b = str.charCodeAt(i++) - 63; r |= (b & 31) << sh; sh += 5; } while (b >= 32);
      const d = r & 1 ? ~(r >> 1) : r >> 1; if (k) lo += d; else la += d;
    }
    out.push([la / 1e5, lo / 1e5]);
  }
  return out;
}
const ARROW = m => /UTURN/.test(m) ? '⤸' : /ROUNDABOUT/.test(m) ? '⟳' : /SLIGHT_LEFT|FORK_LEFT|RAMP_LEFT|MERGE/.test(m) ? '↖'
  : /SLIGHT_RIGHT|FORK_RIGHT|RAMP_RIGHT/.test(m) ? '↗' : /LEFT/.test(m) ? '↰' : /RIGHT/.test(m) ? '↱' : '↑';
async function saveTrip(id) {
  const w = wellById(id); if (!w || !hasGPS(w)) return;
  const e = entranceOf(w), t = navTarget(w);
  S.trip = {sid: w.sid, at: Date.now(), name: title(w), op: w.operator || '', note: S.notes[w.sid] || '', wlat: w.lat, wlon: w.lon,
    tlat: t.lat, tlon: t.lon, road: e ? (e.path || [[e.lat, e.lon]]).concat([[w.lat, w.lon]]) : null, arriveAt: nextArrival(S.arriveBy),
    route: null, steps: null};
  save();
  if (!hasKey) return;
  try {   // Google's route + turns, kept for the no-signal case
    const o = await getOrigin(); if (!o || !S.trip || S.trip.sid !== w.sid) return;
    const r = await fetch('https://routes.googleapis.com/directions/v2:computeRoutes', {method: 'POST',
      headers: {'Content-Type': 'application/json', 'X-Goog-Api-Key': CFG.googleMapsApiKey,
        'X-Goog-FieldMask': 'routes.polyline.encodedPolyline,routes.legs.steps.startLocation,routes.legs.steps.navigationInstruction'},
      body: JSON.stringify({origin: {location: {latLng: {latitude: o.lat, longitude: o.lon}}}, destination: {location: {latLng: {latitude: t.lat, longitude: t.lon}}}, travelMode: 'DRIVE'})});
    const j = await r.json(), rt = j.routes && j.routes[0]; if (!r.ok || !rt || !S.trip || S.trip.sid !== w.sid) return;
    let pts = decodePoly(rt.polyline.encodedPolyline);
    if (pts.length > 800) { const k = pts.length / 800; pts = Array.from({length: 800}, (_, i) => pts[Math.floor(i * k)]).concat([pts[pts.length - 1]]); }
    const near = (la, lo) => { let bi = 0, bd = 1e9; pts.forEach((p, i) => { const d = (p[0] - la) ** 2 + (p[1] - lo) ** 2; if (d < bd) { bd = d; bi = i; } }); return bi; };
    const steps = [];
    (rt.legs || []).forEach(L => (L.steps || []).forEach(st => {
      const ni = st.navigationInstruction, ll = st.startLocation && st.startLocation.latLng;
      if (ni && ll && ni.instructions) steps.push({i: near(ll.latitude, ll.longitude), t: ni.instructions.split('\n')[0], m: ni.maneuver || ''});
    }));
    S.trip.route = pts; S.trip.steps = steps; save(); MapView.refresh();
  } catch {}
}
function tripArrivedCheck() {
  const t = activeTrip(); if (!t || !myPos) return paintTrip();
  if (miles(myPos.lat, myPos.lon, t.wlat, t.wlon) * 1609 < 75) clearTrip(); else paintTrip();
}
function paintTrip() {
  const el = $('#tripPill'); if (!el) return;
  const t = activeTrip();
  const show = t && !offNav && !document.body.classList.contains('navblur') && !entW && !homeCandidate() &&
    !(myPos && miles(myPos.lat, myPos.lon, t.wlat, t.wlon) * 1609 < 150);
  el.classList.toggle('hidden', !show);
  if (show) el.querySelector('.hp-t').innerHTML = (navigator.onLine ? 'Resume drive · <b>' : 'No signal · follow route to <b>') + esc(t.name) + '</b>';
}
function resumeTrip() {
  const t = activeTrip(); if (!t) return paintTrip();
  if (!navigator.onLine) return startOffNav('No signal · following your saved route');
  if (inAppNav()) {
    if (wellById(t.sid)) return startInAppNav(t.sid);
    document.body.classList.add('navblur');
    window.Capacitor.Plugins.PadNav.start({lat: t.tlat, lon: t.tlon, title: t.name, well: t.name, operator: t.op, note: t.note,
        arriveAt: t.arriveAt || 0, wlat: t.wlat, wlon: t.wlon, road: t.road ? JSON.stringify(t.road) : '', lang: window.prLang || 'en'})
      .then(r => { unblurMap(); const res = (r && r.result) || ''; if (/^(atwell|arrived)$/.test(res)) clearTrip(); else if (/^(error|route)/.test(res)) startOffNav('No signal for Google navigation · following your saved route'); })
      .catch(() => { unblurMap(); startOffNav('Navigation could not start · following your saved route'); });
    return;
  }
  window.open(navURL(t.tlat, t.tlon), '_blank');
}
function bindTrip() {
  const el = $('#tripPill'); if (!el) return;
  el.querySelector('.hp-go').onclick = resumeTrip;
  el.querySelector('.hp-x').onclick = () => { if (confirm('Forget this drive? You can still find the well in History.')) clearTrip(); };
  addEventListener('online', paintTrip); addEventListener('offline', paintTrip);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) paintTrip(); });
  paintTrip();
}
function drawTrip(cx, scr) {
  const t = activeTrip(); if (!t || !t.route || t.route.length < 2 || entW) return;
  cx.lineCap = cx.lineJoin = 'round';
  const xy = t.route.map(p => scr(p[0], p[1]));
  const path = () => { cx.beginPath(); xy.forEach((p, i) => i ? cx.lineTo(...p) : cx.moveTo(...p)); };
  cx.lineWidth = 9; cx.strokeStyle = 'rgba(13,27,42,.7)'; path(); cx.stroke();
  cx.lineWidth = 5.5; cx.strokeStyle = '#4fc3f7'; path(); cx.stroke();
  if (t.road && t.road.length > 1 && !(selectedId === t.sid && entranceOf(wellById(t.sid)))) {   // lease road (drawn by drawEntrance when that well is selected)
    const r = t.road.map(p => scr(p[0], p[1]));
    cx.beginPath(); r.forEach((p, i) => i ? cx.lineTo(...p) : cx.moveTo(...p)); cx.lineWidth = 5; cx.strokeStyle = '#ff9800'; cx.stroke();
    const end = r[r.length - 1]; cx.beginPath(); cx.arc(end[0], end[1], 8, 0, 7); cx.fillStyle = '#ff9800'; cx.fill(); cx.lineWidth = 2.5; cx.strokeStyle = '#fff'; cx.stroke();
  }
  cx.lineCap = 'butt'; cx.lineJoin = 'miter';
}

// Offline route mode: the banner gives the next turn from the saved list; the map follows you along the blue line
function startOffNav(msg) {
  const t = activeTrip(); if (!t) return toast('No saved drive to follow', 4000);
  unblurMap();
  offNav = {off: 0, lastStep: -1, spoke: {}, lease: false, best: 1e9};
  if (wellById(t.sid)) selectWell(t.sid, false);
  sheetPeek($('#sheet'), true);
  document.body.classList.add('offnav-on');
  $('#offNav').classList.remove('hidden'); paintTrip();
  $('#onvT').textContent = 'Waiting for GPS…'; $('#onvS').textContent = t.name; $('#onvA').textContent = '↑';
  try { navigator.wakeLock && navigator.wakeLock.request('screen').then(l => offNav && (offNav.lock = l)).catch(() => {}); } catch {}
  if (myPos) { MapView.focus(myPos.lat, myPos.lon, 16, false); offNavFix({latitude: myPos.lat, longitude: myPos.lon, accuracy: myPos.acc}); }
  toast(msg + (t.route ? '' : ' · no route was saved, so this points straight at the well'), 6500);
}
function stopOffNav() {
  if (!offNav) return;
  try { offNav.lock && offNav.lock.release(); } catch {}
  try { speechSynthesis.cancel(); } catch {}
  offNav = null; document.body.classList.remove('offnav-on'); $('#offNav').classList.add('hidden'); paintTrip(); MapView.refresh();
}
function say(txt) {
  if (S.offMute) return;
  try { const u = new SpeechSynthesisUtterance(txt); u.lang = window.prLang === 'es' ? 'es-US' : window.prLang === 'fr' ? 'fr-CA' : 'en-US'; speechSynthesis.cancel(); speechSynthesis.speak(u); } catch {}
}
const fmtNav = mi => mi < 0.1 ? Math.max(50, Math.round(mi * 5280 / 50) * 50) + ' ft' : mi < 10 ? mi.toFixed(1) + ' mi' : Math.round(mi) + ' mi';
const COMPASS = ['north', 'northeast', 'east', 'southeast', 'south', 'southwest', 'west', 'northwest'];
// nearest point on a polyline: {d: miles off the line, i: segment, rest: miles left along the line}
function alongLine(pts, la, lo) {
  const ky = 69.05, kx = 69.17 * Math.cos(la * Math.PI / 180); let best = {d: 1e9, i: 0, f: 0};
  for (let i = 0; i < pts.length - 1; i++) {
    const ax = (pts[i][1] - lo) * kx, ay = (pts[i][0] - la) * ky, bx = (pts[i + 1][1] - lo) * kx, by = (pts[i + 1][0] - la) * ky;
    const dx = bx - ax, dy = by - ay, L = dx * dx + dy * dy, f = L ? Math.max(0, Math.min(1, -(ax * dx + ay * dy) / L)) : 0;
    const d = Math.hypot(ax + f * dx, ay + f * dy); if (d < best.d) best = {d, i, f};
  }
  let rest = miles(pts[best.i][0], pts[best.i][1], pts[best.i + 1][0], pts[best.i + 1][1]) * (1 - best.f);
  for (let k = best.i + 1; k < pts.length - 1; k++) rest += miles(pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1]);
  best.rest = rest; return best;
}
function offNavFix(c) {
  const t = activeTrip(); if (!t || !offNav) return stopOffNav();
  const la = c.latitude, lo = c.longitude, N = offNav;
  MapView.focus(la, lo, 16, false);
  const toWell = miles(la, lo, t.wlat, t.wlon);
  if (toWell * 1609 < 75) {   // on the pad
    $('#onvA').textContent = '✓'; $('#onvT').textContent = "You've arrived"; $('#onvS').textContent = t.name; say("You've arrived");
    clearTrip(); setTimeout(stopOffNav, 5000); return;
  }
  const roadMiles = t.road ? t.road.reduce((m, p, i) => i ? m + miles(t.road[i - 1][0], t.road[i - 1][1], p[0], p[1]) : 0, 0) : 0;
  let arrow = '↑', head = '', sub = '', left = toWell, step = null;
  const onRoute = t.route && t.route.length > 1 && !N.lease ? alongLine(t.route, la, lo) : null;
  if (onRoute && onRoute.rest > 0.05) {
    left = onRoute.rest + roadMiles;
    N.off = onRoute.d > 0.1 ? N.off + 1 : 0;
    const steps = t.steps || []; const si = steps.findIndex(s => s.i > onRoute.i);
    if (N.off >= 3) {
      const p = t.route[Math.min(onRoute.i + 1, t.route.length - 1)];
      head = 'Off route · head ' + COMPASS[Math.round(bearing(la, lo, p[0], p[1]) / 45) % 8] + ' to the blue line'; arrow = '⤴'; sub = fmtNav(onRoute.d) + ' away';
      if (N.off === 3) say('Off route. Head back to the blue line.');
    } else if (si >= 0) {
      step = steps[si];
      const p = t.route[step.i]; const dStep = Math.max(0, onRoute.rest - alongLine(t.route, p[0], p[1]).rest);
      arrow = ARROW(step.m); head = step.t; sub = fmtNav(dStep);
      if (N.lastStep !== si) { N.lastStep = si; say(step.t); }
      else if (dStep < 0.15 && !N.spoke[si]) { N.spoke[si] = 1; say(step.t); }
    } else { head = t.road ? 'Continue to the lease road' : 'Continue to the well'; sub = fmtNav(onRoute.rest); }
  } else if (t.road && t.road.length > 1) {   // lease road: same forgiving follow as the nav screen
    if (!N.lease) { N.lease = true; say('Follow the lease road to the well'); }
    const r = alongLine(t.road, la, lo); left = Math.min(r.rest + r.d, toWell * 1.6 + 0.03);
    N.best = left < N.best || left > N.best + 0.1 ? left : N.best; left = N.best;
    N.off = r.d > 0.075 ? N.off + 1 : 0;
    arrow = '↑'; head = 'Lease road · ' + fmtNav(left); sub = N.off >= 3 ? 'Off the orange line · head back toward it' : 'Follow the orange line';
  } else {   // nothing saved: point at the well
    arrow = '➤'; head = 'Head ' + COMPASS[Math.round(bearing(la, lo, t.wlat, t.wlon) / 45) % 8]; sub = 'straight-line to ' + t.name;
  }
  $('#onvA').textContent = arrow; $('#onvA').classList.toggle('lease', !!N.lease);
  $('#onvT').textContent = head;
  $('#onvS').innerHTML = (sub ? '<b>' + esc(sub) + '</b> · ' : '') + fmtNav(left) + ' to ' + esc(t.name);
}

// ------------------------------------------------------------ head home: standing at the last well, get back out the lease road
// Shows only within ~500 ft of the well you last went to (last 18 h). Goes to one of your leave-from spots,
// out the lease road first, and fills in that drive's Return miles.
const HOME_FT = 500;
function homeCandidate() {
  if (!myPos || entW) return null;
  const h = (S.history || [])[0]; if (!h || Date.now() - h.at > 18 * HOUR) return null;
  if ((S.homeDismiss || {})[h.id]) return null;
  const w = wellById(h.sid) || h.snap; if (!w || !hasGPS(w)) return null;
  if (miles(myPos.lat, myPos.lon, w.lat, w.lon) * 5280 > HOME_FT) return null;
  return {h, w};
}
function homeSpot() {
  const pl = S.places || []; if (!pl.length) return null;
  return pl.find(p => p.id === S.homeSpot) || pl.find(p => p.id === S.leaveFrom) || pl[0];
}
function paintHome() {
  const el = $('#homePill'); if (!el) return;
  const c = homeCandidate();
  el.classList.toggle('hidden', !c);
  if (!c) return;
  const sp = homeSpot();
  el.querySelector('.hp-go').innerHTML = `<span class="hp-ico">↩</span><span class="hp-t">${sp ? 'Head home · <b>' + esc(sp.name) + '</b>' : 'Head home · <b>add a spot</b>'}</span>`;
}
async function pickHomeSpot() {
  const pl = S.places || [];
  return new Promise(res => {
    openForm({title: 'Head home to…', save: 'Close', html: `<div class="hpick">${pl.map(p => `<button class="btn wide${p.id === (homeSpot() || {}).id ? ' on' : ''}" data-hp="${p.id}">${esc(p.name)}</button>`).join('')}
      <button class="btn wide" data-hp="__add">＋ Add a spot…</button></div>`,
      onOpen: body => body.querySelectorAll('[data-hp]').forEach(b => b.onclick = async () => {
        $('#form').classList.add('hidden');
        if (b.dataset.hp === '__add') { const p = await addPlaceFlow(); if (p) { S.homeSpot = p.id; save(); } res(p); return; }
        S.homeSpot = b.dataset.hp; save(); res(homeSpot());
      }),
      onSave: () => { res(null); return true; }});
    $('#formCancel').addEventListener('click', () => res(null), {once: true});
  });
}
async function headHome() {
  const c = homeCandidate(); if (!c) return paintHome();
  let sp = homeSpot();
  if (!sp) { sp = await pickHomeSpot(); if (!sp) return; }
  const {h, w} = c, e = entranceOf(w);
  S.homeDismiss = Object.assign(S.homeDismiss || {}, {[h.id]: 1}); save(); paintHome();
  // Return miles on that well's drive (today), unless typed in by hand
  const d = (S.drives || []).find(x => x.sid === h.sid && Date.now() - x.date < 18 * HOUR);
  if (d && !d.backMiles && d.src !== 'edited' && d.src !== 'manual') {
    routeMiles({lat: w.lat, lon: w.lon}, {lat: sp.lat, lon: sp.lon}).then(r => {
      const back = (r.mi || 0) + (e && e.path ? +roadMi(e, w) : 0);
      if (back > 0) { d.backMiles = +back.toFixed(1); save(); renderDrives(); toast(`Return trip logged: ${d.backMiles} mi`); }
    });
  }
  // In-app nav: out the lease road (orange line), then Google home
  if (inAppNav()) {
    const road = e ? [[w.lat, w.lon]].concat((e.path || [[e.lat, e.lon]]).slice().reverse()) : null;
    document.body.classList.add('navblur');
    setTimeout(() => window.Capacitor.Plugins.PadNav.start({lat: sp.lat, lon: sp.lon, title: sp.name, well: sp.name, operator: '',
        note: '', arriveAt: 0, wlat: sp.lat, wlon: sp.lon, road: road ? JSON.stringify(road) : '', out: true,
        viaLat: e ? e.lat : 0, viaLon: e ? e.lon : 0, lang: window.prLang || 'en'})
      .then(() => unblurMap()).catch(() => { unblurMap(); toast('Navigation could not start', 4000); }), 900);
    return;
  }
  // Other apps: Google Maps goes through the lease road entrance first; Waze / Apple Maps straight home
  let url = navURL(sp.lat, sp.lon);
  if (e && (S.navApp || 'google') === 'google') url = `https://www.google.com/maps/dir/?api=1&destination=${sp.lat},${sp.lon}&waypoints=${e.lat},${e.lon}&travelmode=driving&dir_action=navigate`;
  if (e) { MapView.focus(e.lat, e.lon, 15, false); toast('Follow the orange road out to the highway', 5000); }
  window.open(url, '_blank');
}
function bindHome() {
  const el = $('#homePill'); if (!el) return;
  el.querySelector('.hp-go').onclick = headHome;
  el.querySelector('.hp-pick').onclick = async () => { await pickHomeSpot(); paintHome(); };
  el.querySelector('.hp-x').onclick = () => { const c = homeCandidate(); if (c) { S.homeDismiss = Object.assign(S.homeDismiss || {}, {[c.h.id]: 1}); save(); } paintHome(); };
  let pt = 0;   // long-press = pick a different spot
  el.querySelector('.hp-go').addEventListener('pointerdown', () => { pt = setTimeout(async () => { pt = -1; await pickHomeSpot(); paintHome(); }, 600); });
  el.querySelector('.hp-go').addEventListener('pointerup', ev => { if (pt === -1) ev.preventDefault(); clearTimeout(pt); });
}

// ------------------------------------------------------------ deep links
function openFromHash() { const m = location.hash.match(/^#w=(.+)$/); if (!m) return; const id = decodeURIComponent(m[1]);
  if (/^A\d{10}$/.test(id) && !byId.has(id)) { awLoad(cKey(id.slice(1))).then(() => { if (byId.has(id) || wellById(id)) selectWell(id, true); }); return; }
  if (wellById(id)) selectWell(id, true); }

// ------------------------------------------------------------ my states: apply, banner, first-run welcome, settings, dev tools
function applyStates() {
  for (const key of [...AW.loaded.keys()]) if (!stateOn(key.slice(0, 2))) AW.loaded.delete(key);
  AW.used = AW.used.filter(k => AW.loaded.has(k) || AW.pending.has(k));
  wells = (stateOn('TX') ? permitWells : []).concat(...AW.loaded.values()); byId = new Map(wells.map(w => [w.sid, w]));
  MapView.setWells(wells); awUpdate(); MapView.refresh(); renderMyStates(); stateBanner();
}
let banSoonT = 0;
function stateBanner() {
  const el = $('#stBan'); if (!el) return;
  let st = null; const v = S.states && MapView.bounds && MapView.bounds();
  if (v && v.z >= 7) st = stateAt((v.n + v.s) / 2, (v.e + v.w) / 2);
  const dis = S.stDismiss || {}; let html = '';
  if (st && !dis[st]) {
    if (!hasData(st)) html = `<span>${STATES[st]} wells coming soon</span><button class="x" data-x="${st}" aria-label="Dismiss">✕</button>`;
    else if (!stateOn(st)) html = `<span>${STATES[st]} wells are off</span><button class="on" data-on="${st}">Turn on</button><button class="x" data-x="${st}" aria-label="Dismiss">✕</button>`;
  }
  if (el.dataset.st === (html ? st : '')) return;
  el.dataset.st = html ? st : ''; el.innerHTML = html; el.classList.toggle('hidden', !html);
  clearTimeout(banSoonT);
  if (html && !hasData(st)) banSoonT = setTimeout(() => { S.stDismiss = Object.assign(S.stDismiss || {}, {[st]: 1}); save(); el.classList.add('hidden'); el.dataset.st = ''; }, 6000);   // "coming soon" shows once
}
function stRows(order, checked) {
  return order.map(st => `<label class="strow"><input type="checkbox" value="${st}"${checked.includes(st) ? ' checked' : ''}><span>${STATES[st]}</span>${hasData(st) ? '' : '<small>coming soon</small>'}</label>`).join('');
}
async function welcome() {
  const foot = '<p class="muted" style="font-size:13px;margin:12px 0 0">You can add states anytime in More → My states. Your states update with new wells automatically.</p>';
  openForm({title: 'Welcome to PadRunner 👋', save: 'Looks good',
    html: `<p id="wcMsg">Finding where you are…</p><div id="wcList" class="stlist"></div>${foot}`,
    onOpen: () => $('#formCancel').classList.add('hidden'),
    onSave: b => {
      const pick = [...b.querySelectorAll('#wcList input:checked')].map(i => i.value);
      if (!pick.length) { toast('Pick at least one state'); return false; }
      S.states = pick; S.onboarded = 1; save(); $('#formCancel').classList.remove('hidden'); applyStates();
      toast('Loading wells for ' + pick.filter(hasData).map(k => STATES[k]).join(', '));
    }});
  const p = S.devPos || await getOrigin();
  const home = p ? stateAt(p.lat, p.lon) : null;
  const order = home ? [home, ...NEAR[home], ...ST_LIST.filter(k => k !== home && !NEAR[home].includes(k))] : ST_LIST;
  const near = p ? ST_LIST.filter(k => milesToState(p.lat, p.lon, k) <= 200) : [];
  const msg = $('#wcMsg'), list = $('#wcList'); if (!msg) return;
  msg.innerHTML = home ? (hasData(home) ? `Looks like you're in <b>${STATES[home]}</b>. We'll load wells for:` : `Looks like you're in <b>${STATES[home]}</b>. Wells there are coming soon. Pick the states you work in:`)
    : 'Which states do you work in?';
  list.innerHTML = stRows(order, near);
  if (p && S.devPos) MapView.focus(p.lat, p.lon, 9);
}
// ------------------------------------------------------------ settings: collapsible cards with one-line summaries
const ago = t => { const d = Math.floor((Date.now() - t) / 864e5); return !isFinite(d) ? '' : d <= 0 ? 'today' : d === 1 ? 'yesterday' : d < 30 ? d + ' days ago' : new Date(t).toLocaleDateString(); };
function paintSources() {
  const el = $('#dataInfo'); if (!el) return;
  const src = Object.values(AW.sources || {}).filter(v => v && v.name).sort((a, b) => a.name.localeCompare(b.name));
  el.innerHTML = src.map(v => { const t = new Date(v.updated).getTime(), old = Date.now() - t > 14 * 864e5;
    return `<div class="src"><span>${esc(v.name)}</span><small${old ? ' class="old"' : ''}>${ago(t)}</small></div>`; }).join('') ||
    '<p class="muted">Loading sources…</p>';
}
function paintFolds() {
  const set = (id, t) => { const x = $('#' + id + 'S'); if (x) x.textContent = t; };
  const st = S.states || ST_LIST;
  set('fStates', st.length === ST_LIST.length ? 'All states' : st.length <= 3 ? st.map(k => STATES[k] || k).join(', ') : st.length + ' states');
  const src = Object.values(AW.sources || {}), newest = Math.max(0, ...src.map(v => new Date(v.updated).getTime() || 0));
  set('fData', src.length ? `${src.length} sources · newest ${ago(newest)}` : '');
  set('fBackup', 'Export or import');
  const pl = S.places || []; set('fPlaces', pl.length ? pl.map(p => p.name).slice(0, 3).join(', ') : 'None yet');
  const P = S.profile || {}; set('fProfile', [P.name, P.company].filter(Boolean).join(' · ') || 'Not set');
  set('fWake', S.wakeBuf && isPro() ? `Get up ${S.wakeBuf >= 60 ? (S.wakeBuf / 60) + ' hr' : S.wakeBuf + ' min'} early` : 'Off');
  set('fDrive', S.rateOverride > 0 ? `Your rate ${S.rateOverride}¢/mi` : 'IRS rate');
  set('fLang', ({en: 'English', es: 'Español', fr: 'Français'})[window.prLang || 'en'] + ((window.prLangPref || 'auto') === 'auto' ? ' · auto' : ''));
  set('fNav', ({padrunner: 'PadRunner', google: 'Google Maps', waze: 'Waze', apple: 'Apple Maps'})[S.navApp] || '');
}
function renderMyStates() {
  const el = $('#myStates'); if (!el) return;
  el.innerHTML = stRows(ST_LIST, S.states || ST_LIST);
  el.onchange = e => {
    const pick = [...el.querySelectorAll('input:checked')].map(i => i.value);
    if (!pick.length) { e.target.checked = true; return toast('Keep at least one state'); }
    S.states = pick; if (S.stDismiss) delete S.stDismiss[e.target.value]; save(); applyStates();
  };
}
const DEV_SPOTS = {'': 'Real GPS', 'Midland, TX': [31.99, -102.08], 'Wichita Falls, TX': [33.91, -98.49], 'Williston, ND': [48.15, -103.62], 'Oklahoma City, OK': [35.47, -97.52], 'Hobbs, NM': [32.70, -103.14], 'Shreveport, LA': [32.52, -93.75], 'Sidney, MT': [47.72, -104.16], 'Bakersfield, CA': [35.37, -119.02], 'Williamsport, PA': [41.24, -77.0], 'Morgantown, WV': [39.63, -79.96], 'Cambridge, OH': [40.03, -81.59], 'Wichita, KS': [37.69, -97.34], 'Vernal, UT': [40.46, -109.53], 'Deadhorse, AK': [70.2, -148.46], 'Mt. Vernon, IL': [38.32, -88.9], 'Olean, NY': [42.08, -78.43], 'Traverse City, MI': [44.76, -85.62], 'Glasgow, KY': [37.0, -85.91], 'Jay, FL': [30.95, -87.15], 'Buffalo, SD': [45.58, -103.55], 'Greeley, CO': [40.42, -104.71], 'Gillette, WY': [44.29, -105.5], 'Grande Prairie, AB': [55.17, -118.8], 'Estevan, SK': [49.14, -102.99], 'Fort St. John, BC': [56.25, -120.85], 'Virden, MB': [49.85, -100.93]};
function wireDev() {
  const ver = $('#verTap'); if (!ver) return; ver.textContent = 'PadRunner v' + APP_VER;
  let taps = 0, tT = 0;
  const show = () => $('#devCard').classList.toggle('hidden', !S.dev);
  ver.onclick = () => { taps++; clearTimeout(tT); tT = setTimeout(() => taps = 0, 2500); if (taps >= 5) { taps = 0; S.dev = 1; save(); show(); toast('Developer tools on'); } };
  $('#devPos').innerHTML = Object.entries(DEV_SPOTS).map(([k, v]) => `<option value="${esc(k)}">${k ? "Pretend I'm in " + esc(k) : 'Real GPS'}</option>`).join('');
  const cur = S.devPos ? Object.keys(DEV_SPOTS).find(k => DEV_SPOTS[k] && DEV_SPOTS[k][0] === S.devPos.lat) : ''; $('#devPos').value = cur || '';
  $('#devPos').onchange = e => { const v = DEV_SPOTS[e.target.value]; S.devPos = v ? {lat: v[0], lon: v[1]} : null; save(); if (v) { MapView.focus(v[0], v[1], 9); showView('map'); } toast(v ? 'Pretending: ' + e.target.value : 'Using real GPS'); };
  $('#devWelcome').onclick = () => { delete S.states; delete S.onboarded; delete S.stDismiss; save(); applyStates(); showView('map'); welcome(); };
  $('#devFree').checked = !!S.testFree;
  $('#devFree').onchange = e => { S.testFree = e.target.checked ? 1 : 0; save(); paintPro(); renderDrives(); if (!isPro()) adInit(); adSync(); toast(S.testFree ? 'Testing as a free user' : 'Back to your real Pro status'); };
  $('#devOff').onclick = () => { S.dev = 0; S.testFree = 0; S.devPos = null; save(); show(); toast('Developer tools hidden'); };
  show();
}

// ------------------------------------------------------------ wiring
// ------------------------------------------------------------ PadRunner Pro (RevenueCat) and banner ads (AdMob)
// Store app only. The website keeps everything free and ad-free, and an older store build without the purchase plugin stays unlocked.
const RC_KEY = {ios: 'appl_SElfEWmqSNqNzPzKjVzzXoniaXp', android: 'goog_PDXmhEYQTThrANPQAygUckaBkxK', test: 'test_ADEVxbCOpZseoTpBwVIDEjIdlCl'};
const RC_ANDROID_TEST = false;   // RevenueCat closes any release build that uses the Test Store key, so Android uses the real Play key
const PRO_ENT = 'padrunner_pro';
const FREE_DRIVES = 10;   // free drive log shows the newest 10; totals count everything
const AD_LIVE = false;          // false = Google's test banners (safe to tap while testing). Set true for the store launch.
const AD_UNIT = AD_LIVE ? {ios: 'ca-app-pub-5808474829522172/7640721134', android: 'ca-app-pub-5808474829522172/7174826434'}
                        : {ios: 'ca-app-pub-3940256099942544/2435281174', android: 'ca-app-pub-3940256099942544/9214589741'};
const PLAT = NATIVE && window.Capacitor.getPlatform ? window.Capacitor.getPlatform() : 'web';
const STORE = PLAT === 'ios' ? 'App Store' : 'Google Play';
const Pro = {ready: false, known: false, on: false, exp: 0, renew: true, period: '', mgmt: '', pkgs: {}, elig: {}, plan: 'annual', then: null, alt: null, busy: false};
const rcP = () => capP('Purchases');
const proStore = () => NATIVE && !!rcP();
let paintNavApp, paintWake;
function isPro() { if (S.testFree) return false; return !proStore() || (Pro.known ? Pro.on : !!S.proSeen); }
const PRO_WHY = {
  nav: 'Turn-by-turn directions right inside PadRunner, with your lease road at the end and a live drive card on the lock screen.',
  log: 'See your whole drive log and export IRS-rate mileage reports with your fuel receipts, ready for taxes or reimbursement.',
  alarm: 'Alarms and calendar reminders for your Leave-by time, plus a Get up alarm before it.',
  menu: 'Everything PadRunner can do, and no ads.'};
function needPro(why, then, alt) { if (isPro()) then(); else openPro(why, then, alt); }
function openPro(why, then, alt) {
  Pro.then = then || null; Pro.alt = alt || null; Pro.plan = 'annual';
  $('#proWhy').textContent = PRO_WHY[why] || PRO_WHY.menu;
  const a = $('#proAlt'); a.classList.toggle('hidden', !alt); if (alt) a.textContent = alt.label;
  paintProSheet(); $('#pro').classList.remove('hidden');
  if (!Pro.pkgs.annual && !Pro.pkgs.monthly) proOffers();
}
function closePro() { $('#pro').classList.add('hidden'); Pro.then = Pro.alt = null; }
function proFrom(ci) {
  if (!ci) return;
  const was = isPro(), ent = ci.entitlements && ci.entitlements.active && ci.entitlements.active[PRO_ENT];
  Pro.known = true; Pro.on = !!ent; Pro.mgmt = ci.managementURL || '';
  Pro.exp = ent && ent.expirationDate ? Date.parse(ent.expirationDate) || 0 : 0;
  Pro.renew = !ent || ent.willRenew !== false; Pro.period = (ent && ent.periodType) || '';
  if (S.proSeen !== Pro.on) { S.proSeen = Pro.on; save(); }
  paintPro();
  if (was !== isPro()) { if (!isPro()) adInit(); adSync(); }
}
async function proInit() {
  paintPro();
  const RC = rcP(); if (!NATIVE || !RC) return;
  try {
    await RC.configure({apiKey: PLAT === 'ios' ? RC_KEY.ios : RC_ANDROID_TEST ? RC_KEY.test : RC_KEY.android});
    Pro.ready = true;
    const r = await RC.getCustomerInfo(); proFrom(r && r.customerInfo);
  } catch (e) { console.warn('Pro', e); }
  if (!isPro()) adInit();
  proOffers();
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && Pro.ready) RC.getCustomerInfo().then(r => proFrom(r && r.customerInfo)).catch(() => {});
  });
}
async function proOffers() {
  const RC = rcP(); if (!RC || !Pro.ready) return;
  try {
    const o = await RC.getOfferings(), cur = o && (o.current || (o.all && o.all.default)); if (!cur) return;
    (cur.availablePackages || []).forEach(p => { const k = {ANNUAL: 'annual', MONTHLY: 'monthly'}[p.packageType]; if (k) Pro.pkgs[k] = p; });
    if (cur.annual) Pro.pkgs.annual = cur.annual; if (cur.monthly) Pro.pkgs.monthly = cur.monthly;
    if (PLAT === 'ios') try {
      Pro.elig = await RC.checkTrialOrIntroductoryPriceEligibility({productIdentifiers: Object.values(Pro.pkgs).map(p => p.product.identifier)}) || {};
    } catch {}
  } catch (e) { console.warn('Offerings', e); }
  paintProSheet();
}
function trialOf(p) {   // "1 month free" when this person can still get the free trial
  const pr = p && p.product; if (!pr) return '';
  const el = Pro.elig[pr.identifier]; if (el && el.status === 1) return '';   // used it already
  let n = 0, u = '';
  const ip = pr.introPrice; if (ip && !ip.price) { n = ip.periodNumberOfUnits; u = ip.periodUnit; }
  const fp = pr.defaultOption && pr.defaultOption.freePhase; if (!u && fp && fp.billingPeriod) { n = fp.billingPeriod.value; u = fp.billingPeriod.unit; }
  if (!n || !u) return '';
  const w = {DAY: 'day', WEEK: 'week', MONTH: 'month', YEAR: 'year'}[u] || String(u).toLowerCase();
  return n === 1 ? `1 ${w} free` : `${n} ${w}s free`;
}
function paintProSheet() {
  const y = Pro.pkgs.annual, m = Pro.pkgs.monthly, tr = trialOf(y);
  const yp = y ? y.product.priceString : '$99.99', mp = m ? m.product.priceString : '$9.99';
  let off = '';
  if (y && m && y.product.price && m.product.price) { const pc = Math.round((1 - y.product.price / (12 * m.product.price)) * 100); if (pc >= 5) off = ` · save ${pc}%`; }
  $('#pyPrice').textContent = yp; $('#pmPrice').textContent = mp; $('#pySub').textContent = 'per year' + off;
  $('#pyTrial').textContent = tr; $('#pyTrial').classList.toggle('hidden', !tr);
  $$('#proPlans .plan').forEach(b => b.classList.toggle('on', b.dataset.p === Pro.plan));
  const yearly = Pro.plan === 'annual', p = Pro.pkgs[Pro.plan], t = yearly ? tr : '', buy = $('#proBuy');
  buy.disabled = Pro.busy;
  buy.textContent = Pro.busy ? 'Opening ' + STORE + '…' : !p ? (Pro.ready ? 'Connect to the store' : 'Loading…') : t ? 'Start ' + t : 'Get Pro';
  $('#proFine').textContent = t
    ? `${t}, then ${yp} a year. Renews automatically until you cancel in ${STORE} settings. Cancel at least 24 hours before the trial ends and you won't be charged.`
    : `${yearly ? yp + ' a year' : mp + ' a month'}. Renews automatically until you cancel in ${STORE} settings.`;
}
async function proBuy() {
  const RC = rcP(), p = Pro.pkgs[Pro.plan];
  if (!RC || !p) { proOffers(); return toast('Connecting to the ' + STORE + '…'); }
  Pro.busy = true; paintProSheet();
  try {
    const r = await RC.purchasePackage({aPackage: p});
    proFrom(r && r.customerInfo);
    if (isPro()) { const f = Pro.then; closePro(); toast('Welcome to PadRunner Pro', 3000); if (f) setTimeout(f, 400); }
  } catch (e) {
    const msg = String((e && e.message) || '');
    if (!(e && (e.userCancelled || e.code === '1' || e.code === 1)) && !/cancel/i.test(msg)) toast('Purchase did not go through' + (msg ? ': ' + msg : ''), 5000);
  }
  Pro.busy = false; paintProSheet();
}
async function proRestore() {
  const RC = rcP(); if (!RC || !Pro.ready) return toast('Store not reachable. Try again with signal.');
  toast('Checking your ' + STORE + ' purchases…');
  try {
    const r = await RC.restorePurchases(); proFrom(r && r.customerInfo);
    if (isPro()) { const f = Pro.then; closePro(); toast('PadRunner Pro restored', 3000); if (f) setTimeout(f, 400); }
    else toast('No PadRunner Pro found on this ' + STORE + ' account', 4000);
  } catch { toast('Could not reach the ' + STORE + '. Try again in a minute.'); }
}
function paintPro() {
  const card = $('#proCard'); if (!card) return;
  const on = isPro(), store = proStore();
  card.classList.toggle('hidden', !store);
  $('#proState').textContent = on ? 'PadRunner Pro' : 'PadRunner Free';
  $('#proSub').textContent = !on ? 'No ads, in-app turn-by-turn, drive log with reports, double wake-up alarm'
    : Pro.exp ? (Pro.period === 'TRIAL' ? 'Free trial · ' : '') + (Pro.renew ? 'Renews ' : 'Ends ') + new Date(Pro.exp).toLocaleDateString() : 'Active';
  $('#proGet').classList.toggle('hidden', on); $('#proManage').classList.toggle('hidden', !on);
  const lock = !on && store, pb = $('#navApp button[data-v="padrunner"]');
  ['#dExport', '#wakeLbl'].forEach(s => $(s) && $(s).classList.toggle('plk', lock)); if (pb) pb.classList.toggle('plk', lock);
  if (paintNavApp) paintNavApp(); if (paintWake) paintWake();
  if (typeof adPaint === 'function' && Ad.ready) adPaint();
}
function proWire() {
  $('#proX').onclick = closePro;
  $('#pro').onclick = e => { if (e.target.id === 'pro') closePro(); };
  $('#proPlans').onclick = e => { const b = e.target.closest('.plan'); if (b) { Pro.plan = b.dataset.p; paintProSheet(); } };
  $('#proBuy').onclick = proBuy;
  $('#proRestore').onclick = $('#proRestore2').onclick = proRestore;
  $('#proAlt').onclick = () => { const a = Pro.alt; closePro(); if (a) a.run(); };
  $('#proGet').onclick = () => openPro('menu');
  $('#dProGet').onclick = () => openPro('log');
  $('#proManage').onclick = () => window.open(Pro.mgmt || (PLAT === 'ios' ? 'https://apps.apple.com/account/subscriptions'
    : 'https://play.google.com/store/account/subscriptions?package=com.padrunner.app'), '_blank');
}

// Banner ad: one strip above the tab bar, never during navigation or over a pop-up, never for Pro.
const Ad = {gap: 0, inited: false, ready: false, shown: false, on: false, loaded: false, h: 0, busy: false, t: 0};
const amP = () => capP('AdMob');
async function adInit() {
  const AM = amP(); if (!NATIVE || !AM || Ad.inited || isPro()) return;
  Ad.inited = true;
  try {
    if (PLAT === 'android') document.body.classList.add('adlow');   // Android ignores the banner offset: ad at the very bottom, tab bar lifted above it
    if (PLAT === 'android' && capP('PadNav') && capP('PadNav').webGap) try { Ad.gap = ((await capP('PadNav').webGap()) || {}).gap || 0; } catch {}
    await AM.initialize({requestTrackingAuthorization: false});   // never show Apple's tracking prompt
    try { const ci = await AM.requestConsentInfo(); if (ci && ci.isConsentFormAvailable && ci.status === 'REQUIRED') await AM.showConsentForm(); } catch {}
    AM.addListener('bannerAdSizeChanged', z => { Ad.h = Math.round((z && z.height) || 0); adPaint(); });
    AM.addListener('bannerAdLoaded', () => { Ad.loaded = true; adPaint(); });
    AM.addListener('bannerAdFailedToLoad', () => { Ad.loaded = false; adPaint(); });
    Ad.ready = true;
    new MutationObserver(() => { clearTimeout(Ad.t); Ad.t = setTimeout(adSync, 120); })
      .observe(document.body, {subtree: true, attributes: true, attributeFilter: ['class']});
    document.addEventListener('visibilitychange', () => setTimeout(adSync, 300));
    adSync();
  } catch (e) { console.warn('Ads', e); }
}
function adWant() {
  if (!Ad.ready || isPro() || document.hidden || offNav || document.body.classList.contains('navblur')) return false;
  return !document.querySelector('.dialog:not(.hidden), #viewer:not(.hidden)');
}
function adMargin() {   // banner sits right on top of the tab bar
  const tabs = $('.tabs'), top = tabs ? tabs.getBoundingClientRect().top : innerHeight - 64;
  let m = innerHeight - top;
  if (PLAT === 'ios') { const pr = document.createElement('div'); pr.style.cssText = 'position:fixed;bottom:0;height:env(safe-area-inset-bottom,0px)';
    document.body.appendChild(pr); m -= pr.offsetHeight; pr.remove(); }   // iOS places it from the safe area
  if (PLAT === 'android') m += Ad.gap || 0;   // banner's parent reaches under the nav bar (edge-to-edge); the web view doesn't
  return Math.max(0, Math.round(m));
}
function adPaint() {
  // The strip stays reserved for free users even while the banner is hidden (nav, pop-ups), so the
  // tab bar and map never jump when going into or out of nav mode. Only Pro removes it.
  const show = Ad.ready && Ad.loaded && !isPro(), b = document.body;
  b.style.setProperty('--adh', (Ad.h || 62) + 'px');   // anchored adaptive banner on a phone is about 60 pt
  if (b.classList.contains('adon') !== show) { b.classList.toggle('adon', show); setTimeout(() => MapView.resize(), 60); }
}
async function adSync() {
  const AM = amP(); if (!AM || !Ad.ready || Ad.busy) return;
  const want = adWant(); if (want === Ad.on) return;
  Ad.busy = true;
  try {
    if (want) {
      if (!Ad.shown) { await AM.showBanner({adId: AD_UNIT[PLAT], adSize: 'ADAPTIVE_BANNER', position: 'BOTTOM_CENTER', margin: PLAT === 'android' ? 0 : adMargin(), isTesting: !AD_LIVE}); Ad.shown = true; Ad.loaded = true; }   // make room right away; the load/size events don't always reach us
      else await AM.resumeBanner();
    } else if (Ad.shown) await AM.hideBanner();
    Ad.on = want;
  } catch (e) { console.warn('Banner', e); Ad.on = false; }
  Ad.busy = false; adPaint();
  if (adWant() !== Ad.on) setTimeout(adSync, 60);
}

function wire() {
  $$('.tabs button').forEach(b => b.onclick = () => showView(b.dataset.view));
  // Mike's usual destination: Midland County Jail, 400 S Main St (looked up live; rough spot if the lookup fails)
  const eggRoute = async () => {
    if ($('#results')) $('#results').classList.add('hidden'); $('#q').blur();
    const g = await geocode('Midland County Jail, 400 S Main St, Midland, TX 79701') || {lat: 31.9963, lon: -102.0768};
    MapView.focus(g.lat, g.lon, 16);
    const PN = NATIVE && window.Capacitor.Plugins && window.Capacitor.Plugins.PadNav;
    if (PN && inAppNav()) {
      setTimeout(() => document.body.classList.add('navblur'), 300);
      setTimeout(() => PN.start({lat: g.lat, lon: g.lon, title: 'Midland County Jail', well: 'Midland County Jail',
        operator: "Mike Cavin's usual destination", note: 'Mach chicken mode activated. 🐔💨', lang: window.prLang || 'en'})
        .then(unblurMap).catch(unblurMap), 1300);
    } else {
      setTimeout(() => window.open(`https://www.google.com/maps/dir/?api=1&destination=${g.lat},${g.lon}&travelmode=driving`, '_blank'), 900);
    }
  };
  // Easter eggs (the card stays English on purpose)
  const showEgg = ({cls, ico, html, btn, go, buzz}) => {
    $('#q').blur();   // drop the keyboard so the card isn't hidden behind it
    const d = document.createElement('div');
    d.className = 'egg ' + (cls || ''); d.setAttribute('data-noi18n', '');
    d.innerHTML = `<div class="eggcard"><div class="eggico">${ico}</div><div class="eggtx">${html}</div>` +
      `<button class="eggbtn">${btn}</button><div class="eggtap">tap anywhere else to close</div></div>`;
    const close = () => { d.classList.add('out'); setTimeout(() => d.remove(), 300); };
    d.onclick = close;
    d.querySelector('.eggbtn').onclick = ev => { ev.stopPropagation(); close(); go(); };
    document.body.appendChild(d);
    if (buzz && navigator.vibrate) navigator.vibrate(buzz);
  };
  // Mike Cavin, wild child roughneck: off to his usual destination
  const eggMike = () => showEgg({cls: 'mike', ico: '🐔💨', html: 'Mach chicken mode activated.',
    btn: '🚔 Route to Midland County Jail', go: eggRoute, buzz: [60, 40, 60, 40, 160]});
  // Gary O'Leary: a leader's quote and a pin on Success, Missouri
  const eggGary = () => showEgg({cls: 'gary', ico: '🏆',
    html: '<span class="eggq">“Good leaders build products. Great leaders build cultures. Good leaders deliver results. Great leaders develop people.”</span><span class="eggby">— Adam Grant</span>',
    btn: '📍 Drop a pin on Success', buzz: [30],
    go: async () => {
      if ($('#results')) $('#results').classList.add('hidden'); $('#q').blur();
      const g = await geocode('Success, Missouri') || {lat: 37.4467, lon: -92.0516};
      MapView.focus(g.lat, g.lon, 12);
      if (MapView.drop) setTimeout(() => MapView.drop(g.lat, g.lon, 'Success, MO'), 400);
      toast('📍 Success, MO. Lead the way, Gary', 4000);
    }});
  let eggShown = '';
  let qT = 0; $('#q').addEventListener('input', e => { const egK = /^\s*mike\s*cavin\s*$/i.test(e.target.value) ? 'mike' : /^\s*gary\s*o\s*['’`]?\s*leary\s*$/i.test(e.target.value) ? 'gary' : '';
    if (egK && egK !== eggShown) (egK === 'mike' ? eggMike : eggGary)(); eggShown = egK; $('#qclear').classList.toggle('hidden', !e.target.value); clearTimeout(qT); const v = e.target.value; if (wells.length > 60000) qT = setTimeout(() => search(v), 150); else search(v); });
  $('#q').addEventListener('keydown', e => { if (e.key === 'Enter') { const f = $('#results .item'); if (f) f.click(); } });
  $('#qclear').onclick = () => { $('#q').value = ''; $('#qclear').classList.add('hidden'); search(''); };
  document.addEventListener('click', e => { if (!e.target.closest('.top') && !e.target.closest('#results')) $('#results').classList.add('hidden'); });
  $('#filterBtn').onclick = () => { syncFilterInputs(); filtersChanged(); openSheet('#filters'); };
  $('#filterDone').onclick = () => closeSheets();
  $('#filterReset').onclick = () => { S.filters = {days: 0, hide: {oth: true, plug: true}, horiz: false, op: '', county: ''}; syncFilterInputs(); filtersChanged(); };
  paintDays = segBind('#fDays', () => S.filters.days, v => { S.filters.days = +v; filtersChanged(); });
  paintType = () => {
    $$('#fType button').forEach(b => b.classList.toggle('on', !S.filters.hide[b.dataset.v]));
    $$('#legend button').forEach(b => b.classList.toggle('off', !!S.filters.hide[b.dataset.k]));
  };
  const toggleKind = k => { S.filters.hide[k] = !S.filters.hide[k]; paintType(); filtersChanged(); };
  $('#fType').onclick = e => { const b = e.target.closest('button'); if (b) toggleKind(b.dataset.v); };
  $('#legend').onclick = e => { const b = e.target.closest('button'); if (b) { toggleKind(b.dataset.k); toast((S.filters.hide[b.dataset.k] ? 'Hiding ' : 'Showing ') + KIND_LABEL[b.dataset.k].toLowerCase()); } };
  paintType();
  $('#fHoriz').onchange = e => { S.filters.horiz = e.target.checked; filtersChanged(); };
  $('#fOp').oninput = e => { S.filters.op = e.target.value.trim(); filtersChanged(); };
  $('#fCounty').onchange = e => { S.filters.county = e.target.value; filtersChanged(); };
  if (NATIVE && window.Capacitor.Plugins && window.Capacitor.Plugins.PadNav) {   // store app: in-app directions, on by default
    $('#navApp').insertAdjacentHTML('afterbegin', '<button data-v="padrunner">PadRunner</button>');
    if (!S.navInApp) { S.navInApp = 1; S.navApp = 'padrunner'; save(); }
  }
  paintNavApp = segBind('#navApp', () => S.navApp, v => {
    if (v === 'padrunner' && !isPro()) return openPro('nav', () => { S.navApp = 'padrunner'; save(); paintNavApp(); paintFolds(); });
    S.navApp = v; save();
  });
  segBind('#savedSeg', () => savedTab, v => { savedTab = v; renderSavedTab(); });
  $('#histChips').onclick = e => { const b = e.target.closest('button'); if (!b) return; histRange = +b.dataset.r; $$('#histChips button').forEach(x => x.classList.toggle('on', x === b)); renderHistory(); };
  $('#locBtn').onclick = () => locate(true);
  $('#layerBtn').onclick = () => MapView.nextType();
  $('#viewerClose').onclick = () => $('#viewer').classList.add('hidden');
  $('#viewer').onclick = e => { if (e.target.id === 'viewer') $('#viewer').classList.add('hidden'); };
  paintWake = segBind('#wakeBuf', () => String(isPro() ? S.wakeBuf || 0 : 0), v => {
    if (+v && !isPro()) return openPro('alarm', () => { S.wakeBuf = +v; save(); paintWake(); paintFolds(); });
    S.wakeBuf = +v || 0; save(); paintFolds();
  });
  paintAuto = segBind('#driveAuto', () => S.driveAuto, v => { S.driveAuto = v; if (v === 'ask') S.driveAskAfter = 0; save(); });
  $('#dAdd').onclick = missedDrive;
  $('#dExport').onclick = () => needPro('log', exportDrives);
  proWire();
  document.addEventListener('click', e => {   // free: alarm / calendar buttons on the well card open Pro first
    const b = e.target.closest('#arrAlarm, #arrCal'); if (!b || isPro()) return;
    e.preventDefault(); e.stopImmediatePropagation();
    openPro('alarm', () => { const x = $('#' + b.id); if (!x) return; if (b.id === 'arrCal') window.open(x.href, '_blank'); else x.click(); });
  }, true);
  $('#rateOverride').value = S.rateOverride || '';
  const rateLbl = () => { const x = $('#rateUsing'); if (x) x.textContent = `Using ${(rateFor(Date.now()) * 100).toFixed(1)}¢ per mile${S.rateOverride > 0 ? ' (your rate)' : ' (IRS rate)'}`; };
  $('#rateOverride').oninput = e => { const v = parseFloat(e.target.value); S.rateOverride = v > 0 ? v : null; save(); renderDrives(); rateLbl(); }; rateLbl();
  ['name', 'company', 'vehicle'].forEach(k => { const x = $('#p_' + k); x.value = (S.profile || {})[k] || ''; x.onchange = () => { S.profile = S.profile || {}; S.profile[k] = x.value.trim(); save(); renderDrives(); }; });
  renderPlaces(); $('#addPlace').onclick = () => addPlaceFlow();
  bindHome(); bindTrip(); $('#onvX').onclick = stopOffNav;
  $('#onvM').onclick = () => { S.offMute = !S.offMute; save(); $('#onvM').textContent = S.offMute ? '🔇' : '🔊'; if (S.offMute) try { speechSynthesis.cancel(); } catch {} };
  $('#onvM').textContent = S.offMute ? '🔇' : '🔊';
  document.addEventListener('visibilitychange', () => { if (!document.hidden) paintHome(); });
  renderMyStates(); wireDev(); paintFolds();
  const ls = $('#langSel'); if (ls) { ls.value = window.prLangPref || 'auto'; ls.onchange = () => window.prSetLang && window.prSetLang(ls.value); }
  $("#view-settings").addEventListener("change", () => setTimeout(paintFolds)); $("#view-settings").addEventListener("click", () => setTimeout(paintFolds));
  $('#entDone').onclick = () => entranceDone(true); $('#entCancel').onclick = () => entranceDone(false); $('#entDrop').onclick = entDrop;
  $('#entUndo').onclick = () => { entPts.pop(); entPaintUI(); };
  $('#stBan').onclick = e => {
    const on = e.target.closest('[data-on]'), x = e.target.closest('[data-x]');
    if (on) { const st = on.dataset.on; S.states = [...new Set([...(S.states || []), st])]; save(); applyStates(); toast(STATES[st] + ' wells on'); }
    if (x) { S.stDismiss = Object.assign(S.stDismiss || {}, {[x.dataset.x]: 1}); save(); $('#stBan').classList.add('hidden'); $('#stBan').dataset.st = ''; }
  };
  $('#autoArrive').checked = S.autoArrive !== false; $('#autoArrive').onchange = e => { S.autoArrive = e.target.checked; save(); };
  $('#clearHist').onclick = () => openForm({title: 'Clear visit history?', html: `<p class="muted">Removes all ${S.history.length} visits from this phone. Drive logs and saved wells stay.</p>`, save: 'Clear',
    onSave: () => { S.history = []; save(); renderHistory(); toast('History cleared'); }});
  $('#roadBtn').onclick = () => {
    if (entW) return entranceDone(false);
    const w = selectedId && wellById(selectedId);
    if (!w || !hasGPS(w)) return toast('Tap a well first, then tap this to set its lease road', 3500);
    entranceMode(w);
  };
  $('#refreshBtn').onclick = () => loadData(true);
  $('#exportBtn').onclick = () => {
    const data = JSON.stringify({app: 'padrunner', v: 2, saved: S.saved, notes: S.notes, pins: S.pins, history: S.history, drives: S.drives}, null, 1);
    try { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([data], {type: 'application/json'})); a.download = `padrunner-backup-${isoDay(Date.now())}.json`; a.click(); } catch { copy(data, 'Backup copied'); }
  };
  $('#importFile').onchange = async e => {
    try {
      const d = JSON.parse(await e.target.files[0].text());
      Object.assign(S.saved, d.saved || {}); Object.assign(S.notes, d.notes || {});
      const merge = (arr, add) => { const ids = new Set(arr.map(x => x.id)); (add || []).forEach(x => ids.has(x.id) || arr.push(x)); };
      merge(S.pins, d.pins); merge(S.history, d.history); merge(S.drives, d.drives);
      S.history.sort((a, b) => b.at - a.at);
      save(); renderAll(); MapView.setPins(S.pins); MapView.refresh(); toast('Backup imported');
    } catch { toast('That file is not a PadRunner backup'); }
  };
  // swipe-down / tap grab to close sheets
  $$('.sheet').forEach(sh => {
    if (sh.id === 'sheet') return;   // well card tucks down instead (see sheetPeek)
    let y0 = null;
    sh.querySelector('.grab').onclick = () => closeSheets();
    sh.addEventListener('touchstart', e => { y0 = sh.scrollTop <= 0 ? e.touches[0].clientY : null; }, {passive: true});
    sh.addEventListener('touchend', e => { if (y0 != null && e.changedTouches[0].clientY - y0 > 80) closeSheets(); y0 = null; });
  });
  window.addEventListener('hashchange', openFromHash);
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) return;
    if (generated && Date.now() - new Date(generated) > 20 * HOUR) loadData();
  });
}

wire();
if (!hasKey) { $('#zinBtn').classList.remove('hidden'); $('#zoutBtn').classList.remove('hidden');
  $('#zinBtn').onclick = () => MapView.zoomBy(1); $('#zoutBtn').onclick = () => MapView.zoomBy(-1); }
if (CFG.demo) $('#demoTag').classList.remove('hidden');
MapView.load();
loadData();
proInit();
if (!S.onboarded && !navigator.webdriver) setTimeout(welcome, 600);   // first open: pick states from GPS
if (!NATIVE && 'serviceWorker' in navigator && location.protocol === 'https:') navigator.serviceWorker.register('sw.js').catch(() => {});
window.PR = {$, $$, esc, S, save, openForm, toast, selectWell, wellById, title, hasGPS, showView, MapView, share};   // helpers for team-ui.js
window.__nwf = {S, AW, startInAppNav, newPin, entranceMode, entranceDone, entranceOf, STATES, welcome, applyStates, stateAt, milesToState, stateBanner, viewStates, awInit, awSearch, rangeFor, drivesIn, rangeTotals, exportDrives, pickWell, sheetPeek, closeSheets, mapTapEmpty, get selectedId() { return selectedId; }, logTrip, resumePending, routeTime, renderPlaces, geocode, pickWell, Photos, renderDrives, MapView, get wells() { return wells; }, selectWell, search, passesFilters, kindOf, onPosition, rateFor, drivesCSV, logVisit};
})();
