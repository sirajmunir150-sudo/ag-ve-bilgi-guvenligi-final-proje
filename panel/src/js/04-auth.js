/* ═══════════ Cihaz kimlik doğrulama akışı ═══════════ */
const ACTORS = [
  { x: 110, name: 'Yönetici', sub: 'ayse@', icon: 'user' },
  { x: 360, name: 'Yeni cihaz', sub: 'web-srv', icon: 'server' },
  { x: 620, name: 'Headscale', sub: 'kontrol düzlemi', icon: 'shieldCheck' },
  { x: 860, name: 'Diğer düğümler', sub: 'admin-pc · db-srv', icon: 'net' },
];
const out = (re, fallback = '') => { const t = transcript(re); return t ? t.output : fallback; };
const cmdOf = (re, fallback = '') => { const t = transcript(re); return t ? t.cmd : fallback; };
const linesOf = (re, keep) => out(re).split('\n').filter((l) => keep.test(l)).join('\n');
const block = (re) => [cmdOf(re), out(re)];

function scenarios() {
  const preauth = /preauthkeys create.*tag:web/, upWeb = /\[web-srv\] tailscale up --/;
  return {
    normal: {
      title: 'Normal kayıt',
      actors: ACTORS,
      steps: [
        { f: 0, t: 2, label: 'Etiketli pre-auth anahtarı iste', title: 'Tek kullanımlık anahtar üretilir', desc: 'Yönetici, yalnızca tag:web atayan, 1 saat geçerli ve tek kullanımlık bir anahtar oluşturur. Sunucu kimliği kişiye değil etikete bağlanır.', blocks: [[cmdOf(preauth), '']] },
        { f: 2, t: 0, label: 'hskey-auth-…', title: 'Anahtar yöneticiye döner', desc: 'Anahtar yalnızca bir kez gösterilir ve güvenli bir kanaldan cihaza aktarılır. (Kayıtlarda bilerek maskelendi.)', blocks: [['', out(preauth)]] },
        { f: 1, t: 1, label: 'Anahtar çiftleri üretilir', title: 'Özel anahtarlar cihazda kalır', desc: 'tailscaled cihazda makine, düğüm (WireGuard) ve disco anahtar çiftleri üretir. Sunucuya yalnızca açık (public) yarıları gider; aşağıda Headscale’in web-srv için tuttuğu kayıt var.', blocks: [block(/nodes list -o json/)] },
        { f: 1, t: 2, label: 'tailscale up (TLS + Noise)', title: 'Cihaz kayıt ister', desc: 'Cihaz açık anahtarlarını ve pre-auth anahtarını kontrol sunucusuna gönderir. Kontrol kanalı TLS içinde ayrıca Noise protokolüyle şifrelenir.', blocks: [block(upWeb), block(/grep \/machine\/register/)] },
        { f: 2, t: 2, label: 'Süre · tek kullanım · etiket', title: 'Headscale anahtarı doğrular', desc: 'Anahtarın süresi dolmuş mu, daha önce kullanılmış mı? Geçerliyse anahtardaki etiket (tag:web) düğüme atanır ve anahtar “kullanıldı” olarak işaretlenir.', blocks: [block(/preauthkeys list/)] },
        { f: 2, t: 1, label: 'IP + netmap + filtre', title: 'Kimliğe bağlı yapılandırma', desc: 'Düğüme tailnet IP’si atanır; görebileceği eşler (netmap) ve gelen trafiğe uygulayacağı paket filtresi gönderilir.', blocks: [block(/^headscale nodes list\s+# özet/)] },
        { f: 2, t: 3, label: 'Yeni eş: web-srv', title: 'Eşler güncellenir', desc: 'Yalnızca ACL’de ilişkisi olan düğümlere web-srv’nin açık anahtarı bildirilir. İlişkisi olmayan düğüm onu görmez bile.', blocks: [block(/\[admin-pc\] tailscale status/)] },
        { f: 1, t: 3, label: 'WireGuard el sıkışması (P2P)', title: 'Doğrudan şifreli tünel', desc: 'Düğümler uç noktalarını deneyip doğrudan bağlanır; mümkün değilse gömülü DERP rölesi kullanılır. Veri trafiği Headscale’den geçmez.', blocks: [block(/\[web-srv\] tailscale ping/), block(/\[web-srv\] tailscale status/)] },
        { f: 3, t: 1, label: 'Her bağlantı ACL’den geçer', title: 'Sürekli doğrulama', desc: 'Kayıt olmak erişim demek değildir: her yeni TCP bağlantısı hedef düğümün filtresinden geçer. db-srv’nin web-srv’ye hiçbir izni yok.', blocks: [[cmdOf(/\[db-srv\] tailscale nc/), linesOf(/\[db-srv\] tailscale nc/, /^web-srv/)]] },
      ],
    },
    rogue: {
      title: 'Yetkisiz cihaz',
      actors: [ACTORS[0], { ...ACTORS[1], name: 'Bilinmeyen cihaz', sub: '10.10.0.66', icon: 'alert' }, ACTORS[2], { ...ACTORS[3], sub: 'admin · web · db' }],
      steps: [
        { f: 1, t: 2, label: 'up + kullanılmış anahtar', title: 'Sızdırılmış anahtar denemesi', desc: 'Saldırgan, web-srv’nin daha önce kullanılmış anahtarını ele geçirip kayıt olmayı dener.', blocks: [[cmdOf(/kullanılmış anahtarı/), '']] },
        { f: 2, t: 1, label: 'authkey already used', deny: true, title: 'Reddedildi', desc: 'Pre-auth anahtarı tek kullanımlık olduğu için sızması tek başına bir işe yaramaz.', blocks: [['', out(/kullanılmış anahtarı/)]] },
        { f: 1, t: 2, label: 'anahtarsız kayıt isteği', title: 'Anahtarsız deneme', desc: 'Saldırgan bu kez anahtar vermeden bağlanır.', blocks: [[cmdOf(/anahtarsız/), '']] },
        { f: 2, t: 1, label: 'kayıt bağlantısı (beklemede)', title: 'Onay bekler', desc: 'Headscale isteği beklemeye alır ve istemciye bir kayıt kimliği döner. Yönetici onaylamadıkça cihaz IP, netmap ve eş anahtarı almaz.', blocks: [['', out(/anahtarsız/)]] },
        { f: 0, t: 2, label: 'auth reject', deny: true, title: 'Yönetici reddeder', desc: 'headscale auth reject ile istek kalıcı olarak düşürülür. Onaylansaydı headscale auth register kullanılırdı.', blocks: [block(/auth reject/)] },
        { f: 3, t: 1, label: 'netmap yok → erişim yok', deny: true, title: 'Ağda görünmez', desc: 'Cihaz düğüm listesinde yoktur; fiziksel ağdan yaptığı taramalar da nftables tarafından düşürülür.', blocks: [block(/yetkisiz cihaz listede yok/), block(/firewall AÇIK/)] },
      ],
    },
  };
}

function seqSVG(sc) {
  const top = 112, gap = 46, H = top + sc.steps.length * gap + 14;
  const msg = (s, i) => {
    const y = top + i * gap, x1 = sc.actors[s.f].x, x2 = sc.actors[s.t].x;
    const self = s.f === s.t;
    const d = self ? `M ${x1} ${y - 10} h 38 a 8 8 0 0 1 8 8 v 6 a 8 8 0 0 1 -8 8 h -32` : `M ${x1 + Math.sign(x2 - x1) * 12} ${y} L ${x2 - Math.sign(x2 - x1) * 6} ${y}`;
    const tx = self ? x1 + 56 : (x1 + x2) / 2;
    return `<g class="msg ${s.deny ? 'deny' : ''}" data-i="${i}" style="cursor:pointer">
      <rect x="${Math.min(x1, x2) - 14}" y="${y - 24}" width="${self ? 260 : Math.abs(x2 - x1) + 28}" height="38" fill="transparent"/>
      <path class="m-line" d="${d}" marker-end="url(#${s.deny ? 'sq-no' : 'sq'})"/>
      <text x="${tx}" y="${self ? y + 2 : y - 8}" text-anchor="${self ? 'start' : 'middle'}" ${s.deny ? 'style="fill:#A54F3B"' : ''}>${esc(s.label)}</text>
      <circle class="badge" cx="${x1}" cy="${self ? y - 10 : y}" r="10"/><text class="num" x="${x1}" y="${(self ? y - 10 : y) + 3.6}" text-anchor="middle">${i + 1}</text>
    </g>`;
  };
  return `<svg id="seq" viewBox="0 0 980 ${H}" role="img" aria-label="${sc.title} sıra diyagramı">
    <defs>
      <marker id="sq" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1L9 5L0 9z" fill="#B69A62"/></marker>
      <marker id="sq-no" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 1L9 5L0 9z" fill="#A54F3B"/></marker>
    </defs>
    ${sc.actors.map((a, i) => `<line class="lifeline" x1="${a.x}" x2="${a.x}" y1="72" y2="${H - 6}"/>
      <g class="actor" data-a="${i}"><rect x="${a.x - 98}" y="12" width="196" height="60" rx="14"/>
      <rect x="${a.x - 86}" y="24" width="36" height="36" rx="10" fill="#39362F"/>${sicon(a.icon, a.x - 78, 32, 20, '#D6C194')}
      <text x="${a.x - 40}" y="39" font-size="13" font-weight="800">${a.name}</text><text x="${a.x - 40}" y="56" font-size="11" class="t-muted">${a.sub}</text></g>`).join('')}
    ${sc.steps.map(msg).join('')}
  </svg>`;
}

function mountAuth(v) {
  const all = scenarios();
  let key = 'normal', idx = 0, playing = !REDUCED, timer = null;
  v.innerHTML = `
  <div class="card pad">
    <div class="card-h">
      <div class="seg" id="scSeg">${Object.entries(all).map(([k, s]) => `<button type="button" data-sc="${k}" class="${k === key ? 'on' : ''}">${icon(k === 'normal' ? 'key' : 'alert', 14)} ${s.title}</button>`).join('')}</div>
      <div class="row">
        <button type="button" class="btn btn-ghost sm" data-act="prev" aria-label="Önceki adım">${icon('prev', 15)}</button>
        <button type="button" class="btn btn-primary sm" data-act="play"></button>
        <button type="button" class="btn btn-ghost sm" data-act="next" aria-label="Sonraki adım">${icon('next', 15)}</button>
      </div>
    </div>
    <div class="progress"><i id="prog"></i></div>
    <div class="seq-wrap" id="seqWrap" style="margin-top:12px"></div>
  </div>
  <div class="grid g21">
    <div class="card pad" id="stepDetail"></div>
    <div class="card pad"><ol class="steps" id="stepList"></ol></div>
  </div>
  <div class="keys">
    <div class="card"><div class="ki">${icon('laptop')}</div><b>Makine anahtarı</b><p>Cihazın kalıcı kimliği. Kontrol sunucusu ile Noise oturumu bununla kurulur.</p></div>
    <div class="card"><div class="ki">${icon('lock')}</div><b>Düğüm (WireGuard) anahtarı</b><p>Veri tünellerini şifreler. Yalnızca genel anahtar dağıtılır; süresi dolunca yeniden giriş gerekir.</p></div>
    <div class="card"><div class="ki">${icon('key')}</div><b>Pre-auth anahtarı</b><p>Tek kullanımlık, 1 saat geçerli, etiketli. Sunucuların otomatik ve güvenli kaydı için.</p></div>
    <div class="card"><div class="ki">${icon('clock')}</div><b>Anahtar süresi</b><p>Kullanıcı cihazları 180 günde bir yeniden doğrulanır; etiketli sunucular süresiz ama silinebilir.</p></div>
  </div>`;

  const renderScenario = () => {
    const sc = all[key];
    $('#seqWrap', v).innerHTML = seqSVG(sc);
    $('#stepList', v).innerHTML = sc.steps.map((s, i) => `<li data-i="${i}" tabindex="0"><i>${i + 1}</i><span>${esc(s.title)}</span></li>`).join('');
  };
  const show = (i) => {
    const sc = all[key];
    idx = (i + sc.steps.length) % sc.steps.length;
    const s = sc.steps[idx];
    $$('#seq .msg', v).forEach((g) => { const j = +g.dataset.i; g.classList.remove('now', 'done'); if (j < idx) g.classList.add('done'); });
    const cur = $(`#seq .msg[data-i="${idx}"]`, v);
    void cur.getBoundingClientRect();
    cur.classList.add('now');
    $$('#seq .actor', v).forEach((a) => a.classList.toggle('active', +a.dataset.a === s.f || +a.dataset.a === s.t));
    const wrap = $('#seqWrap', v);
    if (wrap.scrollWidth > wrap.clientWidth) {
      // dar ekranda etkin mesajı görünür tut
      const mid = ((sc.actors[s.f].x + sc.actors[s.t].x) / 2 / 980) * wrap.scrollWidth;
      wrap.scrollTo({ left: mid - wrap.clientWidth / 2, behavior: REDUCED ? 'auto' : 'smooth' });
    }
    travel($('#seq', v), $('.m-line', cur), { ms: 900, color: s.deny ? '#A54F3B' : '#B69A62', r: 6 });
    $$('#stepList li', v).forEach((li) => { const j = +li.dataset.i; li.classList.toggle('now', j === idx); li.classList.toggle('done', j < idx); });
    $('#prog', v).style.width = `${((idx + 1) / sc.steps.length) * 100}%`;
    $('#stepDetail', v).innerHTML = `<div class="step-detail">
      <div class="eyebrow">Adım ${idx + 1} / ${sc.steps.length}</div>
      <h3 style="font-size:22px;margin:6px 0 8px">${esc(s.title)}</h3>
      <p style="color:var(--ink-2)">${esc(s.desc)}</p>
      ${s.blocks.some(([c, o]) => c || o) ? `<pre class="code" style="margin-top:14px">${s.blocks.filter(([c, o]) => c || o).map(([c, o]) => `${c ? `<span class="k">$ ${esc(c)}</span>${o ? '\n' : ''}` : ''}${o ? `<span class="${s.deny ? 'n' : 'o'}">${esc(o)}</span>` : ''}`).join('\n\n')}</pre>
      <p class="muted" style="font-size:11.5px;margin-top:6px">${icon('flask', 11)} Laboratuvardan alınan gerçek çıktı</p>` : ''}
    </div>`;
  };
  const setPlaying = (p) => {
    playing = p;
    clearInterval(timer);
    $('[data-act="play"]', v).innerHTML = playing ? `${icon('pause', 14)} Duraklat` : `${icon('play', 14)} Oynat`;
    if (playing) timer = setInterval(() => show(idx + 1), 3200);
  };
  renderScenario();
  show(0);
  setPlaying(playing);

  const click = (e) => {
    const sc = e.target.closest('[data-sc]'), act = e.target.closest('[data-act]'), li = e.target.closest('#stepList li'), m = e.target.closest('#seq .msg');
    if (sc) {
      key = sc.dataset.sc;
      $$('#scSeg button', v).forEach((b) => b.classList.toggle('on', b === sc));
      renderScenario(); show(0); setPlaying(playing);
    } else if (act) {
      const a = act.dataset.act;
      if (a === 'play') setPlaying(!playing);
      else { setPlaying(false); show(idx + (a === 'next' ? 1 : -1)); }
    } else if (li || m) { setPlaying(false); show(+(li || m).dataset.i); }
  };
  const keydown = (e) => { const li = e.target.closest?.('#stepList li'); if (li && e.key === 'Enter') { setPlaying(false); show(+li.dataset.i); } };
  v.addEventListener('click', click);
  v.addEventListener('keydown', keydown);
  return () => { clearInterval(timer); v.removeEventListener('click', click); v.removeEventListener('keydown', keydown); };
}
