/* ═══════════ Klasik VPN ↔ Sıfır Güven ═══════════ */
const CARD = { web: [18, 200], db: [250, 200] };
const SVC_POS = (d, i) => { const [x, y] = CARD[d]; return [x + 16 + (i % 2) * 88, y + 56 + Math.floor(i / 2) * 38]; };

function arenaSVG(mode, victim) {
  const vpn = mode === 'vpn';
  const svc = (d) => NODES[d].ports.map((p, i) => {
    const [x, y] = SVC_POS(d, i);
    return `<g class="svc" data-svc="${d}:${p}"><rect x="${x}" y="${y}" width="80" height="28" rx="9"/><text x="${x + 40}" y="${y + 18}" text-anchor="middle">${p} ${PORT_NAMES[p] === 'PostgreSQL' ? 'PSQL' : PORT_NAMES[p]}</text></g>`;
  }).join('');
  const server = (d) => {
    const [x, y] = CARD[d];
    return `<g class="srv ${victim === d ? 'compromised' : ''}" data-srv="${d}"><rect class="n-box" x="${x}" y="${y}" width="192" height="140" rx="16"/>
      ${sicon(NODES[d].icon, x + 16, y + 14, 22)}<text x="${x + 46}" y="${y + 30}" font-size="13.5" font-weight="800">${NODES[d].host}</text>
      <g class="skull">${sicon('alert', x + 158, y + 12, 22, '#A54F3B', 2)}</g>${svc(d)}</g>`;
  };
  const attacker = `<g class="${victim === 'admin' ? 'compromised' : ''}" data-srv="admin"><rect class="n-box" x="28" y="16" width="152" height="64" rx="16"/>
    ${sicon('laptop', 42, 36, 24)}<text x="76" y="45" font-size="13" font-weight="800">admin-pc</text><text x="76" y="62" font-size="10.5" class="t-muted">${victim === 'admin' ? 'ele geçirildi' : 'yönetici'}</text>
    <g class="skull">${sicon('alert', 148, 24, 20, '#A54F3B', 2)}</g></g>`;
  const infra = vpn
    ? `<rect x="272" y="20" width="160" height="56" rx="14" fill="#39362F"/>${sicon('lock', 288, 36, 22, '#D6C194')}<text x="318" y="45" font-size="13" font-weight="800" style="fill:#FAF8F3">VPN geçidi</text><text x="318" y="62" font-size="10.5" style="fill:#BEB8AB">tek giriş kapısı</text>
       <path d="M 180 48 L 272 48" stroke="#B69A62" stroke-width="6" opacity=".35"/><path d="M 180 48 L 272 48" stroke="#B69A62" stroke-width="2"/>
       <path d="M 352 76 L 352 142" stroke="#BEB8AB" stroke-width="2"/>
       <path d="M 40 142 L 420 142" stroke="#BEB8AB" stroke-width="5" stroke-linecap="round"/>
       <text x="40" y="132" font-size="10.5" class="t-muted">düz iç ağ · 192.168.50.0/24</text>
       <path d="M 114 142 L 114 200 M 346 142 L 346 200" stroke="#BEB8AB" stroke-width="2"/>`
    : `<rect x="272" y="20" width="160" height="56" rx="14" fill="#FFFFFF" stroke="#E2DAC8"/>${sicon('shieldCheck', 288, 36, 22, '#7F683E')}<text x="318" y="45" font-size="13" font-weight="800">Headscale</text><text x="318" y="62" font-size="10.5" class="t-muted">yalnız kontrol</text>
       <path d="M 180 40 L 272 40" class="ctrl-line"/><path d="M 352 76 C 352 130, 336 150, 336 200" class="ctrl-line"/><path d="M 300 76 C 250 130, 160 130, 140 200" class="ctrl-line"/>
       <path class="tunnel" d="M 70 80 C 60 140, 70 170, 80 200"/><path class="tunnel" d="M 150 80 C 200 150, 280 150, 300 200"/><path class="tunnel" d="M 210 290 L 250 290"/>
       ${[[80, 190], [300, 190], [240, 290]].map(([x, y]) => `<circle cx="${x}" cy="${y}" r="11" fill="#39362F"/>${sicon('shield', x - 7, y - 7, 14, '#D6C194', 2)}`).join('')}
       <text x="222" y="186" text-anchor="middle" font-size="10.5" class="t-muted">mesh + kimlik ACL</text>`;
  return `<svg class="arena-svg" data-mode="${mode}" viewBox="0 0 460 352" role="img" aria-label="${vpn ? 'Klasik VPN' : 'Sıfır Güven'} saldırı simülasyonu">
    ${infra}${attacker}${server('web')}${server('db')}<g class="attacks"></g>
  </svg>`;
}

function targetsFor(victim) {
  return (victim === 'admin' ? ['web', 'db'] : ['db']).flatMap((d) => NODES[d].ports.map((p) => ({ d, p })));
}
const reach = {
  vpn: (victim, d, p) => LAB.vpn.some((r) => r.src === victim && r.dst === d && r.port === p && r.ok),
  zt: (victim, d, p) => LAB.mesh.some((r) => r.src === victim && r.dst === d && r.port === p && r.proto === 'tcp' && r.ok),
};
const blast = (mode, victim) => {
  const t = targetsFor(victim);
  return `${t.filter(({ d, p }) => reach[mode](victim, d, p)).length}/${t.length}`;
};
function attackPath(mode, victim, d, p) {
  const i = NODES[d].ports.indexOf(p), [x, y] = SVC_POS(d, i), tx = x + 40, ty = y - 2;
  const cx = CARD[d][0] + 96;
  if (mode === 'vpn') {
    return victim === 'admin'
      ? `M 180 48 L 272 48 M 352 76 L 352 142 L ${cx} 142 L ${cx} 200 L ${tx} ${ty}`
      : `M 114 200 L 114 142 L ${cx} 142 L ${cx} 200 L ${tx} ${ty}`;
  }
  return victim === 'admin'
    ? (d === 'web' ? `M 90 80 C 60 140, 70 170, 80 200 L ${tx} ${ty}` : `M 150 80 C 200 150, 280 150, 300 200 L ${tx} ${ty}`)
    : `M 210 290 L 250 290 L ${tx} ${ty + 30}`;
}

let attackRun = 0;
async function runAttack(v, victim) {
  const run = ++attackRun;
  const targets = targetsFor(victim);
  resetArenas(v, victim);
  await sleep(350);
  for (const mode of ['vpn', 'zt']) {
    (async () => {
      const arena = $(`[data-arena="${mode}"]`, v), layer = $('.attacks', arena);
      let hit = 0;
      for (const { d, p } of targets) {
        if (run !== attackRun || !arena.isConnected) return;
        const ok = reach[mode](victim, d, p);
        const el = $(`[data-svc="${d}:${p}"]`, arena);
        if (ok) {
          const path = svgEl('path', { d: attackPath(mode, victim, d, p), class: 'atk-path go' }, layer);
          await travel($('svg', arena), path, { ms: mode === 'vpn' ? 420 : 520, color: '#A54F3B', r: 5 });
          if (run !== attackRun) return;
          el.classList.add('red');
          hit++;
          $('[data-hit]', arena).textContent = hit;
          arena.classList.add('hit');
          path.style.transition = 'opacity .6s'; path.style.opacity = '.22';
        } else {
          await sleep(mode === 'vpn' ? 300 : 360);
          if (run !== attackRun) return;
          el.classList.add('safe');
          const b = el.querySelector('rect');
          burst($('svg', arena), +b.getAttribute('x') + 40, +b.getAttribute('y') + 4, '#4F7856', 7);
        }
      }
      if (hit < targets.length) arena.classList.add('safe');
    })();
    await sleep(120);
  }
}
function resetArenas(v, victim) {
  for (const mode of ['vpn', 'zt']) {
    const arena = $(`[data-arena="${mode}"]`, v);
    arena.classList.remove('hit', 'safe');
    $('.arena-wrap', arena).innerHTML = arenaSVG(mode, victim);
    $('[data-hit]', arena).textContent = '0';
    $('[data-total]', arena).textContent = targetsFor(victim).length;
  }
}

const compareRows = () => [
  ['Güven modeli', 'Çevre güvenliği: içeri giren güvenilir sayılır', 'Ağ konumuna güvenilmez; her bağlantı kimlik + politika ile doğrulanır'],
  ['Kimlik', 'Çoğunlukla kullanıcı parolası / ortak anahtar → ağa erişim', 'Kullanıcı + cihaz anahtarı + etiket; anahtar süresi'],
  ['Erişim kapsamı', `Tüm alt ağ (testte ${M.vpnOk}/${M.vpnN} servis)`, `Port düzeyinde en az yetki (testte ${M.srvOk}/${M.srvN})`],
  ['Yanal hareket', 'Ele geçirilen cihaz iç ağda serbestçe dolaşır', 'Yalnızca ACL’de yazılı yollar; diğerleri düşürülür'],
  ['Trafik yolu', 'Geçitten dolaşır (hairpin); darboğaz', 'Düğümler arası doğrudan P2P; gerekirse DERP rölesi'],
  ['Arıza etkisi', 'Geçit düşerse tüm erişim biter', 'Kontrol sunucusu düşse mevcut tüneller sürer (ölçüldü); yönetim durur'],
  ['Yetki iptali', 'Geçitte peer/sertifika iptali; içerideki izinler ayrıca yönetilir', `Tek komut: nodes delete → ${tr(LAB.iptal.kesilme_ms / 1000, 1)} sn’de oturum dahil kesilir`],
  ['Yönetim', 'IP tabanlı firewall kuralları, cihaz cihaz', 'Tek HuJSON dosyası, kimlik/etiket tabanlı, testlerle korunur'],
  ['Cihaz sağlığı (posture)', 'Ürüne göre NAC/EDR ile', 'Headscale’de yok (NetBird’de posture check var)'],
  ['Karmaşıklık', 'Başlangıçta basit, büyüdükçe kural yığını', 'Etiket/ACL tasarımı gerektirir, ölçeklenince sade kalır'],
];

function mountCompare(v) {
  let victim = 'admin';
  const arena = (mode, title, sub) => `<div class="card arena" data-arena="${mode}">
    <div class="card-h" style="margin-bottom:6px"><div><h3>${title}</h3><p>${sub}</p></div></div>
    <div class="arena-wrap"></div>
    <div class="score"><span class="muted">ele geçirilebilen servis</span><div class="big-num"><span data-hit>0</span><small> / <span data-total></span></small></div></div>
  </div>`;
  v.innerHTML = `
  <div class="card pad">
    <div class="card-h" style="margin:0">
      <div><h3>Bir cihaz ele geçirilirse ne olur?</h3><p>Sonuçlar laboratuvarda her iki mimariye karşı yapılan gerçek taramalardan</p></div>
      <div class="row">
        <div class="seg" id="victim"><button type="button" data-victim="admin" class="on">${icon('laptop', 14)} Yönetici dizüstü</button><button type="button" data-victim="web">${icon('server', 14)} Web sunucusu</button></div>
        <button type="button" class="btn btn-danger" id="attack">${icon('bolt', 15)} Saldırıyı başlat</button>
      </div>
    </div>
  </div>
  <div class="duel">
    ${arena('vpn', 'Geleneksel VPN', 'WireGuard geçidi → düz iç ağ')}
    ${arena('zt', 'Sıfır Güven (Headscale)', 'Mesh + kimlik tabanlı ACL + firewall')}
  </div>
  <div class="grid g3">
    <div class="card kpi"><div class="k">${icon('laptop', 14)} Dizüstü ele geçirilirse</div><div class="v">${blast('vpn', 'admin')} <small>→</small> ${blast('zt', 'admin')}</div><div class="s">VPN → Zero Trust, ulaşılabilen servis</div></div>
    <div class="card kpi"><div class="k">${icon('server', 14)} Web sunucusu ele geçirilirse</div><div class="v">${blast('vpn', 'web')} <small>→</small> ${blast('zt', 'web')}</div><div class="s">Yalnızca uygulamanın gerçekten kullandığı 5432</div></div>
    <div class="card kpi"><div class="k">${icon('target', 14)} Tüm sunucu yolları</div><div class="v">${M.vpnOk}/${M.vpnN} <small>→</small> ${M.srvOk}/${M.srvN}</div><div class="s">Saldırı yüzeyi %${M.reduction} daraldı</div></div>
  </div>
  <div class="card pad">
    <div class="card-h"><div><h3>Güvenlik ve yönetim karşılaştırması</h3></div></div>
    <div class="table-wrap"><table class="tbl cmp"><thead><tr><th>Ölçüt</th><th>Geleneksel VPN</th><th>Sıfır Güven (Headscale mesh)</th></tr></thead>
    <tbody>${compareRows().map((r) => `<tr><td>${r[0]}</td><td>${r[1]}</td><td>${r[2]}</td></tr>`).join('')}</tbody></table></div>
  </div>
  <div class="grid g2">
    <div class="card pad">
      <div class="card-h"><div><h3>Neden Headscale? (NetBird ile)</h3><p>İkisi de kendi sunucunda barındırılabilir</p></div></div>
      <div class="table-wrap"><table class="tbl"><thead><tr><th></th><th>Headscale</th><th>NetBird</th></tr></thead><tbody>
        <tr><td><b>Yapı</b></td><td>Tek ikili; resmi Tailscale istemcileri</td><td>Kendi istemci + Management, Signal, Relay</td></tr>
        <tr><td><b>Politika</b></td><td>HuJSON ACL/Grants, <span class="mono">tests</span></td><td>Panelde grup + izin politikaları</td></tr>
        <tr><td><b>Web panel</b></td><td>Yerleşik yok</td><td>Yerleşik</td></tr>
        <tr><td><b>Posture check</b></td><td>Yok</td><td>Var</td></tr>
        <tr><td><b>Lisans</b></td><td>BSD-3</td><td>İstemci BSD-3, sunucu AGPLv3</td></tr>
      </tbody></table></div>
      <p class="muted" style="font-size:12.5px;margin-top:10px">Seçim: hafif kurulum, politika-as-code ve 3 düğümlü lab için Headscale. Panel ve cihaz sağlığı denetimi öncelikliyse NetBird.</p>
    </div>
    <div class="card pad">
      <div class="card-h"><div><h3>Sınırlamalar</h3><p>Raporda dürüstçe belirtilmeli</p></div></div>
      <ul class="clean" style="font-size:13px;color:var(--ink-2)">
        <li>Laboratuvar tek makinede ad alanlarıyla kuruldu: yazılım gerçek, donanım sanal; gerçek NAT/internet koşulları test edilmedi.</li>
        <li>tailscaled <span class="mono">userspace-networking</span> modunda; gerçek sunucularda TUN modu önerilir.</li>
        <li>Kontrol sunucusu kritik bileşendir: veritabanı ve noise anahtarı yedeklenmeli.</li>
        <li>Bir kuraldan yalnız port çıkarmak açık oturumu kesmez (iki düğüm arasında başka izin sürdükçe); acil durumda düğümü çıkarın.</li>
        <li>Kullanıcı MFA’sı için Headscale’e OIDC sağlayıcısı bağlanmalı.</li>
      </ul>
    </div>
  </div>`;

  resetArenas(v, victim);
  const auto = setTimeout(() => runAttack(v, victim), 900);
  const click = (e) => {
    const vb = e.target.closest('[data-victim]');
    if (vb) {
      victim = vb.dataset.victim;
      $$('#victim button', v).forEach((b) => b.classList.toggle('on', b === vb));
      clearTimeout(auto);
      runAttack(v, victim);
    } else if (e.target.closest('#attack')) { clearTimeout(auto); runAttack(v, victim); }
  };
  v.addEventListener('click', click);
  return () => { clearTimeout(auto); attackRun++; v.removeEventListener('click', click); };
}
