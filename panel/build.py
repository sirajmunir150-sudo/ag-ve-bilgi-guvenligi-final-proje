#!/usr/bin/env python3
"""Arayüzü tek, bağımsız bir HTML dosyasına derler (internet gerektirmez).

Girdi: src/ (şablon, CSS, JS, yazı tipleri) + sonuclar/lab.json + lab/ yapılandırmaları
Çıktı: panel/index.html
"""
import base64
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "lab"))
from gecit import parse_hujson  # noqa: E402

LATIN = "U+0000-00FF,U+0131,U+2000-206F,U+20AC,U+2122,U+2190-2193,U+2212,U+2215"
LATIN_EXT = "U+0100-024F,U+0259,U+1E00-1EFF,U+20A0-20AB,U+20AD-20C0,U+2C60-2C7F,U+A720-A7FF"
FONTS = [  # aile, dosya öneki, stil, ağırlık
    ("GSerif", "serif", "normal", "300 600"),
    ("GSerifI", "serif-italic", "italic", "400"),
    ("GSans", "sans", "normal", "300 800"),
    ("GMono", "mono", "normal", "400 700"),
]


def font_css() -> str:
    css = []
    for family, prefix, style, weight in FONTS:
        for suffix, rng in (("a", LATIN), ("b", LATIN_EXT)):
            data = base64.b64encode((HERE / "src/fonts" / f"{prefix}-{suffix}.woff2").read_bytes()).decode()
            css.append(f"@font-face{{font-family:'{family}';src:url(data:font/woff2;base64,{data}) format('woff2');"
                       f"font-style:{style};font-weight:{weight};font-display:swap;unicode-range:{rng}}}")
    return "\n".join(css)


def main() -> None:
    lab_file = ROOT / "sonuclar/lab.json"
    if not lab_file.exists():
        sys.exit("sonuclar/lab.json yok. Önce: python3 lab/gecit.py up && python3 lab/gecit.py test")
    policy_text = (ROOT / "lab/policy.hujson").read_text(encoding="utf-8")
    data = {
        "lab": json.loads(lab_file.read_text(encoding="utf-8")),
        "policyText": policy_text,
        "policy": parse_hujson(policy_text),
        "files": {
            "dugum.nft": (ROOT / "lab/firewall/dugum.nft").read_text(encoding="utf-8"),
            "kontrol.nft": (ROOT / "lab/firewall/kontrol.nft").read_text(encoding="utf-8"),
        },
    }
    js = "\n".join(p.read_text(encoding="utf-8") for p in sorted((HERE / "src/js").glob("*.js")))
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = (HERE / "src/template.html").read_text(encoding="utf-8")
    html = (html.replace("/*__FONTS__*/", font_css())
                .replace("/*__CSS__*/", (HERE / "src/styles.css").read_text(encoding="utf-8"))
                .replace("/*__DATA__*/null", payload)
                .replace("/*__JS__*/", "(() => {\n'use strict';\n" + js + "\n})();"))
    out = HERE / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"✔ {out.relative_to(ROOT)}  ({out.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
