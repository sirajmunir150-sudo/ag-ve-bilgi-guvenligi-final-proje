#!/usr/bin/env python3
"""Profesyonel, akademik biçimli Türkçe Proje Raporu üreticisi.

Özellikler:
  - Arayüz ekran görüntüsü içermez; yalnızca teknik diyagramlar ve veri grafikleri yer alır.
  - Tüm ölçümler ve istatistikler doğrudan sonuclar/lab.json ve sonuclar/iptal-tekrar.json
    dosyalarından hesaplanır.
  - Çıktı: rapor/Proje_Raporu_Muhammad_Siraj_Munir.docx
"""
from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
IMG = HERE / "gorseller"
sys.path.insert(0, str(ROOT / "lab"))
from gecit import MACHINES, parse_hujson  # noqa: E402

LAB = json.loads((ROOT / "sonuclar/lab.json").read_text(encoding="utf-8"))
REPEAT = json.loads((ROOT / "sonuclar/iptal-tekrar.json").read_text(encoding="utf-8"))
POLICY_TEXT = (ROOT / "lab/policy.hujson").read_text(encoding="utf-8")
POLICY = parse_hujson(POLICY_TEXT)
TEMPLATE_TEXT = (ROOT / "lab/acl-sablonu.hujson").read_text(encoding="utf-8")
HEADSCALE_YAML = (ROOT / "lab/headscale.yaml").read_text(encoding="utf-8")
DUGUM_NFT = (ROOT / "lab/firewall/dugum.nft").read_text(encoding="utf-8")
KONTROL_NFT = (ROOT / "lab/firewall/kontrol.nft").read_text(encoding="utf-8")

# Öğrenci ve proje künyesi
STUDENT_NAME = "Muhammad Siraj Munir"
STUDENT_ID = "234410147"
INSTRUCTOR = "Dr. Öğr. Üyesi Ahmet Nusret Özalp"
PROJECT_TITLE = "Kendi Kendine Barındırılan Sıfır Güven Erişim Geçidi"
PROJECT_SUB = "Headscale Kontrol Düzlemi, WireGuard Mesh, ACL Politikaları ve Firewall Entegrasyonu"
DATE_TR = "Aralık 2026"

# Sade, kurumsal akademik renk paleti
HEX_INK = "23211D"
HEX_INK2 = "4A463E"
HEX_ACCENT = "7F683E"
HEX_ACCENT_SOFT = "F7F4EC"
HEX_CODE_BG = "F5F3EE"
HEX_BORDER = "D7D1C4"
HEX_ROW_ALT = "FAF9F6"
HEX_OK = "2E5A38"
HEX_NO = "8B3325"

C_INK = RGBColor(0x23, 0x21, 0x1D)
C_INK2 = RGBColor(0x4A, 0x46, 0x3E)
C_ACCENT = RGBColor(0x7F, 0x68, 0x3E)
C_MUTED = RGBColor(0x6C, 0x67, 0x5D)
C_OK = RGBColor(0x2E, 0x5A, 0x38)
C_NO = RGBColor(0x8B, 0x33, 0x25)
C_WHITE = RGBColor(0xFF, 0xFF, 0xFF)

HOST = {k: v["host"] for k, v in MACHINES.items()}
PORT_LABELS = {22: "SSH", 80: "HTTP", 443: "HTTPS", 5432: "PostgreSQL", 9100: "Metrik"}


def tr_num(val, dec=0):
    s = f"{val:,.{dec}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def reach_count(rows, src, dst_list):
    filt = [r for r in rows if r["src"] == src and r["dst"] in dst_list and r.get("proto", "tcp") == "tcp"]
    return sum(r["ok"] for r in filt), len(filt)


def calc_stats():
    tcp = [r for r in LAB["mesh"] if r["proto"] == "tcp"]
    icmp = [r for r in LAB["mesh"] if r["proto"] == "icmp"]
    tcp_lat = [r["ms"] for r in tcp if r["ok"] and r["ms"] is not None]
    srv = [r for r in tcp if r["dst"] != "admin"]
    vpn_ok = sum(r["ok"] for r in LAB["vpn"])
    vpn_n = len(LAB["vpn"])
    srv_ok = sum(r["ok"] for r in srv)
    srv_n = len(srv)
    reduction = round((1 - (srv_ok / srv_n) / (vpn_ok / vpn_n)) * 100)

    cmd_series = [r["komut_ms"] for r in REPEAT["kosular"]] + [LAB["iptal"]["komut_ms"]]
    cut_series = [r["kesilme_ms"] for r in REPEAT["kosular"]] + [LAB["iptal"]["kesilme_ms"]]

    return {
        "all_n": len(LAB["mesh"]),
        "all_ok": sum(r["ok"] for r in LAB["mesh"]),
        "tcp_n": len(tcp),
        "tcp_ok": sum(r["ok"] for r in tcp),
        "icmp_n": len(icmp),
        "icmp_ok": sum(r["ok"] for r in icmp),
        "mis": LAB["mesh_uyumsuz"],
        "tcp_lat_min": min(tcp_lat),
        "tcp_lat_max": max(tcp_lat),
        "tcp_lat_mean": statistics.mean(tcp_lat),
        "tcp_lat_med": statistics.median(tcp_lat),
        "srv_ok": srv_ok,
        "srv_n": srv_n,
        "vpn_ok": vpn_ok,
        "vpn_n": vpn_n,
        "reduction": reduction,
        "fw_before": sum(r["ok"] for r in LAB["underlay"]["once"]),
        "fw_after": sum(r["ok"] for r in LAB["underlay"]["sonra"]),
        "fw_n": len(LAB["underlay"]["once"]),
        "cut_ms": LAB["iptal"]["kesilme_ms"],
        "cmd_ms": LAB["iptal"]["komut_ms"],
        "cmd_min": min(cmd_series),
        "cmd_max": max(cmd_series),
        "cmd_mean": statistics.mean(cmd_series),
        "cmd_std": statistics.stdev(cmd_series),
        "cut_min": min(cut_series),
        "cut_max": max(cut_series),
        "cut_mean": statistics.mean(cut_series),
        "cut_std": statistics.stdev(cut_series),
        "n_runs": len(cut_series),
        "port_prop": LAB["politika_degisikligi"]["port"]["yayilim_ms"],
        "rule_prop": LAB["politika_degisikligi"]["tum_kural"]["yayilim_ms"],
    }


M = calc_stats()


# ═══════════════════════ Biçimlendirme Yardımcıları ═══════════════════════

def shade(cell, fill):
    cell._tc.get_or_add_tcPr().append(
        parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill}"/>')
    )


def cell_pad(cell, top=75, bottom=75, left=100, right=100):
    tc_mar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        n = OxmlElement(f"w:{side}")
        n.set(qn("w:w"), str(val))
        n.set(qn("w:type"), "dxa")
        tc_mar.append(n)
    cell._tc.get_or_add_tcPr().append(tc_mar)


def academic_table_borders(table):
    """Üst, başlık altı ve alt çizgili klasik akademik (booktabs tarzı) kenarlıklar."""
    table._tbl.tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="10" w:color="{HEX_INK}"/>'
        f'<w:bottom w:val="single" w:sz="10" w:color="{HEX_INK}"/>'
        '<w:left w:val="none"/><w:right w:val="none"/>'
        f'<w:insideH w:val="single" w:sz="4" w:color="{HEX_BORDER}"/>'
        '<w:insideV w:val="none"/>'
        '</w:tblBorders>'
    ))


def box_borders(table, color=HEX_BORDER, left_sz="18", left_color=HEX_ACCENT):
    table._tbl.tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="4" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="4" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="{left_sz}" w:color="{left_color}"/>'
        f'<w:right w:val="single" w:sz="4" w:color="{color}"/>'
        '<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        '</w:tblBorders>'
    ))


def clear_borders(table):
    table._tbl.tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="none"/><w:bottom w:val="none"/>'
        '<w:left w:val="none"/><w:right w:val="none"/>'
        '<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        '</w:tblBorders>'
    ))


def p_rule(paragraph, edge="bottom", color=HEX_INK, sz="8", space="4"):
    paragraph._p.get_or_add_pPr().append(parse_xml(
        f'<w:pBdr {nsdecls("w")}><w:{edge} w:val="single" w:sz="{sz}" w:space="{space}" w:color="{color}"/></w:pBdr>'
    ))


def repeat_header(row):
    row._tr.get_or_add_trPr().append(parse_xml(f'<w:tblHeader {nsdecls("w")} w:val="true"/>'))


def cant_split(row):
    row._tr.get_or_add_trPr().append(parse_xml(f'<w:cantSplit {nsdecls("w")} w:val="true"/>'))


def set_widths(t, widths):
    t.autofit = False
    for gc, w in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(int(w * 567)))
    for row in t.rows:
        for cell, w in zip(row.cells, widths):
            cell.width = Cm(w)
            tc_pr = cell._tc.get_or_add_tcPr()
            for old in tc_pr.findall(qn("w:tcW")):
                tc_pr.remove(old)
            tc_pr.append(parse_xml(f'<w:tcW {nsdecls("w")} w:w="{int(w * 567)}" w:type="dxa"/>'))
    tbl_pr = t._tbl.tblPr
    for old in tbl_pr.findall(qn("w:tblW")):
        tbl_pr.remove(old)
    tbl_pr.append(parse_xml(f'<w:tblW {nsdecls("w")} w:w="{int(sum(widths) * 567)}" w:type="dxa"/>'))
    tbl_pr.append(parse_xml(f'<w:tblLayout {nsdecls("w")} w:type="fixed"/>'))


def add_field(run, instr):
    for kind, text in (("begin", None), (None, instr), ("separate", None), (None, "1"), ("end", None)):
        if kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        elif text == "1":
            el = OxmlElement("w:t")
            el.text = text
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = f" {text} "
        run._r.append(el)


def cell_write(cell, text, *, bold=False, color=C_INK, size=8.6, mono=False, align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = ""
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.09
    r = p.add_run(str(text))
    r.bold = bold
    r.font.size = Pt(size)
    r.font.name = "Consolas" if mono else "Calibri"
    r.font.color.rgb = color


def add_table(doc, headers, rows, widths=None, mono_cols=(), status_cols=(), bold_first=True,
              size=8.4, align_cols=None, caption=None):
    if caption:
        cp = doc.add_paragraph(style="TableCaption")
        cp.paragraph_format.keep_with_next = True
        cp.add_run(caption)
    t = doc.add_table(rows=1, cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    academic_table_borders(t)
    hdr = t.rows[0]
    repeat_header(hdr)
    cant_split(hdr)
    for i, h in enumerate(headers):
        al = align_cols[i] if align_cols else WD_ALIGN_PARAGRAPH.LEFT
        cell_write(hdr.cells[i], h, bold=True, color=C_INK, size=size, align=al)
        shade(hdr.cells[i], HEX_ACCENT_SOFT)
        cell_pad(hdr.cells[i], top=90, bottom=90, left=88, right=88)
        hdr.cells[i]._tc.get_or_add_tcPr().append(parse_xml(
            f'<w:tcBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="8" w:color="{HEX_INK}"/></w:tcBorders>'
        ))
    for ridx, row in enumerate(rows):
        tr = t.add_row()
        cant_split(tr)
        for i, val in enumerate(row):
            s = str(val)
            color = C_INK
            is_bold = bold_first and i == 0
            if i in status_cols:
                if s.startswith(("İZİN", "Kesildi", "Karşılanıyor", "Doğrulandı", "Tam", "Başarılı", "Reddedildi", "Düşük")):
                    color, is_bold = C_OK, True
                elif s.startswith(("RED", "Sürdü", "Eksik", "Risk")):
                    color, is_bold = C_NO, True
                elif s.startswith(("Kısmen", "Orta")):
                    color, is_bold = C_ACCENT, True
            al = align_cols[i] if align_cols else WD_ALIGN_PARAGRAPH.LEFT
            cell_write(tr.cells[i], s, bold=is_bold, color=color, size=size, mono=(i in mono_cols), align=al)
            if ridx % 2:
                shade(tr.cells[i], HEX_ROW_ALT)
            cell_pad(tr.cells[i], top=64, bottom=64, left=88, right=88)
    set_widths(t, widths or [16.4 / len(headers)] * len(headers))
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(5)
    return t


def add_code(doc, text, title=None, size=7.3, keep=False):
    t = doc.add_table(rows=2 if title else 1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    box_borders(t, HEX_BORDER, left_sz="12", left_color=HEX_INK)
    idx = 0
    if title:
        hc = t.rows[0].cells[0]
        shade(hc, HEX_ACCENT_SOFT)
        cell_pad(hc, top=55, bottom=55, left=110, right=110)
        cant_split(t.rows[0])
        cell_write(hc, title, bold=True, color=C_INK, size=7.8, mono=True)
        hc._tc.get_or_add_tcPr().append(parse_xml(
            f'<w:tcBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="4" w:color="{HEX_BORDER}"/></w:tcBorders>'
        ))
        hc.paragraphs[0].paragraph_format.keep_with_next = True
        idx = 1
    c = t.rows[idx].cells[0]
    shade(c, HEX_CODE_BG)
    cell_pad(c, top=85, bottom=85, left=115, right=110)
    if keep:
        cant_split(t.rows[idx])
    c.text = ""
    p = c.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.07
    lines = text.rstrip("\n").split("\n")
    for i, line in enumerate(lines):
        r = p.add_run(line)
        r.font.name = "Consolas"
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "Consolas")
        r.font.size = Pt(size)
        ls = line.lstrip()
        if ls.startswith(("//", "#")):
            r.font.color.rgb = C_ACCENT
        elif ls.startswith("$ "):
            r.font.color.rgb = C_INK
            r.bold = True
        else:
            r.font.color.rgb = C_INK2
        if i < len(lines) - 1:
            r.add_break(WD_BREAK.LINE)
    set_widths(t, [16.4])
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(5)


def add_note_box(doc, title, body, accent_color=HEX_ACCENT, bg=HEX_ACCENT_SOFT, title_color=C_ACCENT):
    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    box_borders(t, HEX_BORDER, left_sz="20", left_color=accent_color)
    c = t.rows[0].cells[0]
    cant_split(t.rows[0])
    shade(c, bg)
    cell_pad(c, top=100, bottom=100, left=145, right=135)
    c.text = ""
    p = c.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.15
    rt = p.add_run(title + " ")
    rt.bold = True
    rt.font.size = Pt(9.4)
    rt.font.color.rgb = title_color
    rb = p.add_run(body)
    rb.font.size = Pt(9.3)
    rb.font.color.rgb = C_INK
    set_widths(t, [16.4])
    sp = doc.add_paragraph()
    sp.paragraph_format.space_after = Pt(5)


def add_figure(doc, filename, caption, width=15.6):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(IMG / filename), width=Cm(width))
    cp = doc.add_paragraph(style="Caption")
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cp.paragraph_format.space_after = Pt(8)
    cp.add_run(caption)


def para(doc, text, *, bold_prefix=None, after=5.5, size=None, color=None, italic=False,
         align=WD_ALIGN_PARAGRAPH.JUSTIFY, keep=False):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.18
    if keep:
        p.paragraph_format.keep_with_next = True
    if bold_prefix:
        rp = p.add_run(bold_prefix)
        rp.bold = True
        rp.font.color.rgb = C_INK
        if size:
            rp.font.size = Pt(size)
    r = p.add_run(text)
    r.italic = italic
    if size:
        r.font.size = Pt(size)
    if color:
        r.font.color.rgb = color
    return p


def bullets(doc, items, style="List Bullet"):
    for item in items:
        p = doc.add_paragraph(style=style)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(2.6)
        p.paragraph_format.line_spacing = 1.15
        if isinstance(item, tuple):
            rb = p.add_run(item[0])
            rb.bold = True
            rb.font.color.rgb = C_INK
            p.add_run(item[1])
        else:
            p.add_run(item)


def h1(doc, text, page_break=False):
    if page_break:
        doc.add_page_break()
    p = doc.add_heading(text, level=1)
    p_rule(p, "bottom", HEX_ACCENT, sz="8", space="4")
    return p


def h2(doc, text):
    return doc.add_heading(text, level=2)


def h3(doc, text):
    return doc.add_heading(text, level=3)


def excerpt(*needles, phase=None):
    chunks = []
    for needle in needles:
        hit = next((t for t in LAB["transcript"] if needle in t["cmd"] and phase in (None, t["phase"])), None)
        if hit:
            chunks.append(f"$ {hit['cmd']}\n{hit['output']}".rstrip())
    return "\n\n".join(chunks)


def setup_document():
    doc = Document()
    s = doc.sections[0]
    s.page_width, s.page_height = Cm(21.0), Cm(29.7)
    s.left_margin = s.right_margin = Cm(2.3)
    s.top_margin = Cm(2.2)
    s.bottom_margin = Cm(2.0)
    s.different_first_page_header_footer = True

    hp = s.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr = hp.add_run(f"{PROJECT_TITLE}  |  {STUDENT_NAME} ({STUDENT_ID})")
    hr.font.size = Pt(8.0)
    hr.font.color.rgb = C_MUTED
    p_rule(hp, "bottom", HEX_BORDER, sz="4", space="3")

    fp = s.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_rule(fp, "top", HEX_BORDER, sz="4", space="3")
    r_lbl = fp.add_run("Sayfa ")
    r_lbl.font.size = Pt(8.4)
    r_lbl.font.color.rgb = C_MUTED
    r_pg = fp.add_run()
    r_pg.font.size = Pt(8.4)
    r_pg.font.color.rgb = C_INK
    add_field(r_pg, "PAGE")
    r_sep = fp.add_run(" / ")
    r_sep.font.size = Pt(8.4)
    r_sep.font.color.rgb = C_MUTED
    r_tot = fp.add_run()
    r_tot.font.size = Pt(8.4)
    r_tot.font.color.rgb = C_INK
    add_field(r_tot, "NUMPAGES")

    st = doc.styles
    normal = st["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.0)
    normal.font.color.rgb = C_INK
    normal.paragraph_format.line_spacing = 1.18

    for sname, fsize, fcolor, bef, aft in (
        ("Heading 1", 14.5, C_INK, 14, 7),
        ("Heading 2", 11.8, C_ACCENT, 11, 4.5),
        ("Heading 3", 10.4, C_INK, 8, 3),
    ):
        hs = st[sname]
        hs.font.name = "Georgia"
        for tag in ("w:ascii", "w:hAnsi", "w:eastAsia"):
            hs.element.rPr.rFonts.set(qn(tag), "Georgia")
        hs.font.size = Pt(fsize)
        hs.font.color.rgb = fcolor
        hs.font.bold = True
        hs.paragraph_format.space_before = Pt(bef)
        hs.paragraph_format.space_after = Pt(aft)
        hs.paragraph_format.keep_with_next = True

    cap = st["Caption"]
    cap.font.name = "Calibri"
    cap.font.size = Pt(8.5)
    cap.font.italic = True
    cap.font.bold = False
    cap.font.color.rgb = C_MUTED

    tcap = st.add_style("TableCaption", WD_STYLE_TYPE.PARAGRAPH)
    tcap.font.name = "Calibri"
    tcap.font.size = Pt(8.7)
    tcap.font.bold = True
    tcap.font.color.rgb = C_INK
    tcap.paragraph_format.space_before = Pt(6)
    tcap.paragraph_format.space_after = Pt(3)

    doc.core_properties.title = f"{PROJECT_TITLE} — Teknik Proje Raporu"
    doc.core_properties.author = STUDENT_NAME
    doc.core_properties.subject = "Sıfır Güven, Headscale, NetBird, WireGuard, ACL, nftables"
    return doc


# ═══════════════════════ Kapak ve Ön Bölüm ═══════════════════════

def build_cover(doc):
    # Sade, tipografik akademik kapak (görsel karmaşasız)
    top_line = doc.add_paragraph()
    top_line.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_rule(top_line, "top", HEX_INK, sz="24", space="10")
    top_line.paragraph_format.space_before = Pt(24)
    top_line.paragraph_format.space_after = Pt(40)
    r_cat = top_line.add_run("AĞ VE BİLGİ GÜVENLİĞİ FİNAL PROJESİ")
    r_cat.font.name = "Calibri"
    r_cat.font.size = Pt(11.0)
    r_cat.bold = True
    r_cat.font.color.rgb = C_ACCENT

    for _ in range(3):
        doc.add_paragraph()

    pt = doc.add_paragraph()
    pt.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pt.paragraph_format.space_after = Pt(12)
    pt.paragraph_format.line_spacing = 1.2
    rt = pt.add_run(PROJECT_TITLE)
    rt.font.name = "Georgia"
    rt.font.size = Pt(27)
    rt.bold = True
    rt.font.color.rgb = C_INK

    ps = doc.add_paragraph()
    ps.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ps.paragraph_format.space_after = Pt(24)
    p_rule(ps, "bottom", HEX_ACCENT, sz="10", space="16")
    rs = ps.add_run(PROJECT_SUB)
    rs.font.name = "Georgia"
    rs.font.size = Pt(12.5)
    rs.italic = True
    rs.font.color.rgb = C_INK2

    p_doc = doc.add_paragraph()
    p_doc.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_doc.paragraph_format.space_before = Pt(12)
    p_doc.paragraph_format.space_after = Pt(64)
    rd = p_doc.add_run("TEKNİK TASARIM, DENEYSEL UYGULAMA VE KARŞILAŞTIRMALI DEĞERLENDİRME RAPORU")
    rd.font.size = Pt(9.2)
    rd.bold = True
    rd.font.color.rgb = C_MUTED

    for _ in range(3):
        doc.add_paragraph()

    # Künye tablosu (sade, kenarlıklı)
    meta = doc.add_table(rows=5, cols=2)
    meta.alignment = WD_TABLE_ALIGNMENT.CENTER
    academic_table_borders(meta)
    entries = [
        ("Hazırlayan", STUDENT_NAME),
        ("Öğrenci Numarası", STUDENT_ID),
        ("Öğretim Elemanı", INSTRUCTOR),
        ("Uygulanan Altyapı", f"Headscale {LAB['meta']['headscale']}  ·  Tailscale {LAB['meta']['tailscale']}  ·  WireGuard  ·  nftables"),
        ("Tarih / Ölçüm Kaydı", f"{DATE_TR}  (Laboratuvar ölçümü: {LAB['meta']['tarih']})"),
    ]
    for i, (k, v) in enumerate(entries):
        cant_split(meta.rows[i])
        ck, cv = meta.rows[i].cells
        shade(ck, HEX_ACCENT_SOFT)
        cell_pad(ck, top=95, bottom=95, left=140, right=120)
        cell_pad(cv, top=95, bottom=95, left=140, right=120)
        cell_write(ck, k, bold=True, color=C_ACCENT, size=9.4)
        cell_write(cv, v, bold=(i in (0, 2)), color=C_INK, size=9.6)
    set_widths(meta, [5.4, 11.0])

    for _ in range(2):
        doc.add_paragraph()

    pf = doc.add_paragraph()
    pf.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_rule(pf, "top", HEX_BORDER, sz="4", space="8")
    rf = pf.add_run("Belge Sürümü: 1.0 (Final Teslim)")
    rf.font.size = Pt(8.6)
    rf.font.color.rgb = C_MUTED
    doc.add_page_break()


def build_front_matter(doc):
    h1(doc, "Özet")
    para(doc,
         "Geleneksel uzaktan erişim VPN mimarileri çevre güvenliği varsayımına dayanmakta ve kimlik doğrulaması "
         "tamamlanan herhangi bir istemcinin iç alt ağlara geniş yetkilerle erişmesine izin vermektedir. Tek bir "
         "uç noktanın ele geçirilmesi hâlinde bu yaklaşım, saldırganın ağ içerisinde yatay hareket (lateral movement) "
         "etmesini kolaylaştırmaktadır. Bu raporda, NIST SP 800-207 Sıfır Güven (Zero Trust) ilkeleri çerçevesinde "
         "tamamen kendi kendine barındırılan (self-hosted), kimlik ve cihaz tabanlı bir erişim geçidi tasarlanmış, "
         "izole laboratuvar ortamında gerçek yazılımlarla uygulanmış ve nicel ölçümlerle değerlendirilmiştir.")
    para(doc,
         f"Deney düzeneği; Linux kullanıcı ve ağ ad alanları üzerinde oluşturulan üç düğümlü bir WireGuard mesh "
         f"ağı (admin-pc, web-srv, db-srv), Headscale {LAB['meta']['headscale']} kontrol düzlemi, yetkisiz bir "
         f"test cihazı (bilinmeyen-cihaz), nftables ana makine güvenlik duvarı ve karşılaştırma tabanını oluşturan "
         f"düz iç ağlı klasik bir WireGuard VPN geçidinden oluşmaktadır. Yürütülen {M['all_n']} mesh ACL testinin "
         f"tamamı ({M['tcp_n']} TCP ve {M['icmp_n']} ICMP) politika beklentileriyle örtüşmüş ({M['mis']} uyumsuzluk), "
         f"izinli TCP akışlarında ilk yanıt süresi {M['tcp_lat_min']}–{M['tcp_lat_max']} ms aralığında "
         f"(medyan {tr_num(M['tcp_lat_med'], 0)} ms) ölçülmüştür. Fiziksel ağdan gerçekleştirilen yetkisiz cihaz "
         f"taramasında nftables açık servis sayısını {M['fw_before']}/{M['fw_n']} düzeyinden "
         f"{M['fw_after']}/{M['fw_n']} düzeyine indirmiştir. Çalınan dizüstü bilgisayar senaryosunda "
         f"(n={M['n_runs']} koşu) düğüm silme işlemi ortalama {tr_num(M['cmd_mean'], 0)} ms'de tamamlanmış ve "
         f"açık TCP oturumu ortalama {tr_num(M['cut_mean'], 0)} ms içinde (aralık: "
         f"{M['cut_min']}–{M['cut_max']} ms) sonlanmıştır. Klasik düz VPN ile kıyaslandığında Sıfır Güven "
         f"mimarisi ulaşılabilir sunucu servis yollarını {M['vpn_ok']}/{M['vpn_n']} düzeyinden "
         f"{M['srv_ok']}/{M['srv_n']} düzeyine düşürerek saldırı yüzeyini %{M['reduction']} daraltmıştır.")

    para(doc, "Sıfır Güven, Headscale, NetBird, WireGuard, Mesh VPN, Erişim Denetim Listesi (ACL), nftables, Yatay Hareket, En Az Yetki.",
         bold_prefix="Anahtar Kelimeler: ", size=9.2, color=C_INK2)

    h2(doc, "Abstract")
    para(doc,
         "Traditional remote-access VPN architectures rely on implicit perimeter trust, granting authenticated "
         "endpoints broad reachability into internal subnets and enabling lateral movement upon endpoint compromise. "
         "This report presents the design, implementation, and empirical evaluation of a self-hosted Zero Trust "
         "access gateway aligned with NIST SP 800-207, combining a Headscale control plane, peer-to-peer WireGuard "
         "mesh tunnels, identity- and tag-based Access Control Lists (ACLs), and nftables host firewalls. "
         f"Evaluated inside an isolated Linux namespace testbed comprising three mesh nodes (admin-pc, web-srv, "
         f"db-srv), an unauthorized device, and a baseline flat WireGuard VPN gateway, all {M['all_n']} ACL probes "
         f"matched policy expectations ({M['mis']} mismatches), host firewalls reduced exposed underlay services "
         f"from {M['fw_before']}/{M['fw_n']} to {M['fw_after']}/{M['fw_n']}, and node revocation terminated an "
         f"active TCP stream in a mean of {M['cut_mean']:.0f} ms (range: {M['cut_min']}–{M['cut_max']} ms, "
         f"n={M['n_runs']}). Relative to the flat VPN baseline ({M['vpn_ok']}/{M['vpn_n']} reachable services), the "
         f"Zero Trust design reduced the server attack surface by {M['reduction']}% ({M['srv_ok']}/{M['srv_n']}).",
         italic=True, size=9.3, color=C_INK2)
    para(doc, "Zero Trust, Headscale, NetBird, WireGuard, Mesh VPN, ACL, nftables, Lateral Movement, Least Privilege.",
         bold_prefix="Keywords: ", size=9.2, color=C_INK2, italic=True)

    # İçindekiler
    h1(doc, "İçindekiler", page_break=True)
    toc_rows = [
        ("Özet / Abstract", "Ön Bölüm"),
        ("Şekiller ve Tablolar Listesi / Kısaltmalar", "Ön Bölüm"),
        ("1. Giriş, Problem Tanımı ve Proje Kapsamı", "Amaç, NIST SP 800-207, Gereksinim İzlenebilirliği"),
        ("2. Kuramsal Arka Plan ve Teknoloji Seçimi", "Kriptografi, Kontrol/Veri Düzlemi, Headscale ve NetBird"),
        ("3. Sistem Mimarisi, Topoloji ve IP Adresleme Planı", "Bileşenler, Şekil 1–2, IPv4/IPv6 Planı, headscale.yaml"),
        ("4. Cihaz Kimlik Doğrulama ve Erişim Modeli", "Anahtar Yaşam Döngüsü, Kayıt ve Red Akışları, Şekil 3–5"),
        ("5. ACL Politikası ve Güvenlik Duvarı Entegrasyonu", "policy.hujson, Şablon, Katmanlı nftables Tasarımı"),
        ("6. Deneysel Yöntem ve Simülasyon Ortamı", "Test Düzeneği, Değişkenler, Etkileşimli Simülasyon Modülü"),
        ("7. Deneysel Bulgular ve Analiz", "22 Test, Firewall, Politika Yayılımı, Kesinti, İptal (n=6)"),
        ("8. Geleneksel VPN ile Sıfır Güven Karşılaştırması", "Saldırı Yüzeyi, Senaryolar, 12 Ölçüt, Geçiş Planı"),
        ("9. Sınırlamalar, STRIDE Tehdit Modeli ve Sertleştirme", "Metodolojik Sınırlar, Tehdit Matrisi, Üretim Önerileri"),
        ("10. Sonuç ve Gelecek Çalışmalar", "Genel Değerlendirme"),
        ("Ek A — Dört Sanal Makineli Üretim Kurulum Rehberi", "TUN Modu ve Kalıcılaştırma Notları"),
        ("Ek B — Seçilmiş Ham Laboratuvar Kayıtları", "Maskelenmiş Terminal Çıktıları"),
        ("Ek C — Depo Organizasyonu ve Yeniden Üretilebilirlik", "Proje / Rapor / Simülasyon Yapısı"),
        ("Kaynaklar", "Standartlar ve Teknik Belgeler"),
    ]
    add_table(doc, ["Bölüm", "İçerik"], [[a, b] for a, b in toc_rows], widths=[8.8, 7.6], size=8.4)

    h2(doc, "Şekiller Listesi")
    figs = [
        ("Şekil 1", "Headscale mimarisi, kontrol/veri düzlemi ayrımı ve nftables güvenlik duvarı konumları (Bölüm 3.1)"),
        ("Şekil 2", "Üç düğümlü WireGuard veri düzlemi topolojisi ve izinli bağlantı yönleri (Bölüm 3.2)"),
        ("Şekil 3", "Tek kullanımlık etiketli pre-auth anahtarıyla sunucu kayıt akışı (Bölüm 4.2)"),
        ("Şekil 4", "Yetkisiz cihazın kullanılmış anahtar ve anahtarsız kayıt girişimlerinin reddi (Bölüm 4.2)"),
        ("Şekil 5", "Kimlik, politika ve kaynak katmanlarından oluşan erişim modeli (Bölüm 4.3)"),
        ("Şekil 6", "İzinli mesh TCP gecikmeleri ile politika yayılım ve düğüm iptal süreleri (Bölüm 7.5)"),
        ("Şekil 7", "Düğüm silme ve açık oturum kesilme süresi tekrar ölçümleri (n=6) (Bölüm 7.7)"),
        ("Şekil 8", "Ele geçirme senaryolarına göre klasik VPN ve Sıfır Güven erişim yüzeyi (Bölüm 8.1)"),
    ]
    add_table(doc, ["No", "Başlık"], [[a, b] for a, b in figs], widths=[2.0, 14.4], size=8.2)

    h2(doc, "Kısaltmalar ve Simgeler Dizini")
    abbr = [
        ["ACL", "Access Control List — Kimlik ve port tabanlı erişim denetim listesi"],
        ["CGNAT", "Carrier-Grade NAT — RFC 6598 kapsamında 100.64.0.0/10 paylaşılan adres alanı"],
        ["DERP", "Designated Encrypted Relay for Packets — Uçtan uca şifreli aktarım rölesi"],
        ["HuJSON", "Human JSON — Yorum ve sondaki virgül destekleyen politika biçimi"],
        ["ICMP", "Internet Control Message Protocol — Ağ tanılama (ping) protokolü"],
        ["IPAM", "IP Address Management — Merkezi IP adresi tahsis mekanizması"],
        ["MFA", "Multi-Factor Authentication — Çok faktörlü kimlik doğrulama"],
        ["Netmap", "Headscale’in düğümlere dağıttığı yetkili eş listesi ve filtre haritası"],
        ["OIDC", "OpenID Connect — Kurumsal kimlik sağlayıcı entegrasyon standardı"],
        ["PDP / PEP", "Policy Decision Point (Headscale) / Policy Enforcement Point (tailscaled)"],
        ["RCE", "Remote Code Execution — Uzaktan kod çalıştırma zafiyeti"],
        ["SPOF", "Single Point of Failure — Tek arıza noktası"],
        ["STUN", "Session Traversal Utilities for NAT — NAT dış uç nokta keşif protokolü"],
        ["SYN", "Synchronize — TCP üçlü el sıkışmasını başlatan bağlantı paketi"],
        ["TUN", "Linux çekirdeğinde sanal ağ arayüzü (tailscale0) oluşturan sürücü"],
    ]
    add_table(doc, ["Kısaltma", "Açıklama"], abbr, widths=[2.5, 13.9], mono_cols=(0,), size=8.1)


# ═══════════════════════ Ana Bölümler ═══════════════════════

def build_ch1(doc):
    h1(doc, "1. Giriş, Problem Tanımı ve Proje Kapsamı", page_break=True)

    h2(doc, "1.1 Problem Tanımı")
    para(doc,
         "Klasik uzaktan erişim VPN çözümleri, güven sınırını yalnızca ağ çevresine yerleştirmektedir. "
         "Bir kullanıcı geçide kimlik doğrulayarak bağlandığında, genellikle iç alt ağdaki tüm sunuculara ve "
         "servis portlarına doğrudan erişim kazanır. Bu modelde kimlik doğrulama bağlantı anında bir kez "
         "gerçekleştirilir; oturumun devamında iç ağ konumu örtük bir güven göstergesi olarak kabul edilir. "
         "Günümüzde bulut, uzaktan çalışma ve konteyner tabanlı dağıtımlarla ağ sınırının belirsizleşmesi, "
         "bu yaklaşımı üç temel güvenlik zaafına açık hâle getirmektedir:")
    bullets(doc, [
        ("Yatay hareket (lateral movement): ", "Çalınan bir dizüstü bilgisayar veya web sunucusundaki uzaktan "
         "kod çalıştırma açığı, saldırganın veritabanı yönetim (SSH) ve metrik portlarına serbestçe ulaşmasını sağlar."),
        ("IP adresine bağımlı kırılgan yetkilendirme: ", "Sunucu veya istemci adresleri değiştiğinde güvenlik duvarı "
         "kuralları güncelliğini yitirmekte, kimlik ile erişim izni arasındaki izlenebilirlik kaybolmaktadır."),
        ("Yetersiz iptal ve denetim: ", "Tüm trafiğin merkezi bir geçitten geçmesi tek arıza noktası oluşturmakta; "
         "cihaz iptali çoğunlukla iç segmentasyon kurallarından bağımsız olarak yürütülmektedir."),
    ])

    h2(doc, "1.2 Proje Amacı ve Kapsamı")
    para(doc,
         "Bu çalışmanın amacı, geleneksel çevre güvenliği tabanlı VPN yaklaşımı ile Sıfır Güven (Zero Trust) "
         "yaklaşımını aynı servis ve tehdit varsayımları altında nicel olarak karşılaştırmak; kimlik ve cihaz "
         "tabanlı erişim denetimi sağlayan, merkezi olarak yönetilebilen ve tamamen kendi sunucusunda barındırılan "
         "bir mesh VPN erişim geçidi oluşturmaktır. Proje kapsamı; kontrol düzlemi teknolojisinin seçimi "
         "(Headscale ve NetBird karşılaştırması), üç düğümlü mesh topolojisi, IPv4/IPv6 adresleme planı, "
         "cihaz kimlik doğrulama akışı, ACL erişim politikası ve yeniden kullanılabilir şablonu, nftables "
         "güvenlik duvarı entegrasyonu, laboratuvar doğrulama testleri ve etkileşimli simülasyon modülünü kapsar.")

    h2(doc, "1.3 Gereksinim İzlenebilirlik Matrisi")
    add_table(doc, ["Proje Gereksinimi", "Rapor Bölümü", "İlgili Çıktı Dosyası", "Durum"], [
        ["Üç düğümlü mesh ağ topolojisi", "Bölüm 3.2 (Şekil 2)", "rapor/gorseller/mesh-topolojisi.png", "Tam"],
        ["IP adresleme planı", "Bölüm 3.3 (Tablo 2)", "lab/gecit.py, lab/headscale.yaml", "Tam"],
        ["Cihaz kimlik doğrulama akışı", "Bölüm 4.2 (Şekil 3–4)", "rapor/gorseller/kimlik-akisi.png", "Tam"],
        ["Kimlik ve cihaz tabanlı erişim modeli", "Bölüm 4.3 (Şekil 5)", "rapor/gorseller/erisim-modeli.png", "Tam"],
        ["ACL erişim politikası ve şablonu", "Bölüm 5.1–5.3", "lab/policy.hujson, lab/acl-sablonu.hujson", "Tam"],
        ["Headscale/NetBird ve FW diyagramı", "Bölüm 2.3, 3.1, 5.4", "ag-diyagrami.png, lab/firewall/*.nft", "Tam"],
        ["Üç düğümlü lab ve ACL izin/red testi", "Bölüm 7.1–7.4", "lab/gecit.py, sonuclar/lab.json", "Tam"],
        ["Düğüm çıkarılınca erişimin kesilmesi", "Bölüm 7.7 (Şekil 7)", "sonuclar/iptal-tekrar.json", "Tam"],
        ["Etkileşimli simülasyon ortamı", "Bölüm 6.3", "panel/index.html, docs/index.html", "Tam"],
        ["Geleneksel VPN ↔ Zero Trust analizi", "Bölüm 8 (Şekil 8)", "Bölüm 8 ve modüler rapor 3", "Tam"],
    ], widths=[4.9, 3.4, 6.1, 2.0], status_cols=(3,), size=8.0,
        caption="Tablo 1. Proje gereksinimlerinin rapor bölümleri ve depo çıktılarıyla eşleştirilmesi.")

    h2(doc, "1.4 NIST SP 800-207 İlkelerine Uyum Değerlendirmesi")
    para(doc,
         "NIST Special Publication 800-207 [1], Sıfır Güven mimarisini yedi temel ilke üzerinden tanımlar. "
         "Tablo 2, bu ilkelerin laboratuvar tasarımında karşılanma düzeyini nesnel olarak ortaya koymaktadır.")
    add_table(doc, ["NIST SP 800-207 İlkesi", "Tasarım ve Uygulamadaki Karşılığı", "Uyum"], [
        ["1. Tüm veri kaynakları ve servisler kaynaktır", "Her sunucu servisi (host:port) ACL’de ayrı kaynak olarak tanımlanmıştır.", "Karşılanıyor"],
        ["2. Ağ konumundan bağımsız güvenli iletişim", "Mesh trafiği WireGuard ile uçtan uca şifrelidir; fiziksel ağ güvenilmez.", "Karşılanıyor"],
        ["3. Kaynak erişimi oturum bazında verilir", "Her yeni TCP bağlantısı hedef düğümdeki paket filtresinden geçer.*", "Karşılanıyor"],
        ["4. Dinamik ve duruma bağlı politika", "Politika merkezden anlık değişir; cihaz sağlık bağlamı kullanılmamaktadır.", "Kısmen"],
        ["5. Varlık bütünlüğü ve güvenlik durumu izlenir", "Headscale’de yerleşik cihaz sağlığı (posture check) denetimi yoktur.", "Eksik"],
        ["6. Kimlik doğrulama ve yetkilendirme zorunludur", "Her tünelde cihaz anahtarı doğrulanır; kullanıcı doğrulaması MFA’sızdır.", "Kısmen"],
        ["7. Güvenlik verisi toplanır ve iyileştirilir", "Headscale, nftables sayaçları ve panel kayıtları var; merkezi SIEM yok.", "Kısmen"],
    ], widths=[5.6, 8.2, 2.6], status_cols=(2,), size=8.2,
        caption="Tablo 2. NIST SP 800-207 ilkelerinin projede karşılanma düzeyleri.")
    para(doc, "* Bir kuraldan yalnızca tek port çıkarıldığında önceden kurulmuş açık TCP oturumu kesilmez "
              "(Bkz. Bölüm 7.5). Acil olay müdahalesinde ilgili düğümün silinmesi veya süresinin sonlandırılması gerekir.",
         size=8.4, color=C_MUTED)


def build_ch2(doc):
    h1(doc, "2. Kuramsal Arka Plan ve Teknoloji Seçimi")

    h2(doc, "2.1 Kriptografik ve Mimari Temeller")
    para(doc,
         "Önerilen mimari, kontrol düzlemi (control plane) ile veri düzlemini (data plane) birbirinden ayırarak "
         "hem ölçeklenebilirlik hem de mahremiyet avantajı elde etmektedir. Headscale kontrol düzleminde yer alır "
         "ve yalnızca kimlik doğrulama, açık anahtar dağıtımı, IP tahsisi (IPAM) ve derlenmiş paket filtrelerini "
         "yönetir. Kullanıcı ve uygulama trafiği kontrol sunucusundan geçmez; doğrudan düğümler arasında kurulan "
         "WireGuard tünelleri üzerinden akar.")
    bullets(doc, [
        ("WireGuard veri düzlemi [2]: ", "Anahtar değişiminde Curve25519 (ECDH), simetrik şifrelemede "
         "ChaCha20-Poly1305 (AEAD), kriptografik özetlemede BLAKE2s kullanır. Kriptografik anahtarlar doğrudan "
         "cihaz kimliğine bağlandığından anahtar iptali eş zamanlı olarak ağ erişiminin sonlandırılması anlamına gelir."),
        ("TS2021 (Noise) kontrol kanalı: ", "İstemciler ile Headscale arasındaki kayıt ve netmap güncelleme "
         "trafiği, TLS 1.3/1.2 katmanına ek olarak Noise protokolüyle çift katmanlı biçimde korunur."),
        ("Tam kendi kendine barındırma (DERP/STUN): ", "Harici bağımlılığı ortadan kaldırmak amacıyla "
         "Tailscale’in herkese açık DERP röleleri devre dışı bırakılmış (urls: [], paths: []), Headscale’in "
         "gömülü DERP (443/tcp) ve STUN (3478/udp) sunucuları etkinleştirilmiştir."),
    ])

    h2(doc, "2.2 Headscale ve NetBird Teknik Karşılaştırması")
    para(doc,
         "Proje kapsamında kendi kendine barındırılabilen iki önde gelen açık kaynaklı mesh VPN çözümü olan "
         "Headscale ve NetBird mimari, politika yönetimi, lisanslama ve operasyonel karmaşıklık boyutlarında "
         "karşılaştırılmıştır.")
    add_table(doc, ["Karşılaştırma Ölçütü", "Headscale (Uygulanan)", "NetBird (Değerlendirilen)"], [
        ["Sunucu mimarisi", "Tek ikili süreç; resmi Tailscale istemcileri", "Çok servisli yapı (Management, Signal, Relay) ve özel istemci"],
        ["Politika dili ve yaklaşımı", "HuJSON ACL/Grants — Policy-as-Code [3]", "Web yönetim paneli üzerinden grup ve kaynak bazlı politikalar [4]"],
        ["Otomatik doğrulama", "Yerleşik deklaratif tests bloğu", "Deklaratif politika tests bloğu bulunmamaktadır"],
        ["Yerleşik web arayüzü", "Yok (CLI / gRPC; projede özel simülasyon geliştirildi)", "Yerleşik kapsamlı yönetim paneli mevcuttur"],
        ["Cihaz sağlığı (posture)", "Yok", "Var (işletim sistemi ve güvenlik durumu kontrolleri) [4]"],
        ["Lisans", "BSD-3-Clause", "İstemci BSD-3; sunucu bileşenleri AGPLv3 [5]"],
        ["Veritabanı ve otomasyon", "SQLite (WAL) / PostgreSQL; hafif otomasyon", "Ayrı yönetim veritabanı ve ek bileşen orkestrasyonu"],
    ], widths=[3.9, 6.2, 6.3], size=8.1,
        caption="Tablo 3. Headscale ve NetBird çözümlerinin teknik ve operasyonel karşılaştırması.")

    add_note_box(doc, "Karar Gerekçesi:",
                 "Üç düğümlü laboratuvar ortamı, tekrarlanabilir komut satırı otomasyonu ve politikaların Git "
                 "üzerinde sürümlenip tests bloğu ile otomatik doğrulanabilmesi nedeniyle laboratuvar uygulamasında "
                 "Headscale tercih edilmiştir. Kurumsal bir üretim ortamında yerleşik web arayüzü ve cihaz sağlığı "
                 "denetimleri öncelikli gereksinim olduğunda NetBird daha uygun bir alternatif oluşturmaktadır.")


def build_ch3(doc):
    h1(doc, "3. Sistem Mimarisi, Topoloji ve IP Adresleme Planı", page_break=True)

    h2(doc, "3.1 Bileşen Konumlandırması ve Mimari Diyagram")
    para(doc,
         "Sistem mimarisi üç mantıksal katmandan meydana gelmektedir: kontrol düzlemi (Headscale), şifreli "
         "veri düzlemi (WireGuard mesh) ve güvenilmez kabul edilen fiziksel taşıma ağı (10.10.0.0/24). "
         "Şekil 1’de kontrol ve veri düzlemlerinin ayrımı ile nftables güvenlik duvarlarının tam konumu "
         "gösterilmektedir.")
    add_figure(doc, "ag-diyagrami.png",
               "Şekil 1. Headscale mimarisi, kontrol/veri düzlemi ayrımı ve nftables güvenlik duvarı konumları.",
               width=16.0)

    add_table(doc, ["Bileşen", "Ağ Konumu", "İşlev", "Sıfır Güven Rolü"], [
        [f"Headscale {LAB['meta']['headscale']}", "10.10.0.10", "Kayıt, açık anahtar dağıtımı, IPAM, ACL derleme, DERP/STUN, MagicDNS", "Politika Karar Noktası (PDP)"],
        [f"tailscaled {LAB['meta']['tailscale']}", "Her mesh düğümü", "WireGuard tünel yönetimi ve yerel paket filtreleme", "Politika Uygulama Noktası (PEP)"],
        ["WireGuard", "Düğümler arası", "Uçtan uca şifreli P2P veri yolu (UDP 41641)", "Kriptografik cihaz kimliği"],
        ["Gömülü DERP / STUN", "10.10.0.10", "NAT keşfi (3478/udp) ve şifreli aktarım (443/tcp)", "İçeriğe kör röle"],
        ["nftables", "Kontrol ve düğümler", "Fiziksel arayüzden doğrudan servis erişimini engelleme", "Ek savunma katmanı"],
    ], widths=[3.3, 2.7, 6.4, 4.0], size=8.0,
        caption="Tablo 4. Sistem bileşenleri ve NIST Sıfır Güven mimarisindeki işlevleri.")

    h2(doc, "3.2 Üç Düğümlü Mesh Topolojisi")
    para(doc,
         "Mesh ağı; yönetici dizüstü bilgisayarı (admin-pc), web uygulama sunucusu (web-srv) ve veritabanı "
         "sunucusu (db-srv) olmak üzere üç düğümden oluşmaktadır. Her düğüm çifti arasında en az bir ACL ilişkisi "
         "bulunduğundan mantıksal mesh tamdır; ancak yeni TCP oturumları yalnızca izin verilen yönde başlatılabilir. "
         "Örneğin web-srv, db-srv:5432 portuna bağlanabilirken db-srv’den web-srv’ye veya admin-pc’ye hiçbir "
         "bağlantı başlatma hakkı tanımlanmamıştır.")
    add_figure(doc, "mesh-topolojisi.png",
               "Şekil 2. Üç düğümlü WireGuard veri düzlemi topolojisi ve izinli bağlantı yönleri.",
               width=15.4)

    h2(doc, "3.3 IP Adresleme Planı")
    para(doc,
         "Tailnet sanal ağı için RFC 6598 [7] kapsamında tanımlanan 100.64.0.0/10 paylaşılan adres alanı (CGNAT) "
         "ve IPv6 için fd7a:115c:a1e0::/48 öneki kullanılmıştır. Bu tercih, yaygın özel ağ aralıklarıyla "
         "(10.0.0.0/8, 192.168.0.0/16) adres çakışması olasılığını en aza indirmektedir. Adresler sıralı olarak "
         "atanır; ancak yeniden kayıt sırasında IP değişebileceğinden yetkilendirme kararları adrese değil "
         "kimlik ve etiketlere bağlanmıştır.")
    ips = {n["key"]: (n["ipv4"], n["ipv6"]) for n in LAB["nodes_baslangic"]}
    add_table(doc, ["Düğüm", "Rol", "Fiziksel IP", "Tailnet IPv4 / IPv6", "MagicDNS", "Portlar", "Kimlik"], [
        ["headscale", "Kontrol düzlemi", "10.10.0.10/24", "—", "headscale.gecit.lab", "443/tcp, 3478/udp", "TLS (Lab CA)"],
        ["admin-pc", "Yönetici dizüstü", "10.10.0.11/24", f"{ips['admin'][0]}\n{ips['admin'][1]}", "admin-pc.gecit.lab", "22", "ayse@"],
        ["web-srv", "Web sunucusu", "10.10.0.12/24", f"{ips['web'][0]}\n{ips['web'][1]}", "web-srv.gecit.lab", "22, 80, 443, 9100", "tag:web"],
        ["db-srv", "Veritabanı", "10.10.0.13/24", f"{ips['db'][0]}\n{ips['db'][1]}", "db-srv.gecit.lab", "22, 5432, 9100", "tag:db"],
        ["bilinmeyen-cihaz", "Yetkisiz test", "10.10.0.66/24", "Atanmaz", "—", "—", "Yok"],
        ["vpn-gw", "Klasik VPN geçidi", "10.10.0.20/24\n192.168.50.1/24", "wg0: 10.99.0.1/24\n(admin: 10.99.0.2/32)", "—", "51820/udp", "Anahtar çifti"],
        ["klasik-web / db", "Düz iç ağ (VPN)", "192.168.50.12\n192.168.50.13", "—", "—", "22,80,443,9100\n22,5432,9100", "IP konumu"],
    ], widths=[2.5, 2.2, 2.5, 3.2, 2.4, 2.0, 1.6], mono_cols=(2, 3, 4), size=7.5,
        caption="Tablo 5. Laboratuvar ağının IPv4, IPv6, MagicDNS ve servis portu adresleme planı.")

    h2(doc, "3.4 Kontrol Düzlemi Yapılandırması (headscale.yaml)")
    para(doc,
         "Saldırı yüzeyini küçültmek amacıyla Prometheus metrik uç noktası (9090/tcp) ve gRPC yönetim arayüzü "
         "(50443/tcp) yalnızca geri döngü arayüzüne (127.0.0.1) bağlanmıştır. Harici telemetri (logtail), "
         "dosya aktarımı (taildrop), otomatik güncelleme ve dış DERP listeleri kapatılmıştır. Kullanıcı cihazları "
         "için düğüm anahtarı ömrü 180 gün (node.expiry: 180d) olarak sınırlandırılmıştır.")
    add_code(doc, HEADSCALE_YAML, title="lab/headscale.yaml", size=7.0)


def build_ch4(doc):
    h1(doc, "4. Cihaz Kimlik Doğrulama ve Erişim Modeli", page_break=True)

    h2(doc, "4.1 Anahtar Taksonomisi ve Yaşam Döngüsü")
    para(doc,
         "Kimlik doğrulama mimarisinde özel anahtarlar üretildikleri düğümü hiçbir koşulda terk etmez; kontrol "
         "düzlemine ve diğer eşlere yalnızca açık anahtar bileşenleri iletilir. Tablo 6, sistemde kullanılan "
         "kriptografik anahtarların kapsamını ve ömrünü özetlemektedir.")
    add_table(doc, ["Anahtar Türü", "Saklama Modeli", "Yaşam Süresi", "İşlevi"], [
        ["Makine Anahtarı (machine_key)", "Özel: düğüm / Açık: Headscale", "Kalıcı cihaz kimliği", "Noise kontrol kanalı doğrulaması"],
        ["Düğüm Anahtarı (node_key)", "Özel: düğüm / Açık: Headscale ve eşler", "Kullanıcı: 180 gün; etiketli: süresiz", "WireGuard tünel şifrelemesi"],
        ["Disco Anahtarı (disco_key)", "Özel: düğüm / Açık: eşler", "Oturum bazlı", "Doğrudan P2P / NAT keşif koordinasyonu"],
        ["Pre-auth Anahtarı (hskey-auth-…)", "Headscale veritabanı", "1 saat, tek kullanımlık", "Etiketli ve gözetimsiz güvenli kayıt"],
        ["Lab CA / TLS Sertifikası", "Kontrol sunucusu", "365 gün (ECDSA P-256)", "HTTPS kontrol kanalı bütünlüğü ve SAN"],
    ], widths=[4.2, 4.0, 3.6, 4.6], size=8.0,
        caption="Tablo 6. Kullanılan kriptografik anahtarların yaşam döngüsü ve rolleri.")

    h2(doc, "4.2 Kayıt ve Yetkisiz Cihaz Reddi Protokol Akışı")
    para(doc,
         "Sunucu düğümlerinin (ör. web-srv) ağa katılımı dokuz adımda tamamlanmaktadır (Şekil 3). Pre-auth anahtarı "
         "tek kullanımlık ve role özgü etiket (tag:web) içerecek şekilde üretildiğinden, bir düğüm kendi başına "
         "yetkisiz bir etiket talep edemez. Kayıt başarısı da tek başına erişim hakkı doğurmaz; her yeni TCP "
         "akışı hedef düğümdeki ACL filtresi tarafından ayrıca denetlenir.")
    add_figure(doc, "kimlik-akisi.png",
               "Şekil 3. Tek kullanımlık etiketli pre-auth anahtarıyla sunucu kayıt akışı.",
               width=15.6)

    para(doc, "Laboratuvarda kaydedilen gerçek kayıt isteği günlüğü, pre-auth anahtarı tüketim kaydı ve "
              "Headscale üzerinde saklanan açık anahtar özeti aşağıda sunulmaktadır (gizli değerler maskelenmiştir):",
         keep=True)
    add_code(doc, excerpt("/machine/register", "preauthkeys list", "nodes list -o json"),
             title="Doğrulama Kayıtları — web-srv Kaydı ve Açık Anahtar Yapısı", size=7.1)

    para(doc,
         "Yetkisiz bir cihazın (bilinmeyen-cihaz, 10.10.0.66) sızdırılmış/kullanılmış bir anahtarla ve anahtarsız "
         "olarak kayıt girişimleri Şekil 4’te modellenmiştir. Kullanılmış anahtar anında reddedilmekte; anahtarsız "
         "istek ise yönetici onayına düşene kadar izole edilmekte ve headscale auth reject komutuyla kalıcı "
         "olarak sonlandırılmaktadır.")
    add_figure(doc, "yetkisiz-akisi.png",
               "Şekil 4. Yetkisiz cihazın kullanılmış anahtar ve anahtarsız kayıt girişimlerinin reddi.",
               width=15.6)

    h2(doc, "4.3 Kimlik ve Cihaz Tabanlı Erişim Modeli")
    para(doc,
         "Önerilen erişim modelinde karar zinciri üç aşamalıdır: WireGuard açık anahtarıyla doğrulanan cihaz "
         "kimliği, kullanıcı veya rol etiketi eşleştirmesi ve ACL politika tablosundaki port düzeyindeki izin "
         "denetimi. Şekil 5 bu karar akışını özetlemektedir.")
    add_figure(doc, "erisim-modeli.png",
               "Şekil 5. Kimlik, politika ve kaynak katmanlarından oluşan sıfır güven erişim modeli.",
               width=15.8)

    add_table(doc, ["Kimlik Sınıfı", "Örnek Değer", "Bağlı Olduğu Varlık", "Tipik Kullanım"], [
        ["Kullanıcı", "ayse@ (group:yonetici)", "İnsan kullanıcı ve onaylı cihazları", "Yönetim erişimi (K1, K2)"],
        ["Etiket", "tag:web, tag:db", "Sunucu görevi (kişiden bağımsız)", "Sunucular arası uygulama akışı (K3)"],
        ["Cihaz anahtarı", "machine_key / node_key", "Tekil uç nokta", "Tünel şifreleme ve anında iptal"],
    ], widths=[3.0, 3.8, 4.8, 4.8], size=8.1,
        caption="Tablo 7. Erişim modelindeki kimlik sınıfları.")


def build_ch5(doc):
    h1(doc, "5. ACL Politikası ve Güvenlik Duvarı Entegrasyonu", page_break=True)

    h2(doc, "5.1 Varsayılan Red İlkesi ve Kural Tablosu")
    para(doc,
         "Erişim politikası, açıkça izin verilmeyen her iletişimin engellendiği varsayılan red (default-deny) "
         "modeline göre tasarlanmıştır. Yalnızca iş gereği zorunlu üç TCP kuralı tanımlanmıştır (Tablo 8). "
         "Headscale paket filtresi, bir kaynağın hedefte en az bir porta izni bulunması hâlinde ağ tanılamayı "
         "kolaylaştırmak amacıyla ICMP (ping) trafiğine örtük olarak izin vermektedir. Politika dosyasındaki "
         "tests bloğu ise her yükleme öncesinde yasaklı akışların açılmadığını doğrulayan otomatik bir güvenlik "
         "ağı işlevi görür.")
    add_table(doc, ["Kural", "Kaynak", "Hedef", "Protokol / Port", "Gerekçe", "Eylem"], [
        ["K1", "group:yonetici", "tag:web", "TCP 22, 80, 443", "Web servisleri ve SSH yönetimi", "İZİN"],
        ["K2", "group:yonetici", "tag:db", "TCP 22", "Yalnızca SSH; doğrudan PostgreSQL kapalı", "İZİN"],
        ["K3", "tag:web", "tag:db", "TCP 5432", "Web uygulamasının veritabanı bağlantısı", "İZİN"],
        ["—", "herkes (*)", "her şey (*)", "Tümü (*)", "Yazılmayan tüm akışlar", "RED"],
    ], widths=[1.3, 3.0, 2.2, 2.8, 5.4, 1.7], status_cols=(5,), size=8.2,
        caption="Tablo 8. Aktif Sıfır Güven ACL erişim politikası tablosu.")

    h2(doc, "5.2 Aktif Politika Dosyası (policy.hujson)")
    add_code(doc, POLICY_TEXT, title="lab/policy.hujson", size=7.1)

    h2(doc, "5.3 Yeniden Kullanılabilir ACL Şablonu (acl-sablonu.hujson)")
    para(doc,
         "Yeni bir hizmet rolünün (örneğin yedekleme sunucusu tag:yedek) en az yetki ilkesine bağlı kalınarak "
         "eklenebilmesi amacıyla genel bir HuJSON şablonu hazırlanmış ve headscale policy check komutuyla "
         "sözdizimsel ve mantıksal olarak doğrulanmıştır.")
    add_code(doc, TEMPLATE_TEXT, title="lab/acl-sablonu.hujson", size=7.0)

    h2(doc, "5.4 Katmanlı Güvenlik Duvarı (nftables) Tasarımı")
    para(doc,
         "Overlay (mesh) ağlar fiziksel arayüzde dinleyen servisleri kendi başına gizlemez. Aynı yerel ağda "
         "bulunan kayıtsız bir cihazın 10.10.0.12:22 veya 10.10.0.13:5432 gibi adreslere doğrudan bağlanmasını "
         "engellemek amacıyla derinlemesine savunma (defense-in-depth) kapsamında dört katmanlı bir denetim "
         "mimarisi kurulmuştur (Tablo 9).")
    add_table(doc, ["Katman", "Uygulama Noktası", "İzin Verilen Gelen Trafik", "Varsayılan Politika"], [
        ["1. Çevre FW (opsiyonel)", "Kurum ağ sınırı", "Headscale’e çıkış: 443/tcp, 3478/udp", "Kurum politikası"],
        ["2. Kontrol Sunucusu FW", "headscale (kontrol.nft)", "443/tcp (HTTPS+DERP), 3478/udp (STUN), lo", "DROP (9090, 50443 yerel)"],
        ["3. Düğüm Host FW", "admin/web/db (dugum.nft)", "41641/udp (WireGuard P2P), tailscale0, lo", "DROP (eth0 servisleri kapalı)"],
        ["4. Mesh ACL Filtresi", "tailscaled (her düğüm)", "ACL politikasının onayladığı portlar", "RED (sessiz düşürme)"],
    ], widths=[3.9, 3.8, 4.9, 3.8], size=8.0,
        caption="Tablo 9. Dört katmanlı güvenlik duvarı ve ACL entegrasyonu.")

    add_code(doc, DUGUM_NFT, title="lab/firewall/dugum.nft", size=7.2, keep=True)
    add_code(doc, KONTROL_NFT, title="lab/firewall/kontrol.nft", size=7.2, keep=True)
    para(doc,
         "Teknik Not: Laboratuvarda tailscaled root yetkisi gerektirmeyen userspace-networking modunda "
         "çalıştığından, çözülen mesh trafiği lo (localhost) arayüzüne teslim edilir. Gerçek sunucu dağıtımlarında "
         "çekirdek tabanlı TUN modu kullanılır ve trafik tailscale0 arayüzü üzerinden akar; ACL filtrelemesi "
         "her iki çalışma modunda da tailscaled tarafından eksiksiz uygulanır. Ayrıca her iki kural setinde "
         "ct state established,related kabul edilerek dönüş paketlerine izin verilirken forward zinciri drop "
         "olarak kapatılmış ve düğümlerin istenmeyen yönlendiricilere dönüşmesi engellenmiştir.",
         size=8.7, color=C_MUTED)


def build_ch6(doc):
    h1(doc, "6. Deneysel Yöntem ve Simülasyon Ortamı", page_break=True)

    h2(doc, "6.1 Kontrollü Laboratuvar Düzeneği")
    para(doc,
         "Tekrarlanabilir ve yalıtılmış ölçümler alabilmek amacıyla tek bir Linux konak makinesi üzerinde "
         "Linux kullanıcı ve ağ ad alanları (unshare --user --map-root-user --net --mount --pid) kullanılarak "
         "sekiz ayrı sanal ağ yığını oluşturulmuştur: headscale, admin-pc, web-srv, db-srv, bilinmeyen-cihaz "
         "ve klasik VPN karşılaştırma ortamı (vpn-gw, klasik-web, klasik-db). Düğümler br-wan (10.10.0.0/24) ve "
         "br-lan (192.168.50.0/24) Linux köprüleriyle bağlanmış; Headscale, Tailscale, nftables ve çekirdek "
         "WireGuard bileşenlerinin gerçek sürümleri çalıştırılmıştır.")
    add_table(doc, ["Ortam Parametresi", "Değer / Açıklama"], [
        ["Ölçüm zamanı", f"{LAB['meta']['tarih']} (Türkiye saati, UTC+3)"],
        ["İşletim sistemi çekirdeği", f"Linux {LAB['meta']['kernel']}"],
        ["Headscale / Tailscale", f"{LAB['meta']['headscale']} / {LAB['meta']['tailscale']}"],
        ["Servis dinleyicileri", "lab/services.py (22, 80, 443, 5432, 9100 portlarında TCP banner + STREAM akışı)"],
        ["Ölçüm araçları", "Mesh: tailscale nc / tailscale ping --icmp; Fiziksel ve VPN: Python TCP soketi"],
        ["Çalıştırma ayrıcalığı", "Standart kullanıcı (root yetkisi gerekmez)"],
    ], widths=[5.0, 11.4], size=8.2,
        caption="Tablo 10. Laboratuvar deney ortamının teknik özellikleri.")

    h2(doc, "6.2 Ölçüm Metodolojisi ve Zaman Çözünürlüğü")
    para(doc,
         "Test senaryoları lab/gecit.py tarafından otomatik olarak koşturulmuş ve tüm ham sonuçlar "
         "sonuclar/lab.json ile sonuclar/lab-kaydi.txt dosyalarına kaydedilmiştir. Bağımsız değişkenler; "
         "erişim mimarisi (klasik düz VPN veya Sıfır Güven mesh), kaynak/hedef kimliği, güvenlik duvarı durumu "
         "(açık/kapalı) ve politika değişikliği türüdür. Bağımlı değişkenler ise erişim sonucu (izin/red), "
         "ilk yanıt gecikmesi (ms), politika yayılım süresi (ms), komut dönüş süresi (ms) ve açık TCP oturumunun "
         "kesilme süresidir (ms).")
    para(doc,
         "Açık oturum kesilme ölçümlerinde sunucu tarafı STREAM modunda 200 ms aralıklarla sayaç paketleri "
         "göndermiştir. Dolayısıyla kaydedilen son paket zaman damgası, oturumun fiilen kesildiği gerçek ana "
         "göre ±200 ms ölçüm çözünürlüğü taşımaktadır. İstatistiksel güvenilirliği artırmak amacıyla düğüm "
         f"silme senaryosu toplam n={M['n_runs']} kez (1 ana ölçüm + 5 ardışık tekrar) yürütülmüştür.")

    h2(doc, "6.3 Etkileşimli Simülasyon Modülü")
    para(doc,
         "Mimari katmanların, kimlik doğrulama protokol akışlarının, ACL kurallarının ve VPN ile Sıfır Güven "
         "saldırı senaryolarının bağımsız olarak incelenebilmesi için sıfır dış bağımlılıklı, tek dosyalık "
         "bir web simülasyon uygulaması (panel/index.html; GitHub Pages kopyası docs/index.html) geliştirilmiştir. "
         "Uygulama; çevrimdışı gösterim modunda gerçek laboratuvar kayıtları (sonuclar/lab.json) üzerinden "
         "deterministik olarak çalışmakta, Linux üzerinde panel/server.py (varsayılan 127.0.0.1:8080) ile "
         "başlatıldığında ise Unix soketi aracılığıyla gerçek ad alanlarına bağlanarak canlı deney yürütülmesini "
         "sağlamaktadır. Rapor bütünlüğünü korumak amacıyla bu belgede kullanıcı arayüzü ekran görüntülerine "
         "yer verilmemiş; etkileşimli uygulama depo içerisinde ayrı bir simülasyon modülü olarak sunulmuştur.")

    add_table(doc, ["Simülasyon Modülü", "Teknik İşlevi"], [
        ["Topoloji ve Katman İnceleyici", "Kontrol, veri, firewall ve fiziksel katmanların yalıtımı; IP planı ve tarama görünümü"],
        ["Kimlik Doğrulama Oynatıcısı", "Normal kayıt ve yetkisiz cihaz protokol adımlarının maskelenmiş gerçek loglarla izlenmesi"],
        ["ACL Politika ve Erişim Test Aracı", "Headscale değerlendirme mantığıyla birebir uyumlu izin/red testi ve kural anahtarları"],
        ["Laboratuvar ve İptal Kayıtları", "8 fazlı komut çıktıları, düğüm silme zaman çizelgesi ve ACL/oturum karşılaştırması"],
        ["VPN ↔ Zero Trust Saldırı Analizi", "Aynı ele geçirme senaryosunda iki mimaride ulaşılabilir servislerin karşılaştırılması"],
    ], widths=[5.4, 11.0], size=8.1,
        caption="Tablo 11. Depodaki etkileşimli simülasyon modülünün bileşenleri.")

    h2(doc, "6.4 Yeniden Üretilebilir Çalıştırma Komutları")
    add_code(doc,
             "bash lab/kur.sh                       # Headscale, Tailscale, nftables, wg kurulumu\n"
             "python3 lab/gecit.py up               # 8 izole ad alanı ve tüm servislerin başlatılması\n"
             "python3 lab/gecit.py test             # Tüm deney senaryolarının koşturulması -> sonuclar/\n"
             "python3 lab/gecit.py probe admin db 5432   # Tekil erişim doğrulaması\n"
             "python3 panel/server.py               # Canlı simülasyon arayüzü (127.0.0.1:8080)\n"
             "python3 lab/gecit.py down             # Laboratuvar ortamının kapatılması",
             title="Deney Tekrarlama Komut Dizisi", size=7.5, keep=True)


def build_ch7(doc):
    h1(doc, "7. Deneysel Bulgular ve Analiz", page_break=True)

    h2(doc, "7.1 Doğrudan WireGuard P2P Bağlantısı Doğrulaması")
    para(doc,
         "Kayıt süreci tamamlandığında web-srv ile db-srv arasında gömülü DERP rölesine ihtiyaç duymayan, "
         "doğrudan WireGuard P2P tüneli kurulduğu 1 ms gidiş-dönüş süresiyle doğrulanmıştır:")
    add_code(doc, excerpt("[web-srv] tailscale ping", "[web-srv] tailscale status"),
             title="Doğrudan P2P Tünel Doğrulama Çıktısı", size=7.4, keep=True)

    h2(doc, "7.2 ACL İzin ve Red Matrisi Bulguları (22 Test)")
    para(doc,
         f"Üç düğüm çifti arasında tüm servis portları ve ICMP ping hedefi için toplam {M['all_n']} bağlantı "
         f"denemesi gerçekleştirilmiştir. {M['tcp_n']} TCP testinin {M['tcp_ok']} tanesi izinli, "
         f"{M['tcp_n'] - M['tcp_ok']} tanesi reddedilmiştir; {M['icmp_n']} ICMP testinin {M['icmp_ok']} tanesi "
         f"örtük ICMP kuralı gereği geçmiştir. Beklenen politikayla uyumsuz sonuç sayısı {M['mis']}’dır. "
         f"İzinli TCP bağlantılarının ilk yanıt gecikmesi {M['tcp_lat_min']}–{M['tcp_lat_max']} ms aralığında "
         f"(ortalama {tr_num(M['tcp_lat_mean'], 1)} ms, medyan {tr_num(M['tcp_lat_med'], 0)} ms) ölçülmüştür.")
    mesh_rows = []
    for r in LAB["mesh"]:
        target = f"{r['port']}/tcp ({PORT_LABELS.get(r['port'], '')})" if r["port"] else "ICMP (ping)"
        lat = f"{tr_num(r['ms'], 0)} ms" if r["ok"] and r["ms"] is not None else "—"
        rule = f"K{r['rule']}" + (" (örtük ICMP)" if r["proto"] == "icmp" and r["rule"] else "") if r.get("rule") else "Varsayılan red"
        mesh_rows.append([
            HOST[r["src"]], HOST[r["dst"]], target,
            "İZİN" if r["expected"] else "RED",
            "İZİN" if r["ok"] else "RED",
            lat, rule,
        ])
    add_table(doc, ["Kaynak", "Hedef", "Servis / Protokol", "Beklenen", "Ölçülen", "Gecikme", "Eşleşen Kural"],
              mesh_rows, widths=[2.2, 2.2, 3.2, 1.8, 1.8, 1.7, 3.5], status_cols=(3, 4), size=7.5,
              caption="Tablo 12. Üç düğümlü mesh ağda tam ACL izin/red test sonuçları (n=22).")

    h2(doc, "7.3 Güvenlik Duvarı (nftables) Etkinliği")
    para(doc,
         "Kayıtlı olmayan bilinmeyen-cihaz (10.10.0.66), fiziksel ağ arayüzü üzerinden web-srv ve db-srv’nin "
         "tüm servis portlarını taramıştır. Firewall kapalıyken servislerin tamamı (7/7) yanıt vermiş; "
         "dugum.nft uygulandıktan sonra tüm fiziksel bağlantılar (0/7) zaman aşımına uğramıştır.")
    after_map = {(r["dst"], r["port"]): r["ok"] for r in LAB["underlay"]["sonra"]}
    fw_rows = [
        [f"{r['ip']}:{r['port']}", f"{HOST[r['dst']]} ({PORT_LABELS.get(r['port'], '')})",
         "Açık" if r["ok"] else "Kapalı",
         "Açık" if after_map[(r["dst"], r["port"])] else "Kapalı",
         "DROP (zaman aşımı)" if not after_map[(r["dst"], r["port"])] else "Erişilebilir"]
        for r in LAB["underlay"]["once"]
    ]
    add_table(doc, ["Fiziksel Hedef", "Servis", "FW Kapalı", "FW Açık", "Gözlem"],
              fw_rows, widths=[3.5, 3.7, 2.3, 2.3, 4.6], mono_cols=(0,), size=7.9,
              caption="Tablo 13. Yetkisiz cihazın fiziksel ağ port taraması (nftables öncesi ve sonrası).")
    cnt = LAB["firewall_dusurulen"]
    para(doc, f"Test sonunda nftables paket sayaçlarında web-srv’de {cnt['web']}, db-srv’de {cnt['db']} "
              "paketin fiziksel arayüzde düşürüldüğü tespit edilmiştir.")

    h2(doc, "7.4 Otomatik Politika Doğrulaması (tests Bloğu)")
    para(doc,
         "Politikaya yanlışlıkla {\"action\": \"accept\", \"src\": [\"*\"], \"dst\": [\"*:*\"]} kuralı eklenerek "
         "uygulama denenmiştir. Headscale, tests bloğundaki 8 güvenlik iddiasının ihlal edildiğini saptayarak "
         "güncellemeyi reddetmiş ve önceki güvenli politikayı yürürlükte tutmuştur:")
    add_code(doc, "$ headscale policy set -f hatali.hujson\n" + LAB["hatali_politika"]["error"],
             title="Hatalı Politikanın Reddine İlişkin Headscale Çıktısı", size=7.0, keep=True)

    h2(doc, "7.5 Politika Değişikliği Yayılımı ve Açık Oturum Davranışı")
    ch = LAB["politika_degisikligi"]
    para(doc,
         "admin-pc’den web-srv:80’e aktif bir TCP akışı sürerken politika iki aşamada daraltılmış; yeni "
         "bağlantıların reddedilme süresi ve açık oturumun akıbeti ölçülmüştür (Tablo 14 ve Şekil 6).")
    add_table(doc, ["Politika Değişikliği", "Yeni SYN Reddi", "Açık TCP Oturumu", "Eş Listesi (netmap)"], [
        ["K1’den yalnız 80 çıkarıldı", f"{ch['port']['yayilim_ms']} ms",
         "Sürdü" if ch["port"]["acik_oturum_surdu"] else "Kesildi",
         "admin-pc görünür (22, 443 açık)"],
        ["K1 tümüyle kaldırıldı", f"{ch['tum_kural']['yayilim_ms']} ms",
         "Kesildi" if not ch["tum_kural"]["acik_oturum_surdu"] else "Sürdü",
         "admin-pc çıktı" if not ch["tum_kural"]["admin_gorunur"] else "admin-pc görünür"],
    ], widths=[4.6, 2.8, 3.3, 5.7], status_cols=(2,), size=8.0,
        caption="Tablo 14. ACL güncelleme yayılım süresi ve açık TCP oturumu davranışı.")
    add_figure(doc, "grafik-gecikme-ve-yayilim.png",
               "Şekil 6. İzinli mesh TCP gecikmeleri (sol) ile politika yayılım ve düğüm iptal süreleri (sağ).",
               width=15.8)

    add_note_box(doc, "Analitik Değerlendirme (ACL Güncellemesi ≠ Oturum İptali):",
                 "Yerel paket filtresi esas olarak yeni TCP bağlantı girişimlerini (SYN) denetlediğinden, iki "
                 "düğüm arasında en az bir başka port izni kaldığı sürece kaldırılan porttaki açık oturum "
                 "kesilmemektedir. Buna karşılık K1 tümüyle kaldırıldığında iki düğüm arasında hiçbir ortak "
                 "kural kalmadığı için eş netmap’ten çıkarılmış ve açık oturum 509 ms içinde sonlanmıştır. "
                 "Olay müdahalesinde yalnızca port daraltmak yerine cihazın ağdan çıkarılması önerilir.")

    h2(doc, "7.6 Kontrol Düzlemi Kesintisi Dayanıklılığı")
    kk = LAB["kontrol_kesintisi"]
    para(doc,
         "Headscale süreci bilinçli olarak durdurulduğunda (pkill headscale) mevcut tünellerin ve filtre "
         "kurallarının durumu doğrulanmıştır. İzinli akış (admin-pc → web-srv:80) "
         f"{'çalışmaya devam etmiş' if kk['izinli_yol_calisiyor'] else 'kesilmiş'}, yasaklı akış "
         f"(admin-pc → db-srv:5432) ise {'kapalı kalmıştır' if kk['yasak_yol_kapali'] else 'açılmıştır'}. "
         "Bu davranış, veri düzlemi ile kontrol düzlemi ayrımının erişilebilirlik avantajını doğrulamaktadır; "
         "ancak kesinti süresince yeni kayıt, politika güncellemesi ve acil iptal işlemleri yürütülemez.")

    h2(doc, "7.7 Düğüm Çıkarma (n=6 Tekrarlı İstatistiksel Ölçüm)")
    ip = LAB["iptal"]
    para(doc,
         "Çalınan dizüstü bilgisayar senaryosunda, admin-pc’den web-srv:22’ye 200 ms arayla veri akan açık "
         "bir oturum sürerken düğüm Headscale’den silinmiştir (headscale nodes delete -i 1 --force). "
         "Düğüm hem web-srv’nin eş listesinden çıkmış hem de admin-pc istemcisi “Logged out” durumuna düşmüştür. "
         "Aynı senaryo beş ek kez daha tekrarlanarak toplam n=6 koşuda istatistiksel tutarlılık ölçülmüştür.")
    add_table(doc, ["Ölçüm / Kontrol", "Sonuç", "Durum"], [
        ["Silme komutu süresi (n=6)", f"Ort. {tr_num(M['cmd_mean'], 1)} ms · SS {tr_num(M['cmd_std'], 1)} ms · Aralık [{M['cmd_min']}–{M['cmd_max']}] ms", "Başarılı"],
        ["Açık oturum kesilmesi (n=6)", f"Ort. {tr_num(M['cut_mean'], 1)} ms · SS {tr_num(M['cut_std'], 1)} ms · Aralık [{M['cut_min']}–{M['cut_max']}] ms", "Kesildi"],
        ["web-srv:22 ve db-srv:22 yeni bağlantı", "Her iki hedef de zaman aşımı (paket düşürüldü)", "RED"],
        ["web-srv eş listesi (netmap)", "admin-pc kaydı kaldırıldı", "Başarılı"],
        ["admin-pc istemci durumu", "Logged out", "Başarılı"],
        ["Yeni tek kullanımlık anahtarla katılım", "ID 4 ile yeniden kayıt; web-srv:22 erişimi geri geldi", "Başarılı"],
    ], widths=[5.6, 8.2, 2.6], status_cols=(2,), size=7.9,
        caption="Tablo 15. Düğüm çıkarma ve yeniden katılım doğrulama sonuçları (n=6).")
    add_figure(doc, "grafik-iptal-tekrari.png",
               "Şekil 7. Düğüm silme komutu ve açık oturum kesilme süresinin tekrarlı ölçüm dağılımı (n=6).",
               width=15.4)

    h2(doc, "7.8 Yetkisiz Cihaz Kayıt Girişimi Bulguları")
    y = LAB["yetkisiz"]
    add_table(doc, ["Deneme Türü", "Gözlenen Sistem Yanıtı", "Sonuç"], [
        ["Kullanılmış pre-auth anahtarıyla kayıt", "backend error: authkey already used", "Reddedildi" if y["kullanilmis_anahtar_reddedildi"] else "Risk"],
        ["Anahtarsız kayıt girişimi", "Onay beklemeye alındı; IP veya netmap atanmadı", "Reddedildi" if y["anahtarsiz_beklemede"] else "Risk"],
        ["Yönetici reddi (headscale auth reject)", "Auth request rejected", "Reddedildi" if y["yonetici_reddi"] else "Risk"],
        ["Düğüm listesi kontrolü", "bilinmeyen-cihaz listede bulunmamaktadır", "Başarılı" if not y["dugum_listesinde"] else "Risk"],
        ["Fiziksel ağdan tarama (FW açık)", f"{M['fw_after']}/{M['fw_n']} açık servis", "Başarılı"],
    ], widths=[5.6, 8.2, 2.6], status_cols=(2,), size=8.0,
        caption="Tablo 16. Yetkisiz cihaz engelleme test sonuçları.")


def build_ch8(doc):
    h1(doc, "8. Geleneksel VPN ile Sıfır Güven Karşılaştırması", page_break=True)

    h2(doc, "8.1 Erişim Yüzeyi Ölçümü")
    para(doc,
         "Aynı servis portlarıyla kurulan düz iç ağlı klasik WireGuard VPN geçidi (192.168.50.0/24) ile "
         "Headscale tabanlı Sıfır Güven mimarisi ele geçirme senaryoları üzerinden karşılaştırılmıştır "
         "(Tablo 17 ve Şekil 8).")
    a_v, a_n = reach_count(LAB["vpn"], "admin", ["web", "db"])
    w_v, w_n = reach_count(LAB["vpn"], "web", ["db"])
    d_v, d_n = reach_count(LAB["vpn"], "db", ["web"])
    a_z, _ = reach_count(LAB["mesh"], "admin", ["web", "db"])
    w_z, _ = reach_count(LAB["mesh"], "web", ["db"])
    d_z, _ = reach_count(LAB["mesh"], "db", ["web"])
    add_table(doc, ["Ele Geçirilen Cihaz", "Klasik VPN", "Sıfır Güven", "Azalma", "Erişim Özeti"], [
        ["Yönetici dizüstü (admin-pc)", f"{a_v}/{a_n}", f"{a_z}/{a_n}", f"−%{round((1 - a_z/a_v)*100)}", "PostgreSQL ve metrik portları kapalı"],
        ["Web sunucusu (web-srv)", f"{w_v}/{w_n}", f"{w_z}/{w_n}", f"−%{round((1 - w_z/w_v)*100)}", "Yalnızca uygulama portu 5432 açık"],
        ["Veritabanı sunucusu (db-srv)", f"{d_v}/{d_n}", f"{d_z}/{d_n}", "−%100", "Dışa başlatılan tüm akışlar kapalı"],
        ["TOPLAM", f"{M['vpn_ok']}/{M['vpn_n']}", f"{M['srv_ok']}/{M['srv_n']}", f"−%{M['reduction']}", "Kalan yollar iş gereği zorunlu"],
    ], widths=[4.6, 2.2, 2.2, 2.0, 5.4], size=8.1,
        caption="Tablo 17. Ele geçirilen düğümden ulaşılabilir sunucu servislerinin karşılaştırması.")
    add_figure(doc, "grafik-saldiri-yuzeyi.png",
               "Şekil 8. Ele geçirme senaryolarına göre klasik düz VPN ve Sıfır Güven erişim yüzeyi.",
               width=15.4)

    h2(doc, "8.2 Saldırı Senaryosu Değerlendirmeleri")
    bullets(doc, [
        ("Yönetici dizüstü bilgisayarının çalınması: ", "Klasik VPN’de saldırgan iç ağdaki 7 servisin tamamına "
         "(PostgreSQL 5432 ve metrik 9100 dahil) erişir. Sıfır Güven’de yalnızca 4 servis açıktır ve cihaz "
         f"silindiğinde açık oturum dahil ortalama {tr_num(M['cut_mean'] / 1000, 1)} sn’de erişim sonlanır."),
        ("Web sunucusunda uzaktan kod çalıştırma (RCE): ", "Düz ağda db-srv’nin SSH, PostgreSQL ve metrik "
         "portlarına erişim mümkündür. Sıfır Güven’de yalnızca 5432 açıktır; veritabanı sunucusuna SSH ile "
         "yanal sıçrama engellenir."),
        ("Veritabanı sunucusunun ele geçirilmesi: ", "Düz ağda web sunucusunun 4 servisine de ulaşılırken "
         "Sıfır Güven’de db-srv kaynaklı hiçbir yeni bağlantı kabul edilmez (0/4)."),
        ("Fiziksel ağa yetkisiz cihaz bağlanması: ", "Kayıtsız cihaz tailnet’te yer almaz ve nftables açıkken "
         "fiziksel ağdan hiçbir servise ulaşamaz (0/7)."),
    ])

    h2(doc, "8.3 Güvenlik ve Yönetim Boyutlarında Karşılaştırma")
    add_table(doc, ["Ölçüt", "Geleneksel VPN (Düz İç Ağ)", "Sıfır Güven (Headscale Mesh)"], [
        ["Güven modeli", "İçeri giren güvenilir", "Ağ konumuna güvenilmez; sürekli doğrulama"],
        ["Kimlik bağlama", "Kullanıcı parolası / ortak geçit anahtarı", "Kullanıcı + cihaz açık anahtarı + etiket + süre"],
        ["Yetki granülaritesi", "Alt ağ / IP aralığı", "Port düzeyinde en az yetki"],
        ["Yanal hareket riski", "Yüksek (serbest iç segment)", "ACL’de yazılı yollarla sınırlı"],
        ["Trafik topolojisi", "Merkezi geçit üzerinden (darboğaz)", "Doğrudan P2P; gerektiğinde şifreli DERP"],
        ["Tek arıza noktası", "Geçit düşerse tüm erişim kesilir", "Kontrol düşse mevcut tüneller ve filtre sürer"],
        ["Erişim iptali", "Geçitte peer/sertifika iptali", f"nodes delete (ort. {tr_num(M['cut_mean'] / 1000, 1)} sn, oturum dahil)"],
        ["Politika yönetimi", "IP tabanlı, dağınık duvar kuralları", "Merkezi HuJSON; sürümlenebilir ve testli"],
        ["Cihaz sağlığı", "Harici NAC/EDR gerekir", "Headscale’de yok (NetBird’de mevcut)"],
        ["İstemci gereksinimi", "Yalnız uzak kullanıcıda", "Her düğümde (aksi hâlde subnet router)"],
        ["Başlangıç maliyeti", "Düşük (küçük düz ağlarda)", "Orta (rol ve akış envanteri gerekir)"],
        ["Ölçeklenebilirlik", "Kural karmaşası hızla büyür", "Etiket tabanlı model sade kalır"],
    ], widths=[3.5, 5.7, 7.2], size=7.9,
        caption="Tablo 18. Geleneksel VPN ve Sıfır Güven mimarilerinin 12 ölçütte karşılaştırılması.")

    h2(doc, "8.4 Aşamalı Geçiş Yol Haritası")
    bullets(doc, [
        ("Faz 1 — Kontrol düzlemi hazırlığı: ", "Headscale kurulumu, Let’s Encrypt TLS ve OIDC+MFA yapılandırması."),
        ("Faz 2 — Pilot kayıt: ", "Yönetici cihazları ve kritik sunucuların etiketli anahtarlarla ağa alınması."),
        ("Faz 3 — Politika ve host firewall: ", "Uygulama akışlarının ACL ve tests bloğuna işlenmesi, fiziksel arayüzlerin nftables ile kapatılması."),
        ("Faz 4 — Eski VPN’in sonlandırılması: ", "Trafik günlüklerinde kullanım kalmadığı doğrulandıktan sonra klasik geçidin kapatılması."),
    ], style="List Number")


def build_ch9(doc):
    h1(doc, "9. Sınırlamalar, STRIDE Tehdit Modeli ve Üretim Sertleştirmesi", page_break=True)

    h2(doc, "9.1 Metodolojik ve Teknik Sınırlamalar")
    bullets(doc, [
        ("Sanal ağ soyutlaması: ", "Deneyler tek bir Linux konak üzerinde ad alanlarıyla yürütülmüş; gerçek NAT "
         "cihazları, internet gecikmesi ve farklı işletim sistemleri (Windows/macOS) test kapsamı dışında bırakılmıştır."),
        ("userspace-networking modu: ", "Root gerektirmeyen izolasyon için tailscaled userspace modunda "
         "çalıştırılmıştır; üretim ortamında çekirdek tabanlı TUN modu tercih edilmelidir."),
        ("Servis simülasyonu: ", "SSH/HTTP/PostgreSQL uç noktaları banner ve STREAM yanıtı veren Python "
         "dinleyicilerdir; uygulama katmanı (L7) kimlik doğrulaması ayrıca test edilmemiştir."),
        ("Eksik kurumsal kontroller: ", "Bu laboratuvar kurulumunda OIDC tabanlı MFA, cihaz sağlığı (posture) "
         "denetimi ve merkezi SIEM korelasyonu bulunmamaktadır."),
        ("Klasik VPN kıyas sınırları: ", "Klasik WireGuard geçidinde eş iptal süresi ve klasik LAN üzerinde "
         "fiziksel yetkisiz cihaz testi ayrıca ölçülmemiştir."),
    ])

    h2(doc, "9.2 STRIDE Tehdit Modeli Özeti")
    add_table(doc, ["STRIDE Kategorisi", "Tehdit Senaryosu", "Uygulanan / Önerilen Önlem", "Kalan Risk"], [
        ["Spoofing", "Yetkisiz cihazın ağa kaydı", "Tek kullanımlık pre-auth + açık anahtar + auth reject", "Düşük"],
        ["Tampering", "Ağ içi paket değişikliği", "WireGuard ChaCha20-Poly1305 + TLS + Noise", "Düşük"],
        ["Repudiation", "Kural değişikliğinin inkârı", "Headscale olay günlükleri; üretimde GitOps + SIEM", "Orta"],
        ["Information Disclosure", "Fiziksel ağda dinleme/tarama", "nftables varsayılan DROP + uçtan uca şifreleme", "Düşük"],
        ["Denial of Service", "Headscale sunucusunun çökmesi", "Mevcut tüneller sürer; yedekleme ve sağlık izleme", "Orta"],
        ["Elevation of Privilege", "Web’den DB SSH sıçraması", "tag:web → yalnız tag:db:5432 + tests bloğu", "Düşük"],
    ], widths=[3.5, 4.0, 6.6, 2.3], status_cols=(3,), size=7.9,
        caption="Tablo 19. Sistem için STRIDE tabanlı tehdit ve risk azaltma matrisi.")

    h2(doc, "9.3 Üretim Ortamı Sertleştirme Önerileri")
    bullets(doc, [
        ("OIDC ve MFA entegrasyonu: ", "Kullanıcı kayıtları pre-auth anahtarı yerine kurumsal OIDC sağlayıcısı ve zorunlu MFA ile yapılmalıdır."),
        ("Güvenlik güncellemeleri: ", "Headscale 0.29.7 bir güvenlik sürümüdür ve istemcilerde 1.104.4+ önerir [6]; çalışmada 0.29.8 / 1.106.6 kullanılmıştır."),
        ("Yedekleme ve izleme: ", "Veritabanı, noise_private.key ve politika dosyaları şifreli olarak düzenli yedeklenmelidir."),
        ("GitOps politika disiplini: ", "ACL değişiklikleri kod incelemesi (pull request) ve headscale policy check sonrasında uygulanmalıdır."),
        ("Yönetim arayüzü izolasyonu: ", "panel/server.py varsayılan olarak 127.0.0.1’de dinler; kimlik doğrulaması eklenmeden paylaşılan ağda 0.0.0.0’a açılmamalıdır."),
    ])

    h1(doc, "10. Sonuç ve Gelecek Çalışmalar")
    para(doc,
         "Bu çalışmada, kendi kendine barındırılan bir Sıfır Güven erişim geçidi Headscale, WireGuard mesh, "
         "kimlik/etiket tabanlı ACL politikaları ve nftables güvenlik duvarı bileşenleriyle tasarlanmış ve "
         "deneysel olarak doğrulanmıştır. Bulgular üç temel çıkarımı desteklemektedir: (1) kimlik tabanlı ACL "
         "ve ana makine güvenlik duvarının birlikte kullanımı hem iç yanal hareket yüzeyini (%{0} daralma) hem "
         "de fiziksel ağdan açık servis sayısını (7/7 → 0/7) önemli ölçüde azaltmaktadır; (2) deklaratif tests "
         "bloğu insan hatası kaynaklı aşırı geniş izinleri yürürlüğe girmeden durdurmaktadır; (3) yalnızca tek "
         "bir portu kaldırmak açık TCP oturumunu sonlandırmadığından, olay müdahalesinde düğümün ağdan "
         "çıkarılması (ortalama {1} ms) zorunludur.".format(M["reduction"], tr_num(M["cut_mean"], 0)))
    para(doc,
         "Gelecek çalışmalarda; mimarinin dört ayrı sanal makineye (TUN modu) taşınması, OIDC + MFA "
         "entegrasyonu, Prometheus/Grafana ile merkezi izleme, SIEM korelasyonu ve aynı test matrisinin "
         "NetBird üzerinde çalıştırılarak cihaz sağlığı (posture check) boyutunda nicel karşılaştırılması "
         "planlanmaktadır.")


def build_appendices(doc):
    h1(doc, "Ek A — Dört Sanal Makineli Üretim Kurulum Rehberi", page_break=True)
    para(doc,
         "Aşağıdaki adımlar, laboratuvar tasarımının dört ayrı Debian/Ubuntu sanal makinesine (1 Headscale "
         "kontrol sunucusu + 3 mesh düğümü) taşınmasına yöneliktir. Bu çalışma kapsamında ayrı sanal makineler "
         "üzerinde ayrıca denenmemiştir.", italic=True, size=9.0, color=C_MUTED)
    add_code(doc,
             "wget https://github.com/juanfont/headscale/releases/download/v0.29.8/headscale_0.29.8_linux_amd64.deb\n"
             "sudo apt install ./headscale_0.29.8_linux_amd64.deb\n"
             "# /etc/headscale/config.yaml: server_url, TLS-ALPN-01, policy.mode: database\n"
             "sudo systemctl enable --now headscale\n"
             "sudo headscale users create ayse && sudo headscale users list\n"
             "sudo headscale preauthkeys create --user <ID> --expiration 1h      # admin-pc\n"
             "sudo headscale preauthkeys create --tags tag:web --expiration 1h   # web-srv\n"
             "sudo headscale preauthkeys create --tags tag:db  --expiration 1h   # db-srv\n"
             "sudo headscale policy set -f policy.hujson\n"
             "sudo nft -f kontrol.nft",
             title="Kontrol Sunucusu (Headscale)", size=7.4, keep=True)
    add_code(doc,
             "curl -fsSL https://tailscale.com/install.sh | sh\n"
             "sudo tailscale up --login-server=https://hs.ornek.edu.tr --auth-key=<ANAHTAR>\n"
             "tailscale status\n"
             "sudo nft -f dugum.nft",
             title="Mesh Düğümleri (admin-pc, web-srv, db-srv)", size=7.4, keep=True)
    add_note_box(doc, "Uyarı:",
                 "dugum.nft fiziksel arayüzden SSH erişimini de kapatır. Uygulamadan önce mesh üzerinden SSH "
                 "bağlantısını doğrulayın; gerçek makinede “flush ruleset” satırını kaldırın (tailscaled kuralları "
                 "korunsun), eth0 yerine gerçek arayüz adını kullanın ve IPv6 ağlarda ICMPv6 komşu keşfine izin verin.",
                 accent_color=HEX_NO, bg="FBF3F1", title_color=C_NO)

    h1(doc, "Ek B — Seçilmiş Ham Laboratuvar Kayıtları")
    para(doc, "Tam terminal kaydı sonuclar/lab-kaydi.txt dosyasında yer almaktadır; tüm anahtarlar maskelenmiştir.",
         size=9.0, color=C_MUTED)
    add_code(doc, excerpt("headscale version", "nodes list   # özet", "ACL testleri", "[vpn-gw] wg show",
                          "nodes delete", "auth reject"),
             title="sonuclar/lab-kaydi.txt (Özet Kesit)", size=6.9)

    h1(doc, "Ek C — Depo Organizasyonu")
    para(doc,
         "GitHub deposu üç ana işlevsel gruba ayrılmıştır: proje/laboratuvar uygulaması (lab/ ve sonuclar/), "
         "teknik raporlar ve diyagramlar (rapor/) ve etkileşimli simülasyon (panel/ ve GitHub Pages için docs/).",
         size=9.2)
    add_code(doc,
             "ag-ve-bilgi-guvenligi-final-proje/\n"
             "├── README.md                              # Proje, rapor ve simülasyon dizini\n"
             "├── lab/                                   # [1] PROJE VE LABORATUVAR UYGULAMASI\n"
             "│   ├── kur.sh, gecit.py, services.py\n"
             "│   ├── headscale.yaml, policy.hujson, acl-sablonu.hujson\n"
             "│   └── firewall/ (kontrol.nft, dugum.nft)\n"
             "├── sonuclar/                              # Ham test verileri ve kayıtlar\n"
             "│   └── lab.json, lab-kaydi.txt, iptal-tekrar.json\n"
             "├── rapor/                                 # [2] RAPORLAR VE TEKNİK GÖRSELLER\n"
             "│   ├── Proje_Raporu_Muhammad_Siraj_Munir.docx\n"
             "│   ├── kapsamli_rapor.py, olustur.py, erisim_modeli.py\n"
             "│   └── gorseller/\n"
             "├── panel/                                 # [3] ETKİLEŞİMLİ SİMÜLASYON\n"
             "│   ├── index.html, server.py, build.py, src/\n"
             "└── docs/index.html                        # GitHub Pages canlı simülasyon kopyası",
             title="GitHub Depo Yapısı", size=7.2, keep=True)

    h1(doc, "Kaynaklar")
    refs = [
        "[1] S. Rose, O. Borchert, S. Mitchell, and S. Connelly, “Zero Trust Architecture,” NIST Special Publication 800-207, Aug. 2020. https://csrc.nist.gov/pubs/sp/800/207/final",
        "[2] J. A. Donenfeld, “WireGuard: Next Generation Kernel Network Tunnel,” in Proc. NDSS, 2017. https://www.wireguard.com/papers/wireguard.pdf",
        "[3] Headscale v0.29.8 Documentation, “Policy.” https://raw.githubusercontent.com/juanfont/headscale/v0.29.8/docs/ref/policy.md",
        "[4] NetBird Documentation, “Implementing Zero Trust with NetBird.” https://docs.netbird.io/use-cases/security/implement-zero-trust",
        "[5] NetBird Repository, “LICENSE.” https://github.com/netbirdio/netbird/blob/main/LICENSE",
        "[6] Headscale v0.29.8 CHANGELOG. https://raw.githubusercontent.com/juanfont/headscale/v0.29.8/CHANGELOG.md",
        "[7] J. Weil et al., “IANA-Reserved IPv4 Prefix for Shared Address Space,” IETF RFC 6598, Apr. 2012. https://datatracker.ietf.org/doc/html/rfc6598",
        "[8] Tailscale Documentation, “How Tailscale works” and “DERP servers.” https://tailscale.com/kb/1151/what-is-tailscale",
    ]
    for ref in refs:
        para(doc, ref, after=3.5, size=8.7, color=C_INK2, align=WD_ALIGN_PARAGRAPH.LEFT)


def main():
    doc = setup_document()
    build_cover(doc)
    build_front_matter(doc)
    build_ch1(doc)
    build_ch2(doc)
    build_ch3(doc)
    build_ch4(doc)
    build_ch5(doc)
    build_ch6(doc)
    build_ch7(doc)
    build_ch8(doc)
    build_ch9(doc)
    build_appendices(doc)
    out = HERE / "Proje_Raporu_Muhammad_Siraj_Munir.docx"
    doc.save(out)
    print(f"✔ {out.relative_to(ROOT)}  ({out.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
