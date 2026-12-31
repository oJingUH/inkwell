/* Inkwell — tablet dashboard client (ES module, no dependencies) */
'use strict';

const $ = (sel) => document.querySelector(sel);

const PAGES = ['home', 'music', 'fleet', 'hermes', 'system', 'calendar', 'pet'];

const S = {
  page: 'home',
  petNap: false,
  state: null,
  stateFailed: false,
  work: null,
  tasks: null,
  boards: null,
  tasksBoard: null,
  weather: null,
  weatherTried: false,
  wxPage: 0,
  habitats: null,
  calendar: null,
  mail: null,
  googleStatus: null,
  timers: [],
  timersSkew: 0,
  askBusy: false,
  online: null, // null=connecting, true=live, false=offline
  failures: 0,
  host: null,
  mode: null, // 'local'
  media: null,
  mediaBasePos: 0,
  mediaBaseTime: performance.now(),
  artId: undefined,
  artUrl: null,
  lastInteraction: Date.now(),
  volDragging: false,
  calView: null,
  holMap: {},
  history: [],
  historyStart: null,
  chat: {
    busy: false,
    status: null,
    dashboardUrl: '',
    log: [],
    thinkingEl: null,
    thinkingTimer: null,
    thinkingStart: 0,
  },
};

let CFG = {
  unit: 'F',
  showSeconds: true,
  mascot: { enabled: true, size: 160, speech: true },
  weather: { name: 'Denver, CO' },
};

let inky = null;
let artToken = 0;

/* ------------------------------------------------------------------ */
/* tiny DOM helpers                                                    */
/* ------------------------------------------------------------------ */
function h(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined && text !== null) n.textContent = String(text);
  return n;
}

function clear(node) {
  while (node && node.firstChild) node.removeChild(node.firstChild);
}

const ICONS = {
  play: '<svg viewBox="0 0 24 24" fill="currentColor" stroke="none"><path d="M8 5.2v13.6c0 .8.9 1.3 1.6.9l10.2-6.8c.6-.4.6-1.3 0-1.7L9.6 4.3C8.9 3.9 8 4.4 8 5.2z"/></svg>',
  pause: '<svg viewBox="0 0 24 24" fill="currentColor" stroke="none"><rect x="6.5" y="5" width="4" height="14" rx="1.2"/><rect x="13.5" y="5" width="4" height="14" rx="1.2"/></svg>',
  prev: '<svg viewBox="0 0 24 24" fill="currentColor" stroke="none"><path d="M6 5h2.2v14H6z"/><path d="M19 5.5v13c0 .8-.9 1.3-1.6.8L9 12.8c-.6-.4-.6-1.2 0-1.6l8.4-6.5c.7-.5 1.6 0 1.6.8z"/></svg>',
  next: '<svg viewBox="0 0 24 24" fill="currentColor" stroke="none"><path d="M15.8 5H18v14h-2.2z"/><path d="M5 5.5v13c0 .8.9 1.3 1.6.8L15 12.8c.6-.4.6-1.2 0-1.6L6.6 4.7C5.9 4.2 5 4.7 5 5.5z"/></svg>',
  volume: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z"/><path d="M15.5 9a4 4 0 0 1 0 6"/><path d="M18 6.5a7.5 7.5 0 0 1 0 11"/></svg>',
  mute: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9.5h3.5L12 5.5v13l-4.5-4H4z"/><path d="M16 9.5l4.5 5"/><path d="M20.5 9.5l-4.5 5"/></svg>',
  note: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 18V6l10-2v12"/><circle cx="6.5" cy="18" r="2.5"/><circle cx="16.5" cy="16" r="2.5"/></svg>',
};

function icon(name) {
  const t = document.createElement('template');
  t.innerHTML = ICONS[name] || '';
  return t.content.firstChild;
}

/* ------------------------------------------------------------------ */
/* formatting helpers                                                  */
/* ------------------------------------------------------------------ */
function compact(n) {
  if (typeof n !== 'number' || !isFinite(n)) return '—';
  const abs = Math.abs(n);
  if (abs >= 1e9) return (n / 1e9).toFixed(1) + 'B';
  if (abs >= 1e6) return (n / 1e6).toFixed(1) + 'M';
  if (abs >= 1e3) return (n / 1e3).toFixed(1) + 'K';
  return String(Math.round(n));
}

function relTime(ms) {
  if (typeof ms !== 'number' || !isFinite(ms)) return '—';
  const diff = Math.max(0, Date.now() - ms);
  const s = Math.floor(diff / 1000);
  if (s < 10) return 'just now';
  if (s < 60) return s + ' sec ago';
  const m = Math.floor(s / 60);
  if (m < 60) return m + ' min ago';
  const hrs = Math.floor(m / 60);
  if (hrs < 24) return hrs + ' hr ago';
  const days = Math.floor(hrs / 24);
  return days + (days === 1 ? ' day ago' : ' days ago');
}

function wxMetaText(w) {
  if (!w) return '';
  const parts = [];
  if (w.city) parts.push(w.city);
  if (w.updated) parts.push(relTime(w.updated));
  return parts.join(' · ');
}

function fmtBytesRate(bps) {
  if (typeof bps !== 'number' || !isFinite(bps)) return '—';
  const abs = Math.abs(bps);
  if (abs >= 1048576) return (bps / 1048576).toFixed(1) + ' MB/s';
  if (abs >= 1024) return (bps / 1024).toFixed(1) + ' KB/s';
  return Math.round(bps) + ' B/s';
}

function fmtUptime(sec) {
  if (typeof sec !== 'number' || !isFinite(sec)) return '—';
  sec = Math.max(0, Math.floor(sec));
  const d = Math.floor(sec / 86400);
  const hrs = Math.floor((sec % 86400) / 3600);
  const m = Math.floor((sec % 3600) / 60);
  return d + 'd ' + hrs + 'h ' + m + 'm';
}

function fmtClock(ms) {
  if (typeof ms !== 'number' || !isFinite(ms)) return '0:00';
  const total = Math.max(0, Math.floor(ms / 1000));
  const m = Math.floor(total / 60);
  const s = total % 60;
  return m + ':' + String(s).padStart(2, '0');
}

function pctOf(used, total) {
  if (typeof used !== 'number' || typeof total !== 'number' || !(total > 0)) return null;
  return Math.max(0, Math.min(100, (used / total) * 100));
}

function dateKey(d) {
  return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
}

const STATUS_LABEL = { busy: 'Busy', idle: 'Idle', offline: 'Offline', online: 'Idle' };
const TASK_STATUS = { running: 'In progress', ready: 'Ready', todo: 'To do', blocked: 'Blocked', review: 'In review', scheduled: 'Scheduled', triage: 'Triage' };

function googleErrText(err) {
  const e = typeof err === 'string' ? err.trim() : '';
  if (!e) return 'Google error — retrying automatically';
  if (e === 'invalid_grant' || e === 'needs_reconnect' || e === 'HTTP 401') return 'Reconnect Google — the sign-in expired';
  if (e === 'timeout' || e === 'network error') return "Can't reach Google — retrying automatically";
  if (e === 'calendar failed') return "Couldn't load Google Calendar — retrying automatically";
  if (e === 'mail failed') return "Couldn't load Gmail — retrying automatically";
  if (/^HTTP \d+/.test(e)) return 'Google is having trouble — retrying automatically';
  return 'Google error — retrying automatically';
}

/* ------------------------------------------------------------------ */
/* network                                                             */
/* ------------------------------------------------------------------ */
async function fetchWithTimeout(url, opts) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 4000);
  try {
    return await fetch(url, Object.assign({ cache: 'no-store' }, opts || {}, { signal: ctrl.signal }));
  } finally {
    clearTimeout(timer);
  }
}

async function getJSON(url) {
  const res = await fetchWithTimeout(url);
  if (!res.ok) throw new Error('http ' + res.status);
  return await res.json();
}

async function postJSON(url) {
  const res = await fetchWithTimeout(url, { method: 'POST' });
  let data = null;
  try { data = await res.json(); } catch (e) { data = null; }
  return { status: res.status, data };
}

async function postJSONBody(url, body) {
  const res = await fetchWithTimeout(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body || {}),
  });
  let data = null;
  try { data = await res.json(); } catch (e) { data = null; }
  return { status: res.status, data };
}

function markSuccess() {
  S.failures = 0;
  if (S.online !== true) {
    S.online = true;
    updateChip();
  } else {
    updateChip();
  }
}

function markFailure() {
  S.failures++;
  if (S.failures >= 2 && S.online !== false) {
    S.online = false;
    updateChip();
  }
}

function hostName() {
  return (typeof S.host === 'string' && S.host.trim()) ? S.host.trim() : 'this PC';
}

function applyHostAttr() {
  const lower = hostName().toLowerCase();
  try { document.body.dataset.host = lower; } catch (e) { /* ignore */ }
  const tabbar = document.querySelector('.tabbar');
  if (tabbar) tabbar.setAttribute('data-host', lower);
  if (inky && typeof inky.setHost === 'function') {
    try { inky.setHost(hostName()); } catch (e) { /* ignore */ }
  }
}

function updateHostCopy() {
  applyHostAttr();
  const name = hostName();
  const emptyP = document.querySelector('#chat-empty p');
  if (emptyP && !chatDisabled()) {
    emptyP.textContent = 'Ask Hermes anything — it runs on ' + name + ' as the default profile.';
  }
  const note = document.querySelector('.chat-note');
  if (note) {
    const profile = (CFG.chat && CFG.chat.profile) || 'default';
    note.textContent = 'Hermes Agent profile: ' + profile;
  }
  if (refs.music) renderMusicState();
}

function updateChip() {
  const chip = $('#hostchip');
  const label = $('#hostlabel');
  if (!chip || !label) return;
  applyHostAttr();
  if (S.online === true) {
    chip.dataset.live = 'true';
    label.textContent = hostName();
  } else if (S.online === false) {
    chip.dataset.live = 'false';
    label.textContent = 'offline';
  } else {
    chip.dataset.live = 'false';
    label.textContent = 'connecting…';
  }
}

/* ------------------------------------------------------------------ */
/* clock                                                               */
/* ------------------------------------------------------------------ */
let clockEls = null;

function greetingForHour(hr) {
  if (hr < 5) return 'Good evening, Squid';
  if (hr < 12) return 'Good morning, Squid';
  if (hr < 18) return 'Good afternoon, Squid';
  return 'Good evening, Squid';
}

function tickClock() {
  if (!clockEls) return;
  const now = new Date();
  const hh = String(now.getHours()).padStart(2, '0');
  const mm = String(now.getMinutes()).padStart(2, '0');
  const ss = String(now.getSeconds()).padStart(2, '0');
  const hm = hh + ':' + mm;
  if (clockEls.hm.textContent !== hm) {
    clockEls.hm.textContent = hm;
    const upd = $('#wx-updated');
    if (upd && S.weather && S.weather.updated) upd.textContent = wxMetaText(S.weather);
  }
  const secTxt = CFG.showSeconds === false ? '' : ':' + ss;
  if (clockEls.sec.textContent !== secTxt) clockEls.sec.textContent = secTxt;
  const dateTxt = now.toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' });
  if (clockEls.date.textContent !== dateTxt) clockEls.date.textContent = dateTxt;
  const greet = greetingForHour(now.getHours());
  if (clockEls.greet.textContent !== greet) clockEls.greet.textContent = greet;
  // day progress: fraction of the local calendar day elapsed
  const daySec = now.getHours() * 3600 + now.getMinutes() * 60 + now.getSeconds();
  const dayPct = Math.max(0, Math.min(100, (daySec / 86400) * 100));
  if (clockEls.dayfill) clockEls.dayfill.style.width = dayPct.toFixed(2) + '%';
  if (clockEls.daypct) {
    const txt = Math.round(dayPct) + '%';
    if (clockEls.daypct.textContent !== txt) clockEls.daypct.textContent = txt;
  }
}

/* ------------------------------------------------------------------ */
/* WMO weather mapping                                                 */
/* ------------------------------------------------------------------ */
const WMO = {
  0: ['Clear', 'sun'], 1: ['Mainly clear', 'sun'], 2: ['Partly cloudy', 'partly'], 3: ['Overcast', 'cloud'],
  45: ['Fog', 'fog'], 48: ['Rime fog', 'fog'],
  51: ['Light drizzle', 'drizzle'], 53: ['Drizzle', 'drizzle'], 55: ['Heavy drizzle', 'drizzle'],
  56: ['Freezing drizzle', 'drizzle'], 57: ['Freezing drizzle', 'drizzle'],
  61: ['Light rain', 'rain'], 63: ['Rain', 'rain'], 65: ['Heavy rain', 'rain'],
  66: ['Freezing rain', 'rain'], 67: ['Freezing rain', 'rain'],
  71: ['Light snow', 'snow'], 73: ['Snow', 'snow'], 75: ['Heavy snow', 'snow'], 77: ['Snow grains', 'snow'],
  80: ['Rain showers', 'rain'], 81: ['Rain showers', 'rain'], 82: ['Heavy showers', 'rain'],
  85: ['Snow showers', 'snow'], 86: ['Snow showers', 'snow'],
  95: ['Thunderstorm', 'storm'], 96: ['Thunderstorm, hail', 'storm'], 99: ['Thunderstorm, hail', 'storm'],
};

const WMO_SVG = {
  sun: '<svg viewBox="0 0 24 24" fill="none" stroke="var(--amber)" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4.2" fill="var(--amber)" stroke="none"/><path d="M12 2.5v2.6M12 18.9v2.6M2.5 12h2.6M18.9 12h2.6M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M18.7 5.3l-1.8 1.8M7.1 16.9l-1.8 1.8"/></svg>',
  partly: '<svg viewBox="0 0 24 24" fill="none" stroke-linecap="round" stroke-linejoin="round"><circle cx="8.5" cy="8.5" r="3.4" fill="var(--amber)"/><path d="M8.5 2.6v1.8M2.6 8.5h1.8M4.3 4.3l1.3 1.3M12.7 4.3l-1.3 1.3" stroke="var(--amber)" stroke-width="2" stroke-linecap="round"/><path d="M7.5 18.5h10.2a3.3 3.3 0 0 0 .3-6.6 5 5 0 0 0-9.5 1.5 2.8 2.8 0 0 0-1 5.1z" fill="var(--muted)" stroke="var(--muted)" stroke-width="2" stroke-linejoin="round"/></svg>',
  cloud: '<svg viewBox="0 0 24 24" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 17.5h11a3.6 3.6 0 0 0 .3-7.2 5.4 5.4 0 0 0-10.3 1.6 3 3 0 0 0-1 5.6z" fill="var(--muted)" stroke="var(--muted)" stroke-width="2" stroke-linejoin="round"/></svg>',
  fog: '<svg viewBox="0 0 24 24" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 12.5h11a3.4 3.4 0 0 0 .3-6.8A5 5 0 0 0 7.9 7.3a2.8 2.8 0 0 0-1.4 5.2z" fill="var(--muted)" opacity=".85"/><path d="M5 16h14M7 19h10" stroke="var(--muted)" stroke-width="2" stroke-linecap="round"/></svg>',
  drizzle: '<svg viewBox="0 0 24 24" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 12.5h11a3.4 3.4 0 0 0 .3-6.8A5 5 0 0 0 7.9 7.3a2.8 2.8 0 0 0-1.4 5.2z" fill="var(--muted)"/><path d="M8 16l-1 2.5M12 16l-1 2.5M16 16l-1 2.5" stroke="var(--teal)" stroke-width="2" stroke-linecap="round"/></svg>',
  rain: '<svg viewBox="0 0 24 24" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 11.5h11a3.4 3.4 0 0 0 .3-6.8A5 5 0 0 0 7.9 6.3a2.8 2.8 0 0 0-1.4 5.2z" fill="var(--muted)"/><path d="M8 14.5l-1.2 4M12 14.5l-1.2 4M16 14.5l-1.2 4" stroke="var(--teal)" stroke-width="2" stroke-linecap="round"/></svg>',
  snow: '<svg viewBox="0 0 24 24" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 12.5h11a3.4 3.4 0 0 0 .3-6.8A5 5 0 0 0 7.9 7.3a2.8 2.8 0 0 0-1.4 5.2z" fill="var(--muted)"/><path d="M8 16v3M6.7 17.5h2.6M16 16v3M14.7 17.5h2.6M12 17v3M10.7 18.5h2.6" stroke="var(--ink)" stroke-width="2" stroke-linecap="round"/></svg>',
  storm: '<svg viewBox="0 0 24 24" fill="none" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 12.5h11a3.4 3.4 0 0 0 .3-6.8A5 5 0 0 0 7.9 7.3a2.8 2.8 0 0 0-1.4 5.2z" fill="var(--dim)"/><path d="M12.5 13l-2.4 4h2.6l-1.2 3.7 3.6-5h-2.6l1.2-2.7z" fill="var(--amber)"/></svg>',
};

function wmoInfo(code) {
  if (WMO[code]) return { label: WMO[code][0], kind: WMO[code][1] };
  return { label: 'Weather', kind: 'cloud' };
}

function wxIcon(kind, cls) {
  const span = h('span', cls || 'wx-icon');
  span.dataset.kind = kind || 'cloud';
  span.setAttribute('aria-hidden', 'true');
  span.innerHTML = WMO_SVG[kind] || WMO_SVG.cloud;
  return span;
}

function fmtSunTime(iso) {
  if (!iso || typeof iso !== 'string') return '—';
  const d = new Date(iso);
  if (isNaN(d.getTime())) return '—';
  return d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' }).replace(/ /g, '\u00A0');
}

/* ------------------------------------------------------------------ */
/* weather card                                                        */
/* ------------------------------------------------------------------ */
function renderWeather() {
  const body = $('#wx-body');
  const label = $('#wx-label');
  if (!body) return;
  clear(body);
  const w = S.weather;
  if (!w) {
    body.appendChild(h('div', S.weatherTried ? 'empty-note' : 'loading', S.weatherTried ? 'Weather unavailable' : 'Loading weather…'));
    renderMoon();
    return;
  }
  if (w.ok === false) {
    if (label) label.textContent = 'Weather';
    if (clockEls) {
      if (clockEls.sunrise) clockEls.sunrise.textContent = '—';
      if (clockEls.sunset) clockEls.sunset.textContent = '—';
    }
    body.appendChild(h('div', 'empty-note', 'Weather unavailable'));
    const errText = w.error === 'timeout'
      ? "Open-Meteo didn't answer in time — retrying."
      : "Can't reach open-meteo.com — check the internet connection.";
    body.appendChild(h('div', 'dim small', errText));
    renderMoon();
    return;
  }
  const now = w.now || {};
  const info = wmoInfo(now.code);
  if (label) { label.textContent = 'Weather'; label.title = w.city ? ('Weather · ' + w.city) : 'Weather'; }
  const upd = $('#wx-updated');
  if (upd) upd.textContent = wxMetaText(w);
  if (clockEls) {
    if (clockEls.sunrise) clockEls.sunrise.textContent = fmtSunTime(w.sunrise);
    if (clockEls.sunset) clockEls.sunset.textContent = fmtSunTime(w.sunset);
  }

  const hero = h('div', 'wx-hero');
  const tempWrap = h('div', 'wx-temp');
  const t = typeof now.temp === 'number' ? Math.round(now.temp) : null;
  tempWrap.appendChild(document.createTextNode(t === null ? '—' : String(t)));
  tempWrap.appendChild(h('span', 'wx-unit', '°' + (w.unit || 'F')));
  const ic = wxIcon(info.kind);
  const cond = h('div', 'wx-cond');
  cond.appendChild(h('div', 'wx-cond-name', info.label));
  hero.appendChild(tempWrap);
  hero.appendChild(ic);
  hero.appendChild(cond);
  body.appendChild(hero);

  const stats = h('div', 'wx-stats');
  const days = Array.isArray(w.days) ? w.days : [];
  const today = days[0] || {};
  const addStat = (k, v) => {
    const cell = h('div');
    cell.appendChild(h('span', null, k));
    cell.appendChild(h('b', null, v));
    stats.appendChild(cell);
  };
  addStat('Feels like', typeof now.feels === 'number' ? Math.round(now.feels) + '°' : '—');
  addStat('Wind', typeof now.wind === 'number' ? Math.round(now.wind) + ' mph' : '—');
  addStat('Humidity', typeof now.humidity === 'number' ? Math.round(now.humidity) + '%' : '—');
  addStat('High / Low', (typeof today.max === 'number' ? Math.round(today.max) + '°' : '—') + ' / ' + (typeof today.min === 'number' ? Math.round(today.min) + '°' : '—'));
  body.appendChild(stats);

  if (days.length) {
    const strip = h('div', 'wx-days');
    days.slice(0, 5).forEach((d) => {
      const cell = h('div', 'wx-day');
      let wd = '';
      try {
        const dd = new Date(d.date + 'T12:00:00');
        wd = dd.toLocaleDateString('en-US', { weekday: 'short' });
      } catch (e) { wd = d.date || ''; }
      const di = wmoInfo(d.code);
      cell.title = di.label;
      cell.appendChild(h('span', 'd', wd));
      const iconWrap = wxIcon(di.kind, 'ic');
      cell.appendChild(iconWrap);
      cell.appendChild(h('span', 'mx', typeof d.max === 'number' ? Math.round(d.max) + '°' : '—'));
      cell.appendChild(h('span', 'mn', typeof d.min === 'number' ? Math.round(d.min) + '°' : '—'));
      strip.appendChild(cell);
    });
    body.appendChild(strip);
  }
  renderMoon();
}

function fmtMoonDate(at) {
  const d = new Date(at);
  if (isNaN(d.getTime())) return '—';
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

function fmtInDays(n) {
  const d = Math.max(0, Math.round(Number(n) || 0));
  if (d <= 0) return 'today';
  return d === 1 ? 'in 1 day' : 'in ' + d + ' days';
}

function renderMoon() {
  const root = $('#wx-moon');
  if (!root) return;
  clear(root);
  const w = S.weather;
  const m = (w && w.ok !== false && w.moon && typeof w.moon === 'object') ? w.moon : null;
  if (!m) {
    root.appendChild(h('div', 'empty-note', 'Moon data unavailable'));
    return;
  }

  const head = h('div', 'wx-moon-head');
  const img = document.createElement('img');
  img.className = 'wx-moon-big';
  img.src = '/assets/moon/' + (m.slug || 'new') + '.png';
  img.width = 72;
  img.height = 72;
  img.alt = m.name || 'Moon';
  img.draggable = false;
  head.appendChild(img);
  const info = h('div', 'wx-moon-info');
  info.appendChild(h('div', 'wx-moon-name', m.name || ''));
  const illum = Math.round(Number(m.illum) || 0);
  const age = Number(m.ageDays);
  const dayNo = Number.isFinite(age) ? Math.floor(age) + 1 : 1;
  info.appendChild(h('div', 'wx-moon-lit', illum + '% lit · Day ' + dayNo + ' of 30'));
  head.appendChild(info);
  root.appendChild(head);

  const nxt = h('div', 'wx-moon-next');
  const addNext = (label, nd) => {
    const blk = h('div', 'wx-moon-np');
    blk.appendChild(h('span', 'wx-moon-k', label));
    const line = (nd && typeof nd === 'object')
      ? fmtMoonDate(nd.at) + ' · ' + fmtInDays(nd.inDays)
      : '—';
    blk.appendChild(h('span', 'wx-moon-v', line));
    nxt.appendChild(blk);
  };
  addNext('Next full', m.nextFull);
  addNext('Next new', m.nextNew);
  root.appendChild(nxt);

  const days = Array.isArray(m.days) ? m.days : [];
  if (days.length) {
    const strip = h('div', 'wx-moon-nights');
    days.slice(0, 5).forEach((d) => {
      const cell = h('div', 'wx-moon-night');
      let wd = '';
      try {
        wd = new Date(d.date + 'T12:00:00').toLocaleDateString('en-US', { weekday: 'short' });
      } catch (e) { wd = d.date || ''; }
      cell.appendChild(h('span', 'd', wd));
      const mi = document.createElement('img');
      mi.src = '/assets/moon/' + (d.slug || 'new') + '.png';
      mi.width = 28;
      mi.height = 28;
      mi.alt = d.slug || '';
      mi.draggable = false;
      cell.appendChild(mi);
      cell.appendChild(h('span', 'p', Math.round(Number(d.illum) || 0) + '%'));
      strip.appendChild(cell);
    });
    root.appendChild(strip);
  }
}

let wxDrag = null;

function setWxPage(n, animate = true) {
  n = Math.max(0, Math.min(1, Math.round(Number(n) || 0)));
  S.wxPage = n;
  const track = $('#wx-track');
  if (track) {
    const instant = animate === false || (reduceMotion && reduceMotion.matches);
    track.style.transition = instant ? 'none' : '';
    track.style.transform = 'translateX(-' + (n * 100) + '%)';
  }
  document.querySelectorAll('#wx-dots .wx-dot').forEach((dot) => {
    const on = Number(dot.dataset.wxPage) === n;
    dot.setAttribute('aria-selected', on ? 'true' : 'false');
  });
  const upd = $('#wx-updated');
  if (upd) upd.style.visibility = n === 1 ? 'hidden' : '';
}

function setupWxPager() {
  const pager = $('#wx-pager');
  document.querySelectorAll('#wx-dots .wx-dot').forEach((dot) => {
    dot.addEventListener('click', () => setWxPage(Number(dot.dataset.wxPage)));
    dot.addEventListener('keydown', (ev) => {
      if (ev.key !== 'ArrowLeft' && ev.key !== 'ArrowRight') return;
      ev.preventDefault();
      const cur = Number(dot.dataset.wxPage) === 0 ? 0 : 1;
      const next = Math.max(0, Math.min(1, cur + (ev.key === 'ArrowRight' ? 1 : -1)));
      setWxPage(next);
      const target = document.querySelector('#wx-dots .wx-dot[data-wx-page="' + next + '"]');
      if (target) target.focus();
    });
  });
  if (!pager) return;
  pager.addEventListener('pointerdown', (ev) => {
    ev.stopPropagation();
    if (ev.pointerType === 'mouse' && ev.button !== 0) return;
    if (wxDrag) return;
    wxDrag = { id: ev.pointerId, x: ev.clientX, y: ev.clientY, dx: 0, dy: 0, active: false };
  });
  pager.addEventListener('pointermove', (ev) => {
    if (!wxDrag || ev.pointerId !== wxDrag.id) return;
    const dx = ev.clientX - wxDrag.x;
    const dy = ev.clientY - wxDrag.y;
    wxDrag.dx = dx;
    wxDrag.dy = dy;
    if (!wxDrag.active) {
      if (Math.abs(dx) > 10 && Math.abs(dx) > 1.5 * Math.abs(dy)) {
        wxDrag.active = true;
        try { pager.setPointerCapture(ev.pointerId); } catch (e) { /* synthetic */ }
      } else {
        return;
      }
    }
    ev.preventDefault();
    const track = $('#wx-track');
    if (track) {
      track.style.transition = 'none';
      track.style.transform = 'translateX(calc(-' + (S.wxPage * 100) + '% + ' + dx + 'px))';
    }
  });
  const endDrag = (ev) => {
    if (!wxDrag || ev.pointerId !== wxDrag.id) return;
    const g = wxDrag;
    wxDrag = null;
    if (!g.active) return;
    let n = S.wxPage;
    if (Math.abs(g.dx) > 40) n = g.dx < 0 ? S.wxPage + 1 : S.wxPage - 1;
    n = Math.max(0, Math.min(1, n));
    const track = $('#wx-track');
    if (track) {
      track.style.transition = '';
      void track.offsetWidth;
    }
    setWxPage(n, true);
  };
  pager.addEventListener('pointerup', endDrag);
  pager.addEventListener('pointercancel', endDrag);
  setWxPage(S.wxPage, false);
}

function habitatTod(hour) {
  const h = Number(hour);
  if (h >= 6 && h < 17) return 'day';
  if (h >= 17 && h < 20) return 'dusk';
  return 'night';
}

function setupHabitat() {
  const tools = document.querySelector('.habitat-tools');
  if (tools) tools.hidden = !inky;
  const toyBtn = $('#hab-toy');
  if (toyBtn) {
    toyBtn.addEventListener('click', () => {
      if (inky && typeof inky.playToy === 'function') {
        try { inky.playToy(); } catch (e) { /* ignore */ }
      }
    });
  }
  const treatBtn = $('#hab-treat');
  if (treatBtn) {
    treatBtn.addEventListener('click', () => {
      if (inky && typeof inky.giveTreat === 'function') {
        try { inky.giveTreat(); } catch (e) { /* ignore */ }
      }
    });
  }
}

async function updateHabitat() {
  const el = $('#habitat');
  if (!el) return;
  if (!S.habitats) {
    try {
      const j = await getJSON('/assets/habitat/habitats.json');
      S.habitats = (j && typeof j === 'object') ? j : {};
    } catch (e) {
      S.habitats = {};
    }
  }
  let id = 'inky';
  if (inky && typeof inky.character === 'function') {
    try {
      const c = inky.character();
      if (c && c.id) id = String(c.id);
    } catch (e) { /* ignore */ }
  }
  const habits = S.habitats || {};
  const useId = habits[id] ? id : (habits.inky ? 'inky' : id);
  const tod = habitatTod(new Date().getHours());
  const entry = habits[useId] || null;
  const wall = entry && entry.wall ? entry.wall[tod] : '';
  el.style.backgroundImage = "url('/assets/habitat/" + useId + "-" + tod + ".png')";
  if (wall) el.style.setProperty('--hab-wall', wall);
  else el.style.removeProperty('--hab-wall');
  try {
    el.dataset.character = useId;
    el.dataset.tod = tod;
  } catch (e) { /* ignore */ }

  const wx = $('#habitat-weather');
  if (wx) {
    clear(wx);
    const w = S.weather;
    if (w && w.ok !== false && w.now) {
      const info = wmoInfo(w.now.code);
      wx.appendChild(wxIcon(info.kind, 'hab-wx-icon'));
      if (typeof w.now.temp === 'number') {
        wx.appendChild(h('span', 'num', Math.round(w.now.temp) + '°'));
      }
      wx.hidden = false;
    } else {
      wx.hidden = true;
    }
  }
}

async function pollWeather() {
  try {
    const d = await getJSON('/api/weather');
    S.weatherTried = true;
    if (d && d.ok !== false) S.weather = d;
    else if (!S.weather) S.weather = d;
    renderWeather();
    updateHabitat();
  } catch (e) {
    S.weatherTried = true;
    if (!S.weather) renderWeather();
    else renderWeather();
    updateHabitat();
  }
  try { checkBarks(); } catch (e) { /* ignore */ }
}

/* ------------------------------------------------------------------ */
/* art loading                                                         */
/* ------------------------------------------------------------------ */
function makeArtBox() {
  const box = h('div', 'np-art');
  const img = document.createElement('img');
  img.alt = '';
  img.style.display = 'none';
  const ph = h('span', 'art-placeholder');
  ph.innerHTML = ICONS.note;
  box.appendChild(ph);
  box.appendChild(img);
  return { box, img, ph };
}

function renderArt() {
  const boxes = [];
  if (refs.homeNp) boxes.push(refs.homeNp.art);
  if (refs.music) boxes.push(refs.music.art);
  boxes.forEach((b) => {
    if (!b) return;
    if (S.artUrl) {
      if (b.img.src !== S.artUrl) b.img.src = S.artUrl;
      b.img.style.display = 'block';
      b.ph.style.display = 'none';
    } else {
      b.img.style.display = 'none';
      b.ph.style.display = 'flex';
    }
  });
}

async function loadArt(artId) {
  const token = ++artToken;
  if (S.artUrl) {
    try { URL.revokeObjectURL(S.artUrl); } catch (e) { /* ignore */ }
    S.artUrl = null;
  }
  if (artId === null || artId === undefined || artId === '') {
    renderArt();
    return;
  }
  try {
    const res = await fetchWithTimeout('/api/art?v=' + encodeURIComponent(String(artId)));
    if (res.status === 200) {
      const blob = await res.blob();
      if (blob && blob.size > 0 && token === artToken) {
        S.artUrl = URL.createObjectURL(blob);
      }
    }
  } catch (e) { /* placeholder stays */ }
  if (token === artToken) renderArt();
}

/* ------------------------------------------------------------------ */
/* home: now playing                                                   */
/* ------------------------------------------------------------------ */
const refs = {};

function buildHomeNP() {
  const root = $('#home-np');
  clear(root);
  const row = h('div', 'np-row');
  const art = makeArtBox();
  const meta = h('div', 'np-meta');
  const title = h('div', 'np-title', 'Loading…');
  const artist = h('div', 'np-artist', '');
  meta.appendChild(title);
  meta.appendChild(artist);

  const actions = h('div', 'np-actions');
  const prev = h('button', 'roundbtn');
  prev.type = 'button'; prev.setAttribute('aria-label', 'Previous track');
  prev.appendChild(icon('prev'));
  const play = h('button', 'roundbtn primary');
  play.type = 'button'; play.setAttribute('aria-label', 'Play or pause');
  play.appendChild(icon('play'));
  const next = h('button', 'roundbtn');
  next.type = 'button'; next.setAttribute('aria-label', 'Next track');
  next.appendChild(icon('next'));
  actions.appendChild(prev);
  actions.appendChild(play);
  actions.appendChild(next);

  prev.addEventListener('click', () => mediaAction('prev'));
  play.addEventListener('click', () => mediaAction('playpause'));
  next.addEventListener('click', () => mediaAction('next'));

  row.appendChild(art.box);
  row.appendChild(meta);
  row.appendChild(actions);

  const progWrap = h('div', 'np-progress-wrap');
  const prog = h('div', 'progress thin');
  const track = h('div', 'progress-track');
  const fill = h('div', 'progress-fill');
  track.appendChild(fill);
  prog.appendChild(track);
  const times = h('div', 'np-times');
  const cur = h('span', 'np-cur', '0:00');
  const dur = h('span', 'np-dur', '0:00');
  times.appendChild(cur);
  times.appendChild(dur);
  progWrap.appendChild(prog);
  progWrap.appendChild(times);

  const empty = h('div', 'empty-note', 'Nothing playing');

  root.appendChild(row);
  root.appendChild(progWrap);
  root.appendChild(empty);

  refs.homeNp = { root, row, art, title, artist, play, prev, next, prog, progWrap, fill, cur, dur, empty };
  renderHomeNP();
}

function renderHomeNP() {
  const r = refs.homeNp;
  if (!r) return;
  const media = S.media;
  if (!media) {
    r.row.hidden = true;
    r.progWrap.hidden = true;
    r.empty.hidden = false;
    if (S.stateFailed && !S.state) { r.empty.textContent = "Offline — can't reach the Inkwell server"; r.empty.className = 'empty-note'; }
    else if (!S.state) { r.empty.textContent = 'Loading…'; r.empty.className = 'loading'; }
    else { r.empty.textContent = 'Nothing playing'; r.empty.className = 'empty-note'; }
    return;
  }
  r.row.hidden = false;
  r.progWrap.hidden = false;
  r.empty.hidden = true;
  r.title.textContent = media.title || 'Unknown title';
  r.artist.textContent = media.artist || 'Unknown artist';
  const labels = progressLabels();
  r.cur.textContent = labels.curText;
  r.dur.textContent = labels.durText;
  clear(r.play);
  r.play.appendChild(icon(media.playing ? 'pause' : 'play'));
  r.play.setAttribute('aria-label', media.playing ? 'Pause' : 'Play');
}

/* ------------------------------------------------------------------ */
/* home: system glance                                                 */
/* ------------------------------------------------------------------ */
function pctClass(p) {
  if (typeof p !== 'number' || !isFinite(p)) return 'ok';
  const v = Math.round(p);
  if (v >= 90) return 'hot';
  if (v >= 70) return 'warm';
  return 'ok';
}

function mkBarLegend() {
  const wrap = h('div', 'bar-legend');
  const item = (cls, text) => {
    const sp = h('span');
    sp.appendChild(h('i', cls));
    sp.appendChild(document.createTextNode(text));
    return sp;
  };
  wrap.appendChild(item('ok', 'OK <70%'));
  wrap.appendChild(item('warm', 'Warm 70–89%'));
  wrap.appendChild(item('hot', 'High 90%+'));
  return wrap;
}

function buildHomeSys() {
  const root = $('#home-sys');
  clear(root);
  const legRoot = $('#home-sys-legend');
  if (legRoot) {
    clear(legRoot);
    legRoot.appendChild(mkBarLegend());
  }
  const mkRow = (label) => {
    const row = h('div', 'glance-row');
    row.appendChild(h('span', 'g-label', label));
    const bar = h('div', 'bar ok');
    const fill = h('i');
    bar.appendChild(fill);
    row.appendChild(bar);
    const val = h('span', 'g-val', '—');
    row.appendChild(val);
    root.appendChild(row);
    return { bar, fill, val };
  };
  const cpu = mkRow('CPU');
  const gpu = mkRow('GPU');
  const ram = mkRow('RAM');
  const msg = h('div', 'dim small', '');
  root.appendChild(msg);
  refs.homeSys = { cpu, gpu, ram, msg };
  renderHomeSys();
}

function renderHomeSys() {
  const r = refs.homeSys;
  if (!r) return;
  const pc = S.state && S.state.pc ? S.state.pc : null;
  if (!pc) {
    r.cpu.val.textContent = '—'; r.cpu.fill.style.width = '0%'; r.cpu.bar.className = 'bar ok';
    r.gpu.val.textContent = '—'; r.gpu.fill.style.width = '0%'; r.gpu.bar.className = 'bar ok';
    r.ram.val.textContent = '—'; r.ram.fill.style.width = '0%'; r.ram.bar.className = 'bar ok';
    r.msg.textContent = S.stateFailed ? "Offline — can't reach the Inkwell server" : 'Waiting for data…';
    r.msg.hidden = false;
    return;
  }
  r.msg.hidden = true;
  const cpu = typeof pc.cpu === 'number' ? pc.cpu : null;
  const gpu = pc.gpu || (Array.isArray(pc.gpus) ? pc.gpus[0] : null);
  const gpuUtil = gpu && typeof gpu.util === 'number' ? gpu.util : null;
  const ramPct = pctOf(pc.ramUsedGb, pc.ramTotalGb);
  const cpuPct = cpu === null ? null : Math.max(0, Math.min(100, cpu));
  const gpuPct = gpuUtil === null ? null : Math.max(0, Math.min(100, gpuUtil));
  r.cpu.val.textContent = cpu === null ? '—' : Math.round(cpu) + '%';
  r.cpu.fill.style.width = cpuPct === null ? '0%' : cpuPct + '%';
  r.cpu.bar.className = 'bar ' + pctClass(cpuPct);
  r.gpu.val.textContent = gpuUtil === null ? '—' : Math.round(gpuUtil) + '%';
  r.gpu.fill.style.width = gpuPct === null ? '0%' : gpuPct + '%';
  r.gpu.bar.className = 'bar ' + pctClass(gpuPct);
  r.ram.val.textContent = ramPct === null ? '—' : Math.round(ramPct) + '%';
  r.ram.fill.style.width = ramPct === null ? '0%' : ramPct + '%';
  r.ram.bar.className = 'bar ' + pctClass(ramPct);
}

/* ------------------------------------------------------------------ */
/* home: fleet glance                                                  */
/* ------------------------------------------------------------------ */
function renderHomeFleet() {
  const root = $('#home-fleet');
  if (!root) return;
  refillScroll(root, () => fillHomeFleet(root));
}

function fillHomeFleet(root) {
  const countEl = $('#home-fleet-count');
  const setCount = (t) => { if (countEl) countEl.textContent = t || ''; };
  const w = S.work;
  if (!w || w.ok === false || !w.hermes) {
    setCount('');
    root.appendChild(h('div', S.work === null ? 'loading' : 'empty-note', S.work === null ? 'Loading…' : 'Hermes fleet unreachable'));
    return;
  }
  if (w.hermes.online === false) {
    setCount('');
    root.appendChild(h('div', 'empty-note', 'Hermes not detected'));
    return;
  }
  const agents = Array.isArray(w.hermes.agents) ? w.hermes.agents : [];
  const sessions = Array.isArray(w.sessions) ? w.sessions : [];
  const busyCount = sessions.filter((s) => s && s.status === 'busy').length;
  const busyAgents = agents.filter((a) => a && a.status === 'busy').length;
  // One global, accurate running-session count for the whole fleet (sessions are not attributable per agent here).
  setCount(busyCount + (busyCount === 1 ? ' running session' : ' running sessions') +
    (busyAgents ? ' · ' + busyAgents + (busyAgents === 1 ? ' agent busy' : ' agents busy') : ''));
  if (!agents.length) {
    root.appendChild(h('div', 'dim small', 'No agents reported'));
    return;
  }
  agents.forEach((a) => {
    const rawStatus = a.status || 'offline';
    const status = rawStatus === 'online' ? 'idle' : rawStatus;
    const row = h('div', 'fleet-glance-row');
    const dot = h('span', 'statusdot ' + rawStatus);
    row.appendChild(dot);
    row.appendChild(h('span', 'name', a.name || 'agent'));
    row.appendChild(h('span', 'status ' + status, STATUS_LABEL[rawStatus] || status));
    row.appendChild(h('span', 'spacer'));
    row.appendChild(h('span', 'count', relTime(a.lastActive)));
    root.appendChild(row);
  });
}

/* ------------------------------------------------------------------ */
/* media actions                                                       */
/* ------------------------------------------------------------------ */
async function mediaAction(action, query) {
  try {
    const r = await postJSON('/api/media/' + action + (query || ''));
    if (r.status < 400) {
      if (action === 'seek' && query) {
        const mm = /ms=(\d+)/.exec(query);
        if (mm) {
          S.mediaBasePos = Number(mm[1]) || 0;
          S.mediaBaseTime = performance.now();
        }
      }
      pollState();
    }
  } catch (e) { /* leave UI as-is */ }
}

/* ------------------------------------------------------------------ */
/* music page (built once)                                             */
/* ------------------------------------------------------------------ */
function buildMusic() {
  const card = $('#music-card');
  clear(card);
  const inner = h('div', 'music-inner');
  const empty = h('div', 'music-empty', 'No media player running');

  const content = h('div', 'music-content');
  const artBox = h('div', 'music-art');
  const img = document.createElement('img');
  img.alt = '';
  img.style.display = 'none';
  const ph = h('span', 'art-placeholder');
  ph.innerHTML = ICONS.note;
  artBox.appendChild(ph);
  artBox.appendChild(img);

  const title = h('div', 'music-title', '');
  const artist = h('div', 'music-artist', '');
  const album = h('div', 'music-album', '');

  const transport = h('div', 'music-transport');
  const prev = h('button', 'roundbtn');
  prev.type = 'button'; prev.setAttribute('aria-label', 'Previous track'); prev.appendChild(icon('prev'));
  const play = h('button', 'roundbtn primary');
  play.type = 'button'; play.setAttribute('aria-label', 'Play or pause'); play.appendChild(icon('play'));
  const next = h('button', 'roundbtn');
  next.type = 'button'; next.setAttribute('aria-label', 'Next track'); next.appendChild(icon('next'));
  transport.appendChild(prev); transport.appendChild(play); transport.appendChild(next);

  const progWrap = h('div', 'music-progress-wrap');
  const prog = h('div', 'progress');
  prog.setAttribute('role', 'slider');
  prog.setAttribute('aria-label', 'Seek');
  const track = h('div', 'progress-track');
  const fill = h('div', 'progress-fill');
  track.appendChild(fill);
  prog.appendChild(track);
  const times = h('div', 'music-times');
  const cur = h('span', null, '0:00');
  const dur = h('span', null, '0:00');
  times.appendChild(cur);
  times.appendChild(dur);
  progWrap.appendChild(prog);
  progWrap.appendChild(times);

  const volRow = h('div', 'volume-row');
  const muteBtn = h('button', 'iconbtn');
  muteBtn.type = 'button'; muteBtn.setAttribute('aria-label', 'Mute'); muteBtn.appendChild(icon('volume'));
  const slider = document.createElement('input');
  slider.type = 'range';
  slider.className = 'vol-slider';
  slider.min = '0';
  slider.max = '100';
  slider.step = '1';
  slider.value = '0';
  slider.setAttribute('aria-label', 'Volume');
  const volVal = h('span', 'vol-val', '0%');
  volRow.appendChild(muteBtn);
  volRow.appendChild(slider);
  volRow.appendChild(volVal);

  const spectrum = h('div', 'spectrum');
  spectrum.setAttribute('aria-hidden', 'true');
  const bars = [];
  for (let i = 0; i < 24; i++) {
    const b = h('i');
    spectrum.appendChild(b);
    bars.push(b);
  }

  const pane = h('div', 'music-pane');
  pane.appendChild(title);
  pane.appendChild(artist);
  pane.appendChild(album);
  pane.appendChild(transport);
  pane.appendChild(progWrap);
  pane.appendChild(volRow);
  pane.appendChild(spectrum);

  content.appendChild(artBox);
  content.appendChild(pane);
  inner.appendChild(empty);
  inner.appendChild(content);
  card.appendChild(inner);

  prev.addEventListener('click', () => mediaAction('prev'));
  play.addEventListener('click', () => mediaAction('playpause'));
  next.addEventListener('click', () => mediaAction('next'));

  // volume
  let volDebounce = null;
  const applyVolume = (volume, muted) => {
    if (typeof volume === 'number' && !S.volDragging) {
      const v = Math.max(0, Math.min(100, Math.round(volume)));
      slider.value = String(v);
      volVal.textContent = v + '%';
      slider.style.setProperty('--vol', v + '%');
    }
    if (typeof muted === 'boolean') {
      clear(muteBtn);
      muteBtn.appendChild(icon(muted ? 'mute' : 'volume'));
      muteBtn.setAttribute('aria-label', muted ? 'Unmute' : 'Mute');
      muteBtn.dataset.muted = muted ? 'true' : 'false';
    }
  };

  const sendVolume = (level) => {
    postJSON('/api/volume?level=' + Math.round(level)).then((r) => {
      if (r && r.data && typeof r.data.volume === 'number') {
        applyVolume(r.data.volume, r.data.muted);
      }
      pollState();
    }).catch(() => {});
  };

  slider.addEventListener('pointerdown', () => { S.volDragging = true; });
  slider.addEventListener('input', () => {
    S.volDragging = true;
    const v = Math.round(Number(slider.value));
    volVal.textContent = v + '%';
    slider.style.setProperty('--vol', v + '%');
    if (volDebounce) clearTimeout(volDebounce);
    volDebounce = setTimeout(() => { volDebounce = null; sendVolume(v); }, 150);
  });
  const commitVolume = () => {
    const v = Math.round(Number(slider.value));
    if (volDebounce) { clearTimeout(volDebounce); volDebounce = null; }
    sendVolume(v);
    setTimeout(() => { S.volDragging = false; }, 600);
  };
  slider.addEventListener('change', commitVolume);
  slider.addEventListener('pointerup', () => { if (S.volDragging) { /* change handles commit */ } });

  muteBtn.addEventListener('click', () => {
    postJSON('/api/volume?op=mute').then((r) => {
      if (r && r.data) applyVolume(r.data.volume, r.data.muted);
      pollState();
    }).catch(() => {});
  });

  // seek
  let seeking = false;
  const durMs = () => (S.media && typeof S.media.durMs === 'number' ? S.media.durMs : 0);
  const ratioFromEvent = (ev) => {
    const r = prog.getBoundingClientRect();
    if (!r.width) return 0;
    return Math.max(0, Math.min(1, (ev.clientX - r.left) / r.width));
  };
  const previewSeek = (ratio) => {
    fill.style.width = (ratio * 100) + '%';
    cur.textContent = fmtClock(ratio * durMs());
  };
  prog.addEventListener('pointerdown', (ev) => {
    if (!S.media || durMs() <= 0) return;
    seeking = true;
    try { prog.setPointerCapture(ev.pointerId); } catch (e) { /* ignore */ }
    previewSeek(ratioFromEvent(ev));
    ev.preventDefault();
  });
  prog.addEventListener('pointermove', (ev) => {
    if (!seeking) return;
    previewSeek(ratioFromEvent(ev));
  });
  const endSeek = (ev) => {
    if (!seeking) return;
    seeking = false;
    try { prog.releasePointerCapture(ev.pointerId); } catch (e) { /* ignore */ }
    const ratio = ratioFromEvent(ev);
    const target = Math.round(ratio * durMs());
    previewSeek(ratio);
    if (target >= 0) mediaAction('seek', '?ms=' + target);
  };
  prog.addEventListener('pointerup', endSeek);
  prog.addEventListener('pointercancel', () => {
    seeking = false;
    tickProgress();
  });

  refs.music = {
    card, empty, content, art: { box: artBox, img, ph },
    title, artist, album, play, prev, next,
    prog, fill, cur, dur, slider, muteBtn, volVal, applyVolume, spectrum, bars,
    isSeeking: () => seeking,
  };
  renderMusicState();
}

function setMusicControlsDisabled(disabled) {
  const r = refs.music;
  if (!r) return;
  [r.prev, r.play, r.next, r.slider, r.muteBtn].forEach((el) => {
    if (el) el.disabled = !!disabled;
  });
  if (r.prog) {
    r.prog.classList.toggle('disabled', !!disabled);
    r.prog.setAttribute('aria-disabled', disabled ? 'true' : 'false');
  }
}

function renderMusicState() {
  const r = refs.music;
  if (!r) return;
  const media = S.media;
  if (!media) {
    r.content.hidden = true;
    r.empty.hidden = false;
    setMusicControlsDisabled(false);
    if (S.stateFailed && !S.state) r.empty.textContent = "Offline — can't reach the Inkwell server";
    else r.empty.textContent = 'No media player running';
    r.spectrum.classList.remove('on', 'pulse');
    return;
  }
  r.empty.hidden = true;
  r.content.hidden = false;
  setMusicControlsDisabled(false);
  r.title.textContent = media.title || 'Unknown title';
  r.artist.textContent = media.artist || 'Unknown artist';
  r.album.textContent = media.album || '';
  clear(r.play);
  r.play.appendChild(icon(media.playing ? 'pause' : 'play'));
  r.play.setAttribute('aria-label', media.playing ? 'Pause' : 'Play');
  if (S.state && S.state.audio) {
    r.applyVolume(S.state.audio.volume, S.state.audio.muted);
  }
  tickProgress();
}

let musicSpectrumOn = false;
let musicSpectrumPainted = false;
const SPECTRUM_BARS = 24;
const spectrumCurrent = new Array(SPECTRUM_BARS).fill(0);
const reduceMotion = (typeof window.matchMedia === 'function')
  ? window.matchMedia('(prefers-reduced-motion: reduce)')
  : { matches: false };

function spectrumFallbackTarget(i, t) {
  const x = i / (SPECTRUM_BARS - 1);
  const bass = 0.42 * Math.pow(1 - x, 1.15);
  const hump = 0.34 * Math.exp(-Math.pow((i - 8.5) / 3.4, 2));
  const taper = 0.18 * (1 - 0.55 * x);
  const env = bass + hump + taper;
  const drift = 0.5
    + 0.26 * Math.sin(t * 2 * Math.PI * 0.21 + i * 0.83)
    + 0.15 * Math.sin(t * 2 * Math.PI * 0.37 + i * 1.71)
    + 0.09 * Math.sin(t * 2 * Math.PI * 0.13 + i * 2.9);
  const beat = 0.80 + 0.20 * Math.pow(0.5 + 0.5 * Math.sin(t * 2 * Math.PI * 0.9), 2);
  return Math.max(0.05, Math.min(1, env * Math.max(0.25, drift) * beat * 1.55));
}

function applySpectrumBars(targets, lerp) {
  const r = refs.music;
  if (!r) return;
  for (let i = 0; i < r.bars.length && i < SPECTRUM_BARS; i++) {
    const tgt = Math.max(0, Math.min(1, targets[i]));
    const cur = spectrumCurrent[i] + (tgt - spectrumCurrent[i]) * lerp;
    spectrumCurrent[i] = cur;
    r.bars[i].style.height = Math.max(4, Math.round(cur * 100)) + '%';
  }
}

function showSpectrum(pulse) {
  const r = refs.music;
  if (!r) return;
  r.spectrum.classList.add('on');
  r.spectrum.classList.toggle('pulse', !!pulse);
  musicSpectrumOn = true;
}

function hideSpectrum() {
  const r = refs.music;
  if (r) r.spectrum.classList.remove('on', 'pulse');
  musicSpectrumOn = false;
  musicSpectrumPainted = false;
}

function spectrumCoerce(b) {
  if (!Array.isArray(b) || !b.length) return null;
  const vals = new Array(b.length);
  let max = 0;
  for (let i = 0; i < b.length; i++) {
    let v = Number(b[i]);
    if (!isFinite(v)) v = 0;
    v = Math.max(0, Math.min(1, v));
    vals[i] = v;
    if (v > max) max = v;
  }
  return { vals, max };
}

async function pollSpectrum() {
  const r = refs.music;
  if (!r) return;
  if (S.page !== 'music' || document.hidden) return;
  if (!(S.media && S.media.playing)) {
    if (musicSpectrumOn) hideSpectrum();
    return;
  }
  if (reduceMotion.matches) {
    if (!musicSpectrumPainted) {
      const targets = new Array(SPECTRUM_BARS);
      for (let i = 0; i < SPECTRUM_BARS; i++) {
        targets[i] = spectrumFallbackTarget(i, 1.7);
        spectrumCurrent[i] = targets[i];
      }
      applySpectrumBars(targets, 1);
      musicSpectrumPainted = true;
    }
    showSpectrum(true);
    return;
  }
  musicSpectrumPainted = false;
  let parsed = null;
  try {
    const d = await getJSON('/api/spectrum');
    if (d && typeof d === 'object') parsed = spectrumCoerce(d.b);
  } catch (e) { parsed = null; }
  if (S.page !== 'music' || document.hidden || !(S.media && S.media.playing)) return;
  const targets = new Array(SPECTRUM_BARS);
  if (parsed && parsed.vals.length >= 8 && parsed.max > 0.02) {
    const vals = parsed.vals;
    const m = vals.length;
    for (let i = 0; i < SPECTRUM_BARS; i++) {
      targets[i] = vals[Math.min(m - 1, Math.floor((i / SPECTRUM_BARS) * m))];
    }
    showSpectrum(false);
    applySpectrumBars(targets, 0.55);
  } else {
    const t = performance.now() / 1000;
    for (let i = 0; i < SPECTRUM_BARS; i++) targets[i] = spectrumFallbackTarget(i, t);
    showSpectrum(true);
    applySpectrumBars(targets, 0.5);
  }
}

/* ------------------------------------------------------------------ */
/* progress tick                                                       */
/* ------------------------------------------------------------------ */
function currentPosMs() {
  const m = S.media;
  if (!m) return 0;
  let pos = Number(S.mediaBasePos) || 0;
  if (m.playing) pos += performance.now() - S.mediaBaseTime;
  const dur = Number(m.durMs) || 0;
  if (dur > 0) pos = Math.min(pos, dur);
  return Math.max(0, pos);
}

function progressLabels() {
  const m = S.media;
  const dur = m && typeof m.durMs === 'number' && isFinite(m.durMs) && m.durMs > 0 ? m.durMs : 0;
  if (!(dur > 0)) {
    return { pos: 0, dur: 0, ratio: 0, curText: '0:00', durText: '--:--' };
  }
  const pos = Math.max(0, Math.min(currentPosMs(), dur));
  return { pos, dur, ratio: pos / dur, curText: fmtClock(pos), durText: fmtClock(dur) };
}

function tickProgress() {
  const m = S.media;
  const info = progressLabels();
  const ratio = info.ratio;
  if (refs.homeNp && refs.homeNp.fill) {
    refs.homeNp.fill.style.width = (ratio * 100) + '%';
    if (m) {
      refs.homeNp.cur.textContent = info.curText;
      refs.homeNp.dur.textContent = info.durText;
    }
  }
  if (refs.music && refs.music.fill && m) {
    if (!refs.music.isSeeking || !refs.music.isSeeking()) {
      refs.music.fill.style.width = (ratio * 100) + '%';
      refs.music.cur.textContent = info.curText;
    }
    refs.music.dur.textContent = info.durText;
  }
}

/* ------------------------------------------------------------------ */
/* state handling                                                      */
/* ------------------------------------------------------------------ */
function handleState(d) {
  S.state = d;
  S.stateFailed = false;
  const hostBefore = S.host;
  if (d.host) S.host = d.host;
  if (d.mode) S.mode = d.mode;
  if (S.host !== hostBefore) updateHostCopy(); else updateChip();
  const media = d.media || null;
  S.media = media;
  if (media) {
    S.mediaBasePos = Number(media.posMs) || 0;
    S.mediaBaseTime = performance.now();
  }
  const artId = media ? (media.artId === undefined ? null : media.artId) : null;
  if (artId !== S.artId) {
    S.artId = artId;
    loadArt(artId);
  }
  renderHomeNP();
  renderHomeSys();
  renderMusicState();
  renderSystem();
  if (S.page === 'system' && !document.hidden && d.pc) {
    const gpu = d.pc.gpu || (Array.isArray(d.pc.gpus) ? d.pc.gpus[0] : null);
    const ramPct = pctOf(d.pc.ramUsedGb, d.pc.ramTotalGb);
    if (!S.history.length) S.historyStart = Date.now();
    S.history.push({
      cpu: typeof d.pc.cpu === 'number' ? d.pc.cpu : 0,
      gpu: gpu && typeof gpu.util === 'number' ? gpu.util : 0,
      ram: ramPct === null ? 0 : ramPct,
    });
    if (S.history.length > 60) S.history.shift();
    drawHistory();
  }
  computeMood();
}

async function pollHealth() {
  const hostBefore = S.host;
  try {
    const d = await getJSON('/api/health');
    if (d && d.ok && d.mode === 'local') {
      S.mode = d.mode || 'local';
      if (typeof d.host === 'string' && d.host) S.host = d.host;
      S.failures = 0;
      S.online = true;
    } else {
      S.online = false;
    }
  } catch (e) {
    S.online = false;
  }
  if (S.host !== hostBefore) updateHostCopy(); else updateChip();
}

function startHealthPoll() {
  const tick = () => {
    if (document.hidden) return;
    pollHealth();
  };
  tick();
  setInterval(tick, 10000);
}

async function pollState() {
  try {
    const d = await getJSON('/api/state');
    if (!d || d.ok === false) throw new Error((d && d.error) || 'server unreachable');
    markSuccess();
    handleState(d);
  } catch (e) {
    S.stateFailed = true;
    markFailure();
    if (!S.state) {
      renderHomeNP();
      renderHomeSys();
      renderMusicState();
      renderSystem();
    }
    computeMood();
  }
  try { checkBarks(); } catch (e) { /* ignore */ }
}

async function pollWork() {
  try {
    const d = await getJSON('/api/work');
    S.work = d;
    if (d && d.ok === false) markFailure();
    else markSuccess();
  } catch (e) {
    markFailure();
    if (!S.work) S.work = { ok: false, sessions: [], hermes: null, error: 'unreachable' };
  }
  renderHomeFleet();
  renderFleet();
  computeMood();
  try { checkBarks(); } catch (e) { /* ignore */ }
}

const TASKS_BOARD_KEY = 'inkwell.tasks.board';
let tasksPollSeq = 0;

function storedTaskBoard() {
  try {
    const v = localStorage.getItem(TASKS_BOARD_KEY);
    return v && v.trim() ? v.trim() : null;
  } catch (e) { return null; }
}

function saveTaskBoard(slug) {
  try {
    if (slug) localStorage.setItem(TASKS_BOARD_KEY, slug);
    else localStorage.removeItem(TASKS_BOARD_KEY);
  } catch (e) { /* storage unavailable */ }
}

async function pollTasks(force) {
  const seq = ++tasksPollSeq;
  let boardsInfo = null;
  try {
    const b = await getJSON('/api/boards');
    if (b && b.ok !== false && Array.isArray(b.boards)) boardsInfo = b;
  } catch (e) { /* old server or offline — keep last */ }
  if (seq !== tasksPollSeq) return;
  if (boardsInfo) {
    const boards = boardsInfo.boards.filter((x) => x && typeof x.slug === 'string' && x.slug);
    const active = (typeof boardsInfo.active === 'string' && boardsInfo.active) || (boards[0] && boards[0].slug) || 'default';
    const slugs = boards.map((x) => x.slug);
    const stored = storedTaskBoard();
    let sel = S.tasksBoard || stored;
    if (!sel || (slugs.length && slugs.indexOf(sel) === -1)) {
      if (stored && slugs.length && slugs.indexOf(stored) === -1) saveTaskBoard(null);
      sel = active;
    }
    S.tasksBoard = sel;
    S.boards = { active: active, boards: boards };
  }
  const selected = S.tasksBoard || (S.boards && S.boards.active) || '';
  try {
    const url = selected ? '/api/tasks?board=' + encodeURIComponent(selected) : '/api/tasks';
    const d = await getJSON(url);
    if (seq !== tasksPollSeq) return;
    if (d && typeof d === 'object') {
      if (typeof d.board !== 'string' || !d.board) d.board = selected || '';
      S.tasks = d;
      renderFleet(!!force);
    }
  } catch (e) { /* keep last */ }
}

/* ------------------------------------------------------------------ */
/* fleet page                                                          */
/* ------------------------------------------------------------------ */
function renderFleet(force) {
  const grid = $('#fleet-grid');
  if (!grid) return;
  const activeEl = document.activeElement;
  const restoreFocusId = activeEl && activeEl.id && grid.contains(activeEl) ? activeEl.id : null;
  if (!force && restoreFocusId === 'tasks-board') return; // never yank the open board picker
  const prevScroll = captureScroll(grid);
  clear(grid);
  const w = S.work;
  if (!w || w.ok === false || !w.hermes) {
    const card = h('article', 'card s12');
    card.appendChild(h('div', 'muted', 'Hermes fleet unreachable'));
    grid.appendChild(card);
    return;
  }

  const hermesOffline = w.hermes.online === false;
  const agents = Array.isArray(w.hermes.agents) ? w.hermes.agents : [];
  if (hermesOffline) {
    const note = h('article', 'card s12 fleet-offline');
    note.appendChild(h('div', 'fleet-offline-msg', "Hermes not detected on this PC — install Hermes Agent to see the fleet."));
    grid.appendChild(note);
  } else {
    const agentGrid = h('div', 's12 fleet-agents panel-scroll');
    agentGrid.dataset.scrollKey = 'fleet-agents';
    agentGrid.setAttribute('aria-label', 'Fleet agents');
    wireScrollCue(agentGrid);
    agents.forEach((a) => {
      const rawStatus = a.status || 'offline';
      const status = rawStatus === 'online' ? 'idle' : rawStatus;
      const card = h('article', 'card agent-card' + (status === 'busy' ? ' busy' : ''));
      const head = h('div', 'agent-head');
      head.appendChild(h('span', 'statusdot ' + rawStatus));
      head.appendChild(h('span', 'agent-name', a.name || 'agent'));
      const pill = h('span', 'status-pill ' + status, STATUS_LABEL[rawStatus] || status);
      pill.title = rawStatus;
      head.appendChild(pill);
      card.appendChild(head);
      const modelText = a.model || 'No model';
      const modelEl = h('div', 'agent-model' + (a.model ? '' : ' dim'), modelText);
      modelEl.title = modelText;
      card.appendChild(modelEl);
      const stats = h('div', 'agent-stats');
      const add = (k, v, muted, tip) => {
        const cell = h('div');
        cell.appendChild(h('span', null, k));
        const b = h('b', muted ? 'na' : null, v);
        b.title = tip || String(v);
        cell.appendChild(b);
        stats.appendChild(cell);
      };
      add('Tokens', compact(a.tokens));
      add('Cost', typeof a.cost === 'number' ? '$' + a.cost.toFixed(2) : '—');
      add('Sessions', typeof a.sessions === 'number' ? a.sessions.toLocaleString('en-US') : '—');
      const hasActive = typeof a.lastActive === 'number' && isFinite(a.lastActive);
      add('Last seen', hasActive ? relTime(a.lastActive) : 'never', !hasActive, hasActive ? undefined : 'never active');
      card.appendChild(stats);
      agentGrid.appendChild(card);
    });
    if (agents.length) grid.appendChild(agentGrid);
  }

  // sessions
  const sessCard = h('article', 'card s7');
  sessCard.appendChild(h('div', 'label', 'Live sessions'));
  const sessBody = h('div', 'panel-scroll sess-scroll');
  sessBody.dataset.scrollKey = 'fleet-sessions';
  sessBody.setAttribute('aria-label', 'Live sessions');
  sessCard.appendChild(sessBody);
  const sessions = Array.isArray(w.sessions) ? w.sessions.slice() : [];
  sessions.sort((a, b) => {
    const ab = a && a.status === 'busy' ? 1 : 0;
    const bb = b && b.status === 'busy' ? 1 : 0;
    if (bb !== ab) return bb - ab;
    return ((b && b.heartbeat) || 0) - ((a && a.heartbeat) || 0);
  });
  if (!sessions.length) {
    sessBody.appendChild(h('div', 'dim small', 'No live sessions'));
  } else {
    const shown = sessions.slice(0, 12);
    shown.forEach((s) => {
      const row = h('div', 'list-row');
      const main = h('div', 'main');
      main.appendChild(h('div', 't1', s.project || s.name || s.id || 'session'));
      const sub = [];
      if (s.model) sub.push(s.model);
      sub.push('active ' + relTime(s.heartbeat));
      main.appendChild(h('div', 't2', sub.join(' · ')));
      row.appendChild(main);
      const right = h('div', 'right');
      const rawS = s.status || 'idle';
      const chip = h('span', 'chip ' + (rawS === 'busy' ? 'busy' : 'idle'), STATUS_LABEL[rawS] || rawS);
      right.appendChild(chip);
      right.appendChild(h('div', 'small dim', compact(s.totalTokens) + ' tokens'));
      row.appendChild(right);
      sessBody.appendChild(row);
    });
    if (sessions.length > shown.length) {
      sessBody.appendChild(h('div', 'more-line', '+' + (sessions.length - shown.length) + ' more'));
    }
  }
  grid.appendChild(sessCard);

  // tasks
  const taskCard = h('article', 'card s5');
  const taskHead = h('div', 'card-head task-head');
  taskHead.appendChild(h('div', 'label', 'Tasks'));
  const boardResp = S.tasks && typeof S.tasks.board === 'string' ? S.tasks.board : '';
  const boardList = S.boards && Array.isArray(S.boards.boards)
    ? S.boards.boards.filter((b) => b && typeof b.slug === 'string' && b.slug)
    : [];
  const selectedBoard = S.tasksBoard || boardResp || '';
  if (boardList.length || selectedBoard) {
    const tools = h('div', 'task-board-tools');
    const boardMeta = boardList.find((b) => b.slug === selectedBoard);
    const boardLabel = (boardMeta && boardMeta.name) ? boardMeta.name : selectedBoard;
    if (selectedBoard && boardList.length <= 1) tools.appendChild(h('span', 'task-board-name dim small', 'Board · ' + boardLabel));
    if (boardList.length > 1) {
      const pick = h('span', 'task-board-pick');
      const sel = document.createElement('select');
      sel.id = 'tasks-board';
      sel.className = 'task-board-select';
      sel.setAttribute('aria-label', 'Kanban board');
      boardList.forEach((b) => {
        const opt = document.createElement('option');
        opt.value = b.slug;
        opt.textContent = b.name || b.slug;
        if (b.slug === selectedBoard) opt.selected = true;
        sel.appendChild(opt);
      });
      if (selectedBoard) sel.value = selectedBoard;
      sel.addEventListener('change', () => {
        const slug = sel.value;
        S.tasksBoard = slug;
        saveTaskBoard(slug);
        pollTasks(true);
      });
      sel.addEventListener('blur', () => {
        setTimeout(() => {
          if (!document.activeElement || document.activeElement.id !== 'tasks-board') renderFleet(true);
        }, 80);
      });
      pick.appendChild(sel);
      tools.appendChild(pick);
    }
    taskHead.appendChild(tools);
  }
  taskCard.appendChild(taskHead);
  const taskBody = h('div', 'panel-scroll task-scroll');
  taskBody.dataset.scrollKey = 'tasks';
  taskBody.setAttribute('aria-label', 'Tasks');
  taskCard.appendChild(taskBody);
  const tasks = S.tasks && Array.isArray(S.tasks.tasks) ? S.tasks.tasks : [];
  const taskErr = S.tasks && typeof S.tasks.error === 'string' && S.tasks.error ? S.tasks.error : '';
  if (!tasks.length) {
    taskBody.appendChild(h('div', 'dim small', taskErr ? 'Board unavailable — pick another board' : 'Board is clear'));
  } else {
    const groups = { running: [], ready: [], todo: [], blocked: [], review: [], scheduled: [], triage: [] };
    tasks.forEach((t) => {
      const st = t && t.status;
      if (groups[st]) groups[st].push(t);
      else groups.todo.push(t);
    });
    const order = ['running', 'ready', 'todo', 'blocked', 'review', 'scheduled', 'triage'];
    order.forEach((g) => {
      if (!groups[g].length) return;
      taskBody.appendChild(h('div', 'task-group-title', TASK_STATUS[g] + ' · ' + groups[g].length));
      groups[g].forEach((t) => {
        const row = h('div', 'task-row');
        row.appendChild(h('div', 'task-title', t.title || '(untitled)'));
        const meta = h('div', 'task-meta');
        if (t.assignee) meta.appendChild(h('span', 'chip assignee', t.assignee));
        meta.appendChild(h('span', null, 'created ' + relTime(t.created_at)));
        row.appendChild(meta);
        taskBody.appendChild(row);
      });
    });
  }
  grid.appendChild(taskCard);
  applyScroll(grid, prevScroll);
  if (restoreFocusId) {
    const el = document.getElementById(restoreFocusId);
    if (el && typeof el.focus === 'function') {
      try { el.focus({ preventScroll: true }); } catch (e) { try { el.focus(); } catch (e2) { /* ignore */ } }
    }
  }
}

/* ------------------------------------------------------------------ */
/* system page                                                         */
/* ------------------------------------------------------------------ */
function kvRow(k) {
  const row = h('div', 'kv');
  row.appendChild(h('span', 'k', k));
  const v = h('span', 'v', '—');
  row.appendChild(v);
  return { row, v };
}

function buildSystem() {
  const grid = $('#system-grid');
  if (!grid) return;
  clear(grid);

  const sysLegend = mkBarLegend();
  const sysLegendRow = h('div', 's12 sys-legend-head');
  sysLegendRow.appendChild(h('div', 'label', 'System'));
  sysLegendRow.appendChild(sysLegend);
  grid.appendChild(sysLegendRow);

  // CPU
  const cpuCard = h('article', 'card s4');
  cpuCard.appendChild(h('div', 'label', 'CPU'));
  const cpuPctWrap = h('div', 'big-pct');
  const cpuPct = h('span', null, '—');
  cpuPctWrap.appendChild(cpuPct);
  cpuPctWrap.appendChild(h('small', null, '%'));
  cpuCard.appendChild(cpuPctWrap);
  const cpuBar = h('div', 'bar ok');
  const cpuFill = h('i');
  cpuBar.appendChild(cpuFill);
  cpuCard.appendChild(cpuBar);
  const cpuName = h('div', 'sub-name', '—');
  cpuCard.appendChild(cpuName);
  const cpuTemp = kvRow('Temp');
  cpuCard.appendChild(cpuTemp.row);
  grid.appendChild(cpuCard);

  // GPU
  const gpuCard = h('article', 'card s4');
  gpuCard.appendChild(h('div', 'label', 'GPU'));
  const gpuPctWrap = h('div', 'big-pct');
  const gpuPct = h('span', null, '—');
  gpuPctWrap.appendChild(gpuPct);
  gpuPctWrap.appendChild(h('small', null, '%'));
  gpuCard.appendChild(gpuPctWrap);
  const gpuBar = h('div', 'bar ok');
  const gpuFill = h('i');
  gpuBar.appendChild(gpuFill);
  gpuCard.appendChild(gpuBar);
  const gpuName = h('div', 'sub-name', '—');
  gpuCard.appendChild(gpuName);
  const gpuTemp = kvRow('Temp');
  const gpuPower = kvRow('Power');
  const gpuVram = kvRow('VRAM');
  const gpuFan = kvRow('Fan');
  const gpuKv = h('div', 'kv-grid');
  gpuKv.appendChild(gpuTemp.row);
  gpuKv.appendChild(gpuPower.row);
  gpuKv.appendChild(gpuVram.row);
  gpuKv.appendChild(gpuFan.row);
  gpuCard.appendChild(gpuKv);
  grid.appendChild(gpuCard);

  // RAM
  const ramCard = h('article', 'card s4');
  ramCard.appendChild(h('div', 'label', 'RAM'));
  const ramPctWrap = h('div', 'big-pct');
  const ramPct = h('span', null, '—');
  ramPctWrap.appendChild(ramPct);
  ramPctWrap.appendChild(h('small', null, '%'));
  ramCard.appendChild(ramPctWrap);
  const ramBar = h('div', 'bar ok');
  const ramFill = h('i');
  ramBar.appendChild(ramFill);
  ramCard.appendChild(ramBar);
  const ramUsed = kvRow('Used');
  ramCard.appendChild(ramUsed.row);
  grid.appendChild(ramCard);

  // Disks
  const disksCard = h('article', 'card s4');
  disksCard.appendChild(h('div', 'label', 'Disks'));
  const disksBox = h('div', 'panel-scroll disks-scroll');
  disksBox.setAttribute('aria-label', 'Disks');
  wireScrollCue(disksBox);
  disksCard.appendChild(disksBox);
  grid.appendChild(disksCard);

  // Network
  const netCard = h('article', 'card s4');
  netCard.appendChild(h('div', 'label', 'Network'));
  const netDown = kvRow('Down');
  const netUp = kvRow('Up');
  const netPing = kvRow('Ping');
  netCard.appendChild(netDown.row);
  netCard.appendChild(netUp.row);
  netCard.appendChild(netPing.row);
  grid.appendChild(netCard);

  // Uptime
  const upCard = h('article', 'card s4');
  upCard.appendChild(h('div', 'label', 'Uptime'));
  const upVal = h('div', 'uptime-val', '—');
  upCard.appendChild(upVal);
  const upSince = kvRow('Since');
  upCard.appendChild(upSince.row);
  grid.appendChild(upCard);

  // History chart
  const histCard = h('article', 'card s12');
  histCard.appendChild(h('div', 'label', 'History · last minute'));
  const chartWrap = h('div', 'chart-wrap');
  const canvas = document.createElement('canvas');
  chartWrap.appendChild(canvas);
  histCard.appendChild(chartWrap);
  const legend = h('div', 'legend');
  const mkLegend = (cls, text) => {
    const sp = h('span');
    sp.appendChild(h('i', cls));
    sp.appendChild(document.createTextNode(text));
    return sp;
  };
  legend.appendChild(mkLegend('cpu', 'CPU'));
  legend.appendChild(mkLegend('gpu', 'GPU'));
  legend.appendChild(mkLegend('ram', 'RAM'));
  histCard.appendChild(legend);
  grid.appendChild(histCard);

  refs.sys = {
    cpuPct, cpuFill, cpuBar, cpuName, cpuTemp,
    gpuPct, gpuFill, gpuBar, gpuName, gpuTemp, gpuPower, gpuVram, gpuFan,
    ramPct, ramFill, ramBar, ramUsed,
    disksBox, netDown, netUp, netPing, upVal, upSince,
    canvas,
  };
  renderSystem();
  drawHistory();
}

function renderSystem() {
  const r = refs.sys;
  if (!r) return;
  const st = S.state;
  const pc = st && st.pc ? st.pc : null;
  if (!pc) {
    r.cpuPct.textContent = '—'; r.cpuFill.style.width = '0%'; r.cpuBar.className = 'bar ok';
    r.cpuName.textContent = S.stateFailed ? "Offline — can't reach the Inkwell server" : 'Waiting for data…';
    r.cpuTemp.v.textContent = '—';
    r.gpuPct.textContent = '—'; r.gpuFill.style.width = '0%'; r.gpuBar.className = 'bar ok';
    r.gpuName.textContent = '—';
    r.gpuTemp.v.textContent = '—'; r.gpuPower.v.textContent = '—';
    r.gpuVram.v.textContent = '—'; r.gpuFan.v.textContent = '—';
    r.ramPct.textContent = '—'; r.ramFill.style.width = '0%'; r.ramBar.className = 'bar ok';
    r.ramUsed.v.textContent = '—';
    clear(r.disksBox);
    r.disksBox.appendChild(h('div', 'dim small', S.stateFailed ? "Offline — can't reach the Inkwell server" : 'Waiting for data…'));
    r.netDown.v.textContent = '—';
    r.netUp.v.textContent = '—';
    r.netPing.v.textContent = '—';
    r.upVal.textContent = '—';
    r.upSince.v.textContent = '—';
    return;
  }

  // CPU
  const cpu = typeof pc.cpu === 'number' ? pc.cpu : null;
  const cpuPct = cpu === null ? null : Math.max(0, Math.min(100, cpu));
  r.cpuPct.textContent = cpu === null ? '—' : String(Math.round(cpu));
  r.cpuFill.style.width = cpuPct === null ? '0%' : cpuPct + '%';
  r.cpuBar.className = 'bar ' + pctClass(cpuPct);
  r.cpuName.textContent = pc.cpuName || 'CPU';
  r.cpuTemp.v.textContent = typeof pc.cpuTemp === 'number' ? Math.round(pc.cpuTemp) + '°C' : '—';

  // GPU
  const gpu = pc.gpu || (Array.isArray(pc.gpus) ? pc.gpus[0] : null);
  if (gpu) {
    const util = typeof gpu.util === 'number' ? gpu.util : null;
    const utilPct = util === null ? null : Math.max(0, Math.min(100, util));
    r.gpuPct.textContent = util === null ? '—' : String(Math.round(util));
    r.gpuFill.style.width = utilPct === null ? '0%' : utilPct + '%';
    r.gpuBar.className = 'bar ' + pctClass(utilPct);
    r.gpuName.textContent = gpu.name || 'GPU';
    r.gpuTemp.v.textContent = typeof gpu.temp === 'number' ? Math.round(gpu.temp) + '°C' : '—';
    r.gpuPower.v.textContent = (typeof gpu.power === 'number' ? Math.round(gpu.power) : '—') + ' / ' + (typeof gpu.powerLimit === 'number' ? Math.round(gpu.powerLimit) : '—') + ' W';
    r.gpuVram.v.textContent = (typeof gpu.vramUsed === 'number' ? gpu.vramUsed.toFixed(1) : '—') + ' / ' + (typeof gpu.vramTotal === 'number' ? gpu.vramTotal.toFixed(1) : '—') + ' GB';
    r.gpuFan.v.textContent = typeof gpu.fan === 'number' ? Math.round(gpu.fan) + '%' : '—';
  } else {
    r.gpuPct.textContent = '—'; r.gpuFill.style.width = '0%'; r.gpuBar.className = 'bar ok';
    r.gpuName.textContent = 'No GPU data';
    r.gpuTemp.v.textContent = '—'; r.gpuPower.v.textContent = '—';
    r.gpuVram.v.textContent = '—'; r.gpuFan.v.textContent = '—';
  }

  // RAM
  const ramPct = pctOf(pc.ramUsedGb, pc.ramTotalGb);
  r.ramPct.textContent = ramPct === null ? '—' : String(Math.round(ramPct));
  r.ramFill.style.width = ramPct === null ? '0%' : ramPct + '%';
  r.ramBar.className = 'bar ' + pctClass(ramPct);
  r.ramUsed.v.textContent = (typeof pc.ramUsedGb === 'number' ? pc.ramUsedGb.toFixed(1) : '—') + ' / ' + (typeof pc.ramTotalGb === 'number' ? pc.ramTotalGb.toFixed(1) : '—') + ' GB';

  // Disks
  refillScroll(r.disksBox, () => {
    const disks = Array.isArray(pc.disks) ? pc.disks : [];
    if (!disks.length) {
      r.disksBox.appendChild(h('div', 'dim small', 'No disk data'));
      return;
    }
    disks.forEach((d) => {
      const pct = pctOf(d.usedGb, d.totalGb);
      const wrap = h('div', 'disk-row');
      const top = h('div', 'disk-top');
      top.appendChild(h('span', 'dn', d.name || '?'));
      top.appendChild(h('span', null,
        (typeof d.usedGb === 'number' ? Math.round(d.usedGb) : '—') + ' / ' +
        (typeof d.totalGb === 'number' ? Math.round(d.totalGb) : '—') + ' GB · ' +
        (pct === null ? '—' : Math.round(pct) + '%')));
      wrap.appendChild(top);
      const bar = h('div', 'bar ' + pctClass(pct));
      const fill = h('i');
      fill.style.width = pct === null ? '0%' : pct + '%';
      bar.appendChild(fill);
      wrap.appendChild(bar);
      r.disksBox.appendChild(wrap);
    });
  });

  // Network
  r.netDown.v.textContent = fmtBytesRate(pc.netDownBps);
  r.netUp.v.textContent = fmtBytesRate(pc.netUpBps);
  const ping = st.ping && typeof st.ping.ms === 'number' ? st.ping.ms : null;
  r.netPing.v.textContent = ping === null ? '—' : Math.round(ping) + ' ms';

  // Uptime
  r.upVal.textContent = fmtUptime(pc.uptimeSec);
  if (typeof pc.uptimeSec === 'number' && isFinite(pc.uptimeSec)) {
    const boot = new Date(Date.now() - Math.max(0, pc.uptimeSec) * 1000);
    r.upSince.v.textContent = boot.toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
  } else {
    r.upSince.v.textContent = '—';
  }
}

function drawHistory() {
  const r = refs.sys;
  if (!r || !r.canvas) return;
  const canvas = r.canvas;
  const rect = canvas.getBoundingClientRect();
  if (rect.width < 10 || rect.height < 10) return;
  const dpr = window.devicePixelRatio || 1;
  const pw = Math.round(rect.width * dpr);
  const ph = Math.round(rect.height * dpr);
  if (canvas.width !== pw) canvas.width = pw;
  if (canvas.height !== ph) canvas.height = ph;
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  const w = rect.width;
  const h = rect.height;
  ctx.clearRect(0, 0, w, h);

  const padL = 36;
  const padR = 6;
  const padT = 8;
  const padB = 6;
  const plotW = Math.max(10, w - padL - padR);
  const plotH = Math.max(10, h - padT - padB);
  const yFor = (v) => padT + (1 - v / 100) * plotH;

  // resolve theme tokens to concrete colours (Canvas2D rejects var())
  const rootCs = getComputedStyle(document.documentElement);
  const tok = (name, fb) => {
    const val = rootCs.getPropertyValue(name);
    return (val && val.trim()) || fb;
  };
  const colMuted = tok('--muted', '#b7a498');
  const colInk = tok('--ink', '#f7ece2');
  const colTeal = tok('--teal', '#58d6c4');
  const colCoral = tok('--coral', '#ff9b7e');
  const colAmber = tok('--amber', '#ffb347');
  const colEdgeRgb = tok('--edge-rgb', '255, 226, 200');

  // gridlines at 0 / 25 / 50 / 75 / 100 with y-axis labels
  [0, 25, 50, 75, 100].forEach((v) => {
    const y = Math.round(yFor(v)) + 0.5;
    ctx.strokeStyle = 'rgba(' + colEdgeRgb + (v === 50 ? ',.22)' : ',.13)');
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(padL, y);
    ctx.lineTo(w - padR, y);
    ctx.stroke();
  });
  ctx.fillStyle = colMuted;
  ctx.font = '600 12px ui-rounded, "Segoe UI", Roboto, system-ui, sans-serif';
  ctx.textAlign = 'left';
  ctx.textBaseline = 'middle';
  ctx.fillText('100%', 0, yFor(100));
  ctx.fillText('50%', 0, yFor(50));
  ctx.fillText('0%', 0, yFor(0));

  const data = S.history;
  if (data.length < 4) {
    const secs = Math.max(0, Math.floor((Date.now() - (S.historyStart || Date.now())) / 1000));
    ctx.fillStyle = colInk;
    ctx.font = '600 13px ui-rounded, "Segoe UI", Roboto, system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('collecting… ' + secs + 's', padL + plotW / 2, padT + plotH / 2);
    return;
  }
  const maxPoints = 60;
  const stepX = data.length > 1 ? plotW / (maxPoints - 1) : 0;
  const startX = padL + plotW - stepX * (data.length - 1);
  const series = [
    { key: 'cpu', color: colTeal },
    { key: 'gpu', color: colCoral },
    { key: 'ram', color: colAmber },
  ];
  series.forEach((s) => {
    ctx.strokeStyle = s.color;
    ctx.lineWidth = 2;
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';
    ctx.beginPath();
    data.forEach((pt, i) => {
      const x = startX + i * stepX;
      const v = Math.max(0, Math.min(100, Number(pt[s.key]) || 0));
      const y = yFor(v);
      if (i === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.stroke();
  });
}

/* ------------------------------------------------------------------ */
/* calendar page                                                       */
/* ------------------------------------------------------------------ */
function mergeHolidays(list) {
  if (!Array.isArray(list)) return;
  if (!S.holMap) S.holMap = {};
  list.forEach((h) => {
    if (!h || typeof h.observed !== 'string' || typeof h.name !== 'string') return;
    S.holMap[h.observed] = h;
  });
}

function calEventsMap() {
  const map = {};
  const cal = S.calendar;
  if (!cal) return map;
  const add = (ev, source) => {
    if (!ev || typeof ev.date !== 'string' || typeof ev.title !== 'string') return;
    if (!map[ev.date]) map[ev.date] = [];
    map[ev.date].push({
      date: ev.date,
      title: ev.title,
      time: typeof ev.time === 'string' && ev.time ? ev.time : null,
      local: source === 'local',
      source: source || 'local',
    });
  };
  (Array.isArray(cal.local) ? cal.local : []).forEach((ev) => {
    if (ev && typeof ev.date === 'string' && typeof ev.title === 'string') {
      add({ date: ev.date, title: ev.title, time: ev.time }, 'local');
    }
  });
  (Array.isArray(cal.google) ? cal.google : []).forEach((ev) => {
    add(ev, 'google');
  });
  return map;
}

function fmtEventDate(dateStr) {
  const d = new Date(dateStr + 'T12:00:00');
  if (isNaN(d.getTime())) return dateStr;
  return d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
}

function fmtTime12(t) {
  if (typeof t !== 'string') return '';
  const m = /^(\d{1,2}):(\d{2})$/.exec(t);
  if (!m) return t;
  let h = Number(m[1]);
  const ampm = h >= 12 ? 'PM' : 'AM';
  h = h % 12;
  if (h === 0) h = 12;
  return h + ':' + m[2] + ' ' + ampm;
}

function localDateTimeMs(dateStr, timeStr) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(dateStr || '');
  if (!m) return null;
  let hh = 0;
  let mm = 0;
  const tm = /^(\d{1,2}):(\d{2})$/.exec(timeStr || '');
  if (tm) { hh = Number(tm[1]); mm = Number(tm[2]); }
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]), hh, mm, 0, 0);
  const t = d.getTime();
  return isNaN(t) ? null : t;
}

function parseIsoMs(s) {
  if (typeof s !== 'string' || !s) return null;
  const t = Date.parse(s);
  return isNaN(t) ? null : t;
}

function calUpcoming() {
  const cal = S.calendar || {};
  const now = new Date();
  const nowMs = now.getTime();
  const todayKey = dateKey(now);
  const items = [];
  const push = (ev, source) => {
    if (!ev || typeof ev.date !== 'string' || typeof ev.title !== 'string') return;
    if (ev.date < todayKey) return;
    const tm = typeof ev.time === 'string' && /^\d{1,2}:\d{2}$/.test(ev.time) ? ev.time : null;
    let startMs = null;
    let endMs = null;
    let allDay = ev.allDay === true;
    if (source === 'google') {
      const iso = typeof ev.start === 'string' && ev.start.indexOf('T') !== -1 ? ev.start : null;
      if (iso) {
        startMs = parseIsoMs(iso);
        allDay = false;
      }
      if (startMs === null) startMs = localDateTimeMs(ev.date, tm);
      const endIso = typeof ev.end === 'string' && ev.end.indexOf('T') !== -1 ? ev.end : null;
      if (endIso) endMs = parseIsoMs(endIso);
      else if (typeof ev.end === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(ev.end)) endMs = localDateTimeMs(ev.end, null);
    } else {
      startMs = localDateTimeMs(ev.date, tm);
      if (!tm) allDay = false;
    }
    if (startMs === null) return;
    if (endMs !== null && endMs <= nowMs) return;
    items.push({ title: ev.title, date: ev.date, time: tm, allDay, startMs, endMs, source });
  };
  (Array.isArray(cal.local) ? cal.local : []).forEach((ev) => push(ev, 'local'));
  (Array.isArray(cal.google) ? cal.google : []).forEach((ev) => push(ev, 'google'));
  Object.keys(S.holMap || {}).forEach((key) => {
    const hh = S.holMap[key];
    if (!hh || key < todayKey) return;
    const t = localDateTimeMs(hh.observed, null);
    if (t === null) return;
    items.push({
      title: hh.name + (hh.shift ? ' (observed)' : ''),
      date: hh.observed,
      time: null,
      allDay: true,
      startMs: t,
      endMs: null,
      source: 'holiday',
      holiday: hh,
    });
  });
  const byStart = (a, b) => {
    if (a.startMs !== b.startMs) return a.startMs - b.startMs;
    return a.title < b.title ? -1 : a.title > b.title ? 1 : 0;
  };
  items.sort(byStart);
  const sorted = items.filter((it) => it.date >= todayKey);
  let out = sorted.slice(0, 5);
  const nextHol = sorted.find((it) => it.source === 'holiday');
  if (nextHol && out.indexOf(nextHol) === -1) {
    out = out.slice(0, 4).concat([nextHol]);
    out.sort(byStart);
  }
  return out;
}

function calGoogleChipState() {
  const calGs = (S.calendar && typeof S.calendar === 'object' && S.calendar.googleStatus && typeof S.calendar.googleStatus === 'object') ? S.calendar.googleStatus : null;
  const st = (S.googleStatus && typeof S.googleStatus === 'object') ? S.googleStatus : null;
  if (!calGs && !st) return { state: 'loading', text: 'Google Calendar · checking…' };
  const err = (calGs && typeof calGs.error === 'string' && calGs.error) || (st && typeof st.error === 'string' && st.error) || '';
  if ((st && st.needsReconnect) || err === 'needs_reconnect') {
    return { state: 'warn', text: 'Google Calendar · reconnect needed in Settings' };
  }
  if (err) {
    const short = (err === 'timeout' || err === 'network error') ? "can't reach Google" : 'error — see Settings';
    return { state: 'warn', text: 'Google Calendar · ' + short };
  }
  const connected = !!((calGs && calGs.connected) || (st && st.connected));
  if (connected) {
    const account = (calGs && typeof calGs.account === 'string' && calGs.account) || (st && typeof st.account === 'string' && st.account) || 'connected';
    let text = 'Google Calendar · ' + account;
    const evs = (S.calendar && Array.isArray(S.calendar.google)) ? S.calendar.google.length : 0;
    if (evs > 0) text += ' · ' + evs + (evs === 1 ? ' event' : ' events');
    return { state: 'connected', text };
  }
  if (st && st.configured === false) {
    return { state: 'muted', text: 'Google Calendar · not configured' };
  }
  return { state: 'warn', text: 'Google Calendar · not connected — connect in Settings' };
}

function renderCalGoogleStatus() {
  const chip = $('#cal-gstatus');
  const txt = $('#cal-gstatus-text');
  if (!chip || !txt) return;
  const m = calGoogleChipState();
  chip.dataset.state = m.state;
  if (txt.textContent !== m.text) txt.textContent = m.text;
}

/* ---- v1.15.0: scrollable panels ---- */
const scrollCueRO = (typeof ResizeObserver === 'function')
  ? new ResizeObserver((ents) => { ents.forEach((e) => syncScrollCue(e.target)); })
  : null;

function syncScrollCue(el) {
  if (!el) return;
  const max = el.scrollHeight - el.clientHeight;
  const scrollable = max > 1;
  const atTop = el.scrollTop <= 1;
  const atBot = el.scrollTop >= max - 1;
  el.classList.toggle('is-scrollable', scrollable);
  el.classList.toggle('fade-top', scrollable && !atTop);
  el.classList.toggle('fade-bot', scrollable && !atBot);
}

function wireScrollCue(el, opts) {
  if (!el) return;
  el.classList.add('panel-scroll');
  if (opts && opts.focus === false) {
    el.dataset.scrollNoFocus = '1';
    el.removeAttribute('tabindex');
  } else if (!el.dataset.scrollNoFocus) {
    if (!el.hasAttribute('tabindex')) el.tabIndex = 0;
  }
  if (!el.dataset.scrollWired) {
    el.dataset.scrollWired = '1';
    el.addEventListener('scroll', () => syncScrollCue(el), { passive: true });
    if (scrollCueRO) scrollCueRO.observe(el);
  }
  syncScrollCue(el);
}

function refillScroll(el, build) {
  if (!el) { build(); return; }
  const top = el.scrollTop;
  clear(el);
  build();
  el.scrollTop = top;
  wireScrollCue(el);
}

function captureScroll(root) {
  const out = {};
  if (!root) return out;
  root.querySelectorAll('[data-scroll-key]').forEach((n) => { out[n.dataset.scrollKey] = n.scrollTop; });
  return out;
}

function applyScroll(root, out) {
  if (!root || !out) return;
  root.querySelectorAll('[data-scroll-key]').forEach((n) => {
    const k = n.dataset.scrollKey;
    if (typeof out[k] === 'number' && out[k] > 0) n.scrollTop = out[k];
    wireScrollCue(n);
  });
}

function initPanelScrolls() {
  const wire = (sel, label) => {
    const el = $(sel);
    if (!el) return;
    wireScrollCue(el);
    if (label) el.setAttribute('aria-label', label);
  };
  wire('#cal-mail', 'Inbox — newest 15 emails');
  wire('#cal-upcoming', 'Upcoming events');
  wire('#home-fleet', 'Hermes fleet');
  wire('#hermes-cron', 'Cron jobs');
  wire('#hermes-sessions', 'Recent sessions');
}

function renderCalendar() {
  const titleEl = $('#cal-title');
  const weekEl = $('#cal-weekdays');
  const gridEl = $('#cal-grid');
  const upEl = $('#cal-upcoming');
  if (!gridEl) return;
  renderCalGoogleStatus();
  if (!S.calView) {
    const now = new Date();
    S.calView = { y: now.getFullYear(), m: now.getMonth() };
  }
  const { y, m } = S.calView;

  if (titleEl) {
    titleEl.textContent = new Date(y, m, 1).toLocaleDateString('en-US', { month: 'long', year: 'numeric' });
  }
  clear(weekEl);
  ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].forEach((d) => weekEl.appendChild(h('div', null, d)));

  const evMap = calEventsMap();
  const today = new Date();
  const todayKey = dateKey(today);
  const first = new Date(y, m, 1);
  const offset = (first.getDay() + 6) % 7;
  const start = new Date(y, m, 1 - offset);

  clear(gridEl);
  const daysInMonth = new Date(y, m + 1, 0).getDate();
  const cellCount = Math.ceil((offset + daysInMonth) / 7) * 7;
  for (let i = 0; i < cellCount; i++) {
    const d = new Date(start.getFullYear(), start.getMonth(), start.getDate() + i);
    const key = dateKey(d);
    const cell = h('div', 'cal-cell');
    if (d.getMonth() !== m) cell.classList.add('other');
    if (key === todayKey) cell.classList.add('today');
    const num = h('div', 'cal-num', d.getDate());
    cell.appendChild(num);
    const hol = (S.holMap || {})[key];
    if (hol) {
      cell.classList.add('has-hol');
      const star = h('span', 'cal-hol-star', '★');
      star.setAttribute('aria-hidden', 'true');
      cell.appendChild(star);
      const pill = h('div', 'cal-hol');
      pill.appendChild(h('span', 'cal-hol-txt', hol.short || hol.name));
      cell.appendChild(pill);
    }
    const evs = evMap[key] || [];
    if (evs.length) {
      const ev = h('div', 'cal-ev', evs[0].title);
      cell.appendChild(ev);
      if (evs.length > 1) {
        cell.appendChild(h('div', 'dim', '+' + (evs.length - 1)));
      }
    }
    const tips = [];
    if (hol) tips.push('★ ' + hol.name + (hol.shift ? ' (observed)' : '') + ' · holiday');
    evs.forEach((e) => {
      let tip = e.title + (e.time ? ' ' + e.time : '');
      if (e.source === 'google') tip += ' · Google';
      tips.push(tip);
    });
    cell.title = tips.join(' | ');
    gridEl.appendChild(cell);
  }

  // Upcoming: local + Google events from today onward, sorted by real start, next 5
  const upTop = upEl ? upEl.scrollTop : 0;
  clear(upEl);
  const upcoming = calUpcoming();
  if (!upcoming.length) {
    const calGs = (S.calendar && typeof S.calendar === 'object' && S.calendar.googleStatus) || {};
    const connected = !!(calGs.connected || (S.googleStatus && S.googleStatus.connected));
    upEl.appendChild(h('div', 'dim small', connected ? 'No upcoming events' : 'No events yet — add some in events.json'));
  } else {
    upcoming.forEach((ev) => {
      const isHol = ev.source === 'holiday';
      const row = h('div', isHol ? 'up-row up-hol' : 'up-row');
      let dateLine = fmtEventDate(ev.date);
      if (ev.time) dateLine += ' · ' + fmtTime12(ev.time);
      else if (ev.allDay && ev.source === 'google') dateLine += ' · All day';
      const dateEl = h('div', 'up-date', dateLine);
      if (isHol) dateEl.appendChild(h('span', 'hol-tag', 'Holiday'));
      row.appendChild(dateEl);
      row.appendChild(h('div', 'up-title', isHol && ev.holiday ? ev.holiday.name : ev.title));
      if (isHol && ev.holiday && ev.holiday.shift) {
        row.appendChild(h('div', 'up-note',
          'Observed ' + fmtEventDate(ev.holiday.observed) + ' — falls on ' + fmtEventDate(ev.holiday.date)));
      }
      upEl.appendChild(row);
    });
  }
  if (upEl) { upEl.scrollTop = upTop; wireScrollCue(upEl); }
  renderMail();
}

const MAIL_ROWS = 15;

function mailRow(it) {
  const unread = it.unread === true;
  const row = h('div', 'mail-row' + (unread ? ' is-unread' : ' is-read'));
  const dot = h('span', 'mail-dot');
  if (unread) {
    dot.setAttribute('role', 'img');
    dot.setAttribute('aria-label', 'Unread');
    dot.title = 'Unread';
  } else {
    dot.setAttribute('aria-hidden', 'true');
  }
  row.appendChild(dot);
  const main = h('div', 'mail-main');
  const top = h('div', 'mail-top');
  const fromTxt = it.from || it.fromAddress || '(unknown)';
  const from = h('span', 'mail-from', fromTxt);
  from.title = fromTxt;
  top.appendChild(from);
  let ts = typeof it.ts === 'number' && it.ts > 0 ? it.ts : NaN;
  if (!isFinite(ts) && typeof it.date === 'string' && it.date) ts = Date.parse(it.date);
  top.appendChild(h('span', 'mail-when', isFinite(ts) ? relTime(ts) : ''));
  main.appendChild(top);
  const subjTxt = it.subject || it.snippet || '(no subject)';
  const subj = h('div', 'mail-subj', subjTxt);
  subj.title = subjTxt;
  main.appendChild(subj);
  row.appendChild(main);
  row.title = (it.from || '') + (it.subject ? ' — ' + it.subject : '');
  return row;
}

function renderMail() {
  const el = $('#cal-mail');
  const pill = $('#mail-count');
  if (!el) return;
  const showState = (txt, sig) => {
    if (el.dataset.mailSig === sig) { syncScrollCue(el); return; }
    el.dataset.mailSig = sig;
    clear(el);
    el.appendChild(h('div', sig === 'loading' ? 'loading' : 'dim small', txt));
    wireScrollCue(el);
  };
  const m = S.mail;
  if (!m || typeof m !== 'object') {
    if (pill) pill.textContent = '0';
    showState('Loading…', 'loading');
    return;
  }
  const unread = typeof m.unread === 'number' && isFinite(m.unread) ? m.unread : 0;
  const unreadTxt = unread > 9999 ? '9,999+' : unread.toLocaleString('en-US');
  if (pill) {
    pill.textContent = unreadTxt;
    pill.title = unread.toLocaleString('en-US') + ' unread';
  }
  const items = (Array.isArray(m.items) ? m.items : [])
    .filter((it) => it && typeof it === 'object')
    .slice(0, MAIL_ROWS);
  if (!m.connected) { showState('Connect Google in Settings to see mail', 'disconnected'); return; }
  if (m.error && !items.length) { showState(googleErrText(m.error), 'err:' + m.error); return; }
  if (!items.length) { showState('No mail in your inbox', 'empty'); return; }
  // Same ids + flags + text => keep the DOM (and the scroll position) untouched.
  const sig = items.map((it) => [
    it.id, it.unread ? 1 : 0, it.from || '', it.subject || '', it.snippet || '', it.ts || '',
  ].join('\u0001')).join('\u0002');
  if (el.dataset.mailSig === sig && el.childElementCount) { syncScrollCue(el); return; }
  el.dataset.mailSig = sig;
  const prevTop = el.scrollTop;
  clear(el);
  const frag = document.createDocumentFragment();
  items.forEach((it) => frag.appendChild(mailRow(it)));
  el.appendChild(frag);
  el.scrollTop = prevTop;
  wireScrollCue(el);
}

async function pollCalendar(year) {
  try {
    const d = await getJSON('/api/calendar' + (year ? '?year=' + encodeURIComponent(year) : ''));
    if (d && typeof d === 'object') {
      S.calendar = d;
      mergeHolidays(d.holidays);
      renderCalendar();
    }
  } catch (e) { /* keep last */ }
}

async function pollMail() {
  try {
    const d = await getJSON('/api/mail');
    if (d && typeof d === 'object') {
      S.mail = d;
      renderMail();
    }
  } catch (e) { /* keep last */ }
}

/* ------------------------------------------------------------------ */
/* hermes tab: chat + dashboard launcher + sessions + cron             */
/* ------------------------------------------------------------------ */
const CHAT_PIN_KEY = 'inkwell.chat.pin';
const CHAT_LOG_KEY = 'inkwell.chat.log';
let chatPinDigits = '';
let chatPinSubmitting = false;

function getStoredChatPin() {
  try { return localStorage.getItem(CHAT_PIN_KEY) || ''; } catch (e) { return ''; }
}

function fmtHM(t) {
  const d = new Date(typeof t === 'number' && isFinite(t) ? t : Date.now());
  return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0');
}

function scrollChatBottom() {
  const log = $('#chat-log');
  if (log) log.scrollTop = log.scrollHeight;
}

function addBubble(role, text, t, animate) {
  const log = $('#chat-log');
  if (!log) return null;
  const bubble = h('div', 'bubble ' + (role === 'user' ? 'user' : 'hermes') + (animate === false ? ' no-anim' : ''));
  const body = h('div', 'bubble-text', text);
  const time = h('div', 'bubble-time', fmtHM(t));
  bubble.appendChild(body);
  bubble.appendChild(time);
  log.appendChild(bubble);
  scrollChatBottom();
  return bubble;
}

function chatDisabled() {
  return !!(S.chat && S.chat.status && S.chat.status.enabled === false);
}

function applyChatAvailability() {
  const disabled = chatDisabled();
  const card = $('#chat-card');
  if (card) card.classList.toggle('chat-disabled', disabled);
  const input = $('#chat-input');
  const send = $('#chat-send');
  const chips = $('#chat-chips');
  const inputRow = document.querySelector('.chat-input-row');
  const emptyP = document.querySelector('#chat-empty p');
  if (disabled) {
    if (input) { input.disabled = true; input.placeholder = 'Hermes Agent not installed'; }
    if (send) send.disabled = true;
    if (chips) chips.hidden = true;
    if (inputRow) inputRow.hidden = true;
    if (emptyP) {
      emptyP.textContent = S.chat.status.reason === 'hermes-not-found'
        ? 'Hermes chat needs Hermes Agent installed on this PC'
        : 'Hermes chat is disabled';
    }
    hidePinOverlay();
  } else {
    if (input) input.disabled = false;
    if (chips) chips.hidden = false;
    if (inputRow) inputRow.hidden = false;
    if (emptyP) emptyP.textContent = 'Ask Hermes anything — it runs on ' + hostName() + ' as the default profile.';
  }
  return disabled;
}

function updateChatEmpty() {
  const empty = $('#chat-empty');
  const log = $('#chat-log');
  if (!empty || !log) return;
  if (chatDisabled()) {
    empty.hidden = false;
    return;
  }
  const hasBubbles = !!log.querySelector('.bubble');
  empty.hidden = hasBubbles || S.chat.busy;
}

function saveChatLog() {
  try {
    localStorage.setItem(CHAT_LOG_KEY, JSON.stringify(S.chat.log.slice(-40)));
  } catch (e) { /* storage unavailable */ }
}

function pushChatLog(role, text, t) {
  S.chat.log.push({ role: role === 'user' ? 'user' : 'hermes', text: String(text), t: t });
  while (S.chat.log.length > 40) {
    S.chat.log.shift();
    const log = $('#chat-log');
    const oldest = log && log.querySelector('.bubble:not(.thinking)');
    if (oldest) oldest.remove();
  }
  saveChatLog();
  updateChatEmpty();
}

function appendChatMessage(role, text, t, animate) {
  const ts = typeof t === 'number' ? t : Date.now();
  addBubble(role, String(text), ts, animate !== false);
  pushChatLog(role, String(text), ts);
}

function loadChatLog() {
  let entries = [];
  try {
    const raw = localStorage.getItem(CHAT_LOG_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) {
        entries = parsed.filter((m) => m && (m.role === 'user' || m.role === 'hermes') && typeof m.text === 'string' && typeof m.t === 'number');
      }
    }
  } catch (e) { entries = []; }
  entries = entries.slice(-40);
  const log = $('#chat-log');
  if (!log) return;
  Array.from(log.querySelectorAll('.bubble')).forEach((el) => el.remove());
  S.chat.log = [];
  entries.forEach((m) => addBubble(m.role, m.text, m.t, false));
  S.chat.log = entries;
  updateChatEmpty();
}

function startThinking() {
  stopThinking();
  const log = $('#chat-log');
  if (!log) return;
  const bubble = h('div', 'bubble hermes thinking');
  const dots = h('span', 'thinking-dots');
  dots.appendChild(h('i'));
  dots.appendChild(h('i'));
  dots.appendChild(h('i'));
  const sec = h('span', 'thinking-sec', '0s');
  bubble.appendChild(dots);
  bubble.appendChild(sec);
  log.appendChild(bubble);
  scrollChatBottom();
  S.chat.thinkingEl = bubble;
  updateChatEmpty();
  S.chat.thinkingStart = Date.now();
  S.chat.thinkingTimer = setInterval(() => {
    const el = S.chat.thinkingEl;
    if (!el) return;
    const s = Math.max(0, Math.floor((Date.now() - S.chat.thinkingStart) / 1000));
    const secEl = el.querySelector('.thinking-sec');
    if (secEl) secEl.textContent = s + 's';
  }, 1000);
}

function stopThinking() {
  if (S.chat.thinkingTimer) {
    clearInterval(S.chat.thinkingTimer);
    S.chat.thinkingTimer = null;
  }
  if (S.chat.thinkingEl) {
    try { S.chat.thinkingEl.remove(); } catch (e) { /* ignore */ }
    S.chat.thinkingEl = null;
  }
  updateChatEmpty();
}

function updateChatChrome() {
  const disabled = applyChatAvailability();
  const status = $('#chat-status');
  if (status) {
    if (disabled) {
      status.dataset.state = 'off';
      status.textContent = S.chat.status.reason === 'hermes-not-found' ? 'not installed' : 'disabled';
    } else if (S.chat.busy) {
      status.dataset.state = 'thinking';
      status.textContent = 'thinking…';
    } else {
      status.dataset.state = 'ready';
      status.textContent = 'ready';
    }
  }
  const input = $('#chat-input');
  const send = $('#chat-send');
  if (input && !disabled) input.placeholder = S.chat.busy ? 'Hermes is thinking…' : 'Ask Hermes anything…';
  if (send && input) send.disabled = disabled || S.chat.busy || !input.value.trim();
  const sub = $('#chat-sub');
  if (sub) {
    const profile = (CFG.chat && CFG.chat.profile) || 'default';
    const session = (S.chat.status && S.chat.status.session) || (CFG.chat && CFG.chat.session) || 'inkwell-tablet';
    sub.textContent = 'profile ' + profile + ' · session ' + session;
  }
  renderDashboardUrl();
}

function renderDashboardUrl() {
  const url = S.chat.dashboardUrl || CFG.dashboardUrl || '';
  const card = $('#dash-card');
  const el = $('#dash-url');
  if (card) card.hidden = !url;
  if (!el) return;
  if (!url) {
    el.textContent = '';
    el.title = '';
    return;
  }
  let shown = url;
  try { shown = new URL(url).host || url; } catch (e) { shown = url; }
  el.textContent = shown;
  el.title = url;
}

function autoGrowChatInput() {
  const input = $('#chat-input');
  if (!input) return;
  input.style.height = 'auto';
  let line = 22;
  let pad = 24;
  try {
    const cs = getComputedStyle(input);
    const lh = parseFloat(cs.lineHeight);
    if (isFinite(lh) && lh > 0) line = lh;
    pad = (parseFloat(cs.paddingTop) || 0) + (parseFloat(cs.paddingBottom) || 0);
  } catch (e) { /* ignore */ }
  const maxH = Math.round(line * 4 + pad);
  const next = Math.min(input.scrollHeight, maxH);
  input.style.height = Math.max(Math.round(line + pad), next) + 'px';
  input.style.overflowY = input.scrollHeight > maxH ? 'auto' : 'hidden';
}

function setChatBusy(busy) {
  S.chat.busy = !!busy;
  updateChatChrome();
  computeMood();
}

function renderPinDots() {
  const dots = document.querySelectorAll('#pin-dots span');
  dots.forEach((d, i) => d.classList.toggle('filled', i < chatPinDigits.length));
}

function setChatBehindInert(on) {
  const card = $('#chat-card');
  if (!card) return;
  Array.from(card.children).forEach((ch) => {
    if (ch.id === 'pin-overlay') return;
    if (on) ch.setAttribute('inert', '');
    else ch.removeAttribute('inert');
  });
}

function openPinOverlay() {
  if (chatDisabled()) return;
  const ov = $('#pin-overlay');
  if (!ov) return;
  chatPinDigits = '';
  chatPinSubmitting = false;
  renderPinDots();
  const err = $('#pin-error');
  if (err) err.textContent = '';
  ov.hidden = false;
  setChatBehindInert(true);
}

function hidePinOverlay() {
  const ov = $('#pin-overlay');
  if (!ov) return;
  ov.hidden = true;
  setChatBehindInert(false);
}

function shakePinSheet() {
  const sheet = $('#pin-sheet');
  if (!sheet) return;
  sheet.classList.remove('shake');
  // force reflow so the animation can restart
  void sheet.offsetWidth;
  sheet.classList.add('shake');
}

async function submitPin() {
  if (chatPinSubmitting) return;
  const pin = chatPinDigits;
  const err = $('#pin-error');
  chatPinSubmitting = true;
  let res = null;
  let data = null;
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 6000);
  try {
    res = await fetch('/api/chat/pin', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pin: pin }),
      cache: 'no-store',
      signal: ctrl.signal,
    });
    try { data = await res.json(); } catch (e) { data = null; }
  } catch (e) {
    chatPinSubmitting = false;
    chatPinDigits = '';
    renderPinDots();
    if (err) err.textContent = "Couldn't reach the Inkwell server.";
    return;
  } finally {
    clearTimeout(timer);
  }
  if (res && res.ok && data && data.ok) {
    try { localStorage.setItem(CHAT_PIN_KEY, pin); } catch (e) { /* ignore */ }
    chatPinSubmitting = false;
    if (err) err.textContent = '';
    renderPinDots();
    hidePinOverlay();
    return;
  }
  chatPinSubmitting = false;
  chatPinDigits = '';
  renderPinDots();
  if (err) err.textContent = 'Wrong PIN — try again.';
  shakePinSheet();
}

function handlePinKey(key) {
  if (chatPinSubmitting) return;
  const err = $('#pin-error');
  if (key === 'clear') {
    chatPinDigits = '';
    if (err) err.textContent = '';
    renderPinDots();
    return;
  }
  if (key === 'back') {
    chatPinDigits = chatPinDigits.slice(0, -1);
    renderPinDots();
    return;
  }
  if (!/^[0-9]$/.test(key)) return;
  if (chatPinDigits.length >= 6) return;
  chatPinDigits += key;
  if (err) err.textContent = '';
  renderPinDots();
  if (chatPinDigits.length === 6) submitPin();
}

function chatErrorText(status, err) {
  if (status === 401 || err === 'pin') return 'PIN required.';
  if (status === 429 || err === 'locked') return 'Too many tries — wait a minute.';
  if (status === 409 || err === 'busy') return 'Still answering, one sec…';
  if (status === 504 || err === 'timeout') return 'Hermes took too long to answer — try again.';
  if (err === 'too_long') return 'Message is too long (2,000 characters max).';
  if (err === 'empty') return 'Message is empty.';
  return "Hermes couldn't answer right now.";
}

async function sendChat(textOverride) {
  if (S.chat.busy || chatDisabled()) return;
  const input = $('#chat-input');
  const text = String((textOverride !== undefined ? textOverride : (input ? input.value : '')) || '').trim();
  if (!text) return;
  const pin = getStoredChatPin();
  if (!pin) {
    openPinOverlay();
    return;
  }
  if (textOverride === undefined && input) input.value = '';
  if (input) { autoGrowChatInput(); updateChatChrome(); }

  appendChatMessage('user', text, Date.now(), true);
  startThinking();
  setChatBusy(true);

  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 250000);
  let res = null;
  let data = null;
  try {
    res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: text, pin: pin }),
      cache: 'no-store',
      signal: ctrl.signal,
    });
    try { data = await res.json(); } catch (e) { data = null; }
  } catch (e) {
    clearTimeout(timer);
    stopThinking();
    const msg = (e && e.name === 'AbortError')
      ? 'Hermes took too long to answer — try again.'
      : "Couldn't reach the Inkwell server.";
    appendChatMessage('hermes', msg, Date.now(), true);
    setChatBusy(false);
    return;
  }
  clearTimeout(timer);
  stopThinking();

  if (res && res.status === 200 && data && data.ok) {
    const reply = String(data.reply == null ? '' : data.reply) || '(no reply)';
    appendChatMessage('hermes', reply, Date.now(), true);
    if (inky && typeof inky.sayKind === 'function') {
      try { inky.sayKind('done'); } catch (e) { /* ignore */ }
    }
  } else {
    const err = data && data.error;
    appendChatMessage('hermes', chatErrorText(res ? res.status : 0, err), Date.now(), true);
    if ((res && res.status === 401) || err === 'pin') {
      try { localStorage.removeItem(CHAT_PIN_KEY); } catch (e) { /* ignore */ }
      openPinOverlay();
    }
  }
  setChatBusy(false);
  updateChatChrome();
}

function initChat() {
  updateHostCopy();
  const input = $('#chat-input');
  const send = $('#chat-send');
  const clearBtn = $('#chat-clear');
  const pad = $('#pin-pad');
  const openDash = $('#open-dash');

  if (input) {
    input.addEventListener('input', () => { autoGrowChatInput(); updateChatChrome(); });
    input.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing) {
        ev.preventDefault();
        if (!S.chat.busy) sendChat();
      }
    });
  }
  if (send) {
    send.addEventListener('click', () => { if (!S.chat.busy) sendChat(); });
  }
  const chips = document.querySelectorAll('#chat-chips .chip-btn');
  chips.forEach((btn) => {
    btn.addEventListener('click', () => {
      if (!S.chat.busy) sendChat(btn.textContent || '');
    });
  });
  if (clearBtn) {
    clearBtn.addEventListener('click', () => {
      S.chat.log = [];
      const log = $('#chat-log');
      if (log) {
        Array.from(log.querySelectorAll('.bubble:not(.thinking)')).forEach((el) => el.remove());
      }
      try { localStorage.removeItem(CHAT_LOG_KEY); } catch (e) { /* ignore */ }
      updateChatEmpty();
    });
  }
  if (pad) {
    pad.addEventListener('click', (ev) => {
      const btn = ev.target && ev.target.closest ? ev.target.closest('button[data-key]') : null;
      if (!btn) return;
      handlePinKey(btn.dataset.key || '');
    });
  }
  if (openDash) {
    openDash.addEventListener('click', () => {
      const url = S.chat.dashboardUrl || CFG.dashboardUrl || '';
      if (url) window.open(url, '_blank', 'noopener');
    });
  }
  loadChatLog();
  autoGrowChatInput();
  updateChatChrome();
}

async function pollChatStatus() {
  try {
    const d = await getJSON('/api/chat/status');
    if (d && typeof d === 'object') {
      S.chat.status = d;
      if (typeof d.dashboardUrl === 'string') S.chat.dashboardUrl = d.dashboardUrl;
      updateChatChrome();
      if (d.enabled === false) {
        hidePinOverlay();
      } else if (d.needsPin && !getStoredChatPin()) openPinOverlay();
      else if (!d.needsPin) hidePinOverlay();
    }
  } catch (e) {
    updateChatChrome();
  }
}

function renderSessions(d) {
  const root = $('#hermes-sessions');
  if (!root) return;
  refillScroll(root, () => fillSessions(root, d));
}

function fillSessions(root, d) {
  if (!d || d.ok === false) {
    root.appendChild(h('div', 'dim small', 'Sessions unavailable'));
    return;
  }
  const sessions = Array.isArray(d.sessions) ? d.sessions : [];
  if (!sessions.length) {
    root.appendChild(h('div', 'dim small', 'No sessions yet'));
    return;
  }
  const shown = sessions.slice(0, 5);
  shown.forEach((s) => {
    if (!s || typeof s !== 'object') return;
    const row = h('div', 'sess-row');
    const title = h('div', 'sess-title', s.title || '(untitled)');
    title.title = s.title || '(untitled)';
    row.appendChild(title);
    const meta = h('div', 'sess-meta');
    const src = typeof s.source === 'string' && s.source ? s.source : 'local';
    meta.appendChild(h('span', 'chip ' + src, src.charAt(0).toUpperCase() + src.slice(1)));
    const count = typeof s.message_count === 'number' ? s.message_count : 0;
    meta.appendChild(h('span', null, count + ' msgs'));
    meta.appendChild(h('span', null, relTime(s.last_activity_at)));
    row.appendChild(meta);
    root.appendChild(row);
  });
  if (sessions.length > shown.length) {
    root.appendChild(h('div', 'sess-more', 'Showing ' + shown.length + ' of ' + sessions.length));
  }
}

async function pollSessions() {
  try {
    const d = await getJSON('/api/hermes/sessions');
    renderSessions(d);
  } catch (e) {
    renderSessions({ ok: false });
  }
}

function renderCron(d) {
  const root = $('#hermes-cron');
  if (!root) return;
  refillScroll(root, () => fillCron(root, d));
}

function fillCron(root, d) {
  if (!d || d.ok === false) {
    root.appendChild(h('div', 'dim small', 'Cron jobs unavailable'));
    return;
  }
  const jobs = Array.isArray(d.jobs) ? d.jobs : [];
  if (!jobs.length) {
    root.appendChild(h('div', 'dim small', 'No cron jobs'));
    return;
  }
  jobs.forEach((j) => {
    if (!j || typeof j !== 'object') return;
    const row = h('div', 'cron-row');
    row.appendChild(h('span', 'cron-dot ' + (j.enabled ? 'on' : 'off')));
    const main = h('div', 'cron-main');
    main.appendChild(h('div', 'cron-name', j.name || '(unnamed)'));
    main.appendChild(h('div', 'cron-sched small dim', j.schedule || '—'));
    row.appendChild(main);
    const st = j.last_status == null ? '' : String(j.last_status).toLowerCase();
    const stLabel = st === 'ok' ? 'OK' : (['error', 'failed'].indexOf(st) !== -1 ? 'Failed' : '—');
    row.appendChild(h('span', 'cron-status ' + (st === 'ok' ? 'ok' : 'other'), stLabel));
    root.appendChild(row);
  });
}

async function pollCron() {
  try {
    const d = await getJSON('/api/hermes/cron');
    renderCron(d);
  } catch (e) {
    renderCron({ ok: false });
  }
}

/* ------------------------------------------------------------------ */
/* mascot mood                                                         */
/* ------------------------------------------------------------------ */
function mascotContextLine() {
  const w = S.work;
  const agents = w && w.hermes && Array.isArray(w.hermes.agents) ? w.hermes.agents : [];
  const sessions = w && Array.isArray(w.sessions) ? w.sessions : [];
  const busySessions = sessions.filter((s) => s && s.status === 'busy').length;
  if (busySessions > 0) return busySessions + (busySessions === 1 ? ' running session.' : ' running sessions.');
  const busy = agents.filter((a) => a && a.status === 'busy');
  if (busy.length) return (busy[0].name || 'An agent') + ' is busy.';
  if (S.media && S.media.playing) return 'Good track.';
  if (agents.length) return 'All quiet.';
  if (inky && typeof inky.pickLine === 'function') {
    try {
      const line = inky.pickLine('idle');
      if (line) return line;
    } catch (e) { /* ignore */ }
  }
  return 'All quiet.';
}

function mascotHasContext() {
  const w = S.work;
  const agents = w && w.hermes && Array.isArray(w.hermes.agents) ? w.hermes.agents : [];
  const sessions = w && Array.isArray(w.sessions) ? w.sessions : [];
  const busySessions = sessions.filter((s) => s && s.status === 'busy').length;
  const busy = agents.filter((a) => a && a.status === 'busy');
  if (busySessions > 0 || busy.length) return true;
  if (S.media && S.media.playing) return true;
  return agents.length > 0;
}

function computeMood() {
  if (!inky) return;
  if (S.petNap) {
    inky.setMood('sleep');
    return;
  }
  if (focusTimerActive()) {
    inky.setMood('sleep');
    return;
  }
  if (S.chat && S.chat.busy) {
    inky.setMood('wow');
    return;
  }
  const st = S.state;
  const pc = st && st.pc ? st.pc : {};
  const media = st && st.media;
  const groove = !!(media && media.playing);
  const gpu = pc.gpu || (Array.isArray(pc.gpus) ? pc.gpus[0] : null);
  const hot = !!((gpu && typeof gpu.temp === 'number' && gpu.temp >= 80) ||
    (typeof pc.cpu === 'number' && pc.cpu >= 90));
  const agents = S.work && S.work.hermes && Array.isArray(S.work.hermes.agents) ? S.work.hermes.agents : [];
  const wow = agents.some((a) => a && a.status === 'busy');
  const idleFor = Date.now() - S.lastInteraction;
  let mood;
  if (groove) mood = 'groove';
  else if (idleFor >= 180000) mood = 'sleep';
  else if (hot) mood = 'hot';
  else if (wow) mood = 'wow';
  else mood = 'idle';
  inky.setMood(mood);
}

function onUserInteraction() {
  S.lastInteraction = Date.now();
  if (inky) computeMood();
  if (briefingPending()) scheduleInteractionBriefing();
}

/* ------------------------------------------------------------------ */
/* pollers / router                                                    */
/* ------------------------------------------------------------------ */
let activePollers = [];

function addPoller(fn, ms, immediate) {
  const p = { fn, ms, timer: null, run: null };
  p.run = () => {
    if (document.hidden) return;
    try {
      const out = fn();
      if (out && typeof out.catch === 'function') out.catch(() => {});
    } catch (e) { /* never let a poller kill the app */ }
  };
  activePollers.push(p);
  if (immediate !== false) p.run();
  p.timer = setInterval(p.run, ms);
}

function stopPollers() {
  activePollers.forEach((p) => { if (p.timer) clearInterval(p.timer); });
  activePollers = [];
  if (musicSpectrumOn && refs.music) {
    hideSpectrum();
  }
}

let pendingPageSlide = 0;

function setPage(page) {
  if (PAGES.indexOf(page) === -1) page = 'home';
  S.page = page;
  PAGES.forEach((p) => {
    const sec = document.getElementById('page-' + p);
    if (sec) sec.hidden = p !== page;
  });
  document.querySelectorAll('#tabbar .tab').forEach((a) => {
    const on = a.dataset.tab === page;
    a.classList.toggle('active', on);
    if (on) a.setAttribute('aria-current', 'page');
    else a.removeAttribute('aria-current');
  });
  try { window.scrollTo(0, 0); } catch (e) { /* ignore */ }
  stopPollers();
  if (page === 'home') {
    addPoller(pollState, 1500);
    addPoller(pollWork, 8000);
    addPoller(pollWeather, 300000);
  } else if (page === 'music') {
    addPoller(pollState, 1500);
    addPoller(pollSpectrum, 200);
  } else if (page === 'fleet') {
    addPoller(pollWork, 4000);
    addPoller(pollTasks, 8000);
  } else if (page === 'hermes') {
    pollChatStatus();
    addPoller(pollSessions, 30000);
    addPoller(pollCron, 30000);
  } else if (page === 'system') {
    addPoller(pollState, 1500);
  } else if (page === 'calendar') {
    addPoller(pollCalendar, 60000);
    addPoller(pollMail, 30000);
  } else if (page === 'pet') {
    addPoller(pollTimers, 10000);
    try { renderPetTab(); } catch (e) { /* ignore */ }
    try { drawCharPreviews(); } catch (e) { /* ignore */ }
  }
  if (petStage && typeof petStage.setActive === 'function') {
    try { petStage.setActive(page === 'pet'); } catch (e) { /* ignore */ }
  }
  if (page === 'system') {
    if (!S.history.length) S.historyStart = Date.now();
    renderSystem();
    setTimeout(drawHistory, 30);
  }
  if (page === 'fleet') renderFleet();
  if (page === 'calendar') renderCalendar();
  const slideDir = pendingPageSlide;
  pendingPageSlide = 0;
  if (slideDir) {
    const sec = document.getElementById('page-' + page);
    if (sec && !(reduceMotion && reduceMotion.matches)) {
      const cls = slideDir > 0 ? 'slide-left' : 'slide-right';
      sec.classList.remove('slide-left', 'slide-right');
      void sec.offsetWidth;
      sec.classList.add(cls);
      setTimeout(() => sec.classList.remove(cls), 220);
    }
  }
  computeMood();
}

function pageFromHash() {
  const hsh = (location.hash || '').replace(/^#/, '').toLowerCase();
  return PAGES.indexOf(hsh) !== -1 ? hsh : 'home';
}

/* ------------------------------------------------------------------ */
/* swipe navigation (touch only)                                       */
/* ------------------------------------------------------------------ */
const SWIPE_IGNORE = '.sheet-overlay, #mascot-root, .inky-wrap, .tabbar, input, textarea, select, [contenteditable], #pin-pad, .music-progress-wrap, .volume-row, [data-no-swipe], .sheet, dialog, .weather-card';
const activeTouchPointers = new Set();
let swipe = null;
let suppressClickUntil = 0;

function swipeIgnored(target) {
  if (!(target instanceof Element)) return false;
  if (target.closest(SWIPE_IGNORE)) return true;
  let el = target;
  while (el && el !== document.body && el !== document.documentElement) {
    if (el.scrollWidth > el.clientWidth + 4) {
      const ox = getComputedStyle(el).overflowX;
      if (ox === 'auto' || ox === 'scroll') return true;
    }
    el = el.parentElement;
  }
  return false;
}

function onSwipePointerDown(ev) {
  if (ev.pointerType !== 'touch') return;
  activeTouchPointers.add(ev.pointerId);
  if (activeTouchPointers.size > 1) { swipe = null; return; }
  if (swipe) return;
  if (swipeIgnored(ev.target)) return;
  swipe = {
    id: ev.pointerId,
    x: ev.clientX,
    y: ev.clientY,
    lx: ev.clientX,
    ly: ev.clientY,
    t: performance.now(),
  };
}

function onSwipePointerMove(ev) {
  if (!swipe || ev.pointerId !== swipe.id) return;
  if (Number.isFinite(ev.clientX) && Number.isFinite(ev.clientY)) {
    swipe.lx = ev.clientX;
    swipe.ly = ev.clientY;
  }
}

function onSwipePointerUp(ev) {
  if (ev.pointerType === 'touch') activeTouchPointers.delete(ev.pointerId);
  if (!swipe || ev.pointerId !== swipe.id) {
    if (ev.pointerId === swipe?.id) swipe = null;
    return;
  }
  const g = swipe;
  swipe = null;
  const endX = (Number.isFinite(ev.clientX) && (ev.clientX !== 0 || ev.clientY !== 0)) ? ev.clientX : g.lx;
  const endY = (Number.isFinite(ev.clientY) && (ev.clientX !== 0 || ev.clientY !== 0)) ? ev.clientY : g.ly;
  const dt = performance.now() - g.t;
  const dx = endX - g.x;
  const dy = endY - g.y;
  if (dt > 700) return;
  if (Math.abs(dx) < 64) return;
  if (Math.abs(dx) < 1.6 * Math.abs(dy)) return;
  suppressClickUntil = performance.now() + 450;
  const idx = PAGES.indexOf(S.page);
  if (idx === -1) return;
  const dir = dx < 0 ? 1 : -1;
  const next = idx + dir;
  if (next < 0 || next >= PAGES.length) return;
  pendingPageSlide = dir;
  const page = PAGES[next];
  const targetHash = '#' + page;
  if (location.hash === targetHash) setPage(page);
  else location.hash = targetHash;
}

function onSwipePointerCancel(ev) {
  if (ev.pointerType === 'touch') activeTouchPointers.delete(ev.pointerId);
  if (swipe && ev.pointerId === swipe.id) swipe = null;
}

function setupSwipe() {
  document.addEventListener('pointerdown', onSwipePointerDown, { passive: true });
  document.addEventListener('pointermove', onSwipePointerMove, { passive: true });
  document.addEventListener('pointerup', onSwipePointerUp, { passive: true });
  document.addEventListener('pointercancel', onSwipePointerCancel, { passive: true });
  document.addEventListener('click', (ev) => {
    if (performance.now() < suppressClickUntil) {
      ev.preventDefault();
      ev.stopPropagation();
    }
  }, true);
}

/* ------------------------------------------------------------------ */
/* themes + settings sheet                                              */
/* ------------------------------------------------------------------ */
const THEMES = ['phosphor', 'cyberdeck', 'limewire', 'mainframe', 'moss', 'ember', 'sakura', 'abyssal', 'drafting', 'sunset'];
const THEME_KEY = 'inkwell.theme';
const THEME_META = { phosphor: '#020604', cyberdeck: '#020604', limewire: '#050705', mainframe: '#010402', moss: '#0e1712', ember: '#15110f', sakura: '#1d1420', abyssal: '#061622', drafting: '#f2ecdd', sunset: '#150a28' };
const CHAR_KEY = 'inkwell.character';
const CHAR_FALLBACK = [
  { id: 'inky', name: 'Inky', tagline: 'the squid' },
  { id: 'mochi', name: 'Mochi', tagline: 'the ginger cat' },
  { id: 'bloop', name: 'Bloop', tagline: 'the slime' },
  { id: 'watt', name: 'Watt', tagline: 'the little robot' },
  { id: 'pip', name: 'Pip', tagline: 'the owl' },
];
let settingsReturnFocus = null;

function normalizeTheme(v) {
  return THEMES.indexOf(v) !== -1 ? v : 'ember';
}

function applyTheme(name, save) {
  const t = normalizeTheme(name);
  document.documentElement.dataset.theme = t;
  if (save !== false) {
    try { localStorage.setItem(THEME_KEY, t); } catch (e) { /* ignore */ }
  }
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta && THEME_META[t]) meta.setAttribute('content', THEME_META[t]);
  document.querySelectorAll('[data-theme-choice]').forEach((b) => {
    b.setAttribute('aria-pressed', b.dataset.themeChoice === t ? 'true' : 'false');
  });
  const ov = $('#settings-overlay');
  if (ov && !ov.hidden) drawCharPreviews();
}

/* ------------------------------------------------------------------ */
/* companion picker                                                    */
/* ------------------------------------------------------------------ */
function charList() {
  if (window.Inky && Array.isArray(window.Inky.CHARACTERS) && window.Inky.CHARACTERS.length) {
    return window.Inky.CHARACTERS;
  }
  return CHAR_FALLBACK;
}

function storedCharacter() {
  let v = '';
  try { v = localStorage.getItem(CHAR_KEY) || ''; } catch (e) { v = ''; }
  const list = charList();
  return list.some((c) => c && c.id === v) ? v : 'inky';
}

function currentCharId() {
  if (inky && typeof inky.character === 'function') {
    try {
      const c = inky.character();
      if (c && c.id) return c.id;
    } catch (e) { /* ignore */ }
  }
  return storedCharacter();
}

function buildCharTiles() {
  ['#char-grid', '#pet-char-grid'].forEach((sel) => {
    const grid = $(sel);
    if (!grid) return;
    clear(grid);
    charList().forEach((c) => {
      if (!c || !c.id) return;
      const tile = h('button', 'char-tile');
      tile.type = 'button';
      tile.dataset.charChoice = c.id;
      tile.setAttribute('aria-pressed', 'false');
      const cv = document.createElement('canvas');
      cv.className = 'char-prev';
      cv.dataset.charPreview = c.id;
      cv.width = 64;
      cv.height = 64;
      cv.setAttribute('aria-hidden', 'true');
      tile.appendChild(cv);
      tile.appendChild(h('span', 'ct-name', c.name || c.id));
      const tagline = c.tagline || '';
      tile.appendChild(h('span', 'ct-tag', sel === '#pet-char-grid' ? tagline.replace(/^the\s+/i, '') : tagline));
      tile.addEventListener('click', () => { chooseCharacter(c.id); });
      grid.appendChild(tile);
    });
  });
  updateCharTiles();
}

function updateCharTiles() {
  const cur = currentCharId();
  document.querySelectorAll('.char-tile[data-char-choice]').forEach((t) => {
    const on = t.dataset.charChoice === cur;
    t.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
}

function drawCharPreviews() {
  if (!window.Inky || typeof window.Inky.drawPreview !== 'function') return;
  document.querySelectorAll('canvas.char-prev[data-char-preview]').forEach((cv) => {
    try { window.Inky.drawPreview(cv, cv.dataset.charPreview); } catch (e) { /* ignore */ }
  });
}

async function chooseCharacter(id) {
  if (!inky || typeof inky.setCharacter !== 'function') {
    try { localStorage.setItem(CHAR_KEY, id); } catch (e) { /* ignore */ }
    updateCharTiles();
    try { renderPetTab(); } catch (e) { /* ignore */ }
    return;
  }
  let ok = false;
  try { ok = await inky.setCharacter(id); } catch (e) { ok = false; }
  if (!ok) return;
  try { localStorage.setItem(CHAR_KEY, id); } catch (e) { /* ignore */ }
  S.petNap = false;
  updateCharTiles();
  updateHabitat();
  syncPetNameInput();
  try { mascotSeenTouch(); } catch (e) { /* ignore */ }
  try { syncAccessories(); } catch (e) { /* ignore */ }
  try { renderPetTab(); } catch (e) { /* ignore */ }
  // When the mascot stays behind the sheet overlay (portrait), the picked preview hops instead.
  if (!document.body.classList.contains('mascot-front')) {
    document.querySelectorAll('.char-tile[data-char-choice="' + id + '"]').forEach((tile) => {
      tile.classList.remove('just-picked');
      void tile.offsetWidth;
      tile.classList.add('just-picked');
      setTimeout(() => { tile.classList.remove('just-picked'); }, 600);
    });
  }
}

function mascotOverlapsSheet() {
  const sheet = $('#settings-sheet');
  const canvas = document.querySelector('.inky-canvas');
  if (!sheet || !canvas) return true;
  const sr = sheet.getBoundingClientRect();
  const rects = [canvas.getBoundingClientRect()];
  const bubble = document.querySelector('.inky-bubble');
  if (bubble) rects.push(bubble.getBoundingClientRect());
  return rects.some((r) => r.width > 0 && r.height > 0 &&
    !(r.right <= sr.left || r.left >= sr.right || r.bottom <= sr.top || r.top >= sr.bottom));
}

function positionMascotForSheet() {
  const ov = $('#settings-overlay');
  if (!ov || ov.hidden) {
    document.body.classList.remove('mascot-front');
    return;
  }
  document.body.classList.toggle('mascot-front', !mascotOverlapsSheet());
}

function syncSoundToggle() {
  const el = $('#sound-toggle');
  if (!el) return;
  let on = true;
  try {
    if (localStorage.getItem('inkwell.mascot.sound') === 'false') on = false;
  } catch (e) { /* default on */ }
  el.checked = on;
}

function syncSpeechToggle() {
  const speech = $('#speech-toggle');
  if (!speech) return;
  let on = true;
  try {
    const v = localStorage.getItem('inkwell.mascot.speech');
    if (v === 'true') on = true;
    else if (v === 'false') on = false;
  } catch (e) { /* default on */ }
  speech.checked = on;
}

function petNameInputs() {
  return Array.from(document.querySelectorAll('#pet-name-input, #pet-tab-name-input, #pet-custom-name-input'));
}

function bindPetNameInput(inp) {
  if (!inp || inp.dataset.petNameBound) return;
  inp.dataset.petNameBound = '1';
  const commit = () => {
    setPetName(inp.value);
    syncPetNameInput();
  };
  inp.addEventListener('input', () => {
    setPetName(inp.value);
    syncPetNameInput(inp);
  });
  inp.addEventListener('change', commit);
  inp.addEventListener('keydown', (ev) => {
    if (ev.key === 'Enter') {
      ev.preventDefault();
      commit();
      try { inp.blur(); } catch (e) { /* ignore */ }
    }
  });
}

function syncPetPrefToggles() {
  let soundOn = true;
  try { if (localStorage.getItem('inkwell.mascot.sound') === 'false') soundOn = false; } catch (e) { /* default on */ }
  const barksOn = barksEnabled();
  ['#sound-toggle', '#pet-sound-toggle'].forEach((sel) => {
    const el = $(sel);
    if (el) el.checked = soundOn;
  });
  ['#set-barks', '#pet-barks-toggle'].forEach((sel) => {
    const el = $(sel);
    if (el) el.checked = barksOn;
  });
}

function setPetPref(kind, on) {
  const val = !!on;
  if (kind === 'sound') {
    let ok = false;
    if (inky && typeof inky.setSound === 'function') {
      try { inky.setSound(val); ok = true; } catch (e) { ok = false; }
    }
    if (!ok) petLSSet('inkwell.mascot.sound', val ? 'true' : 'false');
  } else if (kind === 'barks') {
    petLSSet(BARKS_PREFS_KEY, val ? '1' : '0');
  } else if (kind === 'speech') {
    let ok = false;
    if (inky && typeof inky.setSpeech === 'function') {
      try { inky.setSpeech(val); ok = true; } catch (e) { ok = false; }
    }
    if (!ok) petLSSet('inkwell.mascot.speech', val ? 'true' : 'false');
  }
  syncPetPrefToggles();
  try { renderPetTab(); } catch (e) { /* ignore */ }
}

function syncLocationField(clearMsg) {
  const input = $('#location-input');
  if (!input) return;
  const name = (CFG.weather && CFG.weather.name) || (S.weather && S.weather.city) || '';
  input.value = name;
  const msg = $('#location-msg');
  if (msg && clearMsg) {
    msg.textContent = '';
    msg.className = 'location-msg';
  }
}

async function saveLocation() {
  const input = $('#location-input');
  const btn = $('#location-save');
  const msg = $('#location-msg');
  if (!input || !btn) return;
  const name = String(input.value || '').trim();
  const show = (text, cls) => {
    if (!msg) return;
    msg.textContent = text;
    msg.className = 'location-msg' + (cls ? ' ' + cls : '');
  };
  if (!name) {
    show('Enter a city name (e.g. Austin or Austin, TX).', 'err');
    return;
  }
  btn.disabled = true;
  show('Saving…', '');
  let res = null;
  try {
    res = await postJSONBody('/api/weather/location', { name: name });
  } catch (e) {
    res = null;
  }
  btn.disabled = false;
  if (res && res.status === 200 && res.data && res.data.ok) {
    CFG.weather = Object.assign({}, CFG.weather || {}, { name: res.data.name });
    input.value = res.data.name;
    show('Saved — updating weather', 'ok');
    try { await pollWeather(); } catch (e) { /* weather will refresh on next poll */ }
    updateHabitat();
    return;
  }
  const err = res && res.data && res.data.error;
  if (res && (res.status === 404 || err === 'not_found')) {
    show("No match for that place — try 'City, State'.", 'err');
  } else if (res && (res.status === 400 || err === 'bad_name' || err === 'too_large')) {
    show('Enter a city name (120 characters max).', 'err');
  } else if (res && (res.status === 502 || err === 'upstream')) {
    show('Weather service unreachable — try again.', 'err');
  } else {
    show("Couldn't save the location — try again.", 'err');
  }
}

async function savePin() {
  const curInput = $('#pin-current');
  const newInput = $('#pin-new');
  const btn = $('#pin-save');
  const msg = $('#pin-msg');
  if (!curInput || !newInput || !btn) return;
  const current = String(curInput.value || '').trim();
  const newPin = String(newInput.value || '').trim();
  const show = (text, cls) => {
    if (!msg) return;
    msg.textContent = text;
    msg.className = 'location-msg' + (cls ? ' ' + cls : '');
  };
  if (!/^\d{6}$/.test(newPin)) {
    show('New PIN must be 6 digits.', 'err');
    return;
  }
  btn.disabled = true;
  show('Saving…', '');
  let res = null;
  try {
    res = await postJSONBody('/api/chat/pin/change', { current: current, new: newPin });
  } catch (e) {
    res = null;
  }
  btn.disabled = false;
  if (res && res.status === 200 && res.data && res.data.ok) {
    try { localStorage.setItem(CHAT_PIN_KEY, newPin); } catch (e) { /* ignore */ }
    curInput.value = '';
    newInput.value = '';
    show('PIN updated — use the new PIN for chat.', 'ok');
    return;
  }
  const err = res && res.data && res.data.error;
  if (res && (res.status === 401 || err === 'pin')) {
    show("Current PIN doesn't match.", 'err');
  } else if (res && err === 'bad_pin') {
    show('New PIN must be 6 digits.', 'err');
  } else if (res && err === 'same_pin') {
    show('Choose a PIN different from the current one.', 'err');
  } else if (res && (res.status === 429 || err === 'locked')) {
    show('Too many attempts — wait a minute and try again.', 'err');
  } else {
    show("Couldn't update the PIN — try again.", 'err');
  }
}

/* ------------------------------------------------------------------ */
/* Google (Calendar + Gmail) settings                                  */
/* ------------------------------------------------------------------ */
const GOOGLE_POLL_MS = 3000;
let googleConnectTimer = null;
let googleConnectStarted = 0;

function googleSetMsg(text, cls) {
  const msg = $('#google-msg');
  if (!msg) return;
  msg.textContent = text || '';
  msg.className = 'location-msg' + (cls ? ' ' + cls : '');
}

function stopGoogleConnectPoll() {
  if (googleConnectTimer) {
    clearInterval(googleConnectTimer);
    googleConnectTimer = null;
  }
}

function syncGoogleFields() {
  const st = S.googleStatus;
  const cid = $('#g-client-id');
  const sec = $('#g-client-secret');
  if (cid) {
    cid.placeholder = st && st.configured && st.clientIdTail ? ('saved — …' + st.clientIdTail) : 'Client ID';
  }
  if (sec) {
    sec.placeholder = st && st.hasSecret ? 'saved — leave blank to keep' : 'Client secret';
  }
}

function renderGoogleStatus() {
  renderCalGoogleStatus();
  const el = $('#google-status');
  if (!el) return;
  const st = S.googleStatus;
  if (!st) {
    el.textContent = 'Checking…';
    el.className = 'google-status';
    return;
  }
  let text = '';
  let cls = '';
  if (st.error || st.needsReconnect) {
    text = st.error ? googleErrText(st.error) : 'Reconnect Google — the sign-in expired';
    cls = 'warn';
  } else if (!st.configured) {
    text = 'Not configured — add your Google OAuth client below';
  } else if (!st.connected) {
    text = 'Not connected';
  } else {
    text = 'Connected as ' + (st.account || 'Google account');
    cls = 'ok';
  }
  el.textContent = text;
  el.className = 'google-status' + (cls ? ' ' + cls : '');
  const connectBtn = $('#g-connect');
  if (connectBtn) {
    connectBtn.disabled = !(st.configured || st.connected);
    connectBtn.textContent = (st.connected || st.error || st.needsReconnect) ? 'Reconnect Google' : 'Connect Google';
  }
  const discBtn = $('#g-disconnect');
  if (discBtn) discBtn.hidden = !st.connected;
  const n = (st.notify && typeof st.notify === 'object') ? st.notify : {};
  const ev = $('#g-notify-events');
  if (ev) ev.checked = n.events !== false;
  const ml = $('#g-notify-mail');
  if (ml) ml.checked = n.mail !== false;
  const lm = $('#g-lead-min');
  if (lm && document.activeElement !== lm) lm.value = String(typeof n.leadMin === 'number' ? n.leadMin : 15);
  const qsEl = $('#g-quiet-start');
  if (qsEl && document.activeElement !== qsEl) qsEl.value = String(typeof n.quietStart === 'number' ? n.quietStart : 23);
  const qeEl = $('#g-quiet-end');
  if (qeEl && document.activeElement !== qeEl) qeEl.value = String(typeof n.quietEnd === 'number' ? n.quietEnd : 7);
  syncGoogleFields();
}

async function fetchGoogleStatus() {
  try {
    const d = await getJSON('/api/google/status');
    if (d && typeof d === 'object') {
      S.googleStatus = d;
      renderGoogleStatus();
    }
  } catch (e) { /* keep last */ }
}

function mapGoogleConfigError(err) {
  if (err === 'bad_clientId') return 'Enter a valid Client ID (max 512 characters).';
  if (err === 'bad_clientSecret') return 'Enter a valid Client secret (max 512 characters).';
  if (err === 'bad_notify') return 'Announcement settings were invalid — try again.';
  if (err === 'write_failed') return "Couldn't save to config.json.";
  return "Couldn't save Google settings — try again.";
}

async function saveGoogleConfig() {
  const cid = $('#g-client-id');
  const sec = $('#g-client-secret');
  const btn = $('#g-save');
  if (!cid || !sec || !btn) return;
  const clientId = String(cid.value || '').trim();
  const clientSecret = String(sec.value || '').trim();
  if (!clientId) {
    googleSetMsg('Enter the OAuth Client ID.', 'err');
    return;
  }
  btn.disabled = true;
  googleSetMsg('Saving…', '');
  let res = null;
  try {
    res = await postJSONBody('/api/google/config', { clientId, clientSecret });
  } catch (e) { res = null; }
  btn.disabled = false;
  if (res && res.status === 200 && res.data && typeof res.data.configured === 'boolean') {
    S.googleStatus = res.data;
    renderGoogleStatus();
    cid.value = '';
    sec.value = '';
    googleSetMsg('Saved.', 'ok');
    return;
  }
  const err = res && res.data && res.data.error;
  googleSetMsg(mapGoogleConfigError(err), 'err');
}

function startGoogleConnectPoll() {
  stopGoogleConnectPoll();
  googleConnectStarted = Date.now();
  googleConnectTimer = setInterval(async () => {
    if (Date.now() - googleConnectStarted > 180000) {
      stopGoogleConnectPoll();
      googleSetMsg('Google sign-in timed out — try Connect again.', 'err');
      return;
    }
    let d = null;
    try { d = await getJSON('/api/google/status'); } catch (e) { d = null; }
    if (!d || typeof d !== 'object') return;
    S.googleStatus = d;
    renderGoogleStatus();
    if (d.connected && !d.error && !d.needsReconnect) {
      stopGoogleConnectPoll();
      googleSetMsg('Connected as ' + (d.account || 'Google account'), 'ok');
      try { await pollCalendar(); } catch (e) { /* ignore */ }
      try { await pollMail(); } catch (e) { /* ignore */ }
      try { await pollAnnouncements(); } catch (e) { /* ignore */ }
    }
  }, GOOGLE_POLL_MS);
}

async function connectGoogle() {
  const btn = $('#g-connect');
  if (!btn) return;
  btn.disabled = true;
  googleSetMsg('Starting Google sign-in…', '');
  let res = null;
  try { res = await postJSON('/api/google/connect'); } catch (e) { res = null; }
  if (res && res.status === 400 && res.data && res.data.error === 'not_configured') {
    renderGoogleStatus();
    googleSetMsg('Add your Google OAuth Client ID and secret first.', 'err');
    return;
  }
  if (!res || res.status !== 200 || !res.data || !res.data.ok) {
    renderGoogleStatus();
    googleSetMsg("Couldn't start Google sign-in — try again.", 'err');
    return;
  }
  googleSetMsg('Opening Google sign-in in the browser on this PC…', 'ok');
  startGoogleConnectPoll();
  renderGoogleStatus();
}

async function disconnectGoogle() {
  const btn = $('#g-disconnect');
  if (btn) btn.disabled = true;
  let res = null;
  try { res = await postJSON('/api/google/disconnect'); } catch (e) { res = null; }
  if (btn) btn.disabled = false;
  stopGoogleConnectPoll();
  if (res && res.status === 200 && res.data && typeof res.data.connected === 'boolean') {
    S.googleStatus = res.data;
    renderGoogleStatus();
    googleSetMsg('Disconnected from Google.', 'ok');
    try { await pollMail(); } catch (e) { /* ignore */ }
    try { await pollCalendar(); } catch (e) { /* ignore */ }
    return;
  }
  googleSetMsg("Couldn't disconnect — try again.", 'err');
}

async function saveGoogleNotify() {
  const st = S.googleStatus || {};
  const prev = (st.notify && typeof st.notify === 'object') ? st.notify : {};
  const eventsEl = $('#g-notify-events');
  const mailEl = $('#g-notify-mail');
  const leadEl = $('#g-lead-min');
  const qsEl = $('#g-quiet-start');
  const qeEl = $('#g-quiet-end');
  const clampInt = (el, fallback, lo, hi) => {
    if (!el) return fallback;
    const n = parseInt(String(el.value), 10);
    if (!isFinite(n)) return fallback;
    return Math.max(lo, Math.min(hi, n));
  };
  const notify = {
    events: eventsEl ? !!eventsEl.checked : prev.events !== false,
    mail: mailEl ? !!mailEl.checked : prev.mail !== false,
    leadMin: clampInt(leadEl, typeof prev.leadMin === 'number' ? prev.leadMin : 15, 0, 120),
    quietStart: clampInt(qsEl, typeof prev.quietStart === 'number' ? prev.quietStart : 23, 0, 23),
    quietEnd: clampInt(qeEl, typeof prev.quietEnd === 'number' ? prev.quietEnd : 7, 0, 23),
  };
  if (leadEl) leadEl.value = String(notify.leadMin);
  if (qsEl) qsEl.value = String(notify.quietStart);
  if (qeEl) qeEl.value = String(notify.quietEnd);
  let res = null;
  try {
    res = await postJSONBody('/api/google/config', { notify });
  } catch (e) { res = null; }
  if (res && res.status === 200 && res.data && typeof res.data.configured === 'boolean') {
    S.googleStatus = res.data;
    renderGoogleStatus();
  } else {
    googleSetMsg("Couldn't save announcement settings.", 'err');
  }
}

function openSettings() {
  const ov = $('#settings-overlay');
  if (!ov) return;
  settingsReturnFocus = document.activeElement;
  syncSpeechToggle();
  syncSoundToggle();
  syncLocationField(true);
  const pinCur = $('#pin-current');
  const pinNew = $('#pin-new');
  const pinMsg = $('#pin-msg');
  if (pinCur) pinCur.value = '';
  if (pinNew) pinNew.value = '';
  if (pinMsg) {
    pinMsg.textContent = '';
    pinMsg.className = 'location-msg';
  }
  googleSetMsg('', '');
  syncGoogleFields();
  fetchGoogleStatus();
  ov.hidden = false;
  updateCharTiles();
  syncPetNameInput();
  positionMascotForSheet();
  requestAnimationFrame(() => {
    positionMascotForSheet();
    drawCharPreviews();
  });
  const closeBtn = $('#settings-close');
  if (closeBtn) setTimeout(() => { try { closeBtn.focus(); } catch (e) { /* ignore */ } }, 0);
}

function closeSettings() {
  const ov = $('#settings-overlay');
  if (!ov || ov.hidden) return;
  ov.hidden = true;
  document.body.classList.remove('mascot-front');
  settingsReturnFocus = null;
  const target = $('#settings-btn');
  if (target && typeof target.focus === 'function') {
    try { target.focus(); } catch (e) { /* ignore */ }
  }
}

function setupSettings() {
  const btn = $('#settings-btn');
  const ov = $('#settings-overlay');
  const closeBtn = $('#settings-close');
  if (!btn || !ov) return;
  btn.addEventListener('click', openSettings);
  if (closeBtn) closeBtn.addEventListener('click', closeSettings);
  ov.addEventListener('click', (ev) => { if (ev.target === ov) closeSettings(); });
  document.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape' && !ov.hidden) {
      ev.preventDefault();
      closeSettings();
    }
  });
  document.querySelectorAll('[data-theme-choice]').forEach((tile) => {
    tile.addEventListener('click', () => { applyTheme(tile.dataset.themeChoice, true); });
  });
  const speech = $('#speech-toggle');
  if (speech) {
    syncSpeechToggle();
    speech.addEventListener('change', () => { setPetPref('speech', !!speech.checked); });
  }
  const sound = $('#sound-toggle');
  if (sound) {
    syncSoundToggle();
    sound.addEventListener('change', () => { setPetPref('sound', !!sound.checked); });
  }
  const barks = $('#set-barks');
  if (barks) {
    const syncBarksToggle = () => {
      let on = true;
      const v = petLSGet(BARKS_PREFS_KEY, '');
      if (v === 'false' || v === '0') on = false;
      else if (v === 'true' || v === '1') on = true;
      barks.checked = on;
    };
    syncBarksToggle();
    barks.addEventListener('change', () => { setPetPref('barks', !!barks.checked); });
  }
  petNameInputs().forEach(bindPetNameInput);
  syncPetNameInput();
  syncPetPrefToggles();
  window.addEventListener('resize', () => { if (!$('#settings-overlay').hidden) positionMascotForSheet(); });
  applyTheme(document.documentElement.dataset.theme, false);
  const locBtn = $('#location-save');
  const locInput = $('#location-input');
  if (locBtn) locBtn.addEventListener('click', () => { saveLocation(); });
  if (locInput) {
    locInput.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') {
        ev.preventDefault();
        saveLocation();
      }
    });
  }
  syncLocationField(false);
  const pinBtn = $('#pin-save');
  const pinCur = $('#pin-current');
  const pinNew = $('#pin-new');
  if (pinBtn) pinBtn.addEventListener('click', () => { savePin(); });
  [pinCur, pinNew].forEach((el) => {
    if (!el) return;
    el.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') {
        ev.preventDefault();
        savePin();
      }
    });
  });
  const gSave = $('#g-save');
  if (gSave) gSave.addEventListener('click', () => { saveGoogleConfig(); });
  const gConnect = $('#g-connect');
  if (gConnect) gConnect.addEventListener('click', () => { connectGoogle(); });
  const gDisc = $('#g-disconnect');
  if (gDisc) gDisc.addEventListener('click', () => { disconnectGoogle(); });
  const gCid = $('#g-client-id');
  const gSec = $('#g-client-secret');
  [gCid, gSec].forEach((el) => {
    if (!el) return;
    el.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') {
        ev.preventDefault();
        saveGoogleConfig();
      }
    });
  });
  ['g-notify-events', 'g-notify-mail'].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.addEventListener('change', () => { saveGoogleNotify(); });
  });
  ['g-lead-min', 'g-quiet-start', 'g-quiet-end'].forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.addEventListener('change', () => { saveGoogleNotify(); });
  });
}

/* ------------------------------------------------------------------ */
/* companion announcements (Google Calendar + Gmail)                    */
/* ------------------------------------------------------------------ */
const ANN_TS_KEY = 'inkwell.announce.ts';
const ANN_SEEN_KEY='inkwell.announce.seen';

function annStorageGet(key, fallback) {
  try {
    const v = localStorage.getItem(key);
    return v === null ? fallback : v;
  } catch (e) { return fallback; }
}

function annStorageSet(key, val) {
  try { localStorage.setItem(key, val); } catch (e) { /* ignore */ }
}

function speechEnabled() {
  const raw = annStorageGet('inkwell.mascot.speech', '');
  if (raw === 'false') return false;
  if (raw === 'true') return true;
  return !(CFG.mascot && CFG.mascot.speech === false);
}

async function pollAnnouncements() {
  if (document.hidden) return;
  const since = Number(annStorageGet(ANN_TS_KEY, '0')) || 0;
  let d = null;
  try {
    d = await getJSON('/api/announcements?since=' + encodeURIComponent(String(since)));
  } catch (e) { return; }
  if (!d || typeof d !== 'object' || !Array.isArray(d.items)) return;
  const now = (typeof d.now === 'number' && isFinite(d.now)) ? d.now : Date.now();
  let seen = [];
  try {
    const raw = JSON.parse(annStorageGet(ANN_SEEN_KEY, '[]'));
    if (Array.isArray(raw)) seen = raw.filter((x) => typeof x === 'string');
  } catch (e) { seen = []; }
  const seenSet = new Set(seen);
  const items = d.items
    .filter((it) => it && typeof it.id === 'string' && typeof it.ts === 'number')
    .slice()
    .sort((a, b) => a.ts - b.ts);
  let newest = since;
  items.forEach((it) => {
    if (it.ts > newest) newest = it.ts;
    if (seenSet.has(it.id)) return;
    seenSet.add(it.id);
    seen.push(it.id);
    const until = typeof it.until === 'number' ? it.until : it.ts;
    const fresh = now <= until && it.ts >= now - 45 * 60000;
    if (!fresh) return;
    if (!speechEnabled()) return;
    const ctl = (typeof window !== 'undefined' && window.inky) || inky;
    if (!ctl || typeof ctl.say !== 'function') return;
    try {
      if (it.kind === 'mail') ctl.say(String(it.text || ''), 4500);
      else ctl.say(String(it.text || ''), 5500);
    } catch (e) { /* ignore */ }
    try {
      if (typeof ctl.setMood === 'function') {
        ctl.setMood('wow');
        setTimeout(() => {
          try { computeMood(); } catch (e2) { /* ignore */ }
        }, 1400);
      }
    } catch (e) { /* ignore */ }
  });
  annStorageSet(ANN_SEEN_KEY, JSON.stringify(seen.slice(-60)));
  const nextTs = Math.max(now, newest);
  if (nextTs > since) annStorageSet(ANN_TS_KEY, String(nextTs));
  else if (!items.length) annStorageSet(ANN_TS_KEY, String(now));
}

/* ------------------------------------------------------------------ */
/* pet assistant: ask · timers · smart barks                            */
/* ------------------------------------------------------------------ */
const TIMER_FIRED_KEY = 'inkwell.timers.fired';
const BARKS_LAST_KEY = 'inkwell.barks.last';
const BARKS_PREFS_KEY = 'inkwell.mascot.barks';
let askInFlight = false;
let firedTimers = null;
let timerAudioCtx = null;
let barksPrevAgents = null;
let barksLastThrottle = 0;

function petLSGet(key, fallback) {
  try {
    const v = localStorage.getItem(key);
    return v === null ? fallback : v;
  } catch (e) { return fallback; }
}

function petLSSet(key, val) {
  try { localStorage.setItem(key, val); } catch (e) { /* ignore */ }
}

function petController() {
  return (typeof window !== 'undefined' && window.inky) || inky;
}

function petSay(text, ms) {
  const ctl = petController();
  if (!ctl) return;
  const dur = typeof ms === 'number' && ms > 0 ? ms : 4500;
  try {
    if (typeof ctl.alert === 'function') ctl.alert(String(text), dur);
    else if (typeof ctl.say === 'function') ctl.say(String(text), dur);
  } catch (e) { /* ignore */ }
}

function loadFiredTimers() {
  if (firedTimers) return firedTimers;
  try {
    const a = JSON.parse(petLSGet(TIMER_FIRED_KEY, '[]'));
    firedTimers = new Set(Array.isArray(a) ? a.filter((x) => typeof x === 'string') : []);
  } catch (e) {
    firedTimers = new Set();
  }
  return firedTimers;
}

function rememberFiredTimer(id) {
  const set = loadFiredTimers();
  set.add(id);
  const last = Array.from(set).slice(-20);
  firedTimers = new Set(last);
  petLSSet(TIMER_FIRED_KEY, JSON.stringify(last));
}

const TIMER_UNITS = {
  s: 1, sec: 1, secs: 1, second: 1, seconds: 1,
  m: 60, min: 60, mins: 60, minute: 60, minutes: 60,
  h: 3600, hr: 3600, hrs: 3600, hour: 3600, hours: 3600,
};

function parseTimerIntent(text) {
  if (typeof text !== 'string') return null;
  const raw = text.trim().replace(/\s+/g, ' ');
  if (!raw) return null;
  const s = raw.toLowerCase();
  const clampSec = (n) => Math.max(5, Math.min(86400, n));
  const cleanLabel = (t) => {
    if (typeof t !== 'string') return '';
    return t.trim().replace(/^to\s+/i, '').replace(/[.!?,;:\s]+$/, '').trim();
  };
  const toSec = (num, unit, defaultMult) => {
    const n = parseFloat(num);
    if (!isFinite(n)) return null;
    const mult = unit ? (TIMER_UNITS[unit.toLowerCase()] || defaultMult) : defaultMult;
    return clampSec(Math.round(n * mult));
  };
  const U = '(seconds?|secs?|s|minutes?|mins?|m|hours?|hrs?|h)';

  // nap / sleep (no unit -> minutes)
  let m = new RegExp('^(?:nap|sleep)\\s+(?:for\\s+)?(\\d+(?:\\.\\d+)?)\\s*' + U + '?$', 'i').exec(s);
  if (m) {
    const sec = toSec(m[1], m[2], 60);
    if (sec !== null) return { kind: 'timer', label: 'Nap', inSec: sec };
  }

  // timer 10 / timer 10 min / set a timer for 5 minutes / timer for 90 seconds (no unit -> seconds)
  m = new RegExp('^(?:set\\s+(?:a\\s+)?timer|timer)\\s+(?:for\\s+)?(\\d+(?:\\.\\d+)?)\\s*' + U + '?$', 'i').exec(s);
  if (m) {
    const sec = toSec(m[1], m[2], 1);
    if (sec !== null) return { kind: 'timer', label: 'Timer', inSec: sec };
  }

  // remind me in 20 min to stretch (no unit -> minutes)
  m = new RegExp('^remind\\s+me\\s+in\\s+(\\d+(?:\\.\\d+)?)\\s*' + U + '?(?:\\s+(?:to\\s+)?(.*))?$', 'i').exec(s);
  if (m) {
    const sec = toSec(m[1], m[2], 60);
    if (sec !== null) {
      const label = cleanLabel(m[3]) || 'Reminder';
      return { kind: 'remind', label: label, inSec: sec };
    }
  }

  // remind me at 4:30 to ... / at 4pm to ... / at 16:00 ...
  m = /^remind\s+me\s+at\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?(?:\s+(?:to\s+)?(.*))?$/i.exec(s);
  if (m) {
    let hh = Number(m[1]);
    const mm = m[2] !== undefined ? Number(m[2]) : 0;
    const ap = m[3] ? m[3].toLowerCase() : '';
    if (ap) {
      if (hh < 1 || hh > 12) return null;
      hh = (hh % 12) + (ap === 'pm' ? 12 : 0);
    }
    if (hh > 23 || mm > 59) return null;
    const now = new Date();
    let target = new Date(now.getFullYear(), now.getMonth(), now.getDate(), hh, mm, 0, 0);
    if (target.getTime() <= now.getTime()) {
      target = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1, hh, mm, 0, 0);
    }
    const inSec = clampSec(Math.round((target.getTime() - now.getTime()) / 1000));
    const label = cleanLabel(m[4]) || 'Reminder';
    return { kind: 'remind', label: label, inSec: inSec };
  }
  return null;
}

function parseFocusIntent(text) {
  if (typeof text !== 'string') return null;
  const raw = text.trim().replace(/\s+/g, ' ');
  if (!raw) return null;
  const s = raw.toLowerCase();
  if (/^(?:focus\s+(?:cancel|stop|off)|(?:cancel|stop|end)\s+focus)$/.test(s)) {
    return { kind: 'focus-cancel' };
  }
  if (/^focus(\s+mode)?$/.test(s)) {
    return { kind: 'focus', minutes: 25, inSec: 1500, label: 'Focus' };
  }
  const m = /^(?:focus(?:\s+session)?|focus\s+for)\s+(\d+(?:\.\d+)?)\s*(m|mins?|minutes?|h|hrs?|hours?)?$/.exec(s);
  if (!m) return null;
  const n = parseFloat(m[1]);
  if (!isFinite(n) || n <= 0) return null;
  const mult = m[2] && /^h/.test(m[2]) ? 60 : 1;
  let minutes = Math.round(n * mult);
  if (!isFinite(minutes) || minutes <= 0) return null;
  minutes = Math.max(1, Math.min(240, minutes));
  return { kind: 'focus', minutes: minutes, inSec: minutes * 60, label: 'Focus' };
}

function fmtTimerDur(sec) {
  const s = Math.max(0, Math.round(Number(sec) || 0));
  if (s >= 3600 && s % 3600 === 0) return (s / 3600) + ' h';
  if (s >= 3600) return Math.floor(s / 3600) + ' h ' + Math.round((s % 3600) / 60) + ' min';
  if (s >= 60 && s % 60 === 0) return (s / 60) + ' min';
  if (s >= 60) return Math.floor(s / 60) + ' min ' + Math.round(s % 60) + ' sec';
  return s + ' sec';
}

function fmtTimerLeft(ms) {
  const total = Math.max(0, Math.ceil((Number(ms) || 0) / 1000));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  if (h >= 1) return h + ':' + String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
  return String(m).padStart(2, '0') + ':' + String(s).padStart(2, '0');
}

function fmtHourShort(timeStr) {
  const d = new Date(String(timeStr) + ':00');
  if (isNaN(d.getTime())) return '';
  const h = d.getHours();
  return (h % 12 || 12) + ' ' + (h >= 12 ? 'PM' : 'AM');
}

function hourlyNext3() {
  const w = S.weather;
  if (!w || w.ok === false || !Array.isArray(w.hourly)) return [];
  const now = Date.now();
  return w.hourly
    .filter((x) => {
      if (!x || typeof x.time !== 'string') return false;
      const t = new Date(x.time + ':00').getTime();
      return !isNaN(t) && t >= now;
    })
    .sort((a, b) => new Date(a.time + ':00').getTime() - new Date(b.time + ':00').getTime())
    .slice(0, 3);
}

function rainRule() {
  const next = hourlyNext3();
  if (!next.length) return null;
  let best = null;
  next.forEach((x) => {
    if (x && typeof x.precip === 'number' && isFinite(x.precip)) {
      if (!best || x.precip > best.precip) best = x;
    }
  });
  if (!best) return null;
  const snow = next.some((x) => {
    const c = Number(x && x.code);
    return (c >= 71 && c <= 77) || c === 85 || c === 86;
  });
  // server.py fetch_weather supplies precipitation_probability (0-100)
  if (best.precip >= 45) return { type: snow ? 'snow' : 'rain', hour: best.time, precip: best.precip };
  return null;
}

function nextEventLine() {
  const todayKey = dateKey(new Date());
  const t0 = localDateTimeMs(todayKey, null);
  const list = calUpcoming().filter((ev) =>
    ev.source !== 'holiday' || Math.round((ev.startMs - t0) / 86400000) <= 14);
  if (!list.length) return 'Nothing on the calendar.';
  const ev = list[0];
  if (ev.source === 'holiday') {
    const days = Math.round((ev.startMs - t0) / 86400000);
    return 'Next up: ' + ev.title + ' — ' + (days <= 0 ? 'today' : 'in ' + days + ' d') + '.';
  }
  const now = Date.now();
  let when = '';
  if (ev.time) when = fmtTime12(ev.time);
  else if (ev.allDay) when = 'all day';
  else when = fmtEventDate(ev.date);
  const diff = ev.startMs - now;
  let rel;
  if (diff <= 0) rel = (ev.allDay && ev.date === dateKey(new Date())) ? 'today' : 'starting now';
  else if (diff < 3600000) rel = 'in ' + Math.max(1, Math.round(diff / 60000)) + ' min';
  else if (diff < 86400000) {
    const hh = Math.round(diff / 3600000);
    rel = 'in ' + hh + (hh === 1 ? ' hour' : ' hours');
  } else {
    const dd = Math.round(diff / 86400000);
    rel = 'in ' + dd + (dd === 1 ? ' day' : ' days');
  }
  return 'Next up: ' + ev.title + (ev.time && when ? ', ' + when : '') + ' — ' + rel + '.';
}

function petSummaryParts() {
  const w = S.weather;
  let weather = '';
  if (w && w.ok !== false && w.now && typeof w.now.temp === 'number') {
    const info = wmoInfo(w.now.code);
    weather = Math.round(w.now.temp) + '° and ' + String(info.label || 'clear').toLowerCase() + '.';
  } else {
    weather = 'No weather data.';
  }
  const next = nextEventLine();
  const extra = [];
  if (S.mail && typeof S.mail === 'object' && S.mail.connected !== false) {
    const n = typeof S.mail.unread === 'number' && isFinite(S.mail.unread) ? S.mail.unread : 0;
    const nTxt = n > 9999 ? '9,999+' : n.toLocaleString('en-US');
    extra.push(nTxt + ' unread mail.');
  }
  if (Array.isArray(S.timers) && S.timers.length) {
    extra.push(S.timers.length + (S.timers.length === 1 ? ' timer' : ' timers') + ' running.');
  }
  return { weather: weather, next: next, extra: extra.join(' ') };
}

function petSummaryText() {
  const p = petSummaryParts();
  return [p.weather, p.next, p.extra].filter(Boolean).join(' ').replace(/\s+/g, ' ').trim();
}

function petBriefingText() {
  const p = petSummaryParts();
  return [p.weather, p.next, p.extra].filter(Boolean).join('\n');
}

/* ---- daily briefing (once per day, inkwell.briefing.date) ---- */
const BRIEFING_DATE_KEY = 'inkwell.briefing.date';
let briefingBusy = false;

function briefingTodayKey() {
  return dateKey(new Date());
}

function briefingShownToday() {
  return petLSGet(BRIEFING_DATE_KEY, '') === briefingTodayKey();
}

function briefingPending() {
  return !briefingShownToday();
}

async function ensureBriefingData() {
  const jobs = [];
  if (!S.weather && !S.weatherTried) jobs.push(pollWeather());
  if (!S.calendar) jobs.push(pollCalendar());
  if (!S.mail) jobs.push(pollMail());
  if (!jobs.length) return;
  const all = Promise.all(jobs.map((p) => Promise.resolve(p).catch(() => {})));
  await Promise.race([all, new Promise((r) => setTimeout(r, 2500))]);
}

async function maybeDailyBriefing(trigger) {
  if (briefingBusy) return false;
  if (welcomeBackBusy) return false;
  if (document.hidden) return false;
  if (!briefingPending()) return false;
  briefingBusy = true;
  try {
    await ensureBriefingData();
    if (document.hidden || !briefingPending()) return false;
    const text = petBriefingText();
    petLSSet(BRIEFING_DATE_KEY, briefingTodayKey());
    petSay(text, 6500);
    return true;
  } catch (e) {
    return false;
  } finally {
    briefingBusy = false;
  }
}

/* ---- focus sessions ---- */
const FOCUS_LOG_KEY = 'inkwell.focus.log';

function nowSrvMs() {
  return Date.now() + (Number(S.timersSkew) || 0);
}

function focusTimers() {
  return (Array.isArray(S.timers) ? S.timers : [])
    .filter((t) => t && t.kind === 'focus' && typeof t.dueAt === 'number');
}

function focusTimerActive() {
  return focusTimers().length > 0;
}

function focusLogRead() {
  try {
    const o = JSON.parse(petLSGet(FOCUS_LOG_KEY, '{}'));
    if (o && typeof o === 'object' && o.days && typeof o.days === 'object') return o;
  } catch (e) { /* ignore */ }
  return { days: {} };
}

function focusLogWrite(o) {
  const days = (o && o.days) || {};
  const keys = Object.keys(days).sort();
  if (keys.length > 60) {
    keys.slice(0, keys.length - 60).forEach((k) => { delete days[k]; });
  }
  petLSSet(FOCUS_LOG_KEY, JSON.stringify({ days: days }));
}

function recordFocusDone() {
  const log = focusLogRead();
  const k = dateKey(new Date());
  log.days[k] = (Number(log.days[k]) || 0) + 1;
  focusLogWrite(log);
  return log;
}

function focusStats() {
  const days = focusLogRead().days || {};
  const today = Number(days[dateKey(new Date())]) || 0;
  let streak = 0;
  const d = new Date();
  if (!(Number(days[dateKey(d)]) > 0)) d.setDate(d.getDate() - 1);
  for (let i = 0; i < 400; i++) {
    if (Number(days[dateKey(d)]) > 0) {
      streak++;
      d.setDate(d.getDate() - 1);
    } else {
      break;
    }
  }
  return { today: today, streak: streak };
}

async function cancelFocusSession() {
  const ids = focusTimers().map((t) => t.id);
  if (!ids.length) {
    petSay('No focus session running.', 4500);
    return;
  }
  let timersOut = null;
  for (const id of ids) {
    try {
      const r = await postJSONBody('/api/timers/cancel', { id: id });
      if (r && r.data && Array.isArray(r.data.timers)) timersOut = r.data.timers;
    } catch (e) { /* ignore */ }
  }
  if (timersOut) S.timers = timersOut;
  else S.timers = (Array.isArray(S.timers) ? S.timers : []).filter((t) => !(t && t.kind === 'focus'));
  renderTimers();
  try { pollTimers(); } catch (e) { /* ignore */ }
  try { computeMood(); } catch (e) { /* ignore */ }
  try { computeMascotMood(); } catch (e) { /* ignore */ }
  petSay('Focus cancelled.', 5000);
  try { petReactAnim('focus', 350); } catch (e) { /* ignore */ }
}

/* ---- mascot moods (happy / neutral / sleepy / excited) ---- */
const MASCOT_MOOD_KEY = 'inkwell.mascot.mood';
const MASCOT_MOODS = ['happy', 'neutral', 'sleepy', 'excited'];
const MASCOT_ACTIVITY_POINTS = { boop: 0.5, pet: 1.5, play: 2.5, treat: 2.5, focus: 2 };

function mascotMoodRead() {
  try {
    const o = JSON.parse(petLSGet(MASCOT_MOOD_KEY, '{}'));
    if (o && typeof o === 'object') return o;
  } catch (e) { /* ignore */ }
  return {};
}

function mascotMoodWrite(st) {
  petLSSet(MASCOT_MOOD_KEY, JSON.stringify(st));
}

function currentMascotMood() {
  const m = mascotMoodRead().mood;
  return MASCOT_MOODS.indexOf(m) !== -1 ? m : 'neutral';
}

function applyMascotMoodUI(mood) {
  const el = $('#rail-mood');
  if (!el) return;
  const m = MASCOT_MOODS.indexOf(mood) !== -1 ? mood : 'neutral';
  el.textContent = 'mood: ' + m;
  el.dataset.mood = m;
  el.hidden = false;
  try { renderPetTab(); } catch (e) { /* ignore */ }
}

function computeMascotMood() {
  const prev = mascotMoodRead();
  const now = Date.now();
  const updatedAt = typeof prev.updatedAt === 'number' && isFinite(prev.updatedAt) ? prev.updatedAt : now;
  let score = typeof prev.score === 'number' && isFinite(prev.score) ? prev.score : 0;
  score = Math.max(0, Math.min(10, score - Math.max(0, (now - updatedAt) / 60000) * 0.05));
  const rec = (k, ms) => typeof prev[k] === 'number' && now - prev[k] <= ms;
  const hour = new Date().getHours();
  let mood;
  if (focusTimerActive()) mood = 'sleepy';
  else if (score >= 5 || rec('lastPlay', 180000) || rec('lastTreat', 180000)) mood = 'excited';
  else if (hour >= 23 || hour < 6) mood = 'sleepy';
  else if (score >= 1 || rec('lastPet', 600000) || rec('lastBoop', 600000)) mood = 'happy';
  else if (now - S.lastInteraction > 600000) mood = 'sleepy';
  else mood = 'neutral';
  const next = Object.assign({}, prev, { mood: mood, score: Math.round(score * 100) / 100, updatedAt: now });
  mascotMoodWrite(next);
  applyMascotMoodUI(mood);
  return mood;
}

function noteMascotActivity(kind) {
  const k = String(kind || '');
  const pts = MASCOT_ACTIVITY_POINTS[k];
  if (!pts) return computeMascotMood();
  const prev = mascotMoodRead();
  const now = Date.now();
  const updatedAt = typeof prev.updatedAt === 'number' && isFinite(prev.updatedAt) ? prev.updatedAt : now;
  let score = typeof prev.score === 'number' && isFinite(prev.score) ? prev.score : 0;
  score = Math.max(0, score - Math.max(0, (now - updatedAt) / 60000) * 0.05);
  score = Math.max(0, Math.min(10, score + pts));
  const field = 'last' + k.charAt(0).toUpperCase() + k.slice(1);
  const next = Object.assign({}, prev, { score: Math.round(score * 100) / 100, updatedAt: now });
  next[field] = now;
  mascotMoodWrite(next);
  return computeMascotMood();
}

/* ---- last-seen tracking (drives missed-you; retired inkwell.mascot.stats) ---- */
const MISSED_MS = 2 * 86400000;
const SEEN_KEY = 'inkwell.mascot.seen';
const LEGACY_STATS_KEY = 'inkwell.mascot.stats';
let welcomeBackBusy = false;

function seenRead() {
  try {
    const o = JSON.parse(petLSGet(SEEN_KEY, '{}'));
    if (o && typeof o === 'object' && !Array.isArray(o)) return o;
  } catch (e) { /* ignore */ }
  return {};
}

function seenWrite(m) {
  petLSSet(SEEN_KEY, JSON.stringify(m && typeof m === 'object' ? m : {}));
}

function mascotSeenAway() {
  const id = currentCharId();
  const now = Date.now();
  const map = seenRead();
  let last = map[id];
  if (!(typeof last === 'number' && isFinite(last) && last > 0)) {
    // one-time carry-over from the retired stats record
    try {
      const old = JSON.parse(petLSGet(LEGACY_STATS_KEY, '{}'));
      const rec = old && typeof old === 'object' ? old[id] : null;
      if (rec && typeof rec.lastSeen === 'number' && isFinite(rec.lastSeen) && rec.lastSeen > 0) last = rec.lastSeen;
    } catch (e) { /* ignore */ }
  }
  let awayMs = 0;
  if (typeof last === 'number' && isFinite(last) && last > 0) awayMs = Math.max(0, now - Math.min(last, now));
  map[id] = now;
  seenWrite(map);
  try { localStorage.removeItem(LEGACY_STATS_KEY); } catch (e) { /* ignore */ }
  return { awayMs: awayMs, days: Math.floor(awayMs / 86400000) };
}

function mascotSeenTouch() {
  const map = seenRead();
  map[currentCharId()] = Date.now();
  seenWrite(map);
}

/* ---- missed-you (2+ days away) ---- */
function scheduleMissedYou(days) {
  if (!(days >= 2) || welcomeBackBusy) return false;
  welcomeBackBusy = true;
  const ctl = petController();
  setTimeout(() => {
    if (document.hidden) { welcomeBackBusy = false; return; }
    try {
      if (ctl && typeof ctl.welcomeBack === 'function') ctl.welcomeBack(days);
      else petSay('Welcome back, ' + currentPetName() + '! I kept your seat warm.', 5600);
    } catch (e) { /* ignore */ }
    setTimeout(() => {
      welcomeBackBusy = false;
      if (briefingPending() && !document.hidden) maybeDailyBriefing('open');
    }, 5800);
  }, 2200);
  return true;
}

/* ---- pet rename (inkwell.mascot.name) ---- */
const PET_NAME_KEY = 'inkwell.mascot.name';

function cleanPetName(v) {
  if (typeof v !== 'string') return '';
  return v.replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 20);
}

function storedPetName() {
  return cleanPetName(petLSGet(PET_NAME_KEY, ''));
}

function defaultPetName() {
  const id = currentCharId();
  const c = charList().find((x) => x && x.id === id);
  return (c && c.name) || 'Inky';
}

function currentPetName() {
  if (inky && typeof inky.name === 'function') {
    try { const n = inky.name(); if (n) return n; } catch (e) { /* ignore */ }
  }
  return storedPetName() || defaultPetName();
}

function setPetName(v) {
  const nm = cleanPetName(v);
  let out = null;
  if (inky && typeof inky.setName === 'function') {
    try { out = inky.setName(nm); } catch (e) { out = null; }
  }
  if (out === null || out === undefined) {
    if (nm) petLSSet(PET_NAME_KEY, nm);
    else { try { localStorage.removeItem(PET_NAME_KEY); } catch (e) { /* ignore */ } }
    out = nm || defaultPetName();
  }
  try { syncPetNameInput(); } catch (e) { /* ignore */ }
  try { renderPetTab(); } catch (e) { /* ignore */ }
  return out;
}

function syncPetNameInput(except) {
  const val = storedPetName();
  const def = defaultPetName();
  petNameInputs().forEach((inp) => {
    inp.placeholder = def;
    if (inp === except) return;
    if (inp.value !== val) inp.value = val;
  });
  const canName = document.getElementById('pet-can-name');
  if (canName) canName.textContent = currentPetName();
}

/* ---- accessories (art lane supplies public/assets/accessories/; absent = no-op) ---- */
let accessoryCatalog = { available: false, unlocks: [] };
const WEAR_KEY = 'inkwell.mascot.wear';

function unlockedAccessoriesFor(id) {
  const ups = (accessoryCatalog && Array.isArray(accessoryCatalog.unlocks)) ? accessoryCatalog.unlocks : [];
  if (!ups.length) return [];
  let counts = {};
  try {
    const o = JSON.parse(petLSGet('inkwell.mascot.pets', '{}'));
    if (o && typeof o === 'object') counts = o;
  } catch (e) { counts = {}; }
  const n = Number(counts && counts[id]) || 0;
  // at <= 0 means free/always unlocked; positive thresholds keep the per-pet pet-count rule.
  return ups.filter((u) => {
    if (!u || !u.id) return false;
    const at = Number(u.at);
    return isFinite(at) && (at <= 0 || n >= at);
  });
}

function wearRead() {
  let o = null;
  try { o = JSON.parse(petLSGet(WEAR_KEY, '')); } catch (e) { o = null; }
  return (o && typeof o === 'object' && !Array.isArray(o)) ? o : {};
}

function wearWrite(o) {
  petLSSet(WEAR_KEY, JSON.stringify(o && typeof o === 'object' ? o : {}));
}

function wornAccessoryIdsFor(id) {
  const cid = String(id || currentCharId());
  const wear = wearRead();
  const sel = Array.isArray(wear[cid]) ? wear[cid].map((x) => String(x)) : [];
  if (!sel.length) return [];
  const chosen = new Set(sel);
  const unlocked = new Set(unlockedAccessoriesFor(cid).map((u) => u.id));
  const ups = (accessoryCatalog && Array.isArray(accessoryCatalog.unlocks)) ? accessoryCatalog.unlocks : [];
  // Catalog order is the stacking order (bottom to top).
  return ups.filter((u) => u && u.id && chosen.has(u.id) && unlocked.has(u.id)).map((u) => u.id);
}

function wornAccessoryEntriesFor(id) {
  const cid = String(id || currentCharId());
  const ids = wornAccessoryIdsFor(cid);
  const ups = (accessoryCatalog && Array.isArray(accessoryCatalog.unlocks)) ? accessoryCatalog.unlocks : [];
  const byId = {};
  ups.forEach((u) => { if (u && u.id) byId[u.id] = u; });
  return ids.map((x) => byId[x]).filter(Boolean);
}

function toggleWornAccessory(id) {
  const cid = currentCharId();
  const aid = String(id || '');
  const ups = (accessoryCatalog && Array.isArray(accessoryCatalog.unlocks)) ? accessoryCatalog.unlocks : [];
  if (!aid || !ups.some((u) => u && u.id === aid)) return;
  const ae = document.activeElement;
  const refocus = !!(ae && ae.classList && ae.classList.contains('pacc-chip') && ae.dataset && ae.dataset.acc === aid);
  const wear = wearRead();
  let sel = Array.isArray(wear[cid]) ? wear[cid].map((x) => String(x)) : [];
  if (sel.indexOf(aid) === -1) sel.push(aid);
  else sel = sel.filter((x) => x !== aid);
  wear[cid] = sel;
  wearWrite(wear);
  try { syncAccessories(); } catch (e) { /* ignore */ }
  try { syncPetStage(); } catch (e) { /* ignore */ }
  try {
    renderPetAccessories();
    if (refocus) {
      const box = $('#pet-accessories');
      const again = box ? box.querySelector('.pacc-chip[data-acc="' + aid + '"]') : null;
      if (again) { try { again.focus(); } catch (e) { /* ignore */ } }
    }
  } catch (e) { /* ignore */ }
}

function syncAccessories() {
  const ctl = petController();
  const entries = wornAccessoryEntriesFor(currentCharId());
  const ids = entries.map((u) => u.id);
  if (ctl && typeof ctl.setAccessories === 'function') {
    try { ctl.setAccessories(entries); } catch (e) { /* ignore */ }
  }
  return ids;
}

function accessorySnapshot() {
  const st = (inky && typeof inky._state === 'function') ? inky._state() : {};
  return {
    catalog: accessoryCatalog,
    unlocked: unlockedAccessoriesFor(currentCharId()).map((u) => u.id),
    active: Array.isArray(st.accessories) ? st.accessories : [],
    ready: Array.isArray(st.accessoriesReady) ? st.accessoriesReady : [],
  };
}

async function fetchAccessoryCatalog() {
  let cat = { available: false, unlocks: [] };
  try {
    const r = await getJSON('/api/accessories');
    if (r && typeof r === 'object' && Array.isArray(r.unlocks)) {
      cat = { available: !!r.available, unlocks: r.unlocks };
    }
  } catch (e) { /* absent art / old server -> skip gracefully */ }
  accessoryCatalog = cat;
  const ctl = petController();
  if (ctl && typeof ctl.setAccessoryCatalog === 'function') {
    try { ctl.setAccessoryCatalog(cat); } catch (e) { /* ignore */ }
  }
  return cat;
}

let briefingInteractionTimer = null;

function scheduleInteractionBriefing() {
  if (briefingInteractionTimer) return;
  briefingInteractionTimer = setTimeout(() => {
    briefingInteractionTimer = null;
    if (briefingPending()) maybeDailyBriefing('interact');
  }, 300);
}

/* ---- companion reaction animations (v1.17.6: 10 new sheet animations) ---- */
// Idle wander picks from the same pool inside mascot.js; here interactions
// (pet / boop / treat / focus) queue a matching reaction animation right after
// the interaction's own beats. Existing mascot line + voice keys still fire as
// before; sleep / focus and reduced-motion suppress reactions.
const PET_REACT_ANIMS = {
  pet: ['heart', 'laugh', 'wave'],
  boop: ['laugh', 'heart', 'wave'],
  treat: ['munch', 'laugh', 'heart'],
  play: ['jump', 'spin', 'laugh'],
  focus: ['stretch', 'yawn', 'wave'],
};
const PET_REACT_DELAY = { pet: 150, boop: 420, treat: 1600, play: 3500, focus: 350 };
const PET_REACT_HOLD = { pet: 1600, boop: 1400, treat: 1500, play: 1400, focus: 1600 };
let petReactTimer = null;

function petReactCancel() {
  if (petReactTimer) { clearTimeout(petReactTimer); petReactTimer = null; }
}

function petReactAnim(kind, delayMs) {
  const pool = PET_REACT_ANIMS[kind];
  if (!pool || !inky) return;
  petReactCancel();
  const wait = Math.max(0, isFinite(Number(delayMs)) ? Number(delayMs) : (PET_REACT_DELAY[kind] || 0));
  const fire = () => {
    petReactTimer = null;
    if (!inky || typeof inky.play !== 'function') return;
    let st = null;
    try { st = typeof inky._state === 'function' ? inky._state() : null; } catch (e) { st = null; }
    if (st && (st.reducedMotion || st.mood === 'sleep')) return;
    if (S.petNap || focusTimerActive()) return;
    const anim = pool[Math.floor(Math.random() * pool.length)];
    if (st && Array.isArray(st.anims) && st.anims.indexOf(anim) === -1) return;
    try {
      inky.play(anim, PET_REACT_HOLD[kind] || 1400);
      // Matching line + voice key for the reaction animation when the pet carries one.
      if (typeof inky.sayKind === 'function' && typeof inky.pickLine === 'function' && inky.pickLine(anim)) {
        inky.sayKind(anim);
      }
    } catch (e) { /* ignore */ }
  };
  if (wait <= 0) fire();
  else petReactTimer = setTimeout(fire, wait);
}

function handleMascotInteract(kind) {
  try { noteMascotActivity(kind); } catch (e) { /* ignore */ }
  try { petHistoryNote(String(kind)); } catch (e) { /* ignore */ }
  if (String(kind) === 'pet') { try { syncAccessories(); } catch (e) { /* ignore */ } }
  if (briefingPending()) maybeDailyBriefing('pet');
  try { renderPetTab(); } catch (e) { /* ignore */ }
  try { petReactAnim(String(kind), PET_REACT_DELAY[String(kind)]); } catch (e) { /* ignore */ }
}

/* ------------------------------------------------------------------ */
/* Pet tab (v1.11.0) — companion, features, stats, customise           */
/* ------------------------------------------------------------------ */
const HISTORY_KEY = 'inkwell.mascot.history';
let petStage = null;
let petStageChar = null;
let petStageAccKey = '';

function petHistoryRead() {
  let o = null;
  try { o = JSON.parse(petLSGet(HISTORY_KEY, '')); } catch (e) { o = null; }
  const out = { firstSeen: 0, plays: 0, treats: 0 };
  if (o && typeof o === 'object' && !Array.isArray(o)) {
    if (typeof o.firstSeen === 'number' && isFinite(o.firstSeen) && o.firstSeen > 0) out.firstSeen = Math.min(o.firstSeen, Date.now());
    if (typeof o.plays === 'number' && isFinite(o.plays) && o.plays >= 0) out.plays = Math.floor(o.plays);
    if (typeof o.treats === 'number' && isFinite(o.treats) && o.treats >= 0) out.treats = Math.floor(o.treats);
  }
  return out;
}

function petHistoryWrite(o) {
  petLSSet(HISTORY_KEY, JSON.stringify({
    firstSeen: (o && o.firstSeen) || 0,
    plays: (o && o.plays) || 0,
    treats: (o && o.treats) || 0
  }));
}

function petHistoryEnsure() {
  const h = petHistoryRead();
  if (!h.firstSeen) {
    h.firstSeen = Date.now();
    petHistoryWrite(h);
  }
  return h;
}

function petHistoryNote(kind) {
  if (kind !== 'play' && kind !== 'treat') return;
  const h = petHistoryEnsure();
  if (kind === 'play') h.plays += 1;
  else h.treats += 1;
  petHistoryWrite(h);
}

function petHistorySnapshot() { return petHistoryEnsure(); }

function petTotalCount() {
  let o = {};
  try {
    const raw = JSON.parse(petLSGet('inkwell.mascot.pets', '{}'));
    if (raw && typeof raw === 'object') o = raw;
  } catch (e) { o = {}; }
  let n = 0;
  Object.keys(o).forEach((k) => {
    const v = Number(o[k]);
    if (isFinite(v) && v > 0) n += Math.floor(v);
  });
  return n;
}

function currentPetCount() {
  const ctl = petController();
  try {
    if (ctl && typeof ctl.petCount === 'function') return ctl.petCount();
  } catch (e) { /* ignore */ }
  let o = {};
  try { o = JSON.parse(petLSGet('inkwell.mascot.pets', '{}')) || {}; } catch (e) { o = {}; }
  const v = Number(o[currentCharId()]);
  return isFinite(v) && v > 0 ? Math.floor(v) : 0;
}

function fmtPetDate(ms) {
  const d = new Date(ms);
  if (isNaN(d.getTime())) return '—';
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

function setPetStat(sel, val) {
  const el = $(sel);
  if (!el) return;
  if (val == null) {
    el.textContent = '—';
    el.classList.add('dim');
  } else {
    el.textContent = String(val);
    el.classList.remove('dim');
  }
}

function renderPetAccessories() {
  const box = $('#pet-accessories');
  if (!box) return;
  refillScroll(box, () => {
    const ups = (accessoryCatalog && Array.isArray(accessoryCatalog.unlocks)) ? accessoryCatalog.unlocks : [];
    if (!ups.length) {
      box.appendChild(h('span', 'pa-empty', 'No accessories available yet.'));
      return;
    }
    const cid = currentCharId();
    const worn = new Set(wornAccessoryIdsFor(cid));
    box.appendChild(h('span', 'pm-k', 'Accessories'));
    ups.forEach((u) => {
      if (!u || !u.id) return;
      const on = worn.has(u.id);
      const chip = h('button', 'pacc-chip' + (on ? ' on' : ''), u.name || u.id);
      chip.type = 'button';
      chip.dataset.acc = u.id;
      chip.setAttribute('aria-pressed', on ? 'true' : 'false');
      chip.setAttribute('aria-label', u.name || u.id);
      chip.title = (u.name || u.id) + (on ? ' — worn, tap to take off' : ' — tap to wear');
      chip.addEventListener('click', () => { toggleWornAccessory(u.id); });
      box.appendChild(chip);
    });
  });
  wireScrollCue(box, { focus: false });
  box.setAttribute('aria-label', 'Accessories');
}

function syncPetStage() {
  if (!petStage) return;
  try {
    const cid = currentCharId();
    if (petStageChar !== cid) {
      petStageChar = cid;
      petStage.setCharacter(cid);
    }
    const ups = wornAccessoryEntriesFor(cid);
    const key = ups.map((u) => u.id).join(',');
    if (key !== petStageAccKey) {
      petStageAccKey = key;
      petStage.setAccessories(ups);
    }
    const asleep = S.petNap || focusTimerActive() ||
      !!(inky && typeof inky._state === 'function' && inky._state().mood === 'sleep');
    petStage.setAnim(asleep ? 'sleep' : 'idle');
  } catch (e) { /* ignore */ }
}

function reactPetStage(anim, ms) {
  if (!petStage || typeof petStage.setAnim !== 'function') return;
  try { petStage.setAnim(anim, ms); } catch (e) { /* ignore */ }
}

function initPetStage() {
  const cv = document.getElementById('pet-stage-canvas');
  if (!cv || petStage) return;
  if (!window.Inky || typeof window.Inky.mountPreview !== 'function') return;
  try {
    petStage = window.Inky.mountPreview(cv, { character: currentCharId(), active: S.page === 'pet' });
  } catch (e) { petStage = null; }
  if (petStage) {
    petStageChar = currentCharId();
    petStageAccKey = '';
    syncPetStage();
  }
}

function renderPetTab() {
  const page = document.getElementById('page-pet');
  if (!page) return;
  const name = currentPetName();
  const canName = $('#pet-can-name');
  if (canName) canName.textContent = name;
  const cid = currentCharId();
  const meta = charList().find((c) => c && c.id === cid) || { id: cid, name: name, tagline: '' };
  const charline = $('#pet-tab-charline');
  if (charline) charline.textContent = (meta.name || cid) + (meta.tagline ? ' · ' + meta.tagline : '');
  const stageBtn = $('#pet-stage');
  if (stageBtn) stageBtn.setAttribute('aria-label', 'Pet ' + (name || meta.name || 'pet'));
  const stageCv = document.getElementById('pet-stage-canvas');
  if (stageCv) stageCv.setAttribute('aria-label', (name || meta.name || 'Pet') + ' preview');

  const mood = currentMascotMood();
  const moodEl = $('#pet-tab-mood');
  if (moodEl) {
    moodEl.textContent = 'mood: ' + mood;
    moodEl.dataset.mood = mood;
  }

  renderPetAccessories();

  const hist = petHistoryEnsure();
  const focus = focusStats();
  const timersN = Array.isArray(S.timers) ? S.timers.length : 0;
  setPetStat('#pstat-timers', timersN);
  setPetStat('#pstat-pets', petTotalCount());
  setPetStat('#pstat-plays', hist.firstSeen ? hist.plays : null);
  setPetStat('#pstat-treats', hist.firstSeen ? hist.treats : null);
  setPetStat('#pstat-focus-today', hist.firstSeen ? focus.today : null);
  setPetStat('#pstat-focus-streak', hist.firstSeen ? focus.streak : null);

  const days = hist.firstSeen ? Math.max(1, Math.floor((Date.now() - hist.firstSeen) / 86400000) + 1) : null;
  const heroSince = $('#pet-hero-since');
  if (heroSince) heroSince.textContent = days ? (days + (days === 1 ? ' day' : ' days') + ' together') : '—';
  const daysTogether = $('#pet-days-together');
  if (daysTogether) daysTogether.textContent = hist.firstSeen ? ('Since ' + fmtPetDate(hist.firstSeen)) : '—';
  const firstSeenEl = $('#pstat-first-seen');
  if (firstSeenEl) firstSeenEl.textContent = hist.firstSeen ? fmtPetDate(hist.firstSeen) : '—';

  const focusActive = focusTimerActive();
  const focusLbl = $('#pet-act-focus-lbl');
  if (focusLbl) focusLbl.textContent = focusActive ? 'Stop focus' : 'Focus';
  const focusBtn = $('#pet-act-focus');
  if (focusBtn) focusBtn.setAttribute('aria-label', focusActive ? 'Stop focus session' : 'Start a focus session');

  const napBtn = document.querySelector('.pet-act[data-pet-action="nap"]');
  if (napBtn) napBtn.setAttribute('aria-pressed', S.petNap ? 'true' : 'false');

  syncPetNameInput();
  updateCharTiles();
  syncPetPrefToggles();
  syncPetStage();
  try { drawCharPreviews(); } catch (e) { /* ignore */ }
}

async function runPetAction(action) {
  const kind = String(action || '');
  const ctl = petController();
  try {
    if (kind === 'pet') {
      if (ctl && typeof ctl.petOnce === 'function') ctl.petOnce();
      else {
        handleMascotInteract('pet');
        petSay(ctl && typeof ctl.pickLine === 'function' ? ctl.pickLine('pet') : '♥', 4500);
      }
      reactPetStage('heart', 1000);
    } else if (kind === 'play') {
      if (ctl && typeof ctl.playToy === 'function') ctl.playToy();
      reactPetStage('spin', 1200);
    } else if (kind === 'treat') {
      if (ctl && typeof ctl.giveTreat === 'function') ctl.giveTreat();
      reactPetStage('munch', 1500);
    } else if (kind === 'nap') {
      S.petNap = true;
      if (ctl && typeof ctl.setMood === 'function') {
        try { ctl.setMood('sleep'); } catch (e) { /* ignore */ }
      }
      petSay(ctl && typeof ctl.pickLine === 'function' ? ctl.pickLine('sleep') : 'Zzz…', 4500);
    } else if (kind === 'wake') {
      S.petNap = false;
      if (ctl && typeof ctl.setMood === 'function') {
        try { ctl.setMood('idle'); } catch (e) { /* ignore */ }
      }
      computeMood();
      try { computeMascotMood(); } catch (e) { /* ignore */ }
      petSay('Up! Ready when you are.', 4000);
    } else if (kind === 'focus') {
      if (focusTimerActive()) {
        await cancelFocusSession();
      } else {
        S.petNap = false;
        await askPet('focus 25');
      }
    }
  } catch (e) { /* never throw */ }
  try { syncPetStage(); } catch (e) { /* ignore */ }
  try { renderPetTab(); } catch (e) { /* ignore */ }
}

function railAskVisible() {
  const rail = document.querySelector('.rail');
  if (!rail) return false;
  const r = rail.getBoundingClientRect();
  if (r.width <= 0 || r.height <= 0) return false;
  try {
    const cs = getComputedStyle(rail);
    return cs.display !== 'none' && cs.visibility !== 'hidden';
  } catch (e) { return true; }
}

function fillAskBar(text) {
  const form = $('#rail-ask');
  const input = $('#rail-ask-input');
  const btn = $('#hab-ask');
  if (!form || !input || !railAskVisible()) return false;
  if (form.hidden) {
    form.hidden = false;
    if (btn) btn.setAttribute('aria-expanded', 'true');
    try { voiceRefreshUI(); } catch (e) { /* ignore */ }
  }
  input.value = String(text == null ? '' : text);
  try {
    input.focus();
    const n = input.value.length;
    input.setSelectionRange(n, n);
  } catch (e) { /* ignore */ }
  return true;
}

async function petTry(el) {
  if (!el) return;
  const mode = el.dataset.try || '';
  const text = el.dataset.text || '';
  try {
    if (mode === 'bark') {
      const line = checkBarks(true);
      if (!line) petSay(barksEnabled() ? 'Nothing to bark about right now.' : 'Smart barks are off — turn them on in Settings → Behaviour.', 4500);
      return;
    }
    if (mode === 'ask') {
      if (text) await askPet(text);
      return;
    }
    if (text) {
      if (fillAskBar(text)) return;
      await askPet(text);
    }
  } catch (e) { /* never throw */ }
}

function setupPetTab() {
  initPetStage();
  const actions = $('#pet-actions');
  if (actions) {
    actions.addEventListener('click', (ev) => {
      const btn = ev.target && ev.target.closest ? ev.target.closest('[data-pet-action]') : null;
      if (!btn) return;
      runPetAction(btn.dataset.petAction);
    });
  }
  const stage = $('#pet-stage');
  if (stage) stage.addEventListener('click', () => { runPetAction('pet'); });
  const can = document.querySelector('.pet-can-card');
  if (can) {
    can.addEventListener('click', (ev) => {
      const btn = ev.target && ev.target.closest ? ev.target.closest('.pet-try') : null;
      if (!btn) return;
      petTry(btn);
    });
  }
  const sound = $('#pet-sound-toggle');
  if (sound) sound.addEventListener('change', () => { setPetPref('sound', !!sound.checked); });
  const barks = $('#pet-barks-toggle');
  if (barks) barks.addEventListener('change', () => { setPetPref('barks', !!barks.checked); });
  syncPetPrefToggles();
  renderPetTab();
}

function petWeatherText() {
  const w = S.weather;
  if (!w || w.ok === false || !w.now || typeof w.now.temp !== 'number') return 'No weather data yet.';
  const info = wmoInfo(w.now.code);
  const nowT = Math.round(w.now.temp);
  const feels = typeof w.now.feels === 'number' ? ' (feels ' + Math.round(w.now.feels) + '°)' : '';
  const today = Array.isArray(w.days) && w.days[0] ? w.days[0] : {};
  const hi = typeof today.max === 'number' ? 'High ' + Math.round(today.max) + '°' : '';
  const lo = typeof today.min === 'number' ? 'low ' + Math.round(today.min) + '°' : '';
  let out = nowT + '°' + feels + ' — ' + String(info.label || 'weather').toLowerCase() + '.';
  const hl = [hi, lo].filter(Boolean).join(', ');
  if (hl) out += ' ' + hl + '.';
  const r = rainRule();
  if (r && r.hour) {
    out += ' ' + (r.type === 'snow' ? 'Snow' : 'Rain') + ' possible around ' + fmtHourShort(r.hour) + '.';
  }
  return out;
}

function petMailText() {
  const m = S.mail && typeof S.mail === 'object' ? S.mail : null;
  if (!m) return 'No mail data yet.';
  if (m.connected === false) return 'Mail is not connected — connect Google in Settings.';
  const n = typeof m.unread === 'number' && isFinite(m.unread) ? m.unread : 0;
  const nTxt = n > 9999 ? '9,999+' : n.toLocaleString('en-US');
  const items = Array.isArray(m.items) ? m.items : [];
  const it = items.length ? items[0] : null;
  if (!it || typeof it !== 'object') return nTxt + ' unread.';
  const sender = it.from || it.fromAddress || '(unknown)';
  const subject = it.subject || it.snippet || '(no subject)';
  return nTxt + ' unread. Newest: ' + sender + ' — ' + subject + '.';
}

function petTimeText() {
  const d = new Date();
  const day = d.toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' });
  const timeStr = d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' });
  return "It's " + timeStr + ' on ' + day + '.';
}

function cleanPetReply(text) {
  let t = String(text == null ? '' : text);
  t = t.replace(/```+/g, ' ').replace(/`+/g, '');
  t = t.replace(/\*\*|__/g, '');
  t = t.split(/\r?\n/).map((ln) => ln.replace(/^\s*(?:#{1,6}\s+|[-*+]\s+|\d+\.\s+)/, '')).join(' ');
  t = t.replace(/\s+/g, ' ').trim();
  if (t.length > 220) t = t.slice(0, 219).replace(/\s+$/, '') + '…';
  return t;
}

async function askHermes(raw, form, input, sendBtn) {
  if (askInFlight) return;
  const pin = getStoredChatPin();
  if (!pin) {
    openPinOverlay();
    petSay('I need the PIN first — unlock me and ask again.', 6000);
    return;
  }
  askInFlight = true;
  S.askBusy = true;
  if (form) form.classList.add('asking');
  if (input) { input.disabled = true; input.value = ''; }
  if (sendBtn) sendBtn.disabled = true;
  petSay('Thinking…', 40000);
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 40000);
  let res = null;
  let data = null;
  try {
    res = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pin: pin, message: raw, style: 'pet' }),
      cache: 'no-store',
      signal: ctrl.signal,
    });
    try { data = await res.json(); } catch (e) { data = null; }
  } catch (e) {
    res = null;
    data = null;
  } finally {
    clearTimeout(timer);
  }
  try {
    if (res && res.status === 200 && data && data.ok) {
      const reply = cleanPetReply(data.reply);
      if (reply) petSay(reply, Math.min(12000, 3000 + reply.length * 60));
    } else if ((res && res.status === 401) || (data && data.error === 'pin')) {
      try { localStorage.removeItem(CHAT_PIN_KEY); } catch (e) { /* ignore */ }
      openPinOverlay();
      petSay('Wrong PIN — unlock me and ask again.', 6000);
    } else {
      petSay("I couldn't reach Hermes for that one.", 6000);
    }
  } finally {
    askInFlight = false;
    S.askBusy = false;
    if (form) form.classList.remove('asking');
    if (input) input.disabled = false;
    if (sendBtn) sendBtn.disabled = false;
  }
}

async function askPet(text) {
  try {
    const raw = String(text == null ? '' : text).trim();
    if (!raw) return;
    const form = $('#rail-ask');
    const input = $('#rail-ask-input');
    const sendBtn = $('#rail-ask-send');
    const clearInput = () => { if (input) input.value = ''; };

    // 0. daily briefing on the first ask of the day
    const isSummaryAsk = /what.?s up|brief|briefing|summary|status/i.test(raw);
    if (briefingPending()) {
      const shown = await maybeDailyBriefing('ask');
      if (shown && isSummaryAsk) { clearInput(); return; }
      if (shown) await new Promise((r) => setTimeout(r, 1600));
    }

    // 0b. focus session intent
    const fi = parseFocusIntent(raw);
    if (fi) {
      clearInput();
      if (fi.kind === 'focus-cancel') {
        await cancelFocusSession();
        return;
      }
      const active = focusTimers();
      if (active.length) {
        const left = Math.max(0, (active[0].dueAt || 0) - nowSrvMs());
        petSay('Focus is already running — ' + fmtTimerLeft(left) + ' left.', 5000);
        return;
      }
      let ok = false;
      try {
        const r = await postJSONBody('/api/timers', { kind: 'focus', label: 'Focus', inSec: fi.inSec });
        if (r && r.status === 200 && r.data && r.data.ok) {
          ok = true;
          if (Array.isArray(r.data.timers)) S.timers = r.data.timers;
        }
      } catch (e) { ok = false; }
      if (!ok) {
        petSay("Couldn't start focus.", 5000);
        return;
      }
      renderTimers();
      try { pollTimers(); } catch (e) { /* ignore */ }
      try { computeMood(); } catch (e) { /* ignore */ }
      try { computeMascotMood(); } catch (e) { /* ignore */ }
      petSay('Focus — ' + fmtTimerDur(fi.inSec) + ". I'll wake you.", 5000);
      return;
    }

    // 1. timer / reminder intent
    const ti = parseTimerIntent(raw);
    if (ti) {
      let ok = false;
      try {
        const r = await postJSONBody('/api/timers', { kind: ti.kind, label: ti.label, inSec: ti.inSec });
        if (r && r.status === 200 && r.data && r.data.ok) {
          ok = true;
          if (Array.isArray(r.data.timers)) {
            S.timers = r.data.timers;
            renderTimers();
          }
          try { pollTimers(); } catch (e) { /* ignore */ }
        }
      } catch (e) { ok = false; }
      clearInput();
      if (!ok) {
        petSay("Couldn't set that timer.", 5000);
        return;
      }
      const dur = fmtTimerDur(ti.inSec);
      if (ti.kind === 'remind') {
        if (/\bat\s+\d/i.test(raw)) {
          const when = new Date(Date.now() + ti.inSec * 1000)
            .toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' });
          const lbl = (ti.label && ti.label !== 'Reminder') ? ti.label.toLowerCase() : 'reminder';
          petSay('Okay — ' + lbl + ' at ' + when + '.', 5000);
        } else {
          const lbl = ti.label && ti.label !== 'Reminder' ? ': ' + ti.label : '';
          petSay("I'll remind you in " + dur + lbl + '.', 5000);
        }
      } else {
        const extra = ti.label && ti.label !== 'Timer' ? ' for ' + ti.label.toLowerCase() : '';
        petSay('Timer set — ' + dur + extra + '.', 5000);
      }
      return;
    }

    // 2. cancel intent
    if (/^(cancel|clear|stop|forget)\b.*\b(timers?|reminders?)\b/i.test(raw) || /^cancel\s+(all\s+)?timers?$/i.test(raw)) {
      try { await postJSONBody('/api/timers/cancel', { id: '*' }); } catch (e) { /* ignore */ }
      S.timers = [];
      renderTimers();
      try { pollTimers(); } catch (e) { /* ignore */ }
      clearInput();
      petSay('All clear — no timers.', 5000);
      return;
    }

    // 3. help
    if (/^(help|what can you do|commands?)\b/i.test(raw)) {
      clearInput();
      petSay('I can set timers ("timer 10"), remind you ("remind me in 20 min to stretch"), tell you the weather, time, next event, mail, or ask Hermes anything.', 9000);
      return;
    }

    // 4. local answers
    if (/what.?s up|brief|briefing|summary|status/i.test(raw)) {
      clearInput();
      petSay(petSummaryText(), 6000);
      return;
    }
    if (/weather|rain|snow|forecast|temperature|how (hot|cold)/i.test(raw)) {
      clearInput();
      petSay(petWeatherText(), 6000);
      return;
    }
    if (/next event|what.?s next|coming up|schedule|calendar/i.test(raw)) {
      clearInput();
      petSay(nextEventLine(), 5500);
      return;
    }
    if (/mail|email|inbox/i.test(raw)) {
      clearInput();
      petSay(petMailText(), 5500);
      return;
    }
    if (/what time|what.?s the time|what day|date today/i.test(raw)) {
      clearInput();
      petSay(petTimeText(), 5000);
      return;
    }
    if (S.media) {
      if (/^(pause|stop music)\b/i.test(raw)) {
        if (S.media.playing) { try { await mediaAction('playpause'); } catch (e) { /* ignore */ } }
        clearInput();
        petSay('Paused.', 4500);
        return;
      }
      if (/^(play|resume)\b/i.test(raw)) {
        if (!S.media.playing) { try { await mediaAction('playpause'); } catch (e) { /* ignore */ } }
        clearInput();
        petSay('Playing.', 4500);
        return;
      }
      if (/^(next|skip)\b/i.test(raw)) {
        try { await mediaAction('next'); } catch (e) { /* ignore */ }
        clearInput();
        petSay('Next.', 4500);
        return;
      }
    }

    // 5. Hermes fallback
    await askHermes(raw, form, input, sendBtn);
  } catch (e) { /* never throw */ }
}

/* ---- timer chips + firing ---- */
function renderTimers() {
  const el = $('#rail-timers');
  if (!el) return;
  const list = Array.isArray(S.timers) ? S.timers.slice().sort((a, b) => a.dueAt - b.dueAt) : [];
  const stats = focusStats();
  const showStats = stats.today > 0 || stats.streak > 0;
  clear(el);
  if (!list.length && !showStats) {
    el.hidden = true;
    try { renderPetTab(); } catch (e) { /* ignore */ }
    return;
  }
  list.forEach((t) => {
    const isFocus = t.kind === 'focus';
    const chip = h('div', 'rt-chip' + (isFocus ? ' rt-focus' : ''));
    chip.dataset.id = t.id;
    if (isFocus) chip.dataset.kind = 'focus';
    chip.appendChild(h('span', 'rt-ico', isFocus ? '🎯' : '⏱'));
    const label = t.label || (t.kind === 'remind' ? 'Reminder' : (isFocus ? 'Focus' : 'Timer'));
    const lab = h('span', 'rt-label', label);
    lab.title = label;
    chip.appendChild(lab);
    const left = h('span', 'rt-left num', fmtTimerLeft(t.dueAt - (Date.now() + (Number(S.timersSkew) || 0))));
    left.dataset.due = String(t.dueAt);
    chip.appendChild(left);
    const x = h('button', 'rt-x', '✕');
    x.type = 'button';
    x.setAttribute('aria-label', 'Cancel timer');
    x.dataset.id = t.id;
    x.addEventListener('click', async () => {
      try { await postJSONBody('/api/timers/cancel', { id: t.id }); } catch (e) { /* ignore */ }
      try { pollTimers(); } catch (e) { /* ignore */ }
    });
    chip.appendChild(x);
    el.appendChild(chip);
  });
  if (showStats) {
    const stat = h('div', 'rt-chip rt-stat');
    stat.id = 'rt-focus-stats';
    stat.appendChild(h('span', 'rt-ico', '🎯'));
    const parts = [];
    if (stats.today > 0) parts.push(stats.today + ' today');
    if (stats.streak > 0) parts.push('🔥 ' + stats.streak + (stats.streak === 1 ? ' day' : ' days'));
    const s = h('span', 'rt-stat-text', parts.join(' · '));
    s.title = 'Focus sessions today · day streak';
    stat.appendChild(s);
    el.appendChild(stat);
  }
  el.hidden = false;
  try { renderPetTab(); } catch (e) { /* ignore */ }
}

function updateTimerChips() {
  const el = $('#rail-timers');
  if (!el || el.hidden) return;
  const nodes = el.querySelectorAll('.rt-left');
  nodes.forEach((n) => {
    const due = Number(n.dataset.due);
    if (!isFinite(due)) return;
    n.textContent = fmtTimerLeft(due - (Date.now() + (Number(S.timersSkew) || 0)));
  });
}

function playTimerChime() {
  try {
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    if (!timerAudioCtx) timerAudioCtx = new AC();
    const ac = timerAudioCtx;
    if (ac.state === 'suspended') {
      try {
        const p = ac.resume();
        if (p && typeof p.catch === 'function') p.catch(() => {});
      } catch (e) { /* ignore */ }
    }
    const t0 = ac.currentTime + 0.01;
    const master = ac.createGain();
    master.gain.setValueAtTime(0.05, t0);
    master.connect(ac.destination);
    [[880, 0], [660, 0.16], [990, 0.32]].forEach((pair) => {
      const f = pair[0];
      const off = pair[1];
      const osc = ac.createOscillator();
      const g = ac.createGain();
      osc.type = 'sine';
      osc.frequency.setValueAtTime(f, t0 + off);
      g.gain.setValueAtTime(0.0001, t0 + off);
      g.gain.linearRampToValueAtTime(1, t0 + off + 0.01);
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + off + 0.14);
      osc.connect(g);
      g.connect(master);
      osc.start(t0 + off);
      osc.stop(t0 + off + 0.15);
    });
  } catch (e) { /* silent */ }
}

function fireTimerAlert(t) {
  if (t && t.kind === 'focus') {
    petSay('Focus done — stretch. 💪', 6500);
    if (petLSGet('inkwell.mascot.sound', 'true') !== 'false') playTimerChime();
    try { S.lastInteraction = Date.now(); } catch (e) { /* ignore */ }
    try {
      const ctl = petController();
      if (ctl && typeof ctl.setMood === 'function') ctl.setMood('wow');
    } catch (e) { /* ignore */ }
    try { noteMascotActivity('focus'); } catch (e) { /* ignore */ }
    setTimeout(() => {
      try { computeMood(); } catch (e) { /* ignore */ }
      try { computeMascotMood(); } catch (e) { /* ignore */ }
      try { petReactAnim('focus', 350); } catch (e) { /* ignore */ }
    }, 1500);
    return;
  }
  const label = String(t.label || '').trim() || (t.kind === 'remind' ? 'Reminder' : 'Timer');
  const msg = label === 'Timer' ? "Timer's up!" : '⏰ ' + label + '!';
  petSay(msg, 6500);
  try {
    const ctl = petController();
    if (ctl && typeof ctl.setMood === 'function') {
      ctl.setMood('wow');
      setTimeout(() => {
        try { computeMood(); } catch (e) { /* ignore */ }
      }, 1500);
    }
  } catch (e) { /* ignore */ }
  if (petLSGet('inkwell.mascot.sound', 'true') !== 'false') playTimerChime();
}

function checkTimersDue() {
  try {
    if (!Array.isArray(S.timers) || !S.timers.length) return;
    const nowSrv = Date.now() + (Number(S.timersSkew) || 0);
    const due = S.timers.filter((t) => t && typeof t.dueAt === 'number' && t.dueAt <= nowSrv && !loadFiredTimers().has(t.id));
    if (!due.length) return;
    const dueIds = new Set(due.map((t) => t.id));
    S.timers = S.timers.filter((t) => !dueIds.has(t.id));
    due.forEach((t) => {
      if (t && t.kind === 'focus') {
        try { recordFocusDone(); } catch (e) { /* ignore */ }
      }
      rememberFiredTimer(t.id);
      fireTimerAlert(t);
      try {
        postJSONBody('/api/timers/cancel', { id: t.id }).then(() => {
          try { pollTimers(); } catch (e) { /* ignore */ }
        }).catch(() => {});
      } catch (e) { /* ignore */ }
    });
    renderTimers();
  } catch (e) { /* ignore */ }
}

async function pollTimers() {
  try {
    const d = await getJSON('/api/timers');
    if (d && d.ok && Array.isArray(d.timers)) {
      S.timers = d.timers;
      if (typeof d.now === 'number' && isFinite(d.now)) S.timersSkew = d.now - Date.now();
    }
  } catch (e) { /* keep last */ }
  renderTimers();
  checkTimersDue();
  try { computeMood(); } catch (e) { /* ignore */ }
}

/* ---- smart barks ---- */
function barksEnabled() {
  const v = petLSGet(BARKS_PREFS_KEY, '');
  return v !== 'false' && v !== '0';
}

function readBarkCooldowns() {
  try {
    const o = JSON.parse(petLSGet(BARKS_LAST_KEY, '{}'));
    return o && typeof o === 'object' ? o : {};
  } catch (e) { return {}; }
}

function writeBarkCooldowns(o) {
  petLSSet(BARKS_LAST_KEY, JSON.stringify(o));
}

function fmtClockHM(ms) {
  const d = new Date(ms);
  if (isNaN(d.getTime())) return '';
  return d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' }).replace(/\u00A0/g, ' ');
}

function checkBarks(force) {
  try {
    const now = Date.now();
    if (!force && now - barksLastThrottle < 5000) return;
    barksLastThrottle = now;
    if (document.hidden) return;
    if (!speechEnabled()) return;
    if (!barksEnabled()) return;
    const hour = new Date().getHours();
    if (hour >= 23 || hour < 7) return;
    if (askInFlight || S.askBusy) return;
    if (S.chat && S.chat.busy) return;
    const ctl = petController();
    if (!ctl || typeof ctl.say !== 'function') return;
    const cd = readBarkCooldowns();
    if (typeof cd._any === 'number' && now - cd._any < 120000) {
      // still track agent transitions on quiet ticks
    }
    const globalOk = !(typeof cd._any === 'number' && now - cd._any < 120000);
    const can = (id, ms) => !(typeof cd[id] === 'number' && now - cd[id] < ms);
    let line = null;
    let ruleId = null;
    let cooldown = 0;

    if (globalOk) {
      // 1. rain / snow
      if (!line && can('rain', 3 * 3600000)) {
        const r = rainRule();
        if (r) {
          ruleId = 'rain';
          cooldown = 3 * 3600000;
          line = r.type === 'snow' ? "Snow's on the way." : "Rain's coming — take a jacket.";
        }
      }
      // 2. ram
      const pc = S.state && S.state.pc ? S.state.pc : null;
      if (!line && pc && can('ram', 90 * 60000)) {
        const r = pctOf(pc.ramUsedGb, pc.ramTotalGb);
        if (r !== null && r >= 92) {
          ruleId = 'ram';
          cooldown = 90 * 60000;
          line = "RAM's at " + Math.round(r) + "% — something's chewing.";
        }
      }
      // 3. disk
      if (!line && pc && Array.isArray(pc.disks) && can('disk', 12 * 3600000)) {
        let hit = null;
        pc.disks.forEach((d) => {
          if (!d) return;
          const r = pctOf(d.usedGb, d.totalGb);
          if (r === null || r < 92) return;
          const isC = d.isSystem === true || /^c:/i.test(String(d.name || ''));
          if (!hit || (isC && !hit.isC)) hit = { d: d, r: r, isC: isC };
        });
        if (hit) {
          ruleId = 'disk';
          cooldown = 12 * 3600000;
          line = String(hit.d.name || 'Disk') + ' is nearly full — ' + Math.round(hit.r) + '%.';
        }
      }
      // 4. sunrise / sunset
      if (!line && can('sun', 6 * 3600000)) {
        const w = S.weather;
        const parseLocal = (s) => (typeof s === 'string' && s ? new Date(s).getTime() : NaN);
        const sr = w && w.ok !== false ? parseLocal(w.sunrise) : NaN;
        const ss = w && w.ok !== false ? parseLocal(w.sunset) : NaN;
        if (!isNaN(sr) && Math.abs(now - sr) <= 5 * 60000) {
          ruleId = 'sun'; cooldown = 6 * 3600000;
          line = 'Sunrise — ' + fmtClockHM(sr) + '.';
        } else if (!isNaN(ss) && Math.abs(now - ss) <= 5 * 60000) {
          ruleId = 'sun'; cooldown = 6 * 3600000;
          line = "Sun's setting — " + fmtClockHM(ss) + '.';
        }
      }
      // 5. full moon
      if (!line && can('moon', 20 * 3600000)) {
        const w = S.weather;
        const moon = w && w.ok !== false ? w.moon : null;
        if (moon && typeof moon.illum === 'number' && moon.illum >= 97 && new Date().getHours() >= 17) {
          ruleId = 'moon'; cooldown = 20 * 3600000;
          line = 'Full moon tonight.';
        }
      }
    }

    // 6. agent finished (compare consecutive polls; skip very first)
    const agents = S.work && S.work.hermes && Array.isArray(S.work.hermes.agents) ? S.work.hermes.agents : null;
    if (agents) {
      const cur = {};
      agents.forEach((a) => {
        if (a && (a.name || a.id)) cur[String(a.name || a.id)] = a.status || 'offline';
      });
      if (barksPrevAgents !== null && globalOk && !line && can('agent_done', 5 * 60000)) {
        for (const name of Object.keys(cur)) {
          if (barksPrevAgents[name] === 'busy' && cur[name] === 'idle') {
            ruleId = 'agent_done';
            cooldown = 5 * 60000;
            line = name + "'s done.";
            break;
          }
        }
      }
      barksPrevAgents = cur;
    }

    if (!line) return '';
    cd[ruleId] = now;
    cd._any = now;
    writeBarkCooldowns(cd);
    try { ctl.say(line, 5000); } catch (e) { /* ignore */ }
    return line;
  } catch (e) { /* never throw */ }
}

/* ---- voice input (v1.8.0): mic on the ask bar ---- */
const VOICE_PLACEHOLDER = 'Ask your pet…';
const VOICE_LISTENING_PLACEHOLDER = 'Listening…';
const VOICE_LABEL = 'Voice input';
const VOICE_STOP_LABEL = 'Stop listening';
const VOICE_NOTICES = {
  'no-speech': ["Didn't catch that — try again", 2200],
  'no-match': ["Didn't catch that — try again", 2200],
  network: ['Voice needs a connection', 2600],
  busy: ['Voice is busy — try again', 2000],
  audio: ['Mic unavailable', 2200],
  unknown: ['Voice failed — type instead', 2400],
};
const VOICE_SESSION_WATCHDOG_MS = 20000;
const VOICE_STOP_WATCHDOG_MS = 6000;

let voiceState = 'idle'; // 'idle' | 'listening' | 'stopping'
let voiceBackendKind = null; // 'native' | 'web' | null
let voiceOffForSession = false;
let lastPartial = '';
let voiceStopRequested = false;
let voiceSessionTimer = null;
let voiceStopTimer = null;
let voiceNoticeTimer = null;
let voiceSession = 0; // bump per session — stale web-adapter callbacks are ignored
let voiceRec = null; // current web SpeechRecognition instance
let voiceDrainNative = false; // native bridge lacks cancel(): swallow events until 'end'

/* native bridge wins over Web Speech; evaluated at call time so mocks/APK upgrades work */
function voiceBackend() {
  try {
    const b = window.inkwellVoice;
    if (b && typeof b.available === 'function' && typeof b.start === 'function'
        && typeof b.stop === 'function' && b.available()) return 'native';
  } catch (e) { /* ignore */ }
  try {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SR && window.isSecureContext !== false) return 'web';
  } catch (e) { /* ignore */ }
  return null;
}

function voiceIsListening() {
  return voiceState !== 'idle';
}

function voiceNormalizeText(text) {
  return String(text == null ? '' : text).replace(/\s+/g, ' ').trim().slice(0, 200);
}

function voiceSetDataset(kind, listening) {
  try {
    if (kind !== undefined) document.documentElement.dataset.inkwellVoice = kind || 'none';
    if (listening !== undefined) document.documentElement.dataset.inkwellVoiceListening = listening ? '1' : '0';
  } catch (e) { /* ignore */ }
}

function voiceClearSessionTimers() {
  if (voiceSessionTimer) { clearTimeout(voiceSessionTimer); voiceSessionTimer = null; }
  if (voiceStopTimer) { clearTimeout(voiceStopTimer); voiceStopTimer = null; }
}

function voiceClearNotice() {
  if (voiceNoticeTimer) { clearTimeout(voiceNoticeTimer); voiceNoticeTimer = null; }
}

/* clear any notice and put the idle placeholder back */
function voiceClearNoticeAndRestore() {
  voiceClearNotice();
  if (voiceState === 'idle') {
    const input = $('#rail-ask-input');
    if (input) input.placeholder = VOICE_PLACEHOLDER;
  }
}

function voiceShowNotice(msg, ms) {
  try {
    voiceClearNotice();
    const input = $('#rail-ask-input');
    if (!input) return;
    input.placeholder = msg;
    voiceNoticeTimer = setTimeout(() => {
      voiceNoticeTimer = null;
      const cur = $('#rail-ask-input');
      if (cur && voiceState === 'idle') cur.placeholder = VOICE_PLACEHOLDER;
    }, ms);
  } catch (e) { /* ignore */ }
}

/* reflect backend + idle/live state in the DOM (mic visibility, aria, placeholder) */
function voiceRefreshUI() {
  try {
    const form = $('#rail-ask');
    const mic = $('#rail-ask-mic');
    const input = $('#rail-ask-input');
    if (voiceState === 'idle') {
      const backend = voiceBackend();
      voiceBackendKind = backend;
      voiceSetDataset(backend, false);
      if (mic) mic.hidden = !backend || voiceOffForSession;
      if (input && !voiceNoticeTimer) input.placeholder = VOICE_PLACEHOLDER;
    } else {
      voiceSetDataset(undefined, true);
      if (mic) mic.hidden = voiceOffForSession;
    }
    if (form && mic) {
      // keep the form class in sync if a stale state was left behind
      if (voiceState === 'idle' && form.classList.contains('listening')) form.classList.remove('listening');
    }
  } catch (e) { /* ignore */ }
}

function voiceBridgeCall(method) {
  try {
    const b = window.inkwellVoice;
    if (b && typeof b[method] === 'function') { b[method](); return true; }
  } catch (e) { /* ignore */ }
  return false;
}

function voiceMapWebError(err) {
  switch (String(err || '')) {
    case 'not-allowed':
    case 'service-not-allowed': return 'no-permission';
    case 'no-speech': return 'no-speech';
    case 'network': return 'network';
    case 'aborted': return 'cancelled';
    case 'audio-capture': return 'audio';
    case 'language-not-supported': return 'unsupported';
    default: return 'unknown';
  }
}

/* ---- web SpeechRecognition adapter ---- */
function voiceStartWeb(token) {
  let SR = null;
  try { SR = window.SpeechRecognition || window.webkitSpeechRecognition || null; } catch (e) { SR = null; }
  if (!SR) {
    handleVoiceEvent({ type: 'error', code: 'unsupported' });
    handleVoiceEvent({ type: 'end' });
    return;
  }
  let rec = null;
  try {
    rec = new SR();
    voiceRec = rec;
    try { rec.lang = navigator.language || 'en-US'; } catch (e) { /* ignore */ }
    rec.interimResults = true;
    rec.continuous = false;
    rec.maxAlternatives = 1;
    rec.onresult = (ev) => {
      if (token !== voiceSession) return;
      try {
        const res = (ev && ev.results) || [];
        let finalText = '';
        let interimText = '';
        let lastAlt = '';
        for (let i = 0; i < res.length; i++) {
          const r = res[i];
          if (!r || !r[0]) continue;
          const t = String(r[0].transcript == null ? '' : r[0].transcript);
          lastAlt = t;
          if (r.isFinal) finalText += t;
          else interimText += t;
        }
        const interim = interimText || lastAlt;
        if (finalText.trim()) handleVoiceEvent({ type: 'final', text: finalText });
        else if (interim.trim()) handleVoiceEvent({ type: 'partial', text: interim });
      } catch (e) { /* ignore */ }
    };
    rec.onerror = (ev) => {
      if (token !== voiceSession) return;
      handleVoiceEvent({ type: 'error', code: voiceMapWebError(ev && ev.error), message: String((ev && ev.error) || '') });
    };
    rec.onend = () => {
      if (token !== voiceSession) return;
      if (voiceRec === rec) voiceRec = null;
      handleVoiceEvent({ type: 'end' });
    };
    rec.start();
  } catch (e) {
    if (token === voiceSession) {
      if (voiceRec === rec) voiceRec = null;
      try { if (rec) { rec.onresult = null; rec.onerror = null; rec.onend = null; } } catch (e2) { /* ignore */ }
      handleVoiceEvent({ type: 'error', code: 'busy' });
      handleVoiceEvent({ type: 'end' });
    }
  }
}

function voiceCancelBackend() {
  const kind = voiceBackendKind;
  if (kind === 'web') {
    const rec = voiceRec;
    voiceRec = null;
    if (rec) {
      try { rec.onresult = null; rec.onerror = null; rec.onend = null; } catch (e) { /* ignore */ }
      try { if (typeof rec.abort === 'function') rec.abort(); else if (typeof rec.stop === 'function') rec.stop(); } catch (e) { /* ignore */ }
    }
  } else if (kind === 'native') {
    if (!voiceBridgeCall('cancel')) {
      if (voiceBridgeCall('stop')) voiceDrainNative = true;
    }
  }
}

/* ---- session controller ---- */
function voiceReset() {
  try {
    voiceClearSessionTimers();
    voiceSession++;
    voiceState = 'idle';
    voiceStopRequested = false;
    lastPartial = '';
    voiceRec = null;
    const form = $('#rail-ask');
    const mic = $('#rail-ask-mic');
    const micLbl = $('#rail-ask-mic-label');
    const input = $('#rail-ask-input');
    if (form) form.classList.remove('listening');
    if (mic && typeof mic.setAttribute === 'function') {
      mic.setAttribute('aria-label', VOICE_LABEL);
      mic.title = VOICE_LABEL;
    }
    if (micLbl) micLbl.textContent = VOICE_LABEL;
    if (input && !voiceNoticeTimer) input.placeholder = VOICE_PLACEHOLDER;
    voiceSetDataset(undefined, false);
  } catch (e) { /* never throw */ }
}

function voiceStart() {
  try {
    if (voiceState !== 'idle') return;
    const form = $('#rail-ask');
    if (S.askBusy || (form && form.classList.contains('asking'))) return;
    if (voiceOffForSession) return;
    const backend = voiceBackend();
    voiceBackendKind = backend;
    voiceSetDataset(backend, false);
    if (!backend) { voiceRefreshUI(); return; }
    const input = $('#rail-ask-input');
    const mic = $('#rail-ask-mic');
    voiceClearSessionTimers();
    voiceClearNotice();
    lastPartial = '';
    voiceStopRequested = false;
    const token = ++voiceSession;
    voiceState = 'listening';
    if (backend === 'native' && input) {
      try { input.blur(); } catch (e) { /* hides the Android soft keyboard */ }
    }
    if (form) form.classList.add('listening');
    if (mic && typeof mic.setAttribute === 'function') {
      mic.hidden = false;
      mic.setAttribute('aria-label', VOICE_STOP_LABEL);
      mic.title = VOICE_STOP_LABEL;
    }
    const micLbl = $('#rail-ask-mic-label');
    if (micLbl) micLbl.textContent = VOICE_STOP_LABEL;
    if (input) input.placeholder = VOICE_LISTENING_PLACEHOLDER;
    voiceSetDataset(backend, true);
    voiceSessionTimer = setTimeout(() => {
      voiceSessionTimer = null;
      if (voiceState !== 'idle') {
        try { voiceCancelBackend(); } catch (e) { /* ignore */ }
        voiceReset();
      }
    }, VOICE_SESSION_WATCHDOG_MS);
    try {
      if (backend === 'native') {
        window.inkwellVoice.start();
      } else {
        voiceStartWeb(token);
      }
    } catch (e) {
      voiceReset();
      voiceShowNotice(VOICE_NOTICES.unknown[0], VOICE_NOTICES.unknown[1]);
      voiceRefreshUI();
    }
  } catch (e) { /* never throw */ }
}

function voiceStop() {
  try {
    if (voiceState !== 'listening') return;
    voiceStopRequested = true;
    voiceState = 'stopping';
    if (voiceStopTimer) { clearTimeout(voiceStopTimer); voiceStopTimer = null; }
    voiceStopTimer = setTimeout(() => {
      voiceStopTimer = null;
      if (voiceState !== 'idle') {
        try { voiceCancelBackend(); } catch (e) { /* ignore */ }
        voiceReset();
      }
    }, VOICE_STOP_WATCHDOG_MS);
    if (voiceBackendKind === 'web') {
      const rec = voiceRec;
      if (rec) {
        try { rec.stop(); } catch (e) { handleVoiceEvent({ type: 'end' }); }
      } else {
        handleVoiceEvent({ type: 'end' });
      }
    } else if (voiceBackendKind === 'native') {
      if (!voiceBridgeCall('stop')) handleVoiceEvent({ type: 'end' });
    } else {
      handleVoiceEvent({ type: 'end' });
    }
  } catch (e) { /* never throw */ }
}

function voiceCancel() {
  try {
    if (voiceState === 'idle') return;
    voiceCancelBackend();
    voiceReset();
  } catch (e) { /* never throw */ }
}

/* ---- event handling (native bridge + web adapter funnel in here) ---- */
function voiceHandleEnd() {
  if (voiceState === 'idle') return;
  const wasStop = voiceStopRequested;
  const partial = lastPartial;
  voiceReset();
  if (wasStop && partial) { submitVoiceTranscript(partial); return; }
  voiceRefreshUI();
  voiceShowNotice(VOICE_NOTICES['no-speech'][0], VOICE_NOTICES['no-speech'][1]);
}

function voiceHandleError(code) {
  const wasStop = voiceStopRequested;
  const partial = lastPartial;
  if (wasStop && (code === 'no-speech' || code === 'no-match') && partial) {
    voiceReset();
    submitVoiceTranscript(partial);
    return;
  }
  voiceReset();
  if (code === 'cancelled') { voiceRefreshUI(); return; }
  if (code === 'no-permission') {
    voiceOffForSession = true;
    voiceRefreshUI();
    petSay('I need mic permission for that.', 5000);
    return;
  }
  if (code === 'unsupported') {
    voiceOffForSession = true;
    voiceRefreshUI();
    return;
  }
  const entry = VOICE_NOTICES[code] || VOICE_NOTICES.unknown;
  voiceRefreshUI();
  voiceShowNotice(entry[0], entry[1]);
}

function handleVoiceEvent(ev) {
  try {
    if (!ev || typeof ev !== 'object') return;
    const type = String(ev.type || '');
    if (voiceDrainNative) {
      if (type === 'end') voiceDrainNative = false;
      return;
    }
    if (type === 'end') { voiceHandleEnd(); return; }
    if (voiceState === 'idle') return; // stale event, no active session
    if (type === 'partial') {
      const t = voiceNormalizeText(ev.text);
      if (!t) return;
      lastPartial = t;
      const input = $('#rail-ask-input');
      if (input) input.placeholder = t;
      return;
    }
    if (type === 'final') {
      const t = voiceNormalizeText(ev.text);
      voiceReset();
      if (t) submitVoiceTranscript(t);
      return;
    }
    if (type === 'error') {
      voiceHandleError(String(ev.code || 'unknown'));
      return;
    }
  } catch (e) { /* never throw */ }
}

/* native bridge calls this via evaluateJavascript — must live on window at module load */
window.inkwellVoiceOn = handleVoiceEvent;

function submitVoiceTranscript(text) {
  try {
    const t = String(text == null ? '' : text).replace(/\s+/g, ' ').trim().slice(0, 200);
    if (!t) return;
    const input = $('#rail-ask-input');
    if (input) input.value = t;
    askPet(t);
  } catch (e) { /* never throw */ }
}

function voiceOnMicClick(ev) {
  try {
    if (ev && typeof ev.preventDefault === 'function') ev.preventDefault();
    const form = $('#rail-ask');
    if (S.askBusy || (form && form.classList.contains('asking'))) return;
    if (voiceState === 'listening') { voiceStop(); return; }
    if (voiceState === 'stopping') return;
    voiceStart();
  } catch (e) { /* never throw */ }
}

function setupPetAssistant() {
  const btn = $('#hab-ask');
  const form = $('#rail-ask');
  const input = $('#rail-ask-input');
  const mic = $('#rail-ask-mic');
  if (!btn || !form) return;
  if (mic) mic.addEventListener('click', voiceOnMicClick);
  btn.addEventListener('click', () => {
    const show = form.hidden;
    if (!show) {
      // closing the bar: abandon any voice session and clear notices
      if (voiceIsListening()) voiceCancel();
      voiceClearNoticeAndRestore();
    }
    form.hidden = !show;
    btn.setAttribute('aria-expanded', show ? 'true' : 'false');
    voiceRefreshUI();
    if (show && input) {
      try { input.focus(); } catch (e) { /* ignore */ }
    }
  });
  // Single send path for every trigger (form submit, Send button, Enter/IME action).
  // Consumes the input synchronously so a second event from the same key press
  // (keydown + implicit form submit, or keydown + keyup) is a no-op.
  const submitAsk = () => {
    try {
      if (voiceIsListening()) voiceCancel();
      voiceClearNoticeAndRestore();
      if (!input) return;
      const raw = String(input.value == null ? '' : input.value);
      if (!raw.trim()) return;
      input.value = '';
      askPet(raw);
    } catch (e) { /* never throw */ }
  };
  form.addEventListener('submit', (ev) => {
    ev.preventDefault();
    submitAsk();
  });
  const sendBtn = $('#rail-ask-send');
  if (sendBtn) {
    sendBtn.addEventListener('click', (ev) => {
      // button is type=submit: swallow the click so the form submit event
      // doesn't fire a second time; submitAsk() is the only sender.
      ev.preventDefault();
      submitAsk();
    });
  }
  if (input) {
    const isImeSubmitType = (t) => t === 'insertLineBreak' || t === 'insertParagraph';
    let imeKeydown = false; // Android IME sent keydown as Unidentified/229
    input.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') {
        ev.preventDefault();
        if (voiceIsListening()) {
          voiceCancel();
          voiceClearNoticeAndRestore();
          return; // do not close the bar on the same press
        }
        voiceClearNoticeAndRestore();
        if (form.hidden) return;
        form.hidden = true;
        btn.setAttribute('aria-expanded', 'false');
        try { input.blur(); } catch (e) { /* ignore */ }
        return;
      }
      if (ev.key === 'Unidentified' || ev.keyCode === 229) { imeKeydown = true; return; }
      if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing) {
        ev.preventDefault();
        imeKeydown = false;
        submitAsk();
      }
    });
    // Android WebView IME: the action key arrives on keyup as keyCode 13 after a
    // keydown that was Unidentified/229 (no usable Enter on keydown).
    input.addEventListener('keyup', (ev) => {
      if (!(ev.keyCode === 13 || ev.key === 'Enter')) return;
      if (!imeKeydown) return; // desktop keydown already handled this press
      imeKeydown = false;
      if (ev.shiftKey) return;
      ev.preventDefault();
      submitAsk();
    });
    // IME action delivered as an editing command (single-line input can't hold a newline).
    input.addEventListener('beforeinput', (ev) => {
      if (isImeSubmitType(ev.inputType || '')) {
        ev.preventDefault();
        submitAsk();
      }
    });
    input.addEventListener('input', (ev) => {
      if (isImeSubmitType((ev && ev.inputType) || '')) submitAsk();
    });
  }
  document.addEventListener('visibilitychange', () => {
    if (document.hidden && voiceIsListening()) voiceCancel();
  });
  voiceRefreshUI();
  loadFiredTimers();
  pollTimers();
  setInterval(() => { updateTimerChips(); checkTimersDue(); }, 1000);
  setInterval(() => { if (!document.hidden) pollTimers(); }, 10000);
  setInterval(() => { try { checkBarks(); } catch (e) { /* ignore */ } }, 30000);
}

window.inkwellPet = {
  ask: askPet,
  parseTimer: parseTimerIntent,
  parseFocus: parseFocusIntent,
  checkBarks: checkBarks,
  briefing: {
    maybe: maybeDailyBriefing,
    pending: briefingPending,
    text: petBriefingText,
    summary: petSummaryText,
  },
  focus: {
    active: focusTimerActive,
    timers: focusTimers,
    stats: focusStats,
    cancel: cancelFocusSession,
    record: recordFocusDone,
    refresh: pollTimers,
  },
  moods: {
    current: currentMascotMood,
    compute: computeMascotMood,
    note: noteMascotActivity,
    lines: () => (window.Inky && window.Inky.MOOD_LINES) || {},
  },
  petTab: {
    render: renderPetTab,
    action: runPetAction,
    try: petTry,
    fillAskBar: fillAskBar,
    stage: () => (petStage && typeof petStage.state === 'function') ? petStage.state() : null,
    history: petHistorySnapshot,
    stageReact: reactPetStage,
  },
  companion: {
    anims: () => (inky && typeof inky.anims === 'function') ? inky.anims() : [],
    play: (name, ms) => (inky && typeof inky.play === 'function') ? inky.play(name, ms) : false,
    react: petReactAnim,
    state: () => (inky && typeof inky._state === 'function') ? inky._state() : null,
  },
  tama: {
    name: currentPetName,
    setName: setPetName,
    accessories: accessorySnapshot,
    syncAccessories: syncAccessories,
    catalog: () => accessoryCatalog,
    fetchCatalog: fetchAccessoryCatalog,
    missedMs: MISSED_MS,
  },
  voice: {
    backend: voiceBackend,
    isListening: voiceIsListening,
    start: voiceStart,
    stop: voiceStop,
    cancel: voiceCancel,
  },
};

/* ------------------------------------------------------------------ */
/* init                                                                */
/* ------------------------------------------------------------------ */
function setupStatic() {
  clockEls = {
    hm: $('#clock-hm'),
    sec: $('#clock-sec'),
    date: $('#clock-date'),
    greet: $('#clock-greet'),
    daypct: $('#clock-daypct'),
    dayfill: $('#clock-dayfill'),
    sunrise: $('#clock-sunrise'),
    sunset: $('#clock-sunset'),
  };
  tickClock();

  const fleetCard = $('#home-fleet-card');
  if (fleetCard) {
    const go = () => { location.hash = '#fleet'; };
    fleetCard.addEventListener('click', go);
    fleetCard.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter' || ev.key === ' ') {
        ev.preventDefault();
        go();
      }
    });
  }

  const prevBtn = $('#cal-prev');
  const nextBtn = $('#cal-next');
  const gChip = $('#cal-gstatus');
  if (gChip) gChip.addEventListener('click', openSettings);
  if (prevBtn) {
    prevBtn.addEventListener('click', () => {
      if (!S.calView) renderCalendar();
      S.calView.m--;
      if (S.calView.m < 0) { S.calView.m = 11; S.calView.y--; }
      renderCalendar();
      pollCalendar(S.calView.y);
    });
  }
  if (nextBtn) {
    nextBtn.addEventListener('click', () => {
      if (!S.calView) renderCalendar();
      S.calView.m++;
      if (S.calView.m > 11) { S.calView.m = 0; S.calView.y++; }
      renderCalendar();
      pollCalendar(S.calView.y);
    });
  }
}

async function init() {
  setupStatic();
  initPanelScrolls();
  setupSettings();
  buildCharTiles();
  buildHomeNP();
  buildHomeSys();
  buildMusic();
  buildSystem();
  initChat();
  renderHomeFleet();
  renderCalendar();

  window.addEventListener('hashchange', () => setPage(pageFromHash()));
  setupSwipe();
  setupWxPager();

  // interaction tracking (sleep mood)
  ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchstart'].forEach((evt) => {
    window.addEventListener(evt, onUserInteraction, { passive: true });
  });

  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) {
      activePollers.forEach((p) => p.run());
      pollHealth();
      pollAnnouncements();
      if (briefingPending()) maybeDailyBriefing('visible');
    }
  });

  window.addEventListener('resize', () => {
    if (S.page === 'system') drawHistory();
  });

  // one lightweight host/agent health poll for every page (chip stays accurate)
  startHealthPoll();

  // start the router immediately; config fetch below only affects mascot/seconds
  setPage(pageFromHash());

  // global clock + progress tick
  setInterval(() => {
    tickClock();
    tickProgress();
  }, 250);

  // mascot
  try {
    const cfg = await getJSON('/api/config');
    if (cfg && typeof cfg === 'object') {
      CFG = Object.assign({}, CFG, cfg);
      if (cfg.mascot && typeof cfg.mascot === 'object') {
        CFG.mascot = Object.assign({ enabled: true, size: 160, speech: true }, cfg.mascot);
      }
    }
  } catch (e) { /* defaults are fine */ }
  if (S.chat) { renderDashboardUrl(); updateChatChrome(); }

  // companion accessories catalog (art lane owns the assets; missing -> skip silently)
  try { await fetchAccessoryCatalog(); } catch (e) { /* ignore */ }

  if (window.Inky && CFG.mascot && CFG.mascot.enabled !== false) {
    try {
      inky = window.Inky.mount(document.getElementById('mascot-root'), {
        size: Number(CFG.mascot.size) || 160,
        speech: CFG.mascot.speech !== false,
        host: hostName(),
        character: storedCharacter(),
        onInteract: handleMascotInteract,
        getLastActivity: () => S.lastInteraction,
      });
      if (inky && typeof inky.setHost === 'function') inky.setHost(hostName());
      window.inky = inky;
    } catch (e) { inky = null; }
    if (inky) {
      setTimeout(() => {
        if (inky && mascotHasContext()) {
          try { inky.say(mascotContextLine()); } catch (e) { /* ignore */ }
        }
      }, 650);
    }
    updateCharTiles();
  }
  setupHabitat();
  setupPetAssistant();
  setupPetTab();
  updateHabitat();
  setInterval(() => { updateHabitat(); }, 300000);
  tickClock();

  // daily briefing (first open) + mascot mood
  try { computeMascotMood(); } catch (e) { /* ignore */ }
  setInterval(() => { try { computeMascotMood(); } catch (e) { /* ignore */ } }, 60000);

  // accessory sync + last-seen tracking (missed-you)
  if (inky && typeof inky.setAccessoryCatalog === 'function') {
    try { inky.setAccessoryCatalog(accessoryCatalog); } catch (e) { /* ignore */ }
  }
  try { syncAccessories(); } catch (e) { /* ignore */ }
  let bootSeen = null;
  try { bootSeen = mascotSeenAway(); } catch (e) { bootSeen = null; }
  setInterval(() => { try { mascotSeenTouch(); } catch (e) { /* ignore */ } }, 60000);
  window.addEventListener('visibilitychange', () => {
    if (!document.hidden) { try { mascotSeenTouch(); } catch (e) { /* ignore */ } }
  });
  const welcomeShown = (bootSeen && bootSeen.awayMs >= MISSED_MS) ? scheduleMissedYou(bootSeen.days) : false;
  if (!welcomeShown) {
    setTimeout(() => { if (briefingPending()) maybeDailyBriefing('open'); }, 1000);
  }

  // companion announcements (checked on every tab while visible)
  try { pollAnnouncements(); } catch (e) { /* ignore */ }
  setInterval(pollAnnouncements, 15000);

  // reduce-motion change also affects mascot internally; compute mood periodically for sleep timer
  setInterval(computeMood, 5000);

  // service worker
  if ('serviceWorker' in navigator) {
    const reg = () => {
      navigator.serviceWorker.register('/sw.js').catch(() => {});
    };
    if (document.readyState === 'complete') reg();
    else window.addEventListener('load', reg);
  }
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init);
} else {
  init();
}
