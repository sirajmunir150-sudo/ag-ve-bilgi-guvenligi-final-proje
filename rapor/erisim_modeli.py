#!/usr/bin/env python3
"""Kimlik/cihaz tabanlı erişim modeli diyagramı (SVG) üretir."""
import base64
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONTS = HERE.parent / "panel/src/fonts"

INK, GOLD, GOLD_D, CREAM, LINE, MUTED, OK, NO = "#39362F", "#B69A62", "#7F683E", "#F6EFDF", "#E6DFCF", "#8B8578", "#4F7856", "#A54F3B"


LATIN = "U+0000-00FF,U+0131,U+2000-206F,U+20AC,U+2122,U+2190-2193,U+2212,U+2215"
LATIN_EXT = "U+0100-024F,U+0259,U+1E00-1EFF,U+20A0-20AB,U+20AD-20C0,U+2C60-2C7F,U+A720-A7FF"


def face(name, file, unicode_range=None):
    data = base64.b64encode((FONTS / file).read_bytes()).decode()
    ur = f";unicode-range:{unicode_range}" if unicode_range else ""
    return f"@font-face{{font-family:{name};src:url(data:font/woff2;base64,{data}) format('woff2');font-weight:300 800{ur}}}"


def text(x, y, s, size=15, weight=500, fill=INK, anchor="start", family="S"):
    return (f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}">{s}</text>')


def card(x, y, w, h, fill="#fff", stroke=LINE, r=16, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="1.5" {extra}/>'


def chip(x, y, label, kind="gold"):
    w = len(label) * 8.4 + 22
    fill, stroke, color = {
        "gold": (CREAM, "#E3D4AE", GOLD_D), "ink": (INK, INK, "#FAF8F3"),
        "ok": ("#E9F1EA", "#BFD5C3", OK), "no": ("#F7EAE5", "#E5C4BA", NO),
    }[kind]
    return card(x, y, w, 26, fill, stroke, 13) + text(x + w / 2, y + 18, label, 13, 700, color, "middle", "M"), w


def main():
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1400" height="760" viewBox="0 0 1400 760">',
           "<style>" + face("S", "sans-a.woff2", LATIN) + face("S", "sans-b.woff2", LATIN_EXT) + face("M", "mono-a.woff2", LATIN) + face("M", "mono-b.woff2", LATIN_EXT) + "</style>",
           f'<defs><marker id="a" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
           f'<path d="M0 1L9 5L0 9z" fill="{GOLD}"/></marker></defs>',
           '<rect width="1400" height="760" fill="#FAF8F3"/>']
    for x, title, sub in [(60, "1 · KİMLİK", "Kim / hangi cihaz?"), (530, "2 · POLİTİKA", "Headscale ACL · varsayılan RED"),
                          (1000, "3 · KAYNAK", "Hangi servise?")]:
        out.append(text(x, 56, title, 15, 800, GOLD_D))
        out.append(text(x, 80, sub, 14, 500, MUTED))

    ids = [(110, "admin-pc", "kullanıcı ayse@ → group:yonetici", "group:yonetici", "ink", "Cihaz anahtarı + kullanıcı"),
           (330, "web-srv", "sunucu kimliği: etiket", "tag:web", "gold", "Etiketi yalnız yönetici atar"),
           (550, "db-srv", "sunucu kimliği: etiket", "tag:db", "gold", "Kişiye değil role bağlı")]
    for y, host, desc, tag, kind, foot in ids:
        out.append(card(60, y, 340, 150))
        out.append(text(84, y + 36, host, 21, 800))
        out.append(text(84, y + 60, desc, 13.5, 500, MUTED))
        c, _ = chip(84, y + 76, tag, kind)
        out.append(c)
        out.append(text(84, y + 130, foot, 12.5, 500, MUTED))

    rules = [(150, "K1", "group:yonetici → tag:web", "tcp 22, 80, 443"),
             (300, "K2", "group:yonetici → tag:db", "tcp 22"),
             (480, "K3", "tag:web → tag:db", "tcp 5432")]
    for y, k, who, what in rules:
        out.append(card(530, y, 330, 90, "#fff", GOLD))
        out.append(f'<circle cx="570" cy="{y + 45}" r="22" fill="{INK}"/>' + text(570, y + 51, k, 15, 800, "#FAF8F3", "middle"))
        out.append(text(606, y + 38, who, 14.5, 700))
        out.append(text(606, y + 64, what, 14, 500, GOLD_D, "start", "M"))
    out.append(card(530, 640, 330, 70, "#F7EAE5", "#E5C4BA", 16, 'stroke-dasharray="6 5"'))
    out.append(text(695, 670, "Yazılmayan her akış → RED", 15, 800, NO, "middle"))
    out.append(text(695, 694, "paket hedef düğümde sessizce düşer", 12.5, 500, MUTED, "middle"))

    res = [(110, "web-srv", [("22 SSH", "ok"), ("80", "ok"), ("443", "ok"), ("9100", "no")], "9100 (metrik): kimseye açık değil"),
           (330, "db-srv", [("22 SSH", "ok"), ("5432", "ok"), ("9100", "no")], "5432 yalnız web-srv’den (K3)"),
           (550, "admin-pc", [("22", "no")], "Hiçbir kaynaktan gelen erişim yok")]
    for y, host, ports, note in res:
        out.append(card(1000, y, 340, 150))
        out.append(text(1024, y + 36, host, 21, 800))
        x = 1024
        for label, kind in ports:
            c, w = chip(x, y + 62, label, kind)
            out.append(c)
            x += w + 10
        out.append(text(1024, y + 128, note, 12.5, 500, MUTED))

    arrows = [
        "M 400 176 C 470 176, 460 195, 528 195",    # admin → K1
        "M 400 210 C 480 215, 450 345, 528 345",    # admin → K2
        "M 400 405 C 470 405, 450 525, 528 525",    # web → K3
        "M 860 185 C 930 185, 930 185, 998 185",    # K1 → web
        "M 860 345 C 940 345, 920 390, 998 392",    # K2 → db
        "M 860 525 C 940 525, 910 440, 998 430",    # K3 → db
    ]
    for d in arrows:
        out.append(f'<path d="{d}" fill="none" stroke="{GOLD}" stroke-width="2.6" marker-end="url(#a)"/>')

    out.append(text(700, 744, "Her yeni bağlantı: WireGuard anahtarı (cihaz) → kimlik (kullanıcı / etiket) → ACL → port. "
                              "Karar IP adresine değil kimliğe göre verilir.", 13.5, 600, INK, "middle"))
    out.append("</svg>")
    (HERE / "gorseller").mkdir(exist_ok=True)
    (HERE / "gorseller/erisim-modeli.svg").write_text("".join(out), encoding="utf-8")
    print("✔ gorseller/erisim-modeli.svg")


if __name__ == "__main__":
    main()
