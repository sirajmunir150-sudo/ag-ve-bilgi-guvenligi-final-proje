/* ═══════════ Genel Bakış ═══════════ */
const FLOWS = [
  { id: 'aw', rule: 0, a: 'admin', b: 'web', d: 'M 96 292 C 150 180, 340 170, 424 236', dur: 2.6 },
  { id: 'ad', rule: 1, a: 'admin', b: 'db', d: 'M 96 300 C 110 380, 190 390, 236 382', dur: 2.9 },
  { id: 'wd', rule: 2, a: 'web', b: 'db', d: 'M 430 260 C 450 340, 380 392, 304 382', dur: 2.3 },
];
const HERO_POS = { admin: [86, 268], web: [434, 236], db: [270, 380] };
const flowsOf = (key) => FLOWS.filter((f) => f.a === key || f.b === key);

function heroMesh() {
  const node = (k) => {
    const n = NODES[k], [x, y] = HERO_POS[k];
    return `<g class="gnode" data-n="${k}" tabindex="0" role="button" aria-label="${n.host}">
      <circle class="halo" cx="${x}" cy="${y}" r="34" style="animation-delay:${MESH.indexOf(k) * 0.9}s"/>
      <circle class="n-box" cx="${x}" cy="${y}" r="34"/>
      ${sicon(n.icon, x - 13, y - 14, 26)}
      <text x="${x}" y="${y + 54}" text-anchor="middle" font-size="13" font-weight="800">${n.host}</text>
      <text class="t-mono t-muted" data-ip="${k}" x="${x}" y="${y + 70}" text-anchor="middle" font-size="11">${n.ip}</text>
      <g class="gone-mark"><circle cx="${x + 25}" cy="${y - 25}" r="11" fill="#A54F3B"/>${sicon('x', x + 18, y - 32, 14, '#fff', 2.6)}</g>
    </g>`;
  };
  const ctrl = [['admin', 'M 232 86 C 160 120, 100 170, 88 232'], ['web', 'M 308 86 C 380 110, 430 150, 434 200'], ['db', 'M 270 104 L 270 344']];
  return `<svg class="hero-svg" viewBox="0 0 520 482" role="img" aria-label="Headscale kontrol düzlemi ve üç düğümlü WireGuard mesh">
    <defs>
      <radialGradient id="hg" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#B69A62" stop-opacity=".16"/><stop offset="1" stop-color="#B69A62" stop-opacity="0"/></radialGradient>
    </defs>
    <circle cx="260" cy="270" r="210" fill="url(#hg)"/>
    <circle cx="260" cy="270" r="156" fill="none" stroke="#EADDBE" stroke-dasharray="1 7" stroke-width="1.5"/>
    ${ctrl.map(([k, d]) => `<g class="ctrl" data-ctrl="${k}"><path class="ctrl-line" d="${d}"/>
      <rect width="7" height="7" rx="1.5" fill="#39362F" opacity=".75" x="-3.5" y="-3.5"><animateMotion dur="3.6s" begin="${MESH.indexOf(k) * 1.1}s" repeatCount="indefinite" path="${d}"/></rect></g>`).join('')}
    ${FLOWS.map((f) => `<g class="link" data-flow="${f.id}">
      <path class="tunnel-glow" d="${f.d}"/><path class="tunnel" id="hp-${f.id}" d="${f.d}"/>
      <g class="flow">${[0, 1, 2].map((i) => `<circle class="packet" r="${4.2 - i * 0.4}" opacity="${1 - i * 0.15}"><animateMotion dur="${f.dur}s" begin="${-(f.dur / 3) * i}s" repeatCount="indefinite" path="${f.d}"/></circle>`).join('')}</g>
    </g>`).join('')}
    <g>
      <rect class="n-box" x="190" y="30" width="160" height="72" rx="18" style="filter:drop-shadow(0 14px 22px rgba(57,54,47,.12))"/>
      <rect x="204" y="46" width="40" height="40" rx="12" fill="#39362F"/>
      <path d="M214 78V66c0-5.5 4.5-10 10-10s10 4.5 10 10v12" fill="none" stroke="#D6C194" stroke-width="2.2" stroke-linecap="round"/>
      <circle cx="224" cy="68" r="2.6" fill="#FAF8F3"/>
      <text x="254" y="62" font-size="14" font-weight="800">Headscale</text>
      <text x="254" y="79" font-size="11" class="t-muted">Kontrol düzlemi</text>
    </g>
    ${MESH.map(node).join('')}
    <g class="hero-legend" font-size="10.5">
      <line x1="120" y1="470" x2="146" y2="470" class="tunnel"/><text x="152" y="474" class="t-muted">WireGuard veri yolu</text>
      <line x1="292" y1="470" x2="318" y2="470" class="ctrl-line"/><text x="324" y="474" class="t-muted">Anahtar & politika</text>
    </g>
  </svg>`;
}

function syncHero(root) {
  MESH.forEach((k) => {
    $$(`[data-n="${k}"]`, root).forEach((g) => g.classList.toggle('gone', State.removed.has(k)));
    $$(`[data-ctrl="${k}"]`, root).forEach((g) => g.classList.toggle('gone', State.removed.has(k)));
    $$(`[data-ip="${k}"]`, root).forEach((t) => (t.textContent = State.removed.has(k) ? 'iptal edildi' : NODES[k].ip));
  });
  FLOWS.forEach((f) => $$(`[data-flow="${f.id}"]`, root).forEach((g) => {
    g.classList.toggle('gone', State.removed.has(f.a) || State.removed.has(f.b));
    g.classList.toggle('off', State.disabled.has(f.rule));
  }));
}

function nodeCard(k) {
  const n = NODES[k], gone = State.removed.has(k), busy = State.busy.has(k);
  return `<article class="card node-card ${gone ? 'gone' : ''}" data-card="${k}">
    <div class="nc-top">
      <div class="nc-icon">${icon(n.icon, 22)}</div>
      <div><b>${n.host}</b><small>${n.name}</small></div>
      <span class="status ${gone ? 'off' : ''}">${gone ? 'iptal' : 'çevrimiçi'}</span>
    </div>
    <dl>
      <dt>Tailnet IP</dt><dd class="mono">${gone ? '—' : n.ip}</dd>
      <dt>Kimlik</dt><dd>${identityChips(n)}</dd>
      <dt>Servisler</dt><dd>${n.ports.map((p) => `<span class="chip mono" title="${PORT_NAMES[p]}">${p}</span>`).join('')}</dd>
    </dl>
    <div class="nc-actions">
      <button type="button" class="btn sm ${gone ? 'btn-gold' : 'btn-danger'}" data-${gone ? 'join' : 'remove'}="${k}" ${busy ? 'disabled' : ''}>
        ${busy ? '<span class="spin"></span> İşleniyor' : gone ? `${icon('refresh', 14)} Yeniden kaydet` : `${icon('trash', 14)} Ağdan çıkar`}
      </button>
    </div>
    <div class="stamp">İPTAL</div>
  </article>`;
}

function feedItems() {
  const base = [
    { time: LAB.meta.tarih.split(' ')[1], text: `Laboratuvar testi: ${M.meshAll - M.mismatch}/${M.meshAll} ACL sonucu beklentiyle uyumlu`, kind: 'ok' },
    { time: LAB.meta.tarih.split(' ')[1], text: 'Yetkisiz cihaz reddedildi (kullanılmış anahtar + yönetici reddi)', kind: 'no' },
    { time: LAB.meta.tarih.split(' ')[1], text: `admin-pc silindi: açık oturum ${tr(M.cut / 1000, 1)} sn içinde kesildi`, kind: 'no' },
    { time: LAB.meta.tarih.split(' ')[1], text: 'Hatalı “*:*” politikası testlere takılıp reddedildi', kind: 'ok' },
    { time: LAB.meta.tarih.split(' ')[1], text: '3 düğüm etiketli/tek kullanımlık anahtarlarla kaydedildi', kind: '' },
  ];
  const live = State.events.map((e) => ({ time: fmtTime(e.t), text: e.text, kind: e.kind }));
  return (State.live ? live : [...live, ...base]).slice(0, 14)
    .map((e) => `<li><span class="tag ${e.kind}"></span><div style="flex:1">${esc(e.text)}</div><time>${e.time}</time></li>`).join('') || '<li class="muted">Henüz olay yok.</li>';
}

const REQUIREMENTS = [
  ['topoloji', '3 düğümlü mesh topolojisi'],
  ['topoloji', 'IP adresleme planı'],
  ['kimlik', 'Cihaz kimlik doğrulama akışı'],
  ['politika', 'ACL erişim politikası tablosu'],
  ['topoloji', 'Firewall entegrasyonlu ağ diyagramı'],
  ['laboratuvar', 'Gerçek kurulum + izin/red testleri'],
  ['laboratuvar', 'Düğüm çıkarınca erişimin kesilmesi'],
  ['karsilastirma', 'Klasik VPN ↔ Sıfır Güven analizi'],
];

function mountOverview(v) {
  v.innerHTML = `
  <div class="card hero">
    <div class="hero-copy">
      <div class="eyebrow">Sıfır Güven · Kendi sunucunda</div>
      <h2 class="hero-title">Hiçbir cihaza güvenme,<br><em>her bağlantıyı<svg viewBox="0 0 220 12" preserveAspectRatio="none"><path d="M3 8C50 3 120 2 217 6"/></svg></em> doğrula.</h2>
      <p>Headscale kontrol düzlemi, WireGuard mesh ve kimlik tabanlı ACL ile kurulmuş üç düğümlü erişim geçidi. Buradaki her sayı gerçek laboratuvar ölçümüdür.</p>
      <div class="row">
        <a class="btn btn-primary" href="#politika">${icon('target', 16)} Erişimi test et</a>
        <a class="btn btn-ghost" href="#karsilastirma">${icon('bolt', 16)} Saldırıyı canlandır</a>
      </div>
    </div>
    <div class="hero-art">${heroMesh()}</div>
  </div>

  <div class="grid kpis">
    <div class="card kpi"><div class="k">${icon('policy', 15)} İzinli yol</div><div class="v"><span data-count="${M.tcpOk}">0</span><small>/ ${M.tcpN}</small></div><div class="s">Geri kalan ${M.tcpN - M.tcpOk} TCP yolu varsayılan olarak kapalı</div></div>
    <div class="card kpi"><div class="k">${icon('target', 15)} Saldırı yüzeyi</div><div class="v">−%<span data-count="${M.reduction}">0</span></div><div class="s">Klasik VPN ${M.vpnOk}/${M.vpnN} → Zero Trust ${M.srvOk}/${M.srvN}</div></div>
    <div class="card kpi"><div class="k">${icon('clock', 15)} İptal süresi</div><div class="v"><span data-count="${M.cut / 1000}" data-dec="1">0</span><small>sn</small></div><div class="s">Cihaz silinince açık oturum dahil kesiliyor</div></div>
    <div class="card kpi"><div class="k">${icon('shield', 15)} Fiziksel ağdan</div><div class="v"><span data-count="${M.fwBefore}">0</span><small>→ ${M.fwAfter}</small></div><div class="s">Firewall sonrası doğrudan erişilebilen servis</div></div>
  </div>

  <div class="section-h"><h3>Mesh düğümleri</h3><span>Bir cihazı ağdan çıkarın; tüm ekranlar anında güncellenir</span></div>
  <div class="grid g3" id="nodeCards">${MESH.map(nodeCard).join('')}</div>

  <div class="grid g21">
    <div class="card pad">
      <div class="card-h"><div><h3>Ödev gereksinimleri</h3><p>Tasarım çıktıları ve laboratuvar maddeleri, ilgili ekrana bağlı</p></div><span class="chip ok">${icon('check', 12)} 8 / 8</span></div>
      <ul class="checks">${REQUIREMENTS.map(([to, t]) => `<li><a href="#${to}"><span class="tick">${icon('check', 13)}</span>${t}</a></li>`).join('')}</ul>
    </div>
    <div class="card pad">
      <div class="card-h"><div><h3>Olay akışı</h3><p>${State.live ? 'Canlı laboratuvardan' : 'Laboratuvar kaydından'}</p></div></div>
      <ul class="feed" id="feed">${feedItems()}</ul>
    </div>
  </div>`;

  syncHero(v);
  countUp(v);
  const click = (e) => {
    const r = e.target.closest('[data-remove]'), j = e.target.closest('[data-join]'), g = e.target.closest('.hero-svg [data-n]');
    if (r) removeNode(r.dataset.remove);
    else if (j) joinNode(j.dataset.join);
    else if (g) location.hash = 'topoloji';
  };
  v.addEventListener('click', click);
  const off = on((what) => {
    if (what === 'nodes' || what === 'busy' || what === 'policy') {
      $('#nodeCards', v).innerHTML = MESH.map(nodeCard).join('');
      syncHero(v);
    }
    if (what === 'events' || what === 'nodes' || what === 'policy') $('#feed', v).innerHTML = feedItems();
  });
  return () => { off(); v.removeEventListener('click', click); };
}
