// Rapor görsellerini arayüzden (animasyonsuz) ve SVG'den PNG olarak üretir.
// Kullanım: node rapor/diyagramlar.js   (playwright + chromium gerekir)
const path = require('path');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
const OUT = path.join(__dirname, 'gorseller');

const STATIC_CSS = `
  .view > * { opacity: 1 !important; transform: none !important; transition: none !important }
  .msg { opacity: 1 !important }
  .msg .m-line, .msg.now .m-line { stroke: #39362F !important; stroke-width: 1.7 !important; stroke-dasharray: none !important; animation: none !important }
  .msg.deny .m-line { stroke: #A54F3B !important }
  .msg circle.badge, .msg.now circle.badge { fill: #39362F !important }
  .msg.deny circle.badge { fill: #A54F3B !important }
  .actor rect:first-child, .actor.active rect:first-child { stroke: #E6DFCF !important; fill: #FFFFFF !important }
  .side, .foot { visibility: hidden }
`;

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1300, height: 900 }, deviceScaleFactor: 2, reducedMotion: 'reduce' });
  const url = 'file://' + path.join(ROOT, 'panel/index.html');
  const open = async (hash) => {
    await page.goto(url + '#' + hash, { waitUntil: 'load' });
    await page.addStyleTag({ content: STATIC_CSS });
    await page.waitForTimeout(1500);
  };
  const stripMotion = () => page.evaluate(() => {
    document.querySelectorAll('animateMotion').forEach((a) => a.parentElement.remove());
    document.querySelectorAll('.particle, .packet').forEach((e) => e.remove());
  });

  await open('topoloji');
  await stripMotion();
  await page.locator('#topo').screenshot({ path: path.join(OUT, 'ag-diyagrami.png') });
  // Yalnız veri düzlemi: diğer katmanları gizle ve görünümü o bölgeye kırp
  await page.locator('#topo').evaluate((s) => {
    s.querySelectorAll('.L-control, .L-phys, .L-fw').forEach((g) => { g.style.display = 'none'; });
    s.setAttribute('viewBox', '8 180 1084 376');
  });
  await page.waitForTimeout(400);
  await page.locator('#topo').screenshot({ path: path.join(OUT, 'mesh-topolojisi.png') });

  await open('kimlik');
  await page.locator('#stepList li').last().click();
  await page.waitForTimeout(1500);
  await stripMotion();
  await page.locator('#seq').screenshot({ path: path.join(OUT, 'kimlik-akisi.png') });
  await page.locator('[data-sc="rogue"]').click();
  await page.locator('#stepList li').last().click();
  await page.waitForTimeout(1500);
  await stripMotion();
  await page.locator('#seq').screenshot({ path: path.join(OUT, 'yetkisiz-akisi.png') });

  // Kenar çubuğunu dışarıda bırakıp yalnız içerik sütununu kırp
  const shot = async (name) => {
    const box = await page.locator('#view').boundingBox();
    await page.screenshot({ path: path.join(OUT, name), clip: { x: box.x - 18, y: 0, width: box.width + 36, height: 900 } });
  };
  await open('genel');
  await page.waitForTimeout(1500);
  await shot('arayuz-genel.png');
  await open('politika');
  await page.waitForTimeout(2500);   // sayfa açılışında varsayılan test (admin-pc → db-srv:5432) kendiliğinden çalışır
  const card = await page.locator('#runBtn').locator('xpath=ancestor::div[contains(concat(" ",normalize-space(@class)," ")," card ")][1]').boundingBox();
  const box = await page.locator('#view').boundingBox();
  await page.screenshot({ path: path.join(OUT, 'arayuz-politika.png'), clip: { x: box.x - 18, y: 0, width: box.width + 36, height: card.y + card.height + 18 } });

  const svg = await browser.newPage({ viewport: { width: 1400, height: 760 }, deviceScaleFactor: 1.6 });
  await svg.goto('file://' + path.join(OUT, 'erisim-modeli.svg'));
  await svg.waitForTimeout(500);
  await svg.screenshot({ path: path.join(OUT, 'erisim-modeli.png') });
  await browser.close();
  console.log('✔ görseller hazır');
})();
