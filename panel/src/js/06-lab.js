/* ═══════════ Laboratuvar ═══════════ */
const PHASES = [
  ['kurulum', 'server', 'Kurulum & kayıt', 'Firewall, Headscale, 3 düğüm'],
  ['firewall', 'shield', 'Firewall taraması', 'Fiziksel ağdan önce / sonra'],
  ['acl', 'policy', 'ACL izin / red', `${M.meshAll} mesh testi`],
  ['politika', 'bolt', 'Politika testleri', 'Hatalı kural + yayılım süresi'],
  ['kontrol', 'wifiOff', 'Kontrol kesintisi', 'Headscale kapalıyken'],
  ['iptal', 'trash', 'Düğüm çıkarma', 'Çalınan dizüstü senaryosu'],
  ['yetkisiz', 'alert', 'Yetkisiz cihaz', 'Reddedilen kayıt'],
  ['vpn', 'route', 'Klasik VPN', 'WireGuard geçidi'],
];

function colorize(line) {
  if (/RED ✘|KESİLDİ|AÇIK |ERİŞİLDİ|expected|already used|Logged out|Error:|timeout|rejected/.test(line)) return `<span class="hl-no">${esc(line)}</span>`;
  if (/İZİN ✔|KAPALI|Policy updated|✔|Node deleted|online|"pass"/.test(line)) return `<span class="hl-ok">${esc(line)}</span>`;
  return esc(line);
}

let termRun = 0;
async function playTerminal(body, phase, instant = false) {
  const run = ++termRun;
  const entries = LAB.transcript.filter((t) => t.phase === phase);
  body.innerHTML = '';
  for (const t of entries) {
    const cmd = document.createElement('div');
    cmd.className = 'cmd';
    body.appendChild(cmd);
    if (instant || REDUCED) cmd.textContent = t.cmd;
    else {
      const step = Math.max(1, Math.ceil(t.cmd.length / 36));
      for (let i = step; i < t.cmd.length + step; i += step) {
        cmd.innerHTML = esc(t.cmd.slice(0, i)) + '<span class="caret"></span>';
        body.scrollTop = body.scrollHeight;
        await sleep(16);
        if (run !== termRun) return;
      }
      cmd.textContent = t.cmd;
    }
    if (t.output) {
      const out = document.createElement('div');
      out.className = 'out';
      out.innerHTML = t.output.split('\n').map(colorize).join('\n');
      body.appendChild(out);
    }
    if (!instant && !REDUCED) {
      body.scrollTop = body.scrollHeight;
      await sleep(Math.min(900, 250 + t.output.length));
      if (run !== termRun) return;
    }
  }
  const end = document.createElement('div');
  end.className = 'cmd';
  end.innerHTML = '<span class="caret"></span>';
  body.appendChild(end);
}

/* Açık oturumun silme anında kesilmesi — gerçek ölçüm */
function heartSVG() {
  const { kesilme_ms: cut, komut_ms: cmd } = LAB.iptal;
  const X = (ms) => 40 + ((ms + 1000) / 3200) * 900;
  const ticks = [];
  for (let t = -1000; t <= cut; t += 200) ticks.push(t);
  let d = `M ${X(-1000)} 90`;
  ticks.forEach((t) => { const x = X(t); d += ` L ${x - 14} 90 L ${x - 8} 74 L ${x - 2} 108 L ${x + 4} 40 L ${x + 10} 90`; });
  d += ` L ${X(cut) + 18} 90`;
  const flat = `M ${X(cut) + 18} 90 L ${X(2200)} 90`;
  return `<svg id="heart" viewBox="0 0 980 160" role="img" aria-label="Silme komutundan ${tr(cut / 1000, 1)} saniye sonra veri akışı durdu">
    ${[-1000, -500, 0, 500, 1000, 1500, 2000].map((t) => `<line class="axis" x1="${X(t)}" x2="${X(t)}" y1="26" y2="126" stroke-dasharray="2 4"/><text x="${X(t)}" y="146" text-anchor="middle" font-size="11" class="t-muted t-mono">${t === 0 ? '0' : tr(t / 1000, 1)} sn</text>`).join('')}
    <rect x="${X(cut) + 18}" y="26" width="${X(2200) - X(cut) - 18}" height="100" fill="#F7EAE5" opacity=".6" id="deadZone"/>
    <path id="beat" d="${d}" fill="none" stroke="#4F7856" stroke-width="2.2" stroke-linejoin="round"/>
    <path id="flat" d="${flat}" fill="none" stroke="#A54F3B" stroke-width="2.6"/>
    <line x1="${X(0)}" x2="${X(0)}" y1="14" y2="126" stroke="#39362F" stroke-width="1.8"/>
    <rect x="${X(0) - 1}" y="8" width="178" height="22" rx="7" fill="#39362F"/><text x="${X(0) + 88}" y="23" text-anchor="middle" font-size="11" font-weight="800" style="fill:#FAF8F3">headscale nodes delete</text>
    <line x1="${X(cmd)}" x2="${X(cmd)}" y1="34" y2="126" stroke="#B69A62" stroke-width="1.5" stroke-dasharray="4 3"/>
    <text x="${X(cmd) + 6}" y="122" font-size="10.5" class="t-gold" font-weight="700">komut döndü ${tr(cmd)} ms</text>
    <text x="${X(cut) + 30}" y="72" font-size="12" font-weight="800" style="fill:#A54F3B">✕ son paket ${tr(cut)} ms</text>
    <text x="${X(-1000)}" y="21" font-size="10.2" class="t-muted">açık oturum: web-srv:22 (200 ms arayla)</text>
  </svg>`;
}
function playHeart(root) {
  const beat = $('#beat', root), flat = $('#flat', root), zone = $('#deadZone', root);
  if (!beat || REDUCED) return;
  const bl = beat.getTotalLength(), fl = flat.getTotalLength();
  beat.style.transition = flat.style.transition = 'none';
  beat.style.strokeDasharray = `${bl}`; beat.style.strokeDashoffset = `${bl}`;
  flat.style.strokeDasharray = `${fl}`; flat.style.strokeDashoffset = `${fl}`;
  zone.style.transition = 'none'; zone.style.opacity = 0;
  void beat.getBoundingClientRect();
  beat.style.transition = 'stroke-dashoffset 2.6s linear';
  beat.style.strokeDashoffset = '0';
  flat.style.transition = 'stroke-dashoffset .8s linear 2.65s';
  flat.style.strokeDashoffset = '0';
  zone.style.transition = 'opacity .6s 2.6s';
  zone.style.opacity = 0.6;
}

function mountLab(v) {
  const ch = LAB.politika_degisikligi, iptal = LAB.iptal;
  const adminLoggedOut = iptal.admin_logged_out ?? (LAB.transcript || []).some(
    (t) => t.phase === 'iptal' && /\[admin-pc\] tailscale status/.test(t.cmd) && /Logged out/.test(t.output)
  );
  const checks = [
    [iptal.oturum_kesildi, `Açık oturum ${tr(iptal.kesilme_ms / 1000, 1)} sn içinde kesildi`],
    [!iptal.yeni_baglanti_web && !iptal.yeni_baglanti_db, 'web-srv ve db-srv’ye yeni bağlantı reddedildi'],
    [iptal.netmap_temiz, 'web-srv’nin eş listesinden silindi'],
    [adminLoggedOut, 'admin-pc istemcisi “Logged out” durumuna düştü'],
    [iptal.yeniden_katilim, 'Yeni anahtarla kayıt → erişim geri geldi'],
  ];
  const cmds = [
    ['bash lab/kur.sh', 'Bağımlılıklar (root gerekmez)'],
    ['python3 lab/gecit.py up', '3 düğüm + Headscale + firewall'],
    ['python3 lab/gecit.py test', 'Tüm senaryolar → sonuclar/'],
    ['python3 panel/server.py', 'Bu arayüz canlı modda :8080'],
    ['python3 lab/gecit.py probe admin db 5432', 'Tek bir erişim denemesi'],
    ['python3 lab/gecit.py down', 'Laboratuvarı kapat'],
  ];
  v.innerHTML = `
  <div class="card pad">
    <div class="card-h"><div><h3>Test ortamı</h3><p>Tek makinede Linux ağ ad alanları: her düğümün kendi ağ yığını, IP’si ve firewall’u var</p></div>
      ${State.live ? '<button type="button" class="btn btn-ghost sm" id="rerun">' + icon('refresh', 14) + ' Testleri yeniden çalıştır</button>' : ''}</div>
    <div class="row">
      <span class="chip gold">${icon('clock', 12)} ${LAB.meta.tarih}</span><span class="chip mono">headscale ${LAB.meta.headscale}</span>
      <span class="chip mono">tailscale ${LAB.meta.tailscale}</span><span class="chip mono">linux ${esc(LAB.meta.kernel)}</span>
      <span class="chip">gerçek WireGuard (klasik VPN)</span><span class="chip">nftables</span><span class="chip ok">${icon('check', 12)} ${M.meshAll - M.mismatch}/${M.meshAll} beklenen sonuç</span>
    </div>
  </div>
  <div class="lab-grid">
    <div class="phases" id="phases">${PHASES.map(([k, ic, t, s], i) => `<button type="button" data-phase="${k}" class="${i ? '' : 'on'}"><i>${icon(ic, 15)}</i><span><b>${t}</b><small>${s}</small></span></button>`).join('')}</div>
    <div class="term">
      <div class="term-bar"><i></i><i></i><i></i><span id="termTitle">gecit-lab — kurulum</span><button type="button" class="btn sm" id="skip">Hızlı geç</button></div>
      <div class="term-body" id="term"></div>
    </div>
  </div>
  <div class="card pad heart">
    <div class="card-h"><div><h3>Düğüm çıkarılınca erişim ne zaman kesiliyor?</h3><p>“Ayşe’nin dizüstü bilgisayarı çalındı” senaryosu · gerçek ölçüm</p></div>
      <div class="row"><div class="big-num">${tr(iptal.kesilme_ms / 1000, 1)}<small> sn</small></div><button type="button" class="btn btn-ghost sm" id="replay">${icon('play', 14)} Oynat</button></div></div>
    <div class="table-wrap"><div style="min-width:640px">${heartSVG()}</div></div>
    <ul class="checks" style="margin-top:14px">${checks.map(([ok, t]) => `<li><a href="#laboratuvar" data-noop><span class="tick">${icon(ok ? 'check' : 'x', 13)}</span>${t}</a></li>`).join('')}</ul>
  </div>
  <div class="section-h"><h3>Bulgu: ACL değişikliği ≠ oturum iptali</h3><span>Ölçülen davranış</span></div>
  <div class="grid g3">
    <div class="card pad"><span class="chip gold">Yalnız port 80 kaldırıldı</span>
      <div class="big-num" style="margin:12px 0 4px">${tr(ch.port.yayilim_ms)}<small> ms</small></div><p class="muted" style="font-size:12.8px">sonra yeni bağlantılar reddedildi.</p>
      <p style="margin-top:10px"><span class="chip ${ch.port.acik_oturum_surdu ? 'no' : 'ok'}">Açık oturum: ${ch.port.acik_oturum_surdu ? 'SÜRDÜ' : 'kesildi'}</span></p>
      <p style="font-size:12.8px;margin-top:8px;color:var(--ink-2)">Filtre yalnızca yeni TCP (SYN) paketlerini süzer.</p></div>
    <div class="card pad"><span class="chip gold">K1 tamamen kaldırıldı</span>
      <div class="big-num" style="margin:12px 0 4px">${tr(ch.tum_kural.yayilim_ms)}<small> ms</small></div><p class="muted" style="font-size:12.8px">sonra yeni bağlantılar reddedildi.</p>
      <p style="margin-top:10px"><span class="chip ${ch.tum_kural.acik_oturum_surdu ? 'no' : 'ok'}">Açık oturum: ${ch.tum_kural.acik_oturum_surdu ? 'sürdü' : 'KESİLDİ'}</span></p>
      <p style="font-size:12.8px;margin-top:8px;color:var(--ink-2)">İki düğüm arasında kural kalmayınca ${ch.tum_kural.admin_gorunur ? 'eş listede kaldı' : 'netmap’ten çıktılar'}.</p></div>
    <div class="card pad"><span class="chip ink">Kontrol sunucusu kapalı</span>
      <div class="stack" style="gap:8px;margin-top:14px">
        <div class="scan-row ${LAB.kontrol_kesintisi.izinli_yol_calisiyor ? 'closed' : 'open'}" style="grid-template-columns:1fr auto"><span class="mono">admin → web:80</span><b>${LAB.kontrol_kesintisi.izinli_yol_calisiyor ? 'ÇALIŞIYOR' : 'KESİK'}</b></div>
        <div class="scan-row ${LAB.kontrol_kesintisi.yasak_yol_kapali ? 'closed' : 'open'}" style="grid-template-columns:1fr auto"><span class="mono">admin → db:5432</span><b>${LAB.kontrol_kesintisi.yasak_yol_kapali ? 'KAPALI' : 'AÇIK'}</b></div>
      </div>
      <p style="font-size:12.8px;margin-top:10px;color:var(--ink-2)">Mevcut tüneller ve filtre düğümlerde sürer; ama yeni kayıt, politika değişikliği ve iptal yapılamaz.</p></div>
  </div>
  <div class="note">${icon('bolt')}<span><b>Operasyonel sonuç:</b> Olay anında yalnızca ACL değiştirmek yetmeyebilir. Şüpheli cihazı <span class="mono">headscale nodes expire</span> / <span class="mono">delete</span> ile ağdan çıkarın; açık oturumlar da kesilir.</span></div>
  <div class="card pad">
    <div class="card-h"><div><h3>Kendi bilgisayarında tekrar et</h3><p>Linux (bu proje Debian 13’te doğrulandı); Windows’ta WSL2 ile denenebilir</p></div></div>
    <div class="grid g2" style="gap:10px">${cmds.map(([c, t]) => `<div class="copyline"><code>${c}</code><span>${t}</span><button type="button" data-copy="${c}" aria-label="Kopyala">${icon('copy', 15)}</button></div>`).join('')}</div>
  </div>`;

  const body = $('#term', v);
  let phase = 'kurulum';
  playTerminal(body, phase);
  const obs = 'IntersectionObserver' in window ? new IntersectionObserver((es) => { if (es[0].isIntersecting) { playHeart(v); obs.disconnect(); } }, { threshold: 0.5 }) : null;
  obs?.observe($('#heart', v));

  const click = async (e) => {
    const p = e.target.closest('[data-phase]');
    if (p) {
      phase = p.dataset.phase;
      $$('#phases button', v).forEach((b) => b.classList.toggle('on', b === p));
      $('#termTitle', v).textContent = `gecit-lab — ${$('b', p).textContent.toLocaleLowerCase('tr-TR')}`;
      playTerminal(body, phase);
    } else if (e.target.closest('#skip')) playTerminal(body, phase, true);
    else if (e.target.closest('#replay')) playHeart(v);
    else if (e.target.closest('[data-noop]')) e.preventDefault();
    else if (e.target.closest('#rerun')) {
      const b = $('#rerun', v);
      b.disabled = true; b.innerHTML = '<span class="spin"></span> ≈1 dk sürüyor…';
      try {
        const r = await api('api/test', {});
        if (!r.mesh) throw new Error(r.error || 'bilinmeyen hata');
        Object.assign(LAB, r);
        computeM();
        toast(`Testler tamamlandı: ${r.mesh.length - r.mesh_uyumsuz}/${r.mesh.length} beklendiği gibi`, 'ok');
        render();
      } catch (err) { toast('Test başarısız: ' + esc(err.message), 'no'); b.disabled = false; b.textContent = 'Testleri yeniden çalıştır'; }
    }
  };
  v.addEventListener('click', click);
  return () => { termRun++; obs?.disconnect(); v.removeEventListener('click', click); };
}
