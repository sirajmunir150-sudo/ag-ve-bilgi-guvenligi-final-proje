/* ═══════════ Topoloji & ağ diyagramı ═══════════ */
const BOX = { admin: [60, 250], web: [440, 408], db: [820, 250] };
const TUNNELS = [
  { rule: 0, a: 'admin', b: 'web', d: 'M 170 354 C 170 440, 300 470, 440 470', label: [262, 440], text: 'K1 · 22, 80, 443' },
  { rule: 1, a: 'admin', b: 'db', d: 'M 280 282 C 450 228, 650 228, 820 282', label: [662, 241], text: 'K2 · 22' },
  { rule: 2, a: 'web', b: 'db', d: 'M 660 470 C 790 470, 930 440, 930 354', label: [840, 438], text: 'K3 · 5432' },
];
const LAYERS = {
  all: ['Tüm katmanlar', 'Kontrol düzlemi kimlikleri yönetir; veri düzleminde trafik düğümler arasında doğrudan (P2P) şifreli akar. Fiziksel ağa güvenilmez.'],
  control: ['Kontrol düzlemi', 'Headscale: düğüm kaydı, genel anahtar dağıtımı, IP ataması (IPAM), ACL derleme ve gömülü DERP/STUN. Kullanıcı trafiği buradan GEÇMEZ.'],
  data: ['Veri düzlemi', 'WireGuard tünelleri: ChaCha20-Poly1305 ile uçtan uca şifreli, düğümden düğüme. Oklar ACL’in izin verdiği yönü gösterir.'],
  fw: ['Firewall', 'nftables: fiziksel arayüzden gelen her şey düşürülür (yalnız WireGuard UDP 41641). Servisler yalnızca mesh üzerinden görünür.'],
  phys: ['Fiziksel ağ', '10.10.0.0/24 — aynı switch’teki yetkisiz bir cihaz bile servislere ulaşamaz. Güvenlik ağ konumundan değil kimlikten gelir.'],
};

function topoSVG() {
  const bus = 640;
  const nodeBox = (k) => {
    const n = NODES[k], [x, y] = BOX[k];
    return `<g class="gnode" data-n="${k}" tabindex="0" role="button" aria-label="${n.host} ayrıntıları">
      <rect class="n-box" x="${x}" y="${y}" width="220" height="104" rx="16" style="filter:drop-shadow(0 14px 18px rgba(57,54,47,.08))"/>
      <rect class="n-ico" x="${x + 14}" y="${y + 16}" width="40" height="40" rx="12"/>
      ${sicon(n.icon, x + 23, y + 25, 22)}
      <text x="${x + 64}" y="${y + 32}" font-size="15" font-weight="800">${n.host}</text>
      <text x="${x + 64}" y="${y + 49}" font-size="11.5" class="t-muted">${n.name}</text>
      <text x="${x + 64}" y="${y + 67}" font-size="11" class="t-mono t-gold">${n.tags[0] || n.user}</text>
      <line x1="${x + 14}" x2="${x + 206}" y1="${y + 77}" y2="${y + 77}" stroke="#EDE8DB"/>
      <text x="${x + 14}" y="${y + 94}" font-size="12" class="t-mono" data-ip="${k}">${n.ip}</text>
      <text x="${x + 206}" y="${y + 94}" font-size="11" class="t-mono t-muted" text-anchor="end">fiz. .${n.underlay.split('.')[3]}</text>
      <g class="gone-mark"><circle cx="${x + 196}" cy="${y + 26}" r="12" fill="#A54F3B"/>${sicon('x', x + 188, y + 18, 16, '#fff', 2.6)}</g>
    </g>`;
  };
  const fwBadge = (cx, cy) => `<g class="fw-badge"><circle cx="${cx}" cy="${cy}" r="15" fill="#39362F"/>${sicon('shield', cx - 9, cy - 9, 18, '#D6C194', 1.9)}</g>`;
  const pill = (t) => {
    const w = t.text.length * 7.1 + 18, [x, y] = t.label;
    return `<g class="lbl-pill" data-pill="${t.rule}"><rect x="${x - w / 2}" y="${y - 12}" width="${w}" height="24" rx="12"/><text x="${x}" y="${y + 4}" text-anchor="middle">${t.text}</text></g>`;
  };
  const chips = ['Kimlik', 'ACL', 'IPAM', 'DERP·STUN'].map((c, i) =>
    `<rect x="${406 + i * 73}" y="112" width="68" height="24" rx="8" fill="#F6EFDF" stroke="#EADDBE"/><text x="${440 + i * 73}" y="128" text-anchor="middle" font-size="11" font-weight="700">${c}</text>`).join('');
  const ctrl = [['admin', 'M 390 92 C 260 92, 170 150, 170 250'], ['db', 'M 710 92 C 840 92, 930 150, 930 250'], ['web', 'M 550 150 L 550 408']];
  const drops = [['admin', 92, 354], ['web', 550, 512], ['db', 1008, 354]];
  const rogueAttack = drops.map(([, x]) => `M 770 662 L 770 ${bus} L ${x} ${bus} L ${x} 616`);
  return `<svg id="topo" viewBox="0 0 1100 724" data-focus="all" role="img" aria-label="Headscale mimarisi ve firewall entegrasyonu ağ diyagramı">
    <defs>
      <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1L9 5L0 9z" fill="#B69A62"/></marker>
    </defs>
    <g class="L L-control">
      <rect class="band" x="14" y="14" width="1072" height="156" rx="18"/>
      <text class="band-label" x="34" y="40">KONTROL DÜZLEMİ</text>
      ${ctrl.map(([k, d], i) => `<g class="ctrl" data-ctrl="${k}"><path class="ctrl-line" d="${d}"/><rect width="8" height="8" x="-4" y="-4" rx="2" fill="#39362F"><animateMotion dur="3.4s" begin="${i * 1.1}s" repeatCount="indefinite" path="${d}"/></rect></g>`).join('')}
      <text x="214" y="112" font-size="11" class="t-muted">anahtar · politika · netmap</text>
      <text x="756" y="112" font-size="11" class="t-muted">TS2021 (Noise) + TLS</text>
    </g>
    <g class="L L-data">
      <rect class="band" x="14" y="186" width="1072" height="362" rx="18"/>
      <text class="band-label" x="34" y="212">VERİ DÜZLEMİ · WireGuard P2P · uçtan uca şifreli</text>
      ${TUNNELS.map((t, i) => `<g class="link" data-link="${i}">
        <path class="tunnel-glow" d="${t.d}"/>
        <path class="tunnel" d="${t.d}" marker-end="url(#arr)"/>
        <g class="flow">${[0, 1].map((j) => `<circle class="packet" r="4.4"><animateMotion dur="${2.4 + i * 0.3}s" begin="${-j * 1.2}s" repeatCount="indefinite" path="${t.d}"/></circle>`).join('')}</g>
        ${pill(t)}
      </g>`).join('')}
    </g>
    <g class="L L-phys">
      <rect class="band" x="14" y="564" width="1072" height="148" rx="18"/>
      <text class="band-label" x="34" y="586">FİZİKSEL AĞ · 10.10.0.0/24 (güvenilmez kabul edilir)</text>
      <line x1="56" x2="1044" y1="${bus}" y2="${bus}" stroke="#BEB8AB" stroke-width="3" stroke-linecap="round"/>
      ${drops.map(([k, x, y]) => `<path d="M ${x} ${y} L ${x} ${bus}" stroke="#D9D3C5" stroke-width="1.5" fill="none"/>
        <circle cx="${x}" cy="${bus}" r="4.5" fill="#8B8578"/><text class="t-mono t-muted" x="${x}" y="${bus + 22}" text-anchor="middle" font-size="11">${NODES[k].underlay}</text>`).join('')}
      <circle cx="300" cy="${bus}" r="4.5" fill="#39362F"/><text class="t-mono t-muted" x="300" y="${bus + 22}" text-anchor="middle" font-size="11">10.10.0.10 headscale</text>
      ${rogueAttack.map((d, i) => `<circle r="4" fill="#A54F3B" opacity=".9"><animateMotion dur="2.8s" begin="${i * 0.45}s" repeatCount="indefinite" path="${d}" keyPoints="0;1;1" keyTimes="0;.75;1" calcMode="linear"/></circle>`).join('')}
      <rect x="668" y="662" width="204" height="38" rx="11" fill="#F7EAE5" stroke="#A54F3B" stroke-dasharray="5 4"/>
      ${sicon('alert', 682, 671, 19, '#A54F3B')}
      <text x="708" y="686" font-size="12" font-weight="800" style="fill:#A54F3B">bilinmeyen-cihaz · .66</text>
    </g>
    <g class="L L-fw">
      ${drops.map(([, x]) => fwBadge(x, 602)).join('')}
      ${MESH.map((k) => fwBadge(BOX[k][0] + 220, BOX[k][1])).join('')}
      ${fwBadge(390, 40)}
      <text x="296" y="34" font-size="11" class="t-mono t-gold" text-anchor="middle">nft · 443, 3478</text>
    </g>
    <g class="L L-control L-nodes">
      <g class="gnode" data-n="control" tabindex="0" role="button" aria-label="Headscale ayrıntıları">
        <rect class="n-box" x="390" y="36" width="320" height="112" rx="18" style="filter:drop-shadow(0 16px 24px rgba(57,54,47,.12))"/>
        <rect x="406" y="54" width="44" height="44" rx="13" fill="#39362F"/>
        <path d="M417 88V76c0-6 5-11 11-11s11 5 11 11v12" fill="none" stroke="#D6C194" stroke-width="2.3" stroke-linecap="round"/><circle cx="428" cy="78" r="2.8" fill="#FAF8F3"/>
        <text x="462" y="72" font-size="16" font-weight="800">Headscale <tspan class="t-muted" font-weight="500" font-size="12">${LAB.meta.headscale}</tspan></text>
        <text x="462" y="92" font-size="11.5" class="t-mono t-muted">10.10.0.10 · HTTPS 443</text>
        ${chips}
      </g>
    </g>
    <g class="L L-nodes">${MESH.map(nodeBox).join('')}</g>
  </svg>`;
}

function syncTopo(root) {
  syncHero(root);
  TUNNELS.forEach((t, i) => {
    const g = $(`[data-link="${i}"]`, root);
    if (!g) return;
    g.classList.toggle('gone', State.removed.has(t.a) || State.removed.has(t.b));
    g.classList.toggle('off', State.disabled.has(t.rule));
    $(`[data-pill="${t.rule}"]`, g)?.classList.toggle('off', State.disabled.has(t.rule) || State.removed.has(t.a) || State.removed.has(t.b));
  });
}

function aclSummary(k) {
  const incoming = [], outgoing = [];
  for (const o of MESH.filter((x) => x !== k)) {
    const pin = NODES[k].ports.filter((p) => decide(o, k, p).ok);
    const pout = NODES[o].ports.filter((p) => decide(k, o, p).ok);
    if (pin.length) incoming.push([o, pin]);
    if (pout.length) outgoing.push([o, pout]);
  }
  const line = ([o, ports], dir) => `<div class="flowline">${dir === 'in' ? `<span class="chip">${nodeName(o)}</span> →` : `→ <span class="chip">${nodeName(o)}</span>`} ${ports.map((p) => `<span class="chip ok mono">${p}</span>`).join('')}</div>`;
  return {
    in: incoming.map((x) => line(x, 'in')).join('') || '<div class="flowline muted">Hiçbir düğüm bu cihaza bağlantı açamaz.</div>',
    out: outgoing.map((x) => line(x, 'out')).join('') || '<div class="flowline muted">Hiçbir yere bağlantı açamaz.</div>',
  };
}

function nodeDetail(k) {
  if (k === 'control') {
    return `<div class="card pad step-detail">
      <div class="card-h"><div><h3>headscale · kontrol sunucusu</h3><p>Merkezi yönetim: tek politika dosyası tüm ağa uygulanır</p></div><span class="chip gold">nftables: kontrol.nft</span></div>
      <div class="detail-grid">
        <div class="mini"><h4>Görevler</h4><ul class="clean" style="font-size:12.8px"><li>Kimlik doğrulama (pre-auth key / onay)</li><li>WireGuard genel anahtarlarını dağıtma</li><li>ACL’i her düğüm için paket filtresine derleme</li><li>Gömülü DERP (röle) + STUN</li></ul></div>
        <div class="mini"><h4>Açık portlar</h4><div class="flowline"><span class="chip ok mono">443/tcp</span> HTTPS kontrol + DERP</div><div class="flowline"><span class="chip ok mono">3478/udp</span> STUN</div><div class="flowline"><span class="chip no mono">9090</span> metrik (yalnız yerel)</div><div class="flowline"><span class="chip no mono">50443</span> gRPC (yalnız yerel)</div></div>
        <div class="mini"><h4>Kritik not</h4><p style="font-size:12.8px">Özel anahtarlar düğümlerden çıkmaz; kontrol sunucusu trafiği çözemez. Ancak sunucunun ele geçirilmesi yeni düğüm eklemeye izin verir → yedekleyin, erişimini kısıtlayın.</p></div>
      </div>
      <pre class="code" style="margin-top:14px">${highlight(D.files['kontrol.nft'])}</pre>
    </div>`;
  }
  const n = NODES[k], acl = aclSummary(k), gone = State.removed.has(k);
  return `<div class="card pad step-detail">
    <div class="card-h"><div><h3>${n.host} · ${n.name}</h3><p>${gone ? 'Bu cihaz ağdan çıkarıldı; hiçbir eşin netmap’inde yok.' : 'Diyagramdan başka bir düğüm seçebilirsiniz'}</p></div>
      <button type="button" class="btn sm ${gone ? 'btn-gold' : 'btn-danger'}" data-${gone ? 'join' : 'remove'}="${k}">${gone ? 'Yeniden kaydet' : 'Ağdan çıkar'}</button></div>
    <div class="detail-grid">
      <div class="mini"><h4>Kimlik & adres</h4>
        <div class="flowline">${identityChips(n)}</div>
        <div class="flowline mono">${n.ip}</div>
        <div class="flowline mono muted">${n.ip6}</div>
        <div class="flowline mono muted">${n.host}.gecit.lab</div>
        <div class="flowline muted">Fiziksel: <span class="mono">${n.underlay}</span></div></div>
      <div class="mini"><h4>Gelen (ACL)</h4>${acl.in}</div>
      <div class="mini"><h4>Giden (ACL)</h4>${acl.out}</div>
    </div>
    <pre class="code" style="margin-top:14px">${highlight(D.files['dugum.nft'])}</pre>
  </div>`;
}

function rejoinNote() {
  const ipOf = (list) => (list || []).find((n) => n.key === 'admin')?.ipv4;
  const before = ipOf(LAB.nodes_baslangic), after = ipOf(LAB.nodes);
  const seen = before && after ? (before === after ? `boşta kalan aynı adresi (${after}) aldı; ancak bu garanti değildir` : `${before} yerine ${after} aldı`) : 'yeni bir adres alabilir';
  return `Testte silinip yeniden kaydedilen admin-pc ${seen}. Bu yüzden ACL’ler IP’ye değil kimlik ve etikete yazılır.`;
}

function mountTopology(v) {
  const scanRows = (key) => LAB.underlay[key].map((r) => `<div class="scan-row ${r.ok ? 'open' : 'closed'}" data-scan="${r.dst}:${r.port}">
    <span class="mono">${NODES[r.dst].underlay}:${r.port} <span class="muted">${NODES[r.dst].host}</span></span><span class="muted">${PORT_NAMES[r.port]}</span><b>${r.ok ? 'AÇIK' : 'KAPALI'}</b></div>`).join('');
  const plan = [
    ['headscale', 'Kontrol sunucusu', '10.10.0.10', '—', 'headscale.gecit.lab', '443/tcp · 3478/udp', '<span class="chip">TLS (Lab CA)</span>'],
    ...MESH.map((k) => { const n = NODES[k]; return [n.host, n.name, n.underlay, `${n.ip}<br><span class="muted">${n.ip6}</span>`, `${n.host}.gecit.lab`, n.ports.join(', '), identityChips(n)]; }),
    ['bilinmeyen-cihaz', 'Yetkisiz cihaz (test)', '10.10.0.66', '<span class="chip no">IP verilmez</span>', '—', '—', '<span class="chip no">kimlik yok</span>'],
    ['vpn-gw', 'Klasik VPN (karşılaştırma)', '10.10.0.20<br><span class="muted">192.168.50.1</span>', 'wg0 10.99.0.1', '—', '51820/udp', '<span class="chip">tek anahtar çifti</span>'],
    ['klasik-web / klasik-db', 'Düz iç ağ sunucuları', '192.168.50.12<br>192.168.50.13', '—', '—', '22,80,443,9100 · 22,5432,9100', '<span class="chip">ağ konumu</span>'],
  ];
  v.innerHTML = `
  <div class="card pad">
    <div class="card-h">
      <div><h3>Ağ diyagramı</h3><p>Katman seçin · bir düğüme tıklayın</p></div>
      <div class="seg" id="layers">${Object.entries(LAYERS).map(([k, [t]], i) => `<button type="button" data-layer="${k}" class="${i ? '' : 'on'}">${t}</button>`).join('')}</div>
    </div>
    <div class="note" style="margin-bottom:14px">${icon('info')}<span id="layerText">${LAYERS.all[1]}</span></div>
    <div class="topo-wrap">${topoSVG()}</div>
  </div>
  <div id="detail">${nodeDetail('web')}</div>
  <div class="card pad">
    <div class="card-h"><div><h3>IP adresleme planı</h3><p>Tailnet: <span class="mono">100.64.0.0/10</span> (CGNAT, RFC 6598 — yerel ağlarla çakışmaz) · IPv6 <span class="mono">fd7a:115c:a1e0::/48</span> · sıralı tahsis</p></div></div>
    <div class="table-wrap"><table class="tbl"><thead><tr><th>Cihaz</th><th>Rol</th><th>Fiziksel IP</th><th>Tailnet IP</th><th>MagicDNS</th><th>Portlar</th><th>Kimlik</th></tr></thead>
    <tbody>${plan.map((r) => `<tr><td><b>${r[0]}</b></td><td>${r[1]}</td><td class="mono">${r[2]}</td><td class="mono">${r[3]}</td><td class="mono">${r[4]}</td><td class="mono">${r[5]}</td><td>${r[6]}</td></tr>`).join('')}</tbody></table></div>
    <p class="muted" style="font-size:12px;margin-top:10px">${rejoinNote()}</p>
  </div>
  <div class="grid g2">
    <div class="card pad">
      <div class="card-h"><div><h3>Firewall entegrasyonu</h3><p>Yetkisiz cihaz (.66) ile gerçek port taraması</p></div>
        <div class="seg" id="fwToggle"><button type="button" data-fw="once">Firewall kapalı</button><button type="button" data-fw="sonra" class="on">Firewall açık</button></div></div>
      <div class="scan" id="scan">${scanRows('sonra')}</div>
      <p style="margin-top:12px;font-size:13px" id="scanSum"></p>
    </div>
    <div class="card pad">
      <div class="card-h"><div><h3>İki katmanlı savunma</h3><p>Mesh ve firewall birbirini tamamlar</p></div></div>
      <div class="stack" style="gap:10px">
        <div class="note">${icon('shield')}<span><b>1 · Ana makine firewall’u (nftables)</b><br>Fiziksel arayüzde varsayılan DROP. Testte web-srv ${LAB.firewall_dusurulen.web}, db-srv ${LAB.firewall_dusurulen.db} paketi düşürdü.</span></div>
        <div class="note">${icon('policy')}<span><b>2 · Headscale ACL (paket filtresi)</b><br>Mesh içinden gelen her yeni bağlantı hedef düğümde kimliğe göre süzülür. Yetkisiz port → paket sessizce düşürülür.</span></div>
      </div>
      <hr class="hair">
      <h4 style="font-size:15px;margin-bottom:8px">Üretim ortamı için kural özeti</h4>
      <div class="table-wrap"><table class="tbl"><thead><tr><th>Sunucu</th><th>Gelen izin</th><th>Kapalı</th></tr></thead><tbody>
        <tr><td>Headscale (VPS)</td><td class="mono">443/tcp, 3478/udp</td><td class="mono">9090, 50443</td></tr>
        <tr><td>Mesh düğümü</td><td class="mono">41641/udp (ops.), tailscale0</td><td>Servis portları (eth0)</td></tr>
        <tr><td>Bulut güvenlik grubu</td><td class="mono">22 yalnız tailnet</td><td>Genel internetten SSH</td></tr>
      </tbody></table></div>
    </div>
  </div>`;

  const svg = $('#topo', v);
  let selected = 'web';
  const select = (k) => {
    selected = k;
    $$('.gnode', svg).forEach((g) => g.classList.toggle('sel', g.dataset.n === k));
    $('#detail', v).innerHTML = nodeDetail(k);
  };
  select('web');
  syncTopo(v);
  const sum = (key) => {
    const n = LAB.underlay[key].filter((r) => r.ok).length;
    $('#scanSum', v).innerHTML = n ? `<span class="chip no">${n}/${M.fwN} servis açık</span> Aynı ağdaki herkes servislere doğrudan ulaşıyor.` : `<span class="chip ok">0/${M.fwN} servis açık</span> Servisler fiziksel ağdan “karanlık”; tek giriş mesh.`;
  };
  sum('sonra');
  let scanRun = 0;
  const click = async (e) => {
    const lb = e.target.closest('[data-layer]'), g = e.target.closest('.gnode'), fw = e.target.closest('[data-fw]');
    const r = e.target.closest('[data-remove]'), j = e.target.closest('[data-join]');
    if (lb) {
      $$('#layers button', v).forEach((b) => b.classList.toggle('on', b === lb));
      svg.dataset.focus = lb.dataset.layer;
      $('#layerText', v).textContent = LAYERS[lb.dataset.layer][1];
    } else if (g) select(g.dataset.n);
    else if (fw) {
      $$('#fwToggle button', v).forEach((b) => b.classList.toggle('on', b === fw));
      const key = fw.dataset.fw, run = ++scanRun;
      for (const row of LAB.underlay[key]) {
        const el = $(`[data-scan="${row.dst}:${row.port}"]`, v);
        el.classList.toggle('open', row.ok); el.classList.toggle('closed', !row.ok);
        $('b', el).textContent = row.ok ? 'AÇIK' : 'KAPALI';
        await sleep(REDUCED ? 0 : 110);
        if (run !== scanRun) return;
      }
      sum(key);
    } else if (r) removeNode(r.dataset.remove);
    else if (j) joinNode(j.dataset.join);
  };
  const keydown = (e) => { const g = e.target.closest?.('.gnode'); if (g && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); select(g.dataset.n); } };
  v.addEventListener('click', click);
  v.addEventListener('keydown', keydown);
  const off = on((what) => { if (['nodes', 'policy'].includes(what)) { syncTopo(v); select(selected); } });
  return () => { off(); v.removeEventListener('click', click); v.removeEventListener('keydown', keydown); };
}
