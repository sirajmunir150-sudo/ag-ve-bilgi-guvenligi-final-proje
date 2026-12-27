/* ═══════════ Çekirdek: veri, politika, canlı mod, yardımcılar ═══════════ */
const D = window.GECIT_DATA;
const LAB = D.lab;
const POLICY = D.policy;

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const REDUCED = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const NS = 'http://www.w3.org/2000/svg';
const tr = (n, d = 0) => Number(n).toLocaleString('tr-TR', { minimumFractionDigits: d, maximumFractionDigits: d });

/* ── Düğümler ── */
const NODES = {
  admin: { key: 'admin', host: 'admin-pc', name: 'Yönetici dizüstü', icon: 'laptop', user: 'ayse@', tags: [], ip: '100.64.0.1', ip6: 'fd7a:115c:a1e0::1', underlay: '10.10.0.11', ports: [22] },
  web: { key: 'web', host: 'web-srv', name: 'Web sunucusu', icon: 'server', tags: ['tag:web'], ip: '100.64.0.2', ip6: 'fd7a:115c:a1e0::2', underlay: '10.10.0.12', ports: [22, 80, 443, 9100] },
  db: { key: 'db', host: 'db-srv', name: 'Veritabanı sunucusu', icon: 'db', tags: ['tag:db'], ip: '100.64.0.3', ip6: 'fd7a:115c:a1e0::3', underlay: '10.10.0.13', ports: [22, 5432, 9100] },
};
(LAB.nodes_baslangic || []).forEach((n) => { if (NODES[n.key] && n.ipv4) { NODES[n.key].ip = n.ipv4; NODES[n.key].ip6 = n.ipv6; } });
const MESH = ['admin', 'web', 'db'];
const ROGUE = { key: 'rogue', host: 'bilinmeyen-cihaz', name: 'Yetkisiz cihaz', icon: 'alert', underlay: '10.10.0.66', tags: [] };
const nodeOf = (k) => NODES[k] || ROGUE;
const PORT_NAMES = { 22: 'SSH', 80: 'HTTP', 443: 'HTTPS', 5432: 'PostgreSQL', 9100: 'Metrik' };

/* ── Politika (Headscale ile aynı mantık; lab'da 22/22 testte birebir uyumlu) ── */
function selectorMatches(sel, key) {
  const n = NODES[key];
  if (!n) return false;
  if (sel === '*') return true;
  if (sel.startsWith('tag:')) return n.tags.includes(sel);
  if (sel.startsWith('group:')) return (POLICY.groups?.[sel] || []).some((s) => selectorMatches(s, key));
  if (sel.endsWith('@')) return n.tags.length === 0 && n.user === sel;
  return sel === n.host || sel === n.ip;
}
function portMatches(spec, port) {
  return spec.split(',').some((p) => {
    if (p === '*') return true;
    const [lo, hi] = p.split('-').map(Number);
    return port >= lo && port <= (hi || lo);
  });
}
const splitDst = (d) => [d.slice(0, d.lastIndexOf(':')), d.slice(d.lastIndexOf(':') + 1)];
function evaluateRules(src, dst, port, proto, disabled) {
  const rules = POLICY.acls.map((r, i) => [r, i]).filter(([, i]) => !disabled.has(i));
  const targets = (r) => (r.src.some((s) => selectorMatches(s, src)) ? r.dst.map(splitDst).filter(([sel]) => selectorMatches(sel, dst)) : []);
  for (const [r, i] of rules) {
    if (r.proto && r.proto !== proto) continue;
    if (targets(r).some(([, ports]) => proto === 'icmp' || portMatches(ports, port))) return i;
  }
  if (proto === 'icmp') { for (const [r, i] of rules) if (targets(r).length) return i; }
  return null;
}

/* ── Durum ── */
const State = { live: false, removed: new Set(), disabled: new Set(), events: [], busy: new Set() };
const listeners = new Set();
const on = (fn) => { listeners.add(fn); return () => listeners.delete(fn); };
const emit = (what) => listeners.forEach((fn) => fn(what));

function decide(src, dst, port, proto = 'tcp') {
  if (src === 'rogue') return { ok: false, reason: 'rogue' };
  if (State.removed.has(src)) return { ok: false, reason: 'src-removed' };
  if (State.removed.has(dst)) return { ok: false, reason: 'dst-removed' };
  const rule = evaluateRules(src, dst, port, proto, State.disabled);
  return rule === null ? { ok: false, reason: 'default-deny' } : { ok: true, rule, implicit: proto === 'icmp' && POLICY.acls[rule].proto !== 'icmp' };
}
function explain(res, src, dst, port) {
  const s = nodeOf(src).host, d = nodeOf(dst).host, what = port ? `${port}/tcp` : 'ping';
  if (res.ok) {
    if (res.rule == null) return `Canlı test izin verdi: ${s} → ${d}:${what}.`;
    return res.implicit
      ? `K${res.rule + 1} ile ${s} → ${d} en az bir porta izinli olduğu için ping de geçer (örtük ICMP).`
      : `K${res.rule + 1} kuralı açıkça izin veriyor: ${s} → ${d}:${what}.`;
  }
  return {
    rogue: 'Cihaz tailnet’e kayıtlı değil: netmap’i, anahtarı ve tüneli yok. Fiziksel ağdan da nftables düşürür.',
    'src-removed': `${s} ağdan çıkarıldı; anahtarı geçersiz ve hiçbir eşin listesinde yok.`,
    'dst-removed': `${d} ağdan çıkarıldı; artık hiçbir düğümün netmap’inde yer almıyor.`,
    'default-deny': `Eşleşen kural yok → varsayılan RED. Paket hedefin (${d}) filtresinde düşürülür.`,
  }[res.reason] || `Bağlantı reddedildi: ${res.detail || `${s} → ${d}:${what}`}`;
}

/* ── Canlı laboratuvar API’si ── */
async function api(path, body) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), body ? 90000 : 3000);
  try {
    const r = await fetch(path, body
      ? { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Gecit': '1' }, body: JSON.stringify(body), signal: ctrl.signal }
      : { signal: ctrl.signal, cache: 'no-store' });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return await r.json();
  } finally { clearTimeout(timer); }
}
function applyLive(s) {
  const removed = new Set(s.nodes.filter((n) => !n.registered).map((n) => n.key));
  const disabled = new Set(s.disabled || []);
  const sig = (a, b) => [...a].sort().join() + '|' + [...b].sort().join();
  const changed = sig(removed, disabled) !== sig(State.removed, State.disabled);
  s.nodes.forEach((n) => { if (n.ipv4) { NODES[n.key].ip = n.ipv4; NODES[n.key].ip6 = n.ipv6; } });
  State.removed = removed;
  State.disabled = disabled;
  State.events = (s.events || []).slice().reverse().map((e) => ({ t: e.t * 1000, text: e.text, kind: /RED|çıkarıldı|reddedildi/.test(e.text) ? 'no' : /İZİN|katıldı|hazır/.test(e.text) ? 'ok' : '' }));
  if (changed) emit('nodes');
  emit('events');
}
async function refreshLive() {
  if (!State.live || State.busy.size) return;
  try { applyLive(await api('api/state')); } catch { /* geçici */ }
}
async function connectLive() {
  if (location.protocol.startsWith('http') && !location.hostname.endsWith('.github.io')) {
    try {
      const s = await api('api/state');
      if (s.nodes) { State.live = true; applyLive(s); setInterval(refreshLive, 4000); }
    } catch { State.live = false; }
  }
  renderMode();
  emit('mode');
}
function addEvent(text, kind = '') {
  State.events.unshift({ t: Date.now(), text, kind });
  State.events = State.events.slice(0, 40);
  emit('events');
}

/* ── Eylemler ── */
async function probe(src, dst, port, proto = 'tcp') {
  const local = decide(src, dst, port, proto);
  if (State.live) {
    try {
      const r = await api('api/probe', { src, dst, port, proto });
      const rule = r.rule != null ? r.rule - 1 : local.rule;
      const implicit = proto === 'icmp' && rule != null && POLICY.acls[rule]?.proto !== 'icmp';
      const mismatch = r.ok !== local.ok;
      return {
        ...local,
        ok: r.ok,
        rule: r.ok ? (r.rule != null ? rule : (mismatch ? null : local.rule)) : null,
        implicit: r.ok ? implicit : false,
        reason: r.ok ? undefined : (mismatch ? undefined : local.reason),
        ms: r.ms,
        live: true,
        detail: r.detail,
        expected: local.ok,
      };
    } catch (e) { toast('Canlı test başarısız: ' + esc(e.message), 'no'); }
  }
  const rec = LAB.mesh.find((m) => m.src === src && m.dst === dst && m.port === port && m.proto === proto);
  return { ...local, ms: local.ok && rec ? rec.ms : null, live: false };
}
async function removeNode(key) {
  if (State.busy.has(key)) return;
  State.busy.add(key); emit('busy');
  try {
    if (State.live) {
      const r = await api('api/remove', { node: key });
      if (!r.ok) { toast(esc(r.error), 'no'); return; }
    } else await sleep(450);
    State.removed.add(key);
    const cut = LAB.iptal?.kesilme_ms;
    toast(`<b>${NODES[key].host}</b> ağdan çıkarıldı.<br>${State.live ? 'Headscale’den gerçekten silindi.' : `Gerçek labda açık oturum ${tr(cut / 1000, 1)} sn içinde kesildi.`}`, 'no');
    addEvent(`${NODES[key].host} ağdan çıkarıldı`, 'no');
  } finally { State.busy.delete(key); emit('nodes'); emit('busy'); }
}
async function joinNode(key) {
  if (State.busy.has(key)) return;
  State.busy.add(key); emit('busy');
  try {
    if (State.live) {
      const r = await api('api/join', { node: key });
      if (!r.ok) { toast(esc(r.error), 'no'); return; }
      applyLive(await api('api/state'));
    } else await sleep(600);
    State.removed.delete(key);
    toast(`<b>${NODES[key].host}</b> yeni, tek kullanımlık anahtarla yeniden kaydedildi.`, 'ok');
    addEvent(`${NODES[key].host} yeniden kaydedildi`, 'ok');
  } finally { State.busy.delete(key); emit('nodes'); emit('busy'); }
}
async function toggleRule(i) {
  const next = new Set(State.disabled);
  next.has(i) ? next.delete(i) : next.add(i);
  if (State.live) {
    State.busy.add('policy');
    try {
      const r = await api('api/policy', { disabled: [...next] });
      if (!r.ok) { toast('Headscale politikayı reddetti: ' + esc(r.error), 'no'); return; }
    } finally { State.busy.delete('policy'); }
  }
  State.disabled = next;
  const msg = `K${i + 1} ${next.has(i) ? 'devre dışı' : 'yeniden etkin'} · politika ${State.live ? 'Headscale’e yüklendi' : 'güncellendi'}`;
  toast(msg, next.has(i) ? 'no' : 'ok');
  addEvent(msg, next.has(i) ? 'no' : 'ok');
  emit('policy');
}

/* ── İkonlar ── */
const ICONS = {
  home: '<path d="M3 11l9-7 9 7"/><path d="M5.5 9.5V20h13V9.5"/><path d="M10 20v-5h4v5"/>',
  net: '<circle cx="12" cy="5" r="2.4"/><circle cx="5" cy="18" r="2.4"/><circle cx="19" cy="18" r="2.4"/><path d="M10.8 7.1L6.2 15.9M13.2 7.1l4.6 8.8M7.4 18h9.2"/>',
  key: '<circle cx="7.5" cy="15.5" r="4"/><path d="M10.5 12.5L20 3M16 7l3 3M13.5 9.5l2 2"/>',
  policy: '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3h6v1M8.5 12.5l2 2 4-4M8.5 17.5h7"/>',
  flask: '<path d="M9 3h6M10 3v6L4.6 18.4A1.7 1.7 0 006.1 21h11.8a1.7 1.7 0 001.5-2.6L14 9V3"/><path d="M7.4 15h9.2"/>',
  versus: '<path d="M12 3v3M12 10v4M12 18v3"/><path d="M8 7L4 12l4 5M16 7l4 5-4 5"/>',
  laptop: '<rect x="4.5" y="5" width="15" height="10.5" rx="1.8"/><path d="M2.5 19h19"/>',
  server: '<rect x="4" y="4" width="16" height="7" rx="2"/><rect x="4" y="13" width="16" height="7" rx="2"/><path d="M7.5 7.5h.01M7.5 16.5h.01M11 7.5h6M11 16.5h6"/>',
  db: '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.8"/><path d="M4.5 5.5v13c0 1.55 3.36 2.8 7.5 2.8s7.5-1.25 7.5-2.8v-13M4.5 12c0 1.55 3.36 2.8 7.5 2.8s7.5-1.25 7.5-2.8"/>',
  shield: '<path d="M12 3l7.5 2.8v5.4c0 4.5-3.1 8.2-7.5 9.8-4.4-1.6-7.5-5.3-7.5-9.8V5.8z"/>',
  shieldCheck: '<path d="M12 3l7.5 2.8v5.4c0 4.5-3.1 8.2-7.5 9.8-4.4-1.6-7.5-5.3-7.5-9.8V5.8z"/><path d="M8.8 11.8l2.3 2.3 4.2-4.4"/>',
  lock: '<rect x="5" y="11" width="14" height="9.5" rx="2"/><path d="M8 11V8a4 4 0 018 0v3"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  x: '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
  play: '<path d="M8 5.5v13l10.5-6.5z"/>',
  pause: '<path d="M9 5.5v13M15 5.5v13"/>',
  prev: '<path d="M14.5 6l-6 6 6 6"/>',
  next: '<path d="M9.5 6l6 6-6 6"/>',
  refresh: '<path d="M19.5 12a7.5 7.5 0 11-2.2-5.3L20 9.3"/><path d="M20 4v5.3h-5.3"/>',
  copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 012-2h9"/>',
  alert: '<path d="M12 3.5l9.5 16.5h-19z"/><path d="M12 10v4M12 17.2h.01"/>',
  bolt: '<path d="M13 2.5L4.5 13.5H11l-1 8 8.5-11H12z"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
  info: '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5.5M12 7.8h.01"/>',
  route: '<circle cx="6" cy="18" r="2.3"/><circle cx="18" cy="6" r="2.3"/><path d="M8.3 18H15a3 3 0 000-6H9a3 3 0 010-6h6.7"/>',
  trash: '<path d="M5 7h14M10 7V4.5h4V7M7 7l1 13h8l1-13M10.5 11v5M13.5 11v5"/>',
  user: '<circle cx="12" cy="8" r="3.8"/><path d="M4.5 20.5c1-4 4-6 7.5-6s6.5 2 7.5 6"/>',
  target: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r=".6"/>',
  present: '<rect x="3" y="4" width="18" height="12" rx="2"/><path d="M8 20h8M12 16v4M10 8l4.5 2-4.5 2z"/>',
  terminal: '<rect x="3" y="4.5" width="18" height="15" rx="2.2"/><path d="M7 9.5l3 2.5-3 2.5M12.5 15h4.5"/>',
  wifiOff: '<path d="M3 3l18 18"/><path d="M8.5 13a6 6 0 016-1M5 9.5a11 11 0 014-2.4M19 9.5a11 11 0 00-6.5-3M12 18h.01"/>',
};
const icon = (name, size = 18) => `<svg class="ic" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name]}</svg>`;
/* SVG içinde kullanmak için */
const sicon = (name, x, y, size = 22, color = '#39362F', sw = 1.6) => `<svg x="${x}" y="${y}" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round">${ICONS[name]}</svg>`;

const identityChips = (n) => (n.tags.length ? n.tags.map((t) => `<span class="chip gold mono">${t}</span>`).join('') : `<span class="chip ink">${icon('user', 12)}${n.user}</span>`);
const nodeName = (k) => nodeOf(k).host;

/* ── Bildirim ── */
function toast(html, kind = '') {
  const el = document.createElement('div');
  el.className = 'toast ' + kind;
  el.innerHTML = `${icon(kind === 'no' ? 'lock' : kind === 'ok' ? 'shieldCheck' : 'info', 18)}<div>${html}</div>`;
  $('#toasts').appendChild(el);
  setTimeout(() => { el.classList.add('out'); setTimeout(() => el.remove(), 360); }, 4200);
}

/* ── Sayaç animasyonu ── */
function countUp(root) {
  $$('[data-count]', root).forEach((el) => {
    const end = parseFloat(el.dataset.count), dec = +el.dataset.dec || 0, t0 = performance.now();
    if (REDUCED) { el.textContent = tr(end, dec); return; }
    const step = (t) => {
      const p = Math.min(1, Math.max(0, (t - t0) / 1200));
      el.textContent = tr(end * (1 - Math.pow(1 - p, 3)), dec);
      if (p < 1) requestAnimationFrame(step);
    };
    el.textContent = tr(0, dec);
    requestAnimationFrame(step);
  });
}

/* ── SVG animasyonları ── */
function svgEl(tag, attrs, parent) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  if (parent) parent.appendChild(el);
  return el;
}
const ease = (p) => (p < 0.5 ? 2 * p * p : 1 - Math.pow(-2 * p + 2, 2) / 2);
function travel(svg, path, { from = 0, to = 1, ms = 800, color = '#B69A62', r = 7 } = {}) {
  return new Promise((done) => {
    const len = path.getTotalLength();
    const g = svgEl('g', { 'pointer-events': 'none' }, svg);
    const dots = [0, 1, 2, 3, 4].map((i) => svgEl('circle', { r: Math.max(1.5, r - i * 1.2), fill: color, opacity: 1 - i * 0.2 }, g));
    const t0 = performance.now(), dur = REDUCED ? 1 : ms;
    const step = (t) => {
      const p = Math.min(1, Math.max(0, (t - t0) / dur));
      dots.forEach((c, i) => {
        const q = Math.max(0, ease(p) - i * 0.03);
        const pt = path.getPointAtLength(len * (from + (to - from) * q));
        c.setAttribute('cx', pt.x); c.setAttribute('cy', pt.y);
      });
      if (p < 1 && g.isConnected) requestAnimationFrame(step);
      else { const end = path.getPointAtLength(len * to); g.remove(); done(end); }
    };
    requestAnimationFrame(step);
  });
}
function burst(svg, x, y, color = '#A54F3B', n = 14) {
  if (REDUCED) return;
  const g = svgEl('g', { 'pointer-events': 'none' }, svg);
  const parts = Array.from({ length: n }, (_, i) => {
    const a = (i / n) * Math.PI * 2 + Math.random() * 0.5, v = 30 + Math.random() * 34;
    return { el: svgEl('circle', { cx: x, cy: y, r: 2 + Math.random() * 2.6, fill: color }, g), dx: Math.cos(a) * v, dy: Math.sin(a) * v };
  });
  const t0 = performance.now();
  const step = (t) => {
    const p = Math.min(1, Math.max(0, (t - t0) / 650)), e = 1 - Math.pow(1 - p, 3);
    parts.forEach((q) => { q.el.setAttribute('cx', x + q.dx * e); q.el.setAttribute('cy', y + q.dy * e + 18 * p * p); q.el.setAttribute('opacity', 1 - p); });
    if (p < 1 && g.isConnected) requestAnimationFrame(step); else g.remove();
  };
  requestAnimationFrame(step);
}
function ripple(svg, x, y, color = '#4F7856') {
  if (REDUCED) return;
  [0, 160].forEach((delay) => setTimeout(() => {
    if (!svg.isConnected) return;
    const c = svgEl('circle', { cx: x, cy: y, r: 10, fill: 'none', stroke: color, 'stroke-width': 2.5 }, svg);
    const t0 = performance.now();
    const step = (t) => {
      const p = Math.min(1, Math.max(0, (t - t0) / 700));
      c.setAttribute('r', 10 + 60 * p); c.setAttribute('opacity', 1 - p);
      if (p < 1 && c.isConnected) requestAnimationFrame(step); else c.remove();
    };
    requestAnimationFrame(step);
  }, delay));
}

/* ── Sözdizimi renklendirme & pano ── */
function highlight(code) {
  return esc(code).replace(/(\/\/[^\n]*|^\s*#[^\n]*)|(&quot;(?:[^&]|&(?!quot;))*?&quot;)(\s*:)?|\b(\d+(?:\.\d+)*)\b|([{}\[\],])/gm,
    (m, com, str, colon, num, punct) => {
      if (com) return `<span class="c">${com}</span>`;
      if (str) return colon ? `<span class="k">${str}</span><span class="p">${colon}</span>` : `<span class="s">${str}</span>`;
      if (num) return `<span class="n">${num}</span>`;
      return `<span class="p">${punct}</span>`;
    });
}
async function copyText(text) {
  try { await navigator.clipboard.writeText(text); }
  catch {
    const ta = document.createElement('textarea'); ta.value = text; document.body.appendChild(ta); ta.select();
    try { document.execCommand('copy'); } finally { ta.remove(); }
  }
  toast('Panoya kopyalandı', 'ok');
}
document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-copy]');
  if (b) copyText(b.dataset.copy);
});
const fmtTime = (t) => new Date(t).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });

/* ── Lab’dan türetilen ölçümler ── */
const M = {};
function computeM() {
  const tcp = LAB.mesh.filter((r) => r.proto === 'tcp');
  const srv = tcp.filter((r) => r.dst !== 'admin');
  const under = LAB.underlay;
  Object.assign(M, {
    tcpOk: tcp.filter((r) => r.ok).length, tcpN: tcp.length,
    srvOk: srv.filter((r) => r.ok).length, srvN: srv.length,
    vpnOk: LAB.vpn.filter((r) => r.ok).length, vpnN: LAB.vpn.length,
    meshAll: LAB.mesh.length, mismatch: LAB.mesh_uyumsuz,
    fwBefore: under.once.filter((r) => r.ok).length, fwAfter: under.sonra.filter((r) => r.ok).length, fwN: under.once.length,
    cut: LAB.iptal.kesilme_ms,
  });
  M.reduction = Math.round((1 - (M.srvOk / M.srvN) / (M.vpnOk / M.vpnN)) * 100);
}
computeM();
const transcript = (re) => LAB.transcript.find((t) => re.test(t.cmd));
