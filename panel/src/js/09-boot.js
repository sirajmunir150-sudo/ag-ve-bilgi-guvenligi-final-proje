/* ═══════════ Yönlendirme & başlatma ═══════════ */
const VIEWS = {
  genel: { nav: 'Genel Bakış', icon: 'home', eyebrow: 'Kontrol merkezi', title: 'Genel Bakış', sub: 'Üç düğümlü sıfır güven ağının anlık durumu', mount: mountOverview },
  topoloji: { nav: 'Topoloji', icon: 'net', eyebrow: 'Tasarım çıktısı', title: 'Mimari & Topoloji', sub: 'Mesh ağ, IP adresleme planı ve firewall entegrasyonu', mount: mountTopology },
  kimlik: { nav: 'Kimlik Doğrulama', icon: 'key', eyebrow: 'Tasarım çıktısı', title: 'Cihaz Kimlik Doğrulama', sub: 'Bir cihaz ağa nasıl katılır, yetkisiz cihaz nasıl reddedilir', mount: mountAuth },
  politika: { nav: 'Erişim Politikaları', icon: 'policy', eyebrow: 'ACL', title: 'Erişim Politikaları', sub: 'Kimlik ve etiket tabanlı, varsayılanı reddeden kurallar', mount: mountPolicy },
  laboratuvar: { nav: 'Laboratuvar', icon: 'flask', eyebrow: 'Uygulama', title: 'Laboratuvar', sub: 'Gerçek kurulum, izin/red testleri ve erişim iptali', mount: mountLab },
  karsilastirma: { nav: 'VPN vs Zero Trust', icon: 'versus', eyebrow: 'Değerlendirme', title: 'Klasik VPN ↔ Sıfır Güven', sub: 'Güvenlik ve yönetim açısından farklar', mount: mountCompare },
};
let cleanup = null, currentView = null;

function moveIndicator() {
  const a = $('#nav a.on'), ind = $('#nav .ind');
  if (!a || !ind) return;
  ind.style.width = a.offsetWidth + 'px';
  ind.style.height = a.offsetHeight + 'px';
  ind.style.transform = `translate(${a.offsetLeft}px, ${a.offsetTop}px)`;
}
function renderNav() {
  $('#nav').innerHTML = '<span class="ind" aria-hidden="true"></span>' + Object.entries(VIEWS)
    .map(([k, x]) => `<a href="#${k}" data-view="${k}">${icon(x.icon, 18)}<span>${x.nav}</span></a>`).join('');
}
function render() {
  const id = VIEWS[location.hash.slice(1)] ? location.hash.slice(1) : 'genel';
  const view = VIEWS[id];
  if (cleanup) cleanup();
  currentView = id;
  $('#eyebrow').textContent = view.eyebrow;
  $('#title').textContent = view.title;
  $('#subtitle').textContent = view.sub;
  document.title = `${view.title} · Geçit`;
  $$('#nav a').forEach((a) => {
    const on = a.dataset.view === id;
    a.classList.toggle('on', on);
    on ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current');
  });
  moveIndicator();
  const active = $('#nav a.on'), navEl = $('#nav');
  if (active && navEl.scrollWidth > navEl.clientWidth) navEl.scrollTo({ left: active.offsetLeft - 40, behavior: 'smooth' });
  const el = $('#view');
  el.classList.remove('in');
  const fresh = el.cloneNode(false);
  el.replaceWith(fresh);
  cleanup = view.mount(fresh) || null;
  requestAnimationFrame(() => requestAnimationFrame(() => fresh.classList.add('in')));
  window.scrollTo(0, 0);
}
function renderMode() {
  const live = State.live;
  $('#mode').innerHTML = `<span class="dot ${live ? 'ok' : ''}"></span><div><b>${live ? 'Canlı laboratuvar' : 'Gösterim modu'}</b><span class="more">${live ? 'Headscale’e bağlı; işlemler gerçek' : 'Gerçek lab kayıtları gösteriliyor'}</span></div>`;
}

renderNav();
$('#tourBtn').innerHTML = `${icon('present', 15)} Sunum turu`;
$('#tourBtn').addEventListener('click', () => showTour(0));
renderMode();
render();
window.addEventListener('hashchange', render);
window.addEventListener('resize', moveIndicator);
document.fonts?.ready.then(moveIndicator);
setTimeout(() => $('#splash')?.classList.add('out'), REDUCED ? 0 : 1150);
on((what) => { if (what === 'mode' && State.live && currentView) render(); });
connectLive();
