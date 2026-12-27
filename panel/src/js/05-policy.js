/* ═══════════ ACL politikaları & erişim test aracı ═══════════ */
const RULE_NOTES = Object.fromEntries([...D.policyText.matchAll(/\/\/\s*K(\d+)\s*·\s*([^\n]+)/g)].map((m) => [+m[1] - 1, m[2].trim()]));
const MATRIX_COLS = [['web', [22, 80, 443, 9100]], ['db', [22, 5432, 9100]], ['admin', [22]]];
const Tester = { src: 'admin', dst: 'db', port: 5432, history: [], run: 0 };

function stageSVG() {
  const node = (id, x, lx) => `<g data-stage="${id}">
    <circle class="halo" cx="${x}" cy="74" r="36"/>
    <circle class="n-box" cx="${x}" cy="74" r="36" stroke-width="1.4"/>
    <g data-ico></g>
    <text data-host x="${lx}" y="134" text-anchor="middle" font-size="13" font-weight="800"></text>
    <text data-sub x="${lx}" y="151" text-anchor="middle" font-size="11" class="t-mono t-muted"></text>
  </g>`;
  return `<svg id="stageSvg" viewBox="0 0 900 164" role="img" aria-label="Erişim testi animasyonu">
    <path class="tunnel-glow" id="wireGlow" d="M 128 74 L 772 74"/>
    <path class="tunnel" id="wire" d="M 128 74 L 772 74" stroke-dasharray="none"/>
    <text id="wireLabel" x="350" y="60" text-anchor="middle" font-size="11" class="t-muted"></text>
    <g class="shield-g" id="shield">
      <path class="sh" d="M600 36 l32 12 v24 c0 20 -14 35 -32 42 c-18 -7 -32 -22 -32 -42 v-24 z"/>
      <g id="shieldIco">${sicon('policy', 587, 58, 26, '#7F683E')}</g>
      <text x="600" y="134" text-anchor="middle" font-size="12" font-weight="800" id="shieldLabel">ACL filtresi</text>
      <text x="600" y="151" text-anchor="middle" font-size="11" class="t-muted" id="shieldSub">hedef düğümde</text>
    </g>
    ${node('src', 88, 92)}
    ${node('dst', 812, 808)}
  </svg>`;
}

function setStage(v) {
  const { src, dst, port } = Tester;
  [['src', src], ['dst', dst]].forEach(([id, k]) => {
    const g = $(`[data-stage="${id}"]`, v), n = nodeOf(k), x = id === 'src' ? 88 : 812;
    $('[data-ico]', g).innerHTML = sicon(n.icon, x - 14, 60, 28, k === 'rogue' ? '#A54F3B' : '#39362F');
    $('[data-host]', g).textContent = n.host;
    $('[data-sub]', g).textContent = id === 'src' ? (k === 'rogue' ? n.underlay : State.removed.has(k) ? 'iptal' : n.ip) : `${port ? port + '/tcp' : 'ping'}`;
    g.classList.toggle('gone', State.removed.has(k));
    $('.n-box', g).style.stroke = State.removed.has(k) || k === 'rogue' ? '#A54F3B' : '';
    $('.n-box', g).style.strokeDasharray = State.removed.has(k) || k === 'rogue' ? '5 4' : '';
  });
  const rogue = src === 'rogue';
  const gone = rogue ? null : [src, dst].find((k) => State.removed.has(k));
  const broken = rogue || !!gone;
  $('#wire', v).style.strokeDasharray = broken ? '4 7' : '';
  $('#wire', v).style.stroke = rogue ? '#BEB8AB' : gone ? '#D3A99E' : '';
  $('#wireGlow', v).style.opacity = broken ? 0 : '';
  $('#wireLabel', v).textContent = rogue ? 'fiziksel ağ · tünel yok' : gone ? `tünel yok · ${nodeOf(gone).host} ağdan çıkarıldı` : 'WireGuard tüneli · uçtan uca şifreli';
  $('#shieldLabel', v).textContent = rogue ? 'nftables' : 'ACL filtresi';
  $('#shieldSub', v).textContent = gone ? 'paket ulaşmaz' : 'hedef düğümde';
  $('#shield', v).style.opacity = gone ? 0.35 : '';
  $('#shield', v).classList.remove('ok', 'no', 'shake');
}

function controlsHTML() {
  const { src, dst, port } = Tester;
  const srcBtns = [...MESH, 'rogue'].map((k) => `<button type="button" data-src="${k}" class="${src === k ? 'on' : ''}">${icon(nodeOf(k).icon, 14)}${nodeOf(k).host}</button>`).join('');
  const dstBtns = MESH.map((k) => `<button type="button" data-dst="${k}" class="${dst === k ? 'on' : ''}" ${src === k ? 'disabled' : ''}>${icon(NODES[k].icon, 14)}${NODES[k].host}</button>`).join('');
  const ports = [...NODES[dst].ports.map((p) => `<button type="button" class="chipbtn ${port === p ? 'on' : ''}" data-port="${p}">${p}<small>${PORT_NAMES[p]}</small></button>`),
    `<button type="button" class="chipbtn ${port === 0 ? 'on' : ''}" data-port="0">ping<small>ICMP</small></button>`].join('');
  return `<label>Kaynak</label><div><div class="seg">${srcBtns}</div></div>
    <label>Hedef</label><div><div class="seg">${dstBtns}</div></div>
    <label>Port</label><div class="row" style="gap:6px">${ports}</div>`;
}

/* Sonucun kaynağı: canlı deneme mi, kayıtlı ölçüm mü, politika motorunun hesabı mı? */
function provenance(res, src, dst, port, proto) {
  if (res.live) return ['ok', 'canlı lab'];
  const rec = src === 'rogue'
    ? LAB.underlay.sonra.find((r) => r.dst === dst && r.port === port)
    : LAB.mesh.find((m) => m.src === src && m.dst === dst && m.port === port && m.proto === proto);
  const pristine = !State.removed.size && !State.disabled.size;
  return pristine && rec && rec.ok === res.ok ? ['gold', 'kayıtlı ölçüm'] : ['', 'simülasyon'];
}

async function runTest(v) {
  const run = ++Tester.run;
  const { src, dst, port } = Tester;
  const proto = port ? 'tcp' : 'icmp';
  const btn = $('#runBtn', v), verdict = $('#verdict', v), svg = $('#stageSvg', v), wire = $('#wire', v), shield = $('#shield', v);
  setStage(v);
  btn.disabled = true;
  btn.innerHTML = '<span class="spin"></span> Test ediliyor';
  verdict.className = 'verdict';
  verdict.innerHTML = `<div class="vi">${icon('route', 22)}</div><div><b>Paket yolda…</b><p class="mono">${nodeName(src)} → ${nodeName(dst)}:${port || 'icmp'}</p></div>`;
  const pending = probe(src, dst, port, proto);
  const local = decide(src, dst, port, proto);
  const early = ['src-removed', 'dst-removed'].includes(local.reason);
  const stop = early ? 0.14 : 0.69;
  const color = src === 'rogue' ? '#A54F3B' : '#B69A62';
  await travel(svg, wire, { to: stop, ms: early ? 360 : 720, color });
  if (run !== Tester.run || !svg.isConnected) return;
  const res = await pending;
  if (run !== Tester.run || !svg.isConnected) return;
  const at = wire.getPointAtLength(wire.getTotalLength() * stop);
  if (res.ok) {
    shield.classList.add('ok');
    await travel(svg, wire, { from: stop, to: 1, ms: 420, color: '#4F7856' });
    if (run !== Tester.run) return;
    ripple(svg, 812, 74, '#4F7856');
  } else {
    if (!early) { shield.classList.add('no'); void shield.getBBox(); shield.classList.add('shake'); }
    burst(svg, at.x, at.y, '#A54F3B');
  }
  const ms = res.ms != null ? (res.ms < 1 ? '&lt;1 ms' : `${tr(res.ms)} ms`) : null;
  const [tone, source] = provenance(res, src, dst, port, proto);
  verdict.className = `verdict pop ${res.ok ? 'ok' : 'no'}`;
  verdict.innerHTML = `<div class="vi">${icon(res.ok ? 'check' : 'lock', 22)}</div>
    <div style="flex:1"><b>${res.ok ? 'İZİN VERİLDİ' : 'ENGELLENDİ'}${res.ok && res.rule != null ? ` · K${res.rule + 1}` : ''}</b><p>${explain(res.ok === local.ok ? local : res, src, dst, port)}</p></div>
    <div style="text-align:right"><span class="chip ${tone}">${source}</span>${ms ? `<p class="mono muted" style="margin-top:4px">${ms}</p>` : ''}</div>`;
  btn.disabled = false;
  btn.innerHTML = `${icon('bolt', 15)} Test et`;
  Tester.history.unshift({ src, dst, port, ok: res.ok });
  Tester.history = Tester.history.slice(0, 8);
  renderHistory(v);
  addEvent(`${nodeName(src)} → ${nodeName(dst)}:${port || 'ping'} ${res.ok ? 'İZİN' : 'RED'}`, res.ok ? 'ok' : 'no');
}
function renderHistory(v) {
  $('#history', v).innerHTML = Tester.history.map((h) => `<span class="chip ${h.ok ? 'ok' : 'no'}">${icon(h.ok ? 'check' : 'x', 11)}<span class="mono">${nodeName(h.src)}→${nodeName(h.dst)}:${h.port || 'ping'}</span></span>`).join('');
}

function rulesTable() {
  const label = (s) => (s.startsWith('group:') ? `<span class="chip ink">${s}</span>` : `<span class="chip gold mono">${s}</span>`);
  const rows = POLICY.acls.map((r, i) => {
    const offRow = State.disabled.has(i);
    const dsts = [...new Set(r.dst.map((d) => splitDst(d)[0]))];
    return `<tr class="${offRow ? 'off' : ''}">
      <td><b>K${i + 1}</b></td>
      <td>${r.src.map(label).join(' ')}</td>
      <td>${dsts.map(label).join(' ')}</td>
      <td class="mono">${(r.proto || 'tcp/udp/icmp').toUpperCase()} ${r.dst.map((d) => splitDst(d)[1]).join(' · ')}</td>
      <td>${esc(RULE_NOTES[i] || '')}</td>
      <td><span class="chip ok">ACCEPT</span></td>
      <td><label class="switch" title="K${i + 1} etkin"><input type="checkbox" data-rule="${i}" ${offRow ? '' : 'checked'} aria-label="K${i + 1} kuralı etkin"><span></span></label></td>
    </tr>`;
  }).join('');
  return `<table class="tbl"><thead><tr><th>Kural</th><th>Kaynak</th><th>Hedef</th><th>Protokol / port</th><th>Amaç</th><th>Eylem</th><th>Etkin</th></tr></thead><tbody>
    ${rows}
    <tr><td><b>—</b></td><td><span class="chip">herkes</span></td><td><span class="chip">her şey</span></td><td class="mono">*</td><td>Yazılmayan her akış (varsayılan davranış)</td><td><span class="chip no">REDDET</span></td><td title="Kapatılamaz">${icon('lock', 16)}</td></tr>
  </tbody></table>`;
}

function matrixHTML() {
  const head1 = MATRIX_COLS.map(([k, ps]) => `<th colspan="${ps.length}">${NODES[k].host}</th>`).join('');
  const head2 = MATRIX_COLS.map(([, ps]) => ps.map((p) => `<th>${p}</th>`).join('')).join('');
  const rows = [...MESH, 'rogue'].map((s) => `<tr><th>${nodeName(s)}</th>${MATRIX_COLS.map(([d, ps]) => ps.map((p) => `<td data-cell="${s}|${d}|${p}"></td>`).join('')).join('')}</tr>`).join('');
  return `<table class="matrix"><thead><tr><th></th>${head1}</tr><tr><th class="muted" style="font-family:var(--sans)">kaynak ↓</th>${head2}</tr></thead><tbody>${rows}</tbody></table>`;
}
function paintMatrix(v, animate = false) {
  $$('[data-cell]', v).forEach((td, i) => {
    const [s, d, p] = td.dataset.cell.split('|');
    const cls = s === d ? 'self' : decide(s, d, +p).ok ? 'ok' : 'no';
    const prev = td.firstElementChild?.dataset.state;
    if (prev === cls) return;
    const html = cls === 'self' ? `<div class="cell self" data-state="self"></div>`
      : `<button type="button" class="cell ${cls}" data-state="${cls}" data-test="${s}|${d}|${p}" title="${nodeName(s)} → ${nodeName(d)}:${p} · ${cls === 'ok' ? 'izin' : 'red'}">${icon(cls === 'ok' ? 'check' : 'x', 16)}</button>`;
    if (animate && prev) {
      const el = td.firstElementChild;
      el.classList.add('flip');
      setTimeout(() => { td.innerHTML = html; }, REDUCED ? 0 : 270 + (i % 8) * 18);
    } else td.innerHTML = html;
  });
}

function mountPolicy(v) {
  v.innerHTML = `
  <div class="card pad tester">
    <div class="card-h"><div><h3>Erişim test aracı</h3><p>${State.live ? 'Testler gerçek laboratuvarda <span class="mono">tailscale nc</span> ile çalışır' : `Gerçek labdaki ${M.meshAll} testle birebir uyumlu politika motoru`}</p></div>
      <button type="button" class="btn btn-primary" id="runBtn">${icon('bolt', 15)} Test et</button></div>
    <div class="tester-controls" id="controls">${controlsHTML()}</div>
    <div class="stage">${stageSVG()}</div>
    <div class="verdict" id="verdict"><div class="vi">${icon('target', 22)}</div><div><b>Bir akış seçip test edin</b><p>Matristeki bir hücreye tıklamak da testi başlatır.</p></div></div>
    <div class="history" id="history"></div>
  </div>
  <div class="card pad">
    <div class="card-h"><div><h3>ACL politika tablosu</h3><p>Anahtarla bir kuralı kapatın: matris${State.live ? ' ve Headscale' : ''} anında güncellenir</p></div><span class="chip gold">policy.hujson</span></div>
    <div class="table-wrap" id="rules">${rulesTable()}</div>
    <p class="muted" style="font-size:12px;margin-top:10px">${icon('info', 13)} Örtük ICMP: bir kaynağın hedefte en az bir porta izni varsa ping de geçer. Bu yüzden ayrı bir ping kuralı yazılmadı.</p>
  </div>
  <div class="card pad">
    <div class="card-h"><div><h3>Erişim matrisi</h3><p>Satır kaynak, sütun hedef:port · ${icon('check', 13)} izin · ${icon('x', 13)} red</p></div></div>
    <div class="table-wrap" id="matrix">${matrixHTML()}</div>
  </div>
  <div class="grid g2">
    <div class="card pad">
      <div class="card-h"><div><h3>policy.hujson</h3><p>Laboratuvarda yüklenen dosyanın kendisi</p></div><button type="button" class="btn btn-ghost sm" data-copy="${esc(D.policyText)}">${icon('copy', 14)} Kopyala</button></div>
      <pre class="code" style="max-height:470px">${highlight(D.policyText)}</pre>
    </div>
    <div class="card pad">
      <div class="card-h"><div><h3>Politika güvenlik ağı</h3><p>Headscale 0.29 <span class="mono">tests</span> bloğu</p></div></div>
      <p style="color:var(--ink-2)">Birisi yanlışlıkla “herkes her yere” kuralı eklerse ne olur? Headscale politikayı yüklemeden önce testleri çalıştırır; biri bile tutmazsa <b>eski politika yürürlükte kalır</b>.</p>
      <pre class="code" style="margin:14px 0">${highlight('"acls": [ …K1, K2, K3,\n  {"action": "accept", "src": ["*"], "dst": ["*:*"]}   // hatalı!\n]')}</pre>
      <button type="button" class="btn btn-danger" id="badBtn">${icon('alert', 15)} Hatalı politikayı yükle</button>
      <div id="badOut" style="margin-top:14px"></div>
    </div>
  </div>`;

  paintMatrix(v);
  setStage(v);
  renderHistory(v);
  const auto = setTimeout(() => { if (!Tester.history.length) runTest(v); }, 700);

  const click = async (e) => {
    const s = e.target.closest('[data-src]'), d = e.target.closest('[data-dst]'), p = e.target.closest('[data-port]'), cell = e.target.closest('[data-test]');
    if (s) {
      Tester.src = s.dataset.src;
      if (Tester.src === Tester.dst) { Tester.dst = MESH.find((k) => k !== Tester.src); Tester.port = NODES[Tester.dst].ports[0]; }
    } else if (d) {
      Tester.dst = d.dataset.dst;
      if (!NODES[Tester.dst].ports.includes(Tester.port) && Tester.port !== 0) Tester.port = NODES[Tester.dst].ports[0];
    } else if (p) Tester.port = +p.dataset.port;
    else if (cell) {
      const [a, b, c] = cell.dataset.test.split('|');
      Object.assign(Tester, { src: a, dst: b, port: +c });
      $('.tester', v).scrollIntoView({ behavior: 'smooth', block: 'start' });
    } else if (e.target.closest('#runBtn')) { runTest(v); return; }
    else if (e.target.closest('#badBtn')) { badPolicy(v); return; }
    else return;
    Tester.run++;
    $('#controls', v).innerHTML = controlsHTML();
    setStage(v);
    runTest(v);
  };
  const change = (e) => { const t = e.target.closest('[data-rule]'); if (t) toggleRule(+t.dataset.rule); };
  v.addEventListener('click', click);
  v.addEventListener('change', change);
  const off = on((what) => {
    if (what === 'nodes' || what === 'policy') {
      paintMatrix(v, true);
      $('#rules', v).innerHTML = rulesTable();
      setStage(v);
    }
  });
  return () => { clearTimeout(auto); Tester.run++; off(); v.removeEventListener('click', click); v.removeEventListener('change', change); };
}

async function badPolicy(v) {
  const btn = $('#badBtn', v), box = $('#badOut', v);
  btn.disabled = true;
  box.innerHTML = `<pre class="code"><span class="k">$ headscale policy set -f hatali.hujson</span>\n<span class="c">testler çalışıyor…</span></pre>`;
  let err = String(LAB.hatali_politika.error || '');
  let rejected = Boolean(LAB.hatali_politika.rejected);
  let failed = false;
  if (State.live) {
    try {
      const r = await api('api/bad_policy', {});
      rejected = Boolean(r.rejected);
      err = String(r.error || (rejected ? 'Politika reddedildi.' : 'Hatalı politika beklendiği gibi reddedilmedi.'));
    } catch (e) {
      failed = true;
      rejected = false;
      err = String(e.message || e);
    }
  } else await sleep(900);
  if (!box.isConnected) return;
  const lines = err.split('\n').map((l) => `<span class="${/expected/.test(l) || failed ? 'n' : 'c'}">${esc(l)}</span>`).join('\n');
  const badge = failed
    ? `<span class="chip no">${icon('alert', 12)} İstek başarısız · sonuç doğrulanamadı</span>`
    : rejected
      ? `<span class="chip ok">${icon('shieldCheck', 12)} Politika reddedildi · mevcut kurallar korunuyor</span>`
      : `<span class="chip no">${icon('alert', 12)} Uyarı: hatalı politika reddedilmedi</span>`;
  box.innerHTML = `<pre class="code step-detail" style="max-height:230px"><span class="k">$ headscale policy set -f hatali.hujson</span>\n${lines}</pre>
    <p style="margin-top:10px">${badge}</p>`;
  btn.disabled = false;
}
