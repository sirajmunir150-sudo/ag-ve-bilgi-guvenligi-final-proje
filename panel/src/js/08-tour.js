/* ═══════════ Sunum turu (hocaya anlatım için) ═══════════ */
function runTourProbe(src, dst, port) {
  Object.assign(Tester, { src, dst, port });
  const v = $('#view');
  const controls = $('#controls', v);
  if (controls) controls.innerHTML = controlsHTML();
  if ($('#stageSvg', v)) setStage(v);
  if ($('#runBtn', v)) runTest(v);
}
const TOUR = [
  { view: 'genel', title: '1 · Proje ve hedef', text: 'Kendi sunucumuzda bir Sıfır Güven erişim geçidi: Headscale kontrol düzlemi, WireGuard mesh, kimlik tabanlı ACL ve firewall. Sayılar gerçek laboratuvar ölçümü.' },
  { view: 'topoloji', title: '2 · Mimari ve IP planı', text: 'Kontrol düzlemi yalnızca anahtar ve politika dağıtır; veri düğümler arasında doğrudan, uçtan uca şifreli akar. Tailnet adresleri 100.64.0.0/10.', run: () => $('[data-layer="data"]')?.click() },
  { view: 'topoloji', title: '3 · Firewall entegrasyonu', text: () => `nftables fiziksel arayüzden gelen servis trafiğini düşürür: yetkisiz cihazın taraması ${M.fwBefore}/${M.fwN} açıktan ${M.fwAfter}/${M.fwN}’ye indi.`, run: () => $('[data-layer="fw"]')?.click() },
  { view: 'kimlik', title: '4 · Cihaz kimlik doğrulama', text: 'Tek kullanımlık, süreli ve etiketli anahtar → Headscale doğrular → IP, netmap ve filtre gönderilir. Kayıt olmak erişim demek değildir.' },
  { view: 'politika', title: '5 · En az yetki: engellenen akış', text: 'Yönetici bile veritabanının PostgreSQL portuna doğrudan erişemez; paket hedefte düşer.', run: () => runTourProbe('admin', 'db', 5432) },
  { view: 'politika', title: '6 · İzin verilen akış', text: 'Web sunucusu uygulamanın ihtiyacı olan tek porta, db-srv:5432’ye erişir (K3).', run: () => runTourProbe('web', 'db', 5432) },
  { view: 'laboratuvar', title: '7 · Düğüm çıkarma testi', text: () => `Çalınan dizüstü Headscale’den silinir: açık oturum ${tr(M.cut / 1000, 1)} saniyede kesilir, yeni bağlantılar reddedilir.`, run: () => { $('[data-phase="iptal"]')?.click(); setTimeout(() => $('#heart')?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 2200); } },
  { view: 'karsilastirma', title: '8 · Klasik VPN ↔ Sıfır Güven', text: 'VPN’de tek cihaz ele geçirilirse bütün iç ağ açılır. Sıfır güvende saldırgan yalnızca izin verilen portlara ulaşır.' },
  { view: 'genel', title: '9 · Sonuç', text: () => `Kimlik ve cihaz tabanlı, merkezi yönetilen, test edilebilir bir ağ: sunucu yollarında saldırı yüzeyi klasik VPN’e göre %${M.reduction} daraldı. Teşekkürler!` },
];
let tourIdx = -1;
function showTour(i) {
  tourIdx = Math.max(0, Math.min(TOUR.length - 1, i));
  const s = TOUR[tourIdx], el = $('#tour');
  const wasHidden = el.hidden;
  el.hidden = false;
  document.body.classList.add('touring');
  el.innerHTML = `<h4>${s.title}</h4><p>${typeof s.text === 'function' ? s.text() : s.text}</p><div class="row">
    <div class="dots">${TOUR.map((_, j) => `<i class="${j <= tourIdx ? 'on' : ''}"></i>`).join('')}</div>
    <button type="button" class="btn btn-ghost sm" data-tour="close">Kapat</button>
    <button type="button" class="btn btn-ghost sm" data-tour="prev" ${tourIdx === 0 ? 'disabled' : ''}>${icon('prev', 14)} Geri</button>
    <button type="button" class="btn btn-gold sm" data-tour="${tourIdx === TOUR.length - 1 ? 'close' : 'next'}">${tourIdx === TOUR.length - 1 ? 'Bitir' : `İleri ${icon('next', 14)}`}</button>
  </div>`;
  if (wasHidden) el.style.animation = '';
  const current = location.hash.slice(1) || 'genel';
  if (current !== s.view) location.hash = s.view;
  const activeIdx = tourIdx;
  setTimeout(() => { if (tourIdx === activeIdx) s.run?.(); }, current !== s.view ? 700 : 80);
}
function closeTour() { $('#tour').hidden = true; document.body.classList.remove('touring'); tourIdx = -1; }
document.addEventListener('click', (e) => {
  const t = e.target.closest('[data-tour]');
  if (!t) return;
  if (t.dataset.tour === 'close') closeTour();
  else showTour(tourIdx + (t.dataset.tour === 'next' ? 1 : -1));
});
document.addEventListener('keydown', (e) => {
  if (tourIdx < 0) return;
  if (e.key === 'ArrowRight' || e.key === 'PageDown') { e.preventDefault(); showTour(tourIdx + 1); }
  else if (e.key === 'ArrowLeft' || e.key === 'PageUp') { e.preventDefault(); showTour(tourIdx - 1); }
  else if (e.key === 'Escape') closeTour();
});
