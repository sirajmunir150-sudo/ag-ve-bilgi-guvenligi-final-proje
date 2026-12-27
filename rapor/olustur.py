#!/usr/bin/env python3
"""Üç proje dokümanını (DOCX) üretir. Tüm ölçümler sonuclar/lab.json'dan okunur.

Kullanım: python3 rapor/olustur.py      (python-docx gerekir)
"""
import json
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT  # noqa: F401
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
IMG = HERE / "gorseller"
sys.path.insert(0, str(ROOT / "lab"))
from gecit import MACHINES, parse_hujson  # noqa: E402

LAB = json.loads((ROOT / "sonuclar/lab.json").read_text(encoding="utf-8"))
POLICY_TEXT = (ROOT / "lab/policy.hujson").read_text(encoding="utf-8")
POLICY = parse_hujson(POLICY_TEXT)
TEMPLATE = (ROOT / "lab/acl-sablonu.hujson").read_text(encoding="utf-8")

INK = RGBColor(0x39, 0x36, 0x2F)
GOLD = RGBColor(0x7F, 0x68, 0x3E)
MUTED = RGBColor(0x6E, 0x69, 0x5E)
OK = RGBColor(0x3D, 0x66, 0x45)
NO = RGBColor(0x96, 0x42, 0x30)

HOST = {k: v["host"] for k, v in MACHINES.items()}
PORT = {22: "SSH", 80: "HTTP", 443: "HTTPS", 5432: "PostgreSQL", 9100: "Metrik"}


def tr_num(x, d=0):
    s = f"{x:,.{d}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


# ─────────────────────── biçim yardımcıları ───────────────────────

def shade(cell, hex_fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def borders(table, color="E2DAC8"):
    tbl_pr = table._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:color"), color)
        b.append(el)
    tbl_pr.append(b)


def repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    tr_pr.append(el)


def no_split(row):
    tr_pr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:cantSplit")
    el.set(qn("w:val"), "true")
    tr_pr.append(el)


def cell_text(cell, text, *, bold=False, color=None, size=9.5, mono=False, align=None):
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.line_spacing = 1.05
    if align:
        p.alignment = align
    r = p.add_run(str(text))
    r.bold = bold
    r.font.size = Pt(size)
    if color:
        r.font.color.rgb = color
    if mono:
        r.font.name = "Consolas"


def set_widths(t, widths):
    t.autofit = False
    for gc, w in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(int(w * 567)))
    for row in t.rows:
        for cell, w in zip(row.cells, widths):
            cell.width = Cm(w)
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    t._tbl.tblPr.append(layout)


def table(doc, header, rows, widths=None, mono_cols=(), status_col=None, size=9.2):
    t = doc.add_table(rows=1, cols=len(header))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    borders(t)
    hdr = t.rows[0]
    repeat_header(hdr)
    for i, h in enumerate(header):
        cell_text(hdr.cells[i], h, bold=True, size=size, color=RGBColor(0xFA, 0xF8, 0xF3))
        shade(hdr.cells[i], "39362F")
    for n, row in enumerate(rows):
        cells = t.add_row().cells
        no_split(t.rows[-1])
        for i, val in enumerate(row):
            color = None
            bold = i == 0
            if status_col is not None and i in (status_col if isinstance(status_col, tuple) else (status_col,)):
                s = str(val)
                if s.startswith(("İZİN", "ERİŞİLDİ", "AÇIK", "Kesildi", "Evet ✓")):
                    color, bold = OK, True
                elif s.startswith(("RED", "KAPALI", "Sürdü", "Hayır ✗")):
                    color, bold = NO, True
            cell_text(cells[i], val, bold=bold, color=color, size=size, mono=i in mono_cols)
            if n % 2:
                shade(cells[i], "FAF8F3")
    set_widths(t, widths or [16.4 / len(header)] * len(header))
    if len(rows) <= 12:   # kısa tablo sayfa ortasında bölünmesin
        for row in t.rows[:-1]:
            for cell in row.cells:
                cell.paragraphs[0].paragraph_format.keep_with_next = True
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return t


def code(doc, text, size=8.2, keep=False):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    borders(t, "E2DAC8")
    c = t.rows[0].cells[0]
    shade(c, "F6F2E8")
    set_widths(t, [16.4])
    if keep:
        no_split(t.rows[0])
    c.text = ""
    p = c.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    lines = text.rstrip("\n").split("\n")
    for i, line in enumerate(lines):
        r = p.add_run(line)
        r.font.name = "Consolas"
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
        r.font.size = Pt(size)
        r.font.color.rgb = GOLD if line.lstrip().startswith(("//", "#")) else INK
        if i < len(lines) - 1:
            r.add_break(WD_BREAK.LINE)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def figure(doc, name, caption, width=16.2):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(str(IMG / name), width=Cm(width))
    c = doc.add_paragraph(style="Caption")
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.add_run(caption)


def para(doc, text, *, bold_prefix=None, italic=False, size=None, color=None, after=6, align=None, keep=False):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(after)
    if keep:
        p.paragraph_format.keep_with_next = True
    if align is not None:
        p.alignment = align
    if bold_prefix:
        p.add_run(bold_prefix).bold = True
    r = p.add_run(text)
    r.italic = italic
    if size:
        r.font.size = Pt(size)
    if color:
        r.font.color.rgb = color
    return p


def bullets(doc, items, style="List Bullet"):
    for it in items:
        p = doc.add_paragraph(style=style)
        p.paragraph_format.space_after = Pt(2)
        if isinstance(it, tuple):
            p.add_run(it[0]).bold = True
            p.add_run(it[1])
        else:
            p.add_run(it)


def callout(doc, title, text, fill="F6EFDF"):
    t = doc.add_table(rows=1, cols=1)
    borders(t, "B69A62")
    c = t.rows[0].cells[0]
    no_split(t.rows[0])
    set_widths(t, [16.4])
    shade(c, fill)
    c.text = ""
    p = c.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run(title + " ")
    r.bold = True
    r.font.color.rgb = GOLD
    p.add_run(text)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def page_number_footer(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
        run._r.append(el)
    run.font.size = Pt(9)
    run.font.color.rgb = MUTED


def setup(doc):
    s = doc.sections[0]
    s.page_width, s.page_height = Cm(21), Cm(29.7)
    s.left_margin = s.right_margin = Cm(2.2)
    s.top_margin = s.bottom_margin = Cm(2.0)
    s.different_first_page_header_footer = True
    page_number_footer(s)
    st = doc.styles
    normal = st["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = INK
    normal.paragraph_format.line_spacing = 1.12
    for name, size, color, before, after in (("Heading 1", 16, INK, 18, 8), ("Heading 2", 13, GOLD, 12, 6),
                                             ("Heading 3", 11.5, INK, 10, 4)):
        h = st[name]
        h.font.name = "Georgia"
        h.element.rPr.rFonts.set(qn("w:eastAsia"), "Georgia")
        h.element.rPr.rFonts.set(qn("w:ascii"), "Georgia")
        h.element.rPr.rFonts.set(qn("w:hAnsi"), "Georgia")
        h.font.size = Pt(size)
        h.font.color.rgb = color
        h.font.bold = True
        h.paragraph_format.space_before = Pt(before)
        h.paragraph_format.space_after = Pt(after)
        h.paragraph_format.keep_with_next = True
    cap = st["Caption"]
    cap.font.size = Pt(9)
    cap.font.color.rgb = MUTED
    cap.font.italic = True
    cap.font.bold = False


# ─────────────────────── veri özetleri ───────────────────────

def metrics():
    tcp = [r for r in LAB["mesh"] if r["proto"] == "tcp"]
    srv = [r for r in tcp if r["dst"] != "admin"]
    return {
        "all": len(LAB["mesh"]), "allow": sum(r["ok"] for r in LAB["mesh"]), "mis": LAB["mesh_uyumsuz"],
        "srv_ok": sum(r["ok"] for r in srv), "srv_n": len(srv),
        "vpn_ok": sum(r["ok"] for r in LAB["vpn"]), "vpn_n": len(LAB["vpn"]),
        "fw_before": sum(r["ok"] for r in LAB["underlay"]["once"]),
        "fw_after": sum(r["ok"] for r in LAB["underlay"]["sonra"]), "fw_n": len(LAB["underlay"]["once"]),
        "cut": LAB["iptal"]["kesilme_ms"], "cmd": LAB["iptal"]["komut_ms"],
    }


def reach(table_, src, dst_list):
    rows = [r for r in table_ if r["src"] == src and r["dst"] in dst_list and r.get("proto", "tcp") == "tcp"]
    return sum(r["ok"] for r in rows), len(rows)


def transcript(substr, phase=None):
    """Komutu `substr` içeren ilk kayıt (istenirse yalnız o test aşamasından)."""
    found = next((t for t in LAB["transcript"] if substr in t["cmd"] and phase in (None, t["phase"])), None)
    if found is None:
        sys.exit(f"lab.json içinde komut kaydı yok: {substr!r} ({phase})")
    return found


def excerpt(*needles, phase=None):
    out = []
    for n in needles:
        t = transcript(n, phase)
        out.append(f"$ {t['cmd']}\n{t['output']}".rstrip())
    return "\n\n".join(out)


def tr_poss(n):
    """Sayıya iyelik eki: 8’i, 14’ü, 6’sı…"""
    units = ["ı", "i", "si", "ü", "ü", "i", "sı", "si", "i", "u"]
    tens = {0: "ü", 10: "u", 20: "si", 30: "u", 40: "ı", 50: "si", 60: "ı", 70: "i", 80: "i", 90: "ı"}
    return f"{n}’{units[n % 10] if n % 10 or n == 0 else tens[n % 100]}"


M = metrics()


# ─────────────────────── ortak parçalar ───────────────────────

PROJE = "Kendi Kendine Barındırılan\nSıfır Güven Erişim Geçidi"

REF = {
    "nist": "S. Rose, O. Borchert, S. Mitchell, S. Connelly, “Zero Trust Architecture”, NIST SP 800-207, Ağustos 2020. "
            "https://csrc.nist.gov/pubs/sp/800/207/final",
    "wg": "J. A. Donenfeld, “WireGuard: Next Generation Kernel Network Tunnel”, NDSS 2017. "
          "https://www.wireguard.com/papers/wireguard.pdf",
    "hs": "Headscale v0.29.8 belgeleri, “Policy”. "
          "https://raw.githubusercontent.com/juanfont/headscale/v0.29.8/docs/ref/policy.md",
    "hscl": "Headscale v0.29.8 CHANGELOG. https://raw.githubusercontent.com/juanfont/headscale/v0.29.8/CHANGELOG.md",
    "nb": "NetBird belgeleri, “Implementing Zero Trust with NetBird”. "
          "https://docs.netbird.io/use-cases/security/implement-zero-trust",
    "nblic": "NetBird deposu, LICENSE. https://github.com/netbirdio/netbird/blob/main/LICENSE",
}


def new_doc(title):
    doc = Document()
    setup(doc)
    doc.core_properties.title = title
    doc.core_properties.author = "Muhammad Siraj Munir"
    return doc


def cover(doc, subtitle, image, width):
    for _ in range(3):
        doc.add_paragraph()
    para(doc, "BİLGİ GÜVENLİĞİ PROJESİ", color=GOLD, size=11, align=WD_ALIGN_PARAGRAPH.CENTER, after=18)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(PROJE)
    r.font.name = "Georgia"
    r.font.size = Pt(27)
    r.font.color.rgb = INK
    para(doc, subtitle, size=16, color=GOLD, align=WD_ALIGN_PARAGRAPH.CENTER, after=28)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(IMG / image), width=Cm(width))
    for _ in range(3):
        doc.add_paragraph()
    for label, val in (
        ("Hazırlayan", "Muhammad Siraj Munir"),
        ("Öğrenci No", "234410147"),
        ("Öğretim Elemanı", "Dr. Öğr. Üyesi Ahmet Nusret Özalp"),
    ):
        para(doc, f"{label}: {val}", align=WD_ALIGN_PARAGRAPH.CENTER, after=4)
    para(doc, "Aralık 2026", color=MUTED, align=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_page_break()


def toc(doc, lines):
    doc.add_heading("İçindekiler", level=1)
    for line in lines:
        para(doc, line, after=2)


def references(doc, keys, level=1):
    doc.add_heading("Kaynaklar", level=level)
    for i, k in enumerate(keys, 1):
        para(doc, f"[{i}] {REF[k]}", size=9.5, after=3)


def save(doc, name):
    out = HERE / name
    doc.save(out)
    print(f"✔ {out.relative_to(ROOT)}  ({out.stat().st_size / 1024:.0f} KB)")


# ═══════════════════ 1 · Tasarım çıktıları ═══════════════════

def design_doc():
    doc = new_doc("Tasarım Çıktıları — Sıfır Güven Erişim Geçidi")
    cover(doc, "Doküman 1/3 · Tasarım Çıktıları", "mesh-topolojisi.png", 13.0)
    toc(doc, ["1. Amaç, kapsam ve ilkeler", "2. Mimari", "3. Üç düğümlü mesh topolojisi", "4. IP adresleme planı",
              "5. Cihaz kimlik doğrulama akışı", "6. Kimlik ve cihaz tabanlı erişim modeli", "7. ACL erişim politikası",
              "8. Firewall entegrasyonu ve konumlandırma", "Kaynaklar"])

    doc.add_heading("1. Amaç, kapsam ve ilkeler", level=1)
    doc.add_heading("1.1 Problem", level=2)
    para(doc, "Geleneksel VPN, çevre güvenliği (castle-and-moat) mantığıyla çalışır: kullanıcı bir kez geçide "
              "bağlandığında iç ağın tamamına ya da büyük bölümüne erişir. Ele geçirilen tek bir dizüstü ya da sunucu, "
              "saldırganın ağ içinde yatay olarak ilerlemesine (lateral movement) olanak tanır. Bu projede kimlik ve "
              "cihaz tabanlı, varsayılanı reddeden ve kendi sunucumuzda barındırılan bir erişim geçidi tasarlanmıştır.")
    doc.add_heading("1.2 Sıfır Güven ilkelerinin projedeki karşılığı", level=2)
    para(doc, "NIST SP 800-207 [1] yedi temel ilke tanımlar. Tablo, her birinin bu tasarımda ne ölçüde karşılandığını "
              "gösterir.", keep=True)
    table(doc, ["NIST ilkesi (özet)", "Projedeki uygulama", "Durum"], [
        ["1. Her veri ve hizmet bir kaynaktır", "Her servis (host:port) ayrı kaynak olarak ACL’de tanımlı", "Karşılanıyor"],
        ["2. Ağ konumundan bağımsız güvenli iletişim", "Mesh trafiği WireGuard ile uçtan uca şifreli; fiziksel ağ güvenilmez",
         "Karşılanıyor"],
        ["3. Erişim oturum bazında verilir", "Her yeni TCP bağlantısı hedef düğümdeki filtreden geçer", "Karşılanıyor*"],
        ["4. Dinamik, duruma bağlı politika", "Politika merkezden anında değişir; cihaz durumu ve davranış "
                                              "değerlendirilmez", "Kısmen"],
        ["5. Varlıkların güvenlik durumu izlenir", "Headscale’de cihaz sağlığı (posture) denetimi yok", "Eksik"],
        ["6. Kimlik doğrulama ve yetkilendirme zorunlu", "Her tünelde cihaz anahtarı doğrulanır; kullanıcı yalnız "
                                                         "kayıtta, MFA’sız", "Kısmen"],
        ["7. Bilgi toplanıp iyileştirmede kullanılır", "Headscale ve panel olay kayıtları; merkezi SIEM yok", "Kısmen"],
    ], widths=[5.4, 8.4, 2.6])
    para(doc, "* Bir kuraldan yalnızca port çıkarıldığında açık TCP oturumu kesilmez (Laboratuvar Raporu, §6).",
         size=9, color=MUTED)
    doc.add_heading("1.3 Gereksinimlerin dokümanlardaki yeri", level=2)
    table(doc, ["Gereksinim", "Doküman ve bölüm"], [
        ["3 düğümlü mesh topolojisi", "Tasarım §3"],
        ["IP adresleme planı", "Tasarım §4"],
        ["Cihaz kimlik doğrulama akışı", "Tasarım §5"],
        ["ACL erişim politikası tablosu", "Tasarım §7"],
        ["Firewall entegrasyonlu ağ diyagramı", "Tasarım §2.3 ve §8"],
        ["Gerçek kurulum ve izin/red testleri", "Laboratuvar Raporu §2 ve §4"],
        ["Düğüm çıkarılınca erişimin kesilmesi", "Laboratuvar Raporu §8"],
        ["Klasik VPN ile Sıfır Güven analizi", "Karşılaştırma Dokümanı"],
    ], widths=[10.0, 6.4])

    doc.add_heading("2. Mimari", level=1)
    doc.add_heading("2.1 Bileşenler", level=2)
    table(doc, ["Bileşen", "Görevi", "Sıfır Güven rolü"], [
        ["Headscale", "Düğüm kaydı, açık anahtar dağıtımı, IP ataması, ACL derleme ve dağıtımı, MagicDNS, gömülü DERP/STUN",
         "Politika karar noktası (PDP)"],
        ["tailscaled", "Her düğümde WireGuard tünelleri ve paket filtresi", "Politika uygulama noktası (PEP)"],
        ["WireGuard", "Düğümler arası uçtan uca şifreli veri yolu (Curve25519, ChaCha20-Poly1305) [2]",
         "Cihaz kimliği = açık anahtar"],
        ["DERP rölesi", "Doğrudan bağlantı kurulamazsa şifreli paketleri aktarır", "İçeriği göremez"],
        ["nftables", "Sunucularda fiziksel arayüzü kapatır", "Ek savunma katmanı"],
    ], widths=[3.0, 9.0, 4.4])
    para(doc, "Temel tasarım kararı kontrol düzlemi ile veri düzleminin ayrılmasıdır. Headscale yalnızca kimlik, "
              "anahtar ve politika dağıtır; kullanıcı trafiği düğümler arasında doğrudan akar, merkezi sunucu darboğaz "
              "olmaz ve içeriği göremez. Tam bağımsızlık için Tailscale’in herkese açık DERP sunucuları kapatılmış, "
              "Headscale’in gömülü DERP’i kullanılmıştır.")
    doc.add_heading("2.2 Neden Headscale? (NetBird ile karşılaştırma)", level=2)
    table(doc, ["Ölçüt", "Headscale", "NetBird"], [
        ["Yapı", "Tek ikili kontrol sunucusu; resmi Tailscale istemcileri", "Kendi istemcisi; Management, Signal, Relay servisleri"],
        ["Politika", "HuJSON ACL/Grants ve tests bloğu [3]", "Panelde gruplar arası, port bazlı politikalar [4]"],
        ["Yönetim arayüzü", "Yerleşik değil (CLI / API)", "Yerleşik web paneli"],
        ["Cihaz sağlığı (posture)", "Yok", "Var [4]"],
        ["Lisans", "BSD-3", "İstemci BSD-3; sunucu bileşenleri AGPLv3 [5]"],
    ], widths=[3.6, 6.4, 6.4])
    para(doc, "Seçim gerekçesi: hafif kurulum, politikanın kod olarak (dosyada, sürümlenebilir, testli) yönetilmesi ve "
              "üç düğümlü laboratuvar için yeterlilik. Web paneli ve cihaz sağlığı denetimi öncelikli olsaydı NetBird "
              "tercih edilirdi.")
    doc.add_heading("2.3 Firewall entegrasyonlu ağ diyagramı", level=2)
    figure(doc, "ag-diyagrami.png", "Şekil 1. Headscale mimarisi; kalkan simgeleri nftables güvenlik duvarının konumlarıdır")

    doc.add_heading("3. Üç düğümlü mesh topolojisi", level=1)
    figure(doc, "mesh-topolojisi.png", "Şekil 2. Veri düzlemi; ok yönü ACL’in izin verdiği bağlantı yönüdür")
    para(doc, "Her düğüm çifti arasında en az bir ACL ilişkisi bulunduğundan mesh tamdır (admin–web, admin–db, web–db). "
              "Tünel iki yönlüdür; yeni bağlantı ise yalnızca ACL’de yazılı yönde başlatılabilir. Aralarında hiçbir "
              "kural kalmayan iki düğüm birbirinin eş listesinden (netmap) çıkar.")

    doc.add_heading("4. IP adresleme planı", level=1)
    ips = {n["key"]: (n["ipv4"], n["ipv6"]) for n in LAB["nodes_baslangic"]}
    table(doc, ["Cihaz", "Rol", "Fiziksel IP", "Tailnet IPv4 / IPv6", "Servis portları", "Kimlik"], [
        ["headscale", "Kontrol sunucusu", "10.10.0.10", "—", "443/tcp, 3478/udp", "TLS (lab CA)"],
        ["admin-pc", "Yönetici dizüstü", "10.10.0.11", "\n".join(ips["admin"]), "22", "ayse@"],
        ["web-srv", "Web sunucusu", "10.10.0.12", "\n".join(ips["web"]), "22, 80, 443, 9100", "tag:web"],
        ["db-srv", "Veritabanı", "10.10.0.13", "\n".join(ips["db"]), "22, 5432, 9100", "tag:db"],
        ["bilinmeyen-cihaz", "Yetkisiz (test)", "10.10.0.66", "atanmaz", "—", "yok"],
        ["vpn-gw", "Klasik VPN geçidi (karşılaştırma)", "10.10.0.20\n192.168.50.1", "wg0: 10.99.0.1\n(admin-pc 10.99.0.2)",
         "51820/udp", "anahtar çifti"],
        ["klasik-web\nklasik-db", "Düz iç ağ (karşılaştırma)", "192.168.50.12\n192.168.50.13", "—", "web-srv ve db-srv ile aynı",
         "IP konumu"],
    ], widths=[2.7, 2.4, 2.9, 4.1, 2.4, 1.9], mono_cols=(2, 3), size=8.2)
    bullets(doc, [
        ("Tailnet: ", "100.64.0.0/10 (RFC 6598 paylaşılan adres alanı; yaygın yerel ağlarla çakışmaz) ve "
                      "fd7a:115c:a1e0::/48."),
        ("Fiziksel: ", "br-wan 10.10.0.0/24 (mesh düğümleri); br-lan 192.168.50.0/24 (yalnız klasik VPN karşılaştırması)."),
        ("MagicDNS: ", "etki alanı gecit.lab (ör. db-srv.gecit.lab). Laboratuvarda istemcilerin sistem DNS’i "
                       "değiştirilmemiştir (--accept-dns=false)."),
        ("Tahsis: ", "Adresleri Headscale verir; yeniden kayıtta cihaz farklı bir adres alabilir. Bu nedenle ACL’ler "
                     "IP’ye değil kimlik ve etikete yazılır."),
    ])

    doc.add_heading("5. Cihaz kimlik doğrulama akışı", level=1)
    figure(doc, "kimlik-akisi.png", "Şekil 3. Etiketli, tek kullanımlık pre-auth anahtarıyla sunucu kaydı")
    table(doc, ["Adım", "Açıklama"], [
        ["1–2", "Yönetici tag:web atayan, 1 saat geçerli, tek kullanımlık bir pre-auth anahtarı üretir."],
        ["3", "Cihaz makine, düğüm (WireGuard) ve disco anahtar çiftlerini üretir; özel anahtarlar cihazdan çıkmaz."],
        ["4", "tailscale up: açık anahtarlar ve pre-auth anahtarı TLS içinde Noise ile şifreli kanaldan gönderilir."],
        ["5", "Headscale anahtarın süresini ve daha önce kullanılıp kullanılmadığını denetler; etiketi düğüme atar."],
        ["6–7", "Düğüme IP, eş listesi (netmap) ve paket filtresi gönderilir; ilişkili düğümlere yeni açık anahtar bildirilir."],
        ["8–9", "Düğümler doğrudan WireGuard tüneli kurar; her yeni bağlantı hedefteki ACL filtresinden geçer."],
    ], widths=[1.6, 14.8])
    para(doc, "Laboratuvarda kaydedilen gerçek çıktılar:", keep=True)
    code(doc, excerpt("/machine/register", "preauthkeys list", "nodes list -o json"), size=7.8)
    para(doc, "Yetkisiz bir cihaz, daha önce kullanılmış bir anahtarla kaydolamaz; anahtarsız isteği yönetici "
              "onaylayana dek beklemede kalır ve reddedilebilir.", keep=True)
    figure(doc, "yetkisiz-akisi.png", "Şekil 4. Yetkisiz cihaz akışı")
    bullets(doc, [
        ("Anahtar süresi: ", "kullanıcı cihazları 180 günde bir yeniden doğrulanır (node.expiry)."),
        ("Üretim önerisi: ", "kullanıcılar için pre-auth anahtarı yerine OIDC (kurumsal hesap + MFA) ile oturum açma."),
    ])

    doc.add_heading("6. Kimlik ve cihaz tabanlı erişim modeli", level=1)
    figure(doc, "erisim-modeli.png", "Şekil 5. Kimlik → politika → kaynak modeli", width=16.4)
    table(doc, ["Kimlik türü", "Örnek", "Neye bağlı", "Kullanımı"], [
        ["Kullanıcı", "ayse@ (group:yonetici)", "İnsan; cihazları onun adına kayıtlı", "Yönetim erişimi (K1, K2)"],
        ["Etiket", "tag:web, tag:db", "Sunucu rolü; kişiden bağımsız", "Sunucular arası akış (K3)"],
        ["Cihaz anahtarı", "machine / node key", "Tek bir cihaz", "Şifreleme ve iptal"],
    ], widths=[3.0, 3.8, 4.8, 4.8])

    doc.add_heading("7. ACL erişim politikası", level=1)
    para(doc, "Varsayılan davranış reddir; yalnızca aşağıdaki üç kural yazılmıştır.", keep=True)
    table(doc, ["Kural", "Kaynak", "Hedef", "Protokol / port", "Gerekçe", "Eylem"], [
        ["K1", "group:yonetici", "tag:web", "TCP 22, 80, 443", "Uygulama ve SSH yönetimi", "İZİN"],
        ["K2", "group:yonetici", "tag:db", "TCP 22", "Yalnız SSH; PostgreSQL’e doğrudan erişim yok", "İZİN"],
        ["K3", "tag:web", "tag:db", "TCP 5432", "Uygulamanın ihtiyaç duyduğu tek akış", "İZİN"],
        ["—", "herkes", "her şey", "*", "Yazılmayan her akış", "RED"],
    ], widths=[1.3, 3.0, 2.0, 2.8, 5.5, 1.8], status_col=5)
    para(doc, "Örtük ICMP: bir kaynağın hedefte en az bir porta izni varsa ping de geçer; ayrı kural gerekmez. "
              "tests bloğu her yüklemede, asla açılmaması gereken akışları denetler [3].")
    doc.add_heading("7.1 Uygulanan politika (lab/policy.hujson)", level=2)
    code(doc, POLICY_TEXT, size=7.6)
    doc.add_heading("7.2 Yeni roller için ACL şablonu (lab/acl-sablonu.hujson)", level=2)
    para(doc, "Şablon, laboratuvardaki Headscale üzerinde “headscale policy check” ile doğrulanmıştır.", keep=True)
    code(doc, TEMPLATE, size=7.6)

    doc.add_heading("8. Firewall entegrasyonu ve konumlandırma", level=1)
    para(doc, "Güvenlik bağımsız katmanlarda uygulanır. Sunucudaki nftables, WireGuard portu dışında fiziksel "
              "arayüzden gelen her şeyi düşürür; böylece servisler yalnızca mesh üzerinden görünür. Mesh içinden gelen "
              "her bağlantı ise tailscaled’in ACL filtresinden geçer. Birinci katman mesh dışındaki cihazları, ikinci "
              "katman mesh içindeki yetki aşımını engeller.")
    table(doc, ["Katman", "Konum", "Gelen trafiğe izin", "Varsayılan"], [
        ["Çevre güvenlik duvarı (varsa)", "Kurum sınırı", "Headscale’e 443/tcp, 3478/udp", "Kurum politikası"],
        ["nftables (kontrol)", "Headscale sunucusu", "443/tcp (HTTPS + DERP), 3478/udp (STUN)",
         "DROP; gRPC 50443 ve metrik 9090 yalnız yerel"],
        ["nftables (düğüm)", "admin-pc, web-srv, db-srv fiziksel arayüzü", "41641/udp (WireGuard P2P)", "DROP"],
        ["ACL filtresi (tailscaled)", "Her düğümün mesh arayüzü", "Politikanın izin verdiği portlar", "RED"],
    ], widths=[3.8, 3.8, 4.6, 4.2])
    para(doc, "Çevre güvenlik duvarı laboratuvarda ayrıca kurulmamıştır. Böyle bir duvar varsa düğümlerin 443/tcp ve "
              "3478/udp çıkışına izin vermesi yeterlidir; doğrudan UDP yolu kurulamazsa trafik DERP üzerinden 443’ten "
              "şifreli olarak aktarılır. Laboratuvarda tailscaled userspace-networking modunda çalıştığından mesh "
              "bağlantıları localhost’a iletilir (kurallardaki lo izni). Gerçek sunucuda TUN modunda trafik tailscale0 "
              "arayüzünden gelir; ACL her iki modda da tailscaled tarafından uygulanır.")
    doc.add_heading("8.1 Mesh düğümü (lab/firewall/dugum.nft)", level=2)
    code(doc, (ROOT / "lab/firewall/dugum.nft").read_text(encoding="utf-8"), size=7.8, keep=True)
    doc.add_heading("8.2 Kontrol sunucusu (lab/firewall/kontrol.nft)", level=2)
    code(doc, (ROOT / "lab/firewall/kontrol.nft").read_text(encoding="utf-8"), size=7.8, keep=True)

    references(doc, ["nist", "wg", "hs", "nb", "nblic"])
    save(doc, "1_Tasarim_Ciktilari.docx")


# ═══════════════════ 2 · Laboratuvar raporu ═══════════════════

def lab_doc():
    ch, kk, ip, y = LAB["politika_degisikligi"], LAB["kontrol_kesintisi"], LAB["iptal"], LAB["yetkisiz"]
    cnt = LAB["firewall_dusurulen"]
    doc = new_doc("Laboratuvar Raporu — Sıfır Güven Erişim Geçidi")
    cover(doc, "Doküman 2/3 · Laboratuvar Raporu", "arayuz-genel.png", 10.0)

    doc.add_heading("Özet", level=1)
    para(doc, f"Headscale {LAB['meta']['headscale']}, Tailscale {LAB['meta']['tailscale']} (WireGuard) ve nftables ile "
              "üç düğümlü bir ağ kurulmuş; erişim kuralları, güvenlik duvarı, erişim iptali ve yetkisiz cihaz "
              "senaryoları test edilmiştir.")
    table(doc, ["Ölçüm", "Sonuç"], [
        ["ACL testleri (TCP ve ping)", f"{M['all']} testin {tr_poss(M['allow'])} izin, {tr_poss(M['all'] - M['allow'])} red; "
                                       f"beklenenle uyumsuz sonuç: {M['mis']}"],
        ["Yetkisiz cihazın fiziksel ağ taraması", f"Firewall kapalı {M['fw_before']}/{M['fw_n']} açık → "
                                                  f"firewall açık {M['fw_after']}/{M['fw_n']} açık"],
        ["Düğüm silinince açık oturumun kesilmesi", f"silme komutu verildikten {tr_num(M['cut'])} ms sonra"],
        ["Hatalı (her şeye izin veren) politika", "Politikadaki testler sayesinde reddedildi"],
        ["Kuraldan yalnız bir port kaldırma", "Yeni bağlantılar reddedildi, açık oturum "
                                              f"{'sürdü' if ch['port']['acik_oturum_surdu'] else 'kesildi'} (bkz. §6)"],
        ["Sunucu servislerine açık yol", f"Klasik VPN {M['vpn_ok']}/{M['vpn_n']} · Sıfır Güven {M['srv_ok']}/{M['srv_n']}"],
    ], widths=[6.2, 10.2])
    toc(doc, ["1. Test ortamı", "2. Kurulum", "3. Düğümler arası güvenli bağlantı", "4. ACL izin / red testleri",
              "5. Firewall testi", "6. Politika değişikliği testleri", "7. Kontrol sunucusu kesintisi",
              "8. Düğümün ağdan çıkarılması", "9. Yetkisiz cihaz testi", "10. Sonuç, sınırlamalar ve öneriler",
              "Ek A — Gerçek sanal makinelerde kurulum", "Ek B — Proje dosyaları ve web arayüzü", "Kaynaklar"])
    doc.add_page_break()

    doc.add_heading("1. Test ortamı", level=1)
    para(doc, "Ağ, tek bir Linux makinede ağ ad alanları (network namespaces) ile kurulmuştur. Her düğümün kendi ağ "
              "yığını, IP adresi ve güvenlik duvarı vardır; düğümler Linux bridge üzerinden bağlanır. Yazılımlar gerçek "
              "sürümlerdir (Headscale, tailscaled, nftables, çekirdek WireGuard); donanım sanaldır. Root yetkisi "
              "gerekmez (kullanıcı ad alanları). Ağ planı Tasarım Çıktıları §4’tedir.")
    table(doc, ["Öğe", "Değer"], [
        ["Ölçüm zamanı (Türkiye saati)", LAB["meta"]["tarih"]],
        ["Linux çekirdeği", LAB["meta"]["kernel"]],
        ["Headscale / Tailscale", f"{LAB['meta']['headscale']} / {LAB['meta']['tailscale']}"],
        ["Servisler", "SSH, HTTP, HTTPS, PostgreSQL ve metrik portlarını taklit eden dinleyiciler"],
        ["Test araçları", "Mesh: tailscale nc (TCP), tailscale ping --icmp; fiziksel ağ: doğrudan TCP bağlantısı"],
    ], widths=[5.0, 11.4])

    doc.add_heading("2. Kurulum", level=1)
    code(doc, "bash lab/kur.sh               # headscale, tailscale, nft, wg indirir (root gerekmez)\n"
              "python3 lab/gecit.py up       # ağ, firewall, Headscale, 3 düğüm, politika\n"
              "python3 lab/gecit.py test     # tüm senaryolar → sonuclar/lab.json, lab-kaydi.txt\n"
              "python3 panel/server.py       # web arayüzü (canlı mod), http://localhost:8080\n"
              "python3 lab/gecit.py down     # laboratuvarı kapat", keep=True)
    para(doc, "Kurulum sırasında Headscale’de çalıştırılan komutların gerçek çıktıları (anahtarlar maskelenmiştir; komut satırı aracının yazdığı tarihler UTC’dir, Türkiye saati 3 saat ileridir):",
         keep=True)
    code(doc, excerpt("users create", "deny-all", "preauthkeys create --expiration 1h --tags tag:web",
                      "[web-srv] tailscale up", "policy set -f policy.hujson", "nodes list   # özet"), size=7.8)

    doc.add_heading("3. Düğümler arası güvenli bağlantı", level=1)
    para(doc, "web-srv ile db-srv arasında röle kullanmayan, doğrudan WireGuard yolu kurulmuştur:", keep=True)
    code(doc, excerpt("[web-srv] tailscale ping", "[web-srv] tailscale status"), size=7.8, keep=True)

    doc.add_heading("4. ACL izin / red testleri", level=1)
    para(doc, f"Her düğümden diğerlerine toplam {M['all']} bağlantı denenmiştir: {M['allow']} izin, "
              f"{M['all'] - M['allow']} red, beklenenle uyumsuz {M['mis']}. Reddedilen paketler hedef düğümde sessizce "
              "düşürülür; istemci zaman aşımı görür.", keep=True)
    rows = []
    for r in LAB["mesh"]:
        what = f"{r['port']}/tcp {PORT.get(r['port'], '')}" if r["port"] else "ping (ICMP)"
        rows.append([HOST[r["src"]], HOST[r["dst"]], what,
                     "İZİN" if r["expected"] else "RED", "İZİN" if r["ok"] else "RED",
                     f"K{r['rule']}" if r.get("rule") else "varsayılan"])
    table(doc, ["Kaynak", "Hedef", "Port", "Beklenen", "Sonuç", "Kural"], rows,
          widths=[3.0, 2.8, 3.6, 2.2, 2.2, 2.6], status_col=(3, 4), size=8.4)

    doc.add_heading("5. Firewall testi", level=1)
    para(doc, "Kayıtlı olmayan bir cihaz (10.10.0.66) fiziksel ağdan sunucu portlarını taramıştır. Tarama, düğümlerin "
              "nftables kuralları yüklenmeden ve yüklendikten sonra tekrarlanmıştır.", keep=True)
    after = {(r["dst"], r["port"]): r["ok"] for r in LAB["underlay"]["sonra"]}
    table(doc, ["Hedef (fiziksel IP)", "Servis", "Firewall kapalı", "Firewall açık"], [
        [f"{r['ip']}:{r['port']}", f"{HOST[r['dst']]} {PORT.get(r['port'], '')}",
         "AÇIK" if r["ok"] else "KAPALI", "AÇIK" if after[(r["dst"], r["port"])] else "KAPALI"]
        for r in LAB["underlay"]["once"]
    ], widths=[4.4, 4.6, 3.7, 3.7], mono_cols=(0,))
    para(doc, f"Açık servis sayısı {M['fw_before']}’den {M['fw_after']}’a inmiştir. Test sonunda nftables sayaçlarında "
              f"web-srv’de {cnt['web']}, db-srv’de {cnt['db']} düşürülmüş paket görülmüştür. Mesh tek başına fiziksel "
              "arayüzü korumaz; host güvenlik duvarı zorunludur.")

    doc.add_heading("6. Politika değişikliği testleri", level=1)
    para(doc, "Güvenlik ağı: “herkes her yere” kuralı eklenmiş hatalı politika yüklenmek istendiğinde Headscale tests "
              "bloğunu çalıştırıp politikayı reddetmiş, eski politika yürürlükte kalmıştır:", keep=True)
    code(doc, "$ headscale policy set -f hatali.hujson\n" + LAB["hatali_politika"]["error"], size=7.8, keep=True)
    para(doc, "Yayılım ve açık oturumlar: admin-pc’den web-srv:80’e açık bir bağlantı varken politika değiştirilmiş, "
              "yeni bağlantıların ne zaman reddedildiği ve açık oturumun durumu ölçülmüştür.", keep=True)
    table(doc, ["Değişiklik", "Yeni bağlantı reddi", "Açık oturum", "Eş listesi"], [
        ["K1’den yalnız 80 çıkarıldı", f"{tr_num(ch['port']['yayilim_ms'])} ms sonra",
         "Sürdü" if ch["port"]["acik_oturum_surdu"] else "Kesildi", "admin-pc görünür (diğer portlar açık)"],
        ["K1 tamamen kaldırıldı", f"{tr_num(ch['tum_kural']['yayilim_ms'])} ms sonra",
         "Sürdü" if ch["tum_kural"]["acik_oturum_surdu"] else "Kesildi",
         "admin-pc hâlâ görünür" if ch["tum_kural"]["admin_gorunur"] else "admin-pc listeden çıktı"],
    ], widths=[5.0, 3.6, 2.6, 5.2], status_col=2)
    callout(doc, "Önemli bulgu:", "ACL değişikliği açık oturum iptali demek değildir. Paket filtresi yeni TCP "
            "bağlantılarını (SYN) denetler; iki düğüm arasında başka bir izin sürdükçe, kaldırılan porttaki açık oturum "
            "devam eder. Olay müdahalesinde şüpheli cihaz ağdan çıkarılmalıdır (nodes expire / delete).")

    doc.add_heading("7. Kontrol sunucusu kesintisi", level=1)
    para(doc, "Headscale süreci durdurulmuştur. "
              f"İzinli yol (admin-pc → web-srv:80) {'çalışmaya devam etmiş' if kk['izinli_yol_calisiyor'] else 'kesilmiş'}, "
              f"yasak yol (admin-pc → db-srv:5432) {'kapalı kalmıştır' if kk['yasak_yol_kapali'] else 'açılmıştır'}. "
              "Mevcut tüneller ve filtreler düğümlerde yaşamaya devam eder; ancak kesinti boyunca yeni kayıt, politika "
              "değişikliği ve iptal yapılamaz. Bu nedenle kontrol sunucusu yedeklenmeli ve izlenmelidir.")

    doc.add_heading("8. Düğümün ağdan çıkarılması", level=1)
    para(doc, "Senaryo: yöneticinin dizüstü bilgisayarı çalındı. web-srv:22’den 200 ms’de bir veri akan açık bir oturum "
              "varken admin-pc Headscale’den silinmiştir.", keep=True)
    table(doc, ["Kontrol", "Sonuç"], [
        ["Silme komutu", f"{tr_num(ip['komut_ms'])} ms’de tamamlandı"],
        ["Açık oturum", f"komut verildikten {tr_num(ip['kesilme_ms'])} ms sonra veri akışı durdu (ölçüm çözünürlüğü ≈200 ms)"],
        ["web-srv:22 ve db-srv:22’ye yeni bağlantı",
         "reddedildi" if not (ip["yeni_baglanti_web"] or ip["yeni_baglanti_db"]) else "açık kaldı"],
        ["web-srv’nin eş listesi", "admin-pc yok" if ip["netmap_temiz"] else "admin-pc hâlâ var"],
        ["Yeni anahtarla yeniden kayıt", "erişim geri geldi" if ip["yeniden_katilim"] else "başarısız"],
    ], widths=[6.0, 10.4])
    code(doc, excerpt("açık oturum (0.2", "nodes delete", "açık oturum + yeni", "[web-srv] tailscale status",
                      "[admin-pc] tailscale status", phase="iptal"), size=7.8)
    repeat_file = ROOT / "sonuclar" / "iptal-tekrar.json"
    if repeat_file.exists():
        runs = [r["kesilme_ms"] for r in json.loads(repeat_file.read_text(encoding="utf-8"))["kosular"]]
        para(doc, f"Aynı senaryo art arda {len(runs)} kez daha çalıştırılmış, son veri paketi silme komutundan "
                  f"{tr_num(min(runs))}–{tr_num(max(runs))} ms sonra alınmıştır. Paketler 200 ms arayla "
                  "gönderildiğinden oturumun fiilen kesildiği an bu değerden en çok yaklaşık 200 ms sonradır.")

    doc.add_heading("9. Yetkisiz cihaz testi", level=1)
    table(doc, ["Deneme", "Sonuç"], [
        ["Kullanılmış (sızdırılmış) pre-auth anahtarıyla kayıt",
         "Reddedildi: authkey already used" if y["kullanilmis_anahtar_reddedildi"] else "Kabul edildi"],
        ["Anahtarsız kayıt isteği", "Onay beklemede kaldı" if y["anahtarsiz_beklemede"] else "Kabul edildi"],
        ["Yöneticinin reddetmesi (headscale auth reject)", "Reddedildi" if y["yonetici_reddi"] else "—"],
        ["Düğüm listesinde görünme", "Hayır" if not y["dugum_listesinde"] else "Evet"],
        ["Fiziksel ağdan servis taraması (firewall açık)", f"{M['fw_after']}/{M['fw_n']} servise erişebildi"],
    ], widths=[8.0, 8.4])
    code(doc, excerpt("kullanılmış anahtarı", "anahtarsız, onay bekler", "auth reject"), size=7.8, keep=True)

    doc.add_heading("10. Sonuç, sınırlamalar ve öneriler", level=1)
    para(doc, "Kimlik ve cihaz tabanlı erişim denetimine sahip, merkezden yönetilen güvenli ağ kurulmuş; izin/red, "
              "firewall, iptal ve yetkisiz cihaz testleriyle doğrulanmıştır.")
    doc.add_heading("Sınırlamalar", level=3)
    bullets(doc, [
        "Sanal ağ tek makinede ad alanlarıyla kurulmuştur; gerçek NAT, internet gecikmesi ve farklı işletim sistemleri test edilmemiştir.",
        "tailscaled userspace-networking modunda çalışmıştır; gerçek sunucularda TUN modu kullanılmalıdır.",
        "Cihaz sağlığı denetimi ve kullanıcı MFA’sı bu kurulumda yoktur.",
        "Servisler gerçek uygulamalar değil, port taklit eden dinleyicilerdir.",
    ])
    doc.add_heading("Üretim için öneriler", level=3)
    bullets(doc, [
        "Headscale’i bir OIDC sağlayıcısına bağlayıp kullanıcı girişlerinde MFA zorunlu kılmak.",
        "Kontrol sunucusunun veritabanını, Noise anahtarını ve politikayı yedeklemek; izleme kurmak.",
        "Politikayı Git’te tutup incelemeden (code review) uygulamamak.",
        "Olay anında ACL değiştirmekle yetinmeyip şüpheli düğümü expire / delete ile çıkarmak.",
        "Güncel kalmak: Headscale 0.29.7 bir güvenlik sürümüdür ve istemcilerde 1.104.4 veya üstünü önerir [1].",
    ])

    doc.add_page_break()
    doc.add_heading("Ek A — Gerçek sanal makinelerde kurulum", level=1)
    para(doc, "Aşağıdaki adımlar yapıyı dört Debian/Ubuntu sanal makinesine (1 Headscale + 3 düğüm) taşımak içindir. "
              "Bu adımlar bu çalışmada ayrı sanal makineler üzerinde denenmemiştir.", italic=True)
    doc.add_heading("Kontrol sunucusu", level=3)
    code(doc, "wget https://github.com/juanfont/headscale/releases/download/v0.29.8/\\\n"
              "headscale_0.29.8_linux_amd64.deb\n"
              "sudo apt install ./headscale_0.29.8_linux_amd64.deb\n"
              "sudo nano /etc/headscale/config.yaml\n"
              "#   server_url: https://hs.ornek.edu.tr\n"
              "#   listen_addr: 0.0.0.0:443\n"
              "#   tls_letsencrypt_hostname: hs.ornek.edu.tr\n"
              "#   tls_letsencrypt_challenge_type: TLS-ALPN-01     # yalnız 443 yeterli\n"
              "#   policy: { mode: database }\n"
              "#   (alan adı yoksa kendi CA’nızla tls_cert_path / tls_key_path)\n"
              "sudo systemctl enable --now headscale\n"
              "sudo headscale users create ayse && sudo headscale users list      # ID’yi not edin\n"
              "sudo headscale preauthkeys create --user <ID> --expiration 1h      # admin-pc\n"
              "sudo headscale preauthkeys create --tags tag:web --expiration 1h\n"
              "sudo headscale preauthkeys create --tags tag:db  --expiration 1h\n"
              "sudo headscale policy set -f policy.hujson\n"
              "sudo nft -f kontrol.nft   # SSH de kapanır: önce konsol erişimini doğrulayın", size=7.8)
    doc.add_heading("Düğümler (admin-pc, web-srv, db-srv)", level=3)
    code(doc, "curl -fsSL https://tailscale.com/install.sh | sh\n"
              "sudo tailscale up --login-server=https://hs.ornek.edu.tr --auth-key=<ANAHTAR>\n"
              "tailscale status\n"
              "sudo nft -f dugum.nft", size=7.8, keep=True)
    callout(doc, "Uyarı:", "dugum.nft fiziksel arayüzden SSH’ı da kapatır; önce mesh üzerinden SSH’ın çalıştığını "
            "doğrulayın. Gerçek makinede “flush ruleset” satırını kaldırın (tailscaled’in kendi kuralları silinmesin), "
            "eth0 yerine kendi arayüz adınızı yazın, IPv6 kullanan ağlarda ICMPv6 komşu keşfine izin ekleyin ve "
            "kuralları /etc/nftables.conf ile kalıcılaştırın.", fill="F7EAE5")

    doc.add_heading("Ek B — Proje dosyaları ve web arayüzü", level=1)
    code(doc, "gecit/\n"
              "├── lab/         kur.sh, gecit.py, policy.hujson, acl-sablonu.hujson, headscale.yaml,\n"
              "│                services.py, firewall/{dugum,kontrol}.nft\n"
              "├── panel/       index.html (tek dosya arayüz), server.py (canlı mod), build.py, src/\n"
              "├── rapor/       üç doküman ve görselleri\n"
              "└── sonuclar/    lab.json, lab-kaydi.txt, iptal-tekrar.json", size=8.4, keep=True)
    para(doc, "panel/index.html doğrudan açılırsa kayıtlı ölçümlerle gösterim modunda; panel/server.py ile açılırsa "
              "laboratuvara bağlı canlı modda çalışır (düğüm silme ve ekleme, kural aç/kapat, erişim testi).", keep=True)
    figure(doc, "arayuz-politika.png", "Şekil 1. Geçit paneli — erişim test aracı", width=15.0)

    references(doc, ["hscl", "hs", "wg"])
    save(doc, "2_Laboratuvar_Raporu.docx")


# ═══════════════════ 3 · Karşılaştırma ═══════════════════

def compare_doc():
    doc = new_doc("Geleneksel VPN ve Sıfır Güven Karşılaştırması")
    cover(doc, "Doküman 3/3 · Geleneksel VPN ile Sıfır Güven Karşılaştırması", "erisim-modeli.png", 15.5)
    reduction = round((1 - (M["srv_ok"] / M["srv_n"]) / (M["vpn_ok"] / M["vpn_n"])) * 100)

    doc.add_heading("1. Karşılaştırılan iki mimari", level=1)
    para(doc, "İki yaklaşım aynı laboratuvarda, aynı servislerle kurulmuştur. Klasik kurguda iç segmentasyon "
              "bilinçli olarak uygulanmamıştır (yaygın “düz ağ” senaryosu).", keep=True)
    table(doc, ["Öğe", "Klasik VPN", "Sıfır Güven"], [
        ["Giriş noktası", "WireGuard VPN geçidi (vpn-gw)", "Headscale + her cihazda istemci"],
        ["İç ağ", "Düz 192.168.50.0/24, sunucular arası serbest", "Her düğüm ayrı; yalnız ACL’de yazılı akışlar"],
        ["Yetki", "IP / alt ağ", "Kullanıcı ve etiket, port düzeyinde"],
        ["Sunucu firewall’u", "Yok", "nftables: fiziksel arayüz kapalı"],
    ], widths=[3.6, 6.4, 6.4])

    doc.add_heading("2. Ölçülen erişim yüzeyi", level=1)
    para(doc, "Ele geçirilen cihazdan ulaşılabilen sunucu servislerinin sayısı:", keep=True)
    rows = []
    for label, src, dsts in (("Yönetici dizüstü", "admin", ["web", "db"]), ("Web sunucusu", "web", ["db"]),
                             ("Veritabanı sunucusu", "db", ["web"])):
        v, n = reach(LAB["vpn"], src, dsts)
        z, m = reach(LAB["mesh"], src, dsts)
        rows.append([label, f"{v}/{n}", f"{z}/{m}"])
    rows.append(["Toplam", f"{M['vpn_ok']}/{M['vpn_n']}", f"{M['srv_ok']}/{M['srv_n']}"])
    table(doc, ["Ele geçirilen", "Klasik VPN", "Sıfır Güven"], rows, widths=[9.0, 3.7, 3.7])
    para(doc, f"Sıfır Güven mimarisi sunucu servislerine giden açık yolları %{reduction} azaltmıştır; kalan yollar iş "
              "gereği bilinçli olarak açılan akışlardır.")

    doc.add_heading("3. Saldırı senaryoları", level=1)
    doc.add_heading("3.1 Yöneticinin dizüstü bilgisayarı çalındı", level=2)
    para(doc, "Klasik VPN’de saldırgan, VPN anahtarıyla iç ağdaki yedi servisin tamamına ulaşır. Sıfır Güven’de "
              "yalnız web-srv 22, 80, 443 ve db-srv 22 açıktır; PostgreSQL ve metrik portlarına doğrudan erişemez. "
              f"Cihaz silindiğinde açık oturum dahil erişim {tr_num(M['cut'] / 1000, 1)} saniyede kesilmiştir. "
              "Klasik geçitte aynı işlem peer/sertifika iptaliyle yapılır (bu çalışmada süresi ölçülmedi).")
    para(doc, "Not: db-srv’de SSH kimlik bilgisi de ele geçirildiyse veriye SSH üzerinden ulaşılabilir. Ağ politikası, "
              "uygulama ve işletim sistemi kimlik doğrulamasının yerini tutmaz.", size=9.5, color=MUTED)
    doc.add_heading("3.2 Web sunucusunda uzaktan kod çalıştırma açığı", level=2)
    para(doc, "Düz ağda saldırgan veritabanı sunucusunun SSH, PostgreSQL ve metrik portlarına ulaşır. Sıfır Güven’de "
              "yalnız 5432 açıktır (uygulamanın zaten ihtiyaç duyduğu yol); veritabanı sunucusuna SSH ile sıçrayamaz "
              "ve yönetici cihazına bağlantı başlatamaz.")
    doc.add_heading("3.3 Veritabanı sunucusu ele geçirildi", level=2)
    para(doc, "Düz ağda web sunucusunun dört servisine de ulaşılır. Sıfır Güven’de veritabanı sunucusundan başlayan hiçbir "
              "bağlantıya izin yoktur (0/4).")
    doc.add_heading("3.4 Ağa yabancı bir cihaz bağlandı", level=2)
    para(doc, f"Kayıtsız cihaz tailnet’te yer almaz ve firewall açıkken fiziksel ağdan {M['fw_after']}/{M['fw_n']} "
              f"servise ulaşabilmiştir. Firewall kapalıyken aynı cihaz {M['fw_before']}/{M['fw_n']} servise erişmiştir: "
              "mesh tek başına yetmez, host güvenlik duvarı şarttır. Klasik kurguda iç ağa fiziksel olarak bağlanan "
              "cihaz için ayrıca ağ erişim denetimi (802.1X / NAC) gerekir; bu senaryo klasik kurguda test edilmemiştir.")

    doc.add_heading("4. Güvenlik ve yönetim açısından karşılaştırma", level=1)
    table(doc, ["Ölçüt", "Geleneksel VPN", "Sıfır Güven (Headscale mesh)"], [
        ["Güven modeli", "İçeri giren güvenilir", "Ağ konumuna güvenilmez; her bağlantı politikadan geçer"],
        ["Kimlik", "Kullanıcı parolası/sertifikası → ağa erişim", "Kullanıcı + cihaz anahtarı + etiket; anahtar süresi"],
        ["Yetki kapsamı", "Alt ağ / IP aralığı", "Port düzeyinde en az yetki"],
        ["Yatay hareket", "Kolay", "ACL’de yazılı yollarla sınırlı"],
        ["Trafik yolu", "Geçitten dolaşır (darboğaz)", "Düğümler arası doğrudan; gerekirse röle"],
        ["Tek arıza noktası", "Geçit düşerse erişim biter", "Kontrol sunucusu düşse tüneller sürer; yönetim durur"],
        ["Yetki iptali", "Geçitte peer/sertifika iptali", f"nodes delete: ≈{tr_num(M['cut'] / 1000, 1)} sn’de oturum dahil"],
        ["Yönetim", "IP tabanlı firewall kuralları, cihaz cihaz", "Tek politika dosyası; kimlik tabanlı ve testli"],
        ["Denetim", "Geçit günlükleri", "Merkezi politika ve düğüm olayları (SIEM ayrıca)"],
        ["İstemci gereksinimi", "VPN istemcisi yalnız uzak kullanıcıda", "Her düğümde istemci (yoksa subnet router)"],
    ], widths=[3.4, 5.6, 7.4])

    doc.add_heading("5. Sıfır Güven’in maliyetleri", level=1)
    bullets(doc, [
        ("Politika tasarımı: ", "hangi rolün neye ihtiyacı olduğu çıkarılmalı; yanlış kural kesinti yaratır (tests bloğu riski azaltır)."),
        ("Kontrol sunucusu: ", "kritik bileşendir; yedek, güncelleme ve izleme ister."),
        ("Anahtar yaşam döngüsü: ", "süre dolumu, iptal ve yeni cihaz kaydı için süreç gerekir."),
        ("İstemci kurulamayan cihazlar: ", "subnet router arkasında kalır; o bölümde güven yine IP’ye dayanır."),
        ("İptal inceliği: ", "kuraldan yalnız port çıkarmak açık oturumu kesmez; acil durumda düğüm çıkarılmalıdır."),
        ("Cihaz sağlığı: ", "Headscale’de posture denetimi yoktur."),
    ])

    doc.add_heading("6. Ne zaman hangisi ve geçiş planı", level=1)
    para(doc, "Az sayıda güvenilir kullanıcının tek bir iç ağa erişmesi gerekiyorsa klasik VPN basit bir çözümdür; ancak "
              "ele geçirilen tek bir cihaz tüm ağı riske atar. Sunucular arası trafiğin kısıtlanması, cihazların hızla "
              "iptal edilmesi ve erişimin kimlik üzerinden denetlenmesi gerekiyorsa Sıfır Güven açık üstünlük sağlar. "
              "Mevcut VPN’den geçiş aşamalı yapılabilir:", keep=True)
    bullets(doc, [
        "Headscale kurulur; yönetici cihazları kaydedilir, SSH mesh üzerinden yapılır.",
        "Sunucular etiketlenir; uygulama akışları ACL’ye ve tests bloğuna yazılır.",
        "Sunucularda fiziksel arayüz güvenlik duvarıyla kapatılır.",
        "Klasik VPN, kullanım kalmadığı günlüklerden doğrulandıktan sonra kapatılır.",
    ], style="List Number")

    doc.add_heading("7. Sonuç", level=1)
    para(doc, f"Aynı servislerle yapılan ölçümde Sıfır Güven, sunuculara giden açık yolları {M['vpn_ok']}’ten "
              f"{M['srv_ok']}’e indirmiş ve çalınan cihazın erişimini saniyeler içinde kesmiştir. Bunun bedeli politika "
              "tasarımı ve kontrol düzleminin güvenilir işletilmesidir.")

    references(doc, ["nist", "wg"], level=2)
    save(doc, "3_VPN_ve_Sifir_Guven_Karsilastirmasi.docx")


def main():
    design_doc()
    lab_doc()
    compare_doc()


if __name__ == "__main__":
    main()
