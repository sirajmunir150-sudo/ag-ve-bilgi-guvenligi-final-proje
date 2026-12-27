# Kendi Kendine Barındırılan Sıfır Güven Erişim Geçidi

**Ağ ve Bilgi Güvenliği Final Projesi** — Headscale kontrol düzlemi, WireGuard eşler arası (P2P) mesh ağı, kimlik ve etiket tabanlı ACL politikaları ile `nftables` güvenlik duvarı entegrasyonunu kapsayan uçtan uca Sıfır Güven (Zero Trust) erişim geçidi tasarımı, laboratuvar uygulaması ve etkileşimli simülasyon ortamı.

[![Headscale](https://img.shields.io/badge/Headscale-v0.29.8-23211D?style=flat-square)](https://github.com/juanfont/headscale)
[![Tailscale](https://img.shields.io/badge/Tailscale-1.106.6-7F683E?style=flat-square)](https://tailscale.com)
[![WireGuard](https://img.shields.io/badge/Veri%20D%C3%BCzlemi-WireGuard%20P2P-2E5A38?style=flat-square)](https://www.wireguard.com)
[![Firewall](https://img.shields.io/badge/Firewall-nftables-4A463E?style=flat-square)](https://netfilter.org/projects/nftables/)
[![Standard](https://img.shields.io/badge/Referans-NIST%20SP%20800--207-23211D?style=flat-square)](https://csrc.nist.gov/pubs/sp/800/207/final)
[![Live Simulation](https://img.shields.io/badge/Canl%C4%B1%20Sim%C3%BClasyon-GitHub%20Pages-7F683E?style=flat-square)](https://sirajmunir150-sudo.github.io/ag-ve-bilgi-guvenligi-final-proje/)

[Canlı Simülasyon](https://sirajmunir150-sudo.github.io/ag-ve-bilgi-guvenligi-final-proje/) · [Depo Düzeni](#depo-düzeni) · [Mimari](#sistem-mimarisi) · [Bulgular](#deneysel-bulgular) · [Kurulum](#kurulum-ve-yeniden-üretilebilirlik) · [Raporlar](#teknik-raporlar) · [Sınırlamalar](#sınırlamalar-ve-güvenlik-notları)

---

## Proje Künyesi

| Alan | Değer |
|---|---|
| **Hazırlayan** | Muhammad Siraj Munir |
| **Öğrenci Numarası** | `234410147` |
| **Öğretim Elemanı** | Dr. Öğr. Üyesi Ahmet Nusret Özalp |
| **Canlı Simülasyon** | https://sirajmunir150-sudo.github.io/ag-ve-bilgi-guvenligi-final-proje/ |
| **Ana Teknik Rapor** | [`rapor/Proje_Raporu_Muhammad_Siraj_Munir.docx`](rapor/Proje_Raporu_Muhammad_Siraj_Munir.docx) |
| **Ölçüm Kaydı** | `2026-12-22 15:09` (UTC+3) · Linux `6.1.190+` |

---

## Özet

Geleneksel uzaktan erişim VPN mimarileri çevre güvenliği varsayımına dayanmakta; kimlik doğrulaması tamamlanan bir uç noktanın iç alt ağlara geniş yetkiyle erişmesine izin vererek yanal hareket (lateral movement) riskini artırmaktadır. Bu projede NIST SP 800-207 ilkeleri doğrultusunda tamamen kendi kendine barındırılan (self-hosted), kimlik ve cihaz tabanlı bir erişim geçidi tasarlanmış ve Linux kullanıcı/ağ ad alanları üzerinde gerçek yazılımlarla (`Headscale`, `Tailscale`, `WireGuard`, `nftables`) doğrulanmıştır.

Aynı servisler üzerinde kurulan klasik düz iç ağlı WireGuard VPN geçidi ile karşılaştırıldığında Sıfır Güven mimarisi, ele geçirme senaryolarında ulaşılabilir sunucu servis yollarını **`14/14` düzeyinden `5/14` düzeyine indirerek saldırı yüzeyini `%64` oranında daraltmıştır**.

---

## Depo Düzeni

Depo üç ana işlevsel gruba ayrılmıştır:

| Grup | Dizin / Dosya | İçerik |
|---|---|---|
| **1. Proje ve Laboratuvar** | [`lab/`](lab/) · [`sonuclar/`](sonuclar/) | Ad alanı tabanlı laboratuvar yöneticisi (`gecit.py`), `headscale.yaml`, ACL politikası (`policy.hujson`), şablon (`acl-sablonu.hujson`), `nftables` kuralları ve ham ölçüm kayıtları |
| **2. Teknik Raporlar** | [`rapor/`](rapor/) | Akademik ana rapor, modüler belgeler, rapor/grafik üreticileri ve teknik görseller |
| **3. Etkileşimli Simülasyon** | [`panel/`](panel/) · [`docs/index.html`](docs/index.html) | Tek dosyalık çevrimdışı web simülasyonu, GitHub Pages dağıtımı ve canlı laboratuvar sunucusu (`server.py`) |

```text
ag-ve-bilgi-guvenligi-final-proje/
├── README.md
├── lab/
│   ├── kur.sh                     # Bağımlılık kurulumu (amd64 / arm64, root gerekmez)
│   ├── gecit.py                   # 8 izole ad alanı ve otomatik test motoru
│   ├── services.py                # Örnek TCP servisleri (STREAM oturum destekli)
│   ├── headscale.yaml             # Kontrol düzlemi yapılandırması (gömülü DERP/STUN)
│   ├── policy.hujson              # Aktif ACL politikası ve deklaratif tests bloğu
│   ├── acl-sablonu.hujson         # Yeni roller için yeniden kullanılabilir ACL şablonu
│   └── firewall/
│       ├── kontrol.nft            # Headscale sunucusu güvenlik duvarı
│       └── dugum.nft              # Mesh düğümleri güvenlik duvarı
├── sonuclar/
│   ├── lab.json                   # Ham ölçümler ve maskelenmiş komut kayıtları
│   ├── lab-kaydi.txt              # İnsan okunabilir tam terminal kaydı
│   └── iptal-tekrar.json          # 5 ek düğüm iptal tekrarı
├── rapor/
│   ├── Proje_Raporu_Muhammad_Siraj_Munir.docx
│   ├── 1_Tasarim_Ciktilari.docx
│   ├── 2_Laboratuvar_Raporu.docx
│   ├── 3_VPN_ve_Sifir_Guven_Karsilastirmasi.docx
│   ├── kapsamli_rapor.py          # Ana rapor üreticisi
│   ├── olustur.py                 # Modüler rapor üreticisi
│   ├── erisim_modeli.py           # Erişim modeli SVG üreticisi
│   └── gorseller/                 # Mimari, sıra diyagramları ve veri grafikleri
├── panel/
│   ├── index.html                 # Derlenmiş tek dosya simülasyon arayüzü
│   ├── server.py                  # Canlı lab bağlantılı yerel sunucu (127.0.0.1:8080)
│   ├── build.py                   # panel/src -> panel/index.html derleyici
│   └── src/                       # HTML şablon, CSS, JS modülleri ve gömülü yazı tipleri
└── docs/
    └── index.html                 # GitHub Pages canlı simülasyon kopyası
```

---

## Sistem Mimarisi

Mimari, kontrol düzlemi (Policy Decision Point) ile veri düzlemini (Policy Enforcement Point) birbirinden ayırır:

- **Kontrol düzlemi (`10.10.0.10`):** Headscale `v0.29.8` yalnızca düğüm kaydı, açık anahtar dağıtımı, IPAM, ACL derleme ve gömülü DERP/STUN hizmetlerini yürütür. Uygulama trafiği kontrol sunucusundan geçmez.
- **Veri düzlemi (`100.64.0.0/10`, `fd7a:115c:a1e0::/48`):** `admin-pc`, `web-srv` ve `db-srv` arasında doğrudan WireGuard P2P şifreli tüneller kurulur.
- **Katmanlı güvenlik duvarı (`nftables`):** Fiziksel ağ (`10.10.0.0/24`) varsayılan olarak `DROP` edilir; kayıtsız cihazlar servis portlarına doğrudan ulaşamaz.

![Headscale Mimarisi ve Firewall Entegrasyonu](rapor/gorseller/ag-diyagrami.png)

### IP Adresleme Planı

| Düğüm | Rol | Fiziksel IP | Tailnet IPv4 | MagicDNS | Portlar | Kimlik |
|---|---|---|---|---|---|---|
| `headscale` | Kontrol düzlemi | `10.10.0.10/24` | — | `headscale.gecit.lab` | `443/tcp`, `3478/udp` | TLS (Lab CA) |
| `admin-pc` | Yönetici dizüstü | `10.10.0.11/24` | `100.64.0.1` | `admin-pc.gecit.lab` | `22` | `ayse@` (`group:yonetici`) |
| `web-srv` | Web sunucusu | `10.10.0.12/24` | `100.64.0.2` | `web-srv.gecit.lab` | `22, 80, 443, 9100` | `tag:web` |
| `db-srv` | Veritabanı sunucusu | `10.10.0.13/24` | `100.64.0.3` | `db-srv.gecit.lab` | `22, 5432, 9100` | `tag:db` |
| `bilinmeyen-cihaz` | Yetkisiz test cihazı | `10.10.0.66/24` | Atanmaz | — | — | Yok |
| `vpn-gw` | Klasik VPN geçidi | `10.10.0.20/24` · `192.168.50.1/24` | `wg0: 10.99.0.1` | — | `51820/udp` | Anahtar çifti |

### Aktif ACL Politikası ([`lab/policy.hujson`](lab/policy.hujson))

Varsayılan davranış **`RED`** olarak tanımlanmıştır; yalnızca aşağıdaki üç TCP akışına izin verilir (örtük ICMP yalnızca en az bir porta izni olan hedeflerde geçerlidir):

| Kural | Kaynak | Hedef | Protokol / Port | Gerekçe | Eylem |
|---|---|---|---|---|---|
| **K1** | `group:yonetici` | `tag:web` | `TCP 22, 80, 443` | Web servisleri ve SSH yönetimi | İZİN |
| **K2** | `group:yonetici` | `tag:db` | `TCP 22` | Yalnızca SSH; doğrudan PostgreSQL erişimi kapalı | İZİN |
| **K3** | `tag:web` | `tag:db` | `TCP 5432` | Web uygulamasının veritabanı bağlantısı | İZİN |
| — | `*` | `*` | `*` | Açıkça tanımlanmayan tüm akışlar | RED |

Yeni hizmet rolleri (ör. `tag:yedek`) eklemek için [`lab/acl-sablonu.hujson`](lab/acl-sablonu.hujson) şablonu sunulmuştur.

---

## Deneysel Bulgular

Tüm sonuçlar [`sonuclar/lab.json`](sonuclar/lab.json) ve [`sonuclar/iptal-tekrar.json`](sonuclar/iptal-tekrar.json) kayıtlarından otomatik doğrulanmıştır:

| Test Senaryosu | Ölçülen Sonuç |
|---|---|
| **ACL İzin / Red Matrisi** | `22/22` beklenen sonuçla uyumlu (`16` TCP + `6` ICMP; `5` TCP izinli, `11` TCP red, `0` uyumsuz) |
| **İzinli TCP Gecikmesi** | `23–61 ms` (ortalama `35,2 ms`, medyan `32 ms`) |
| **Fiziksel Ağ Tarama (`nftables`)** | Firewall kapalı `7/7` açık → açık `0/7` açık (engellenen: web `8`, db `6` paket) |
| **Hatalı Politika (`*:*`) Yükleme** | Headscale `tests` bloğundaki 8 kural ihlali nedeniyle otomatik reddedildi |
| **ACL Güncelleme Yayılımı** | Yalnız port 80 çıkarma: `611 ms` *(açık oturum sürdü)* · K1 kaldırma: `509 ms` *(açık oturum kesildi)* |
| **Kontrol Düzlemi Kesintisi** | Headscale kapalıyken `admin→web:80` çalışmaya devam etti; `admin→db:5432` kapalı kaldı |
| **Düğüm Silme (`n=6` koşu)** | Komut: ort. `726,3 ms` (`720–733 ms`) · Açık oturum kesilmesi: ort. `1191,5 ms` (`1187–1195 ms`) |
| **Yetkisiz Cihaz Kayıt Girişimi** | Kullanılmış anahtar: `authkey already used` · Anahtarsız: `headscale auth reject` ile reddedildi |
| **Saldırı Yüzeyi Karşılaştırması** | Klasik düz VPN `14/14` → Sıfır Güven `5/14` (**`−%64`**) |

![Saldırı Yüzeyi Karşılaştırması](rapor/gorseller/grafik-saldiri-yuzeyi.png)

> **Temel Operasyonel Bulgu:** Paket filtresi yalnızca yeni TCP bağlantı isteklerini (`SYN`) süzdüğü için iki düğüm arasında başka bir port izni kaldığı sürece kaldırılan porttaki açık oturum kesilmez. Acil olay müdahalesinde şüpheli düğüm `headscale nodes delete` veya `expire` ile ağdan çıkarılmalıdır.

---

## Headscale ve NetBird Değerlendirmesi

| Ölçüt | Headscale (Uygulanan) | NetBird (Karşılaştırılan) |
|---|---|---|
| **Mimari** | Tek ikili süreç; resmi Tailscale istemcisi | Management, Signal ve Relay servisleri; özel istemci |
| **Politika** | `HuJSON` ACL/Grants — Policy-as-Code | Web arayüzü üzerinden grup ve kaynak bazlı kurallar |
| **Otomatik doğrulama** | Yerleşik deklaratif `tests` bloğu | Yerleşik deklaratif `tests` bloğu yok |
| **Yerleşik web paneli** | Yok (projede özel simülasyon geliştirildi) | Yerleşik kapsamlı yönetim paneli |
| **Cihaz sağlığı (posture)** | Yok | Mevcut |
| **Lisans** | BSD-3-Clause | İstemci BSD-3; sunucu AGPLv3 |

---

## Etkileşimli Simülasyon

- **Web Üzerinden (kurulum gerektirmez):** **[sirajmunir150-sudo.github.io/ag-ve-bilgi-guvenligi-final-proje](https://sirajmunir150-sudo.github.io/ag-ve-bilgi-guvenligi-final-proje/)**
- **Çevrimdışı Yerel Kullanım:** [`docs/index.html`](docs/index.html) veya [`panel/index.html`](panel/index.html) dosyasını herhangi bir tarayıcıda açın.
- **Canlı Laboratuvar Modu:** Linux üzerinde `python3 panel/server.py` çalıştırıldığında arayüz `http://127.0.0.1:8080` üzerinden gerçek Headscale/Tailscale/nftables laboratuvarına bağlanır.

Simülasyon; topoloji katmanlarını, kayıt ve yetkisiz cihaz protokol adımlarını, etkileşimli ACL erişim test aracını, 8 fazlı laboratuvar kayıtlarını, düğüm iptal zaman çizelgesini, klasik VPN ile Sıfır Güven saldırı karşılaştırmasını ve 9 adımlı sunum turunu içerir.

---

## Kurulum ve Yeniden Üretilebilirlik

Laboratuvar Linux kullanıcı ve ağ ad alanları (`unshare`) ile çalışır; **`root` yetkisi gerektirmez**.

```bash
# 1. Bağımlılıkların kurulumu (Headscale v0.29.8, Tailscale 1.106.6, nftables, wireguard-tools)
bash lab/kur.sh

# 2. Laboratuvarın başlatılması (8 izole ad alanı + klasik VPN karşılaştırma ortamı)
python3 lab/gecit.py up

# 3. Tüm deney senaryolarının çalıştırılması -> sonuclar/lab.json, lab-kaydi.txt
python3 lab/gecit.py test

# 4. Canlı simülasyon panelinin başlatılması (127.0.0.1:8080)
python3 panel/server.py

# 5. Tekil erişim doğrulaması ve kapatma
python3 lab/gecit.py probe admin db 5432
python3 lab/gecit.py down
```

### Çıktıların Yeniden Derlenmesi

```bash
python3 panel/build.py && cp panel/index.html docs/index.html   # Simülasyon ve GitHub Pages
python3 rapor/kapsamli_rapor.py                                  # Ana akademik rapor (python-docx)
python3 rapor/olustur.py                                         # Modüler 3 rapor
```

---

## Teknik Raporlar

- **Ana Teknik Rapor (Önerilen):** [`rapor/Proje_Raporu_Muhammad_Siraj_Munir.docx`](rapor/Proje_Raporu_Muhammad_Siraj_Munir.docx) — Arayüz ekran görüntüsü içermeyen, akademik biçimde hazırlanmış 10 bölümlü teknik rapor (Türkçe Özet / English Abstract, NIST SP 800-207 analizi, Headscale ve NetBird karşılaştırması, 8 teknik diyagram ve veri grafiği, tam 22 testlik ACL matrisi, `n=6` istatistikleri, STRIDE tehdit modeli, 4 VM kurulum rehberi ve kaynakça).
- **Modüler Raporlar:**
  - [`rapor/1_Tasarim_Ciktilari.docx`](rapor/1_Tasarim_Ciktilari.docx)
  - [`rapor/2_Laboratuvar_Raporu.docx`](rapor/2_Laboratuvar_Raporu.docx)
  - [`rapor/3_VPN_ve_Sifir_Guven_Karsilastirmasi.docx`](rapor/3_VPN_ve_Sifir_Guven_Karsilastirmasi.docx)

---

## Sınırlamalar ve Güvenlik Notları

- Deneyler tek bir Linux konak makinede ağ ad alanları ve `userspace-networking` modunda yürütülmüştür; SSH, HTTP ve PostgreSQL portları `lab/services.py` ile taklit edilmiştir. Dört ayrı sanal makineye (TUN modu) taşıma adımları ana raporun **Ek A** bölümündedir.
- Gerçek sunucularda `dugum.nft` uygulanmadan önce mesh üzerinden SSH erişimini doğrulayın ve `flush ruleset` satırını kaldırın.
- `panel/server.py` varsayılan olarak `127.0.0.1` üzerinde dinler; kimlik doğrulaması bulunmadığından paylaşılan ağlarda `0.0.0.0` ile çalıştırılmamalıdır.
- Depodaki tüm kayıt dosyalarında `hskey-*` anahtarları maskelenmiştir.

---

## Kaynaklar

1. S. Rose, O. Borchert, S. Mitchell, S. Connelly, *Zero Trust Architecture*, [NIST SP 800-207](https://csrc.nist.gov/pubs/sp/800/207/final), Ağustos 2020.
2. J. A. Donenfeld, *WireGuard: Next Generation Kernel Network Tunnel*, [NDSS 2017](https://www.wireguard.com/papers/wireguard.pdf).
3. J. Weil et al., *IANA-Reserved IPv4 Prefix for Shared Address Space*, [IETF RFC 6598](https://datatracker.ietf.org/doc/html/rfc6598), Nisan 2012.
4. Headscale `v0.29.8` Documentation, [*Policy*](https://raw.githubusercontent.com/juanfont/headscale/v0.29.8/docs/ref/policy.md) ve [*CHANGELOG*](https://raw.githubusercontent.com/juanfont/headscale/v0.29.8/CHANGELOG.md).
5. NetBird Documentation, [*Implementing Zero Trust with NetBird*](https://docs.netbird.io/use-cases/security/implement-zero-trust).
