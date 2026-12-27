#!/usr/bin/env bash
# Geçit laboratuvarı — bağımlılık kurulumu (root GEREKMEZ)
# Headscale + Tailscale istemcisi resmi sürümlerden indirilir.
# nft / wg sistemde yoksa Debian paketlerinden yerel klasöre açılır.
set -euo pipefail

HEADSCALE_VERSION="0.29.8"
TAILSCALE_VERSION="1.106.6"
DEPS="${GECIT_DEPS:-$HOME/.cache/gecit}"
ARCH="$(uname -m)"; [ "$ARCH" = "x86_64" ] && ARCH=amd64; [ "$ARCH" = "aarch64" ] && ARCH=arm64

mkdir -p "$DEPS/bin" "$DEPS/dl" "$DEPS/sysroot"

say() { printf '\033[1;33m▸\033[0m %s\n' "$*"; }

if ! "$DEPS/bin/headscale" version 2>/dev/null | grep -q "$HEADSCALE_VERSION"; then
  say "Headscale $HEADSCALE_VERSION indiriliyor…"
  curl -fsSL -o "$DEPS/bin/headscale" \
    "https://github.com/juanfont/headscale/releases/download/v${HEADSCALE_VERSION}/headscale_${HEADSCALE_VERSION}_linux_${ARCH}"
  chmod +x "$DEPS/bin/headscale"
fi

if ! "$DEPS/bin/tailscale" version 2>/dev/null | grep -q "$TAILSCALE_VERSION"; then
  say "Tailscale istemcisi $TAILSCALE_VERSION indiriliyor…"
  curl -fsSL -o "$DEPS/dl/tailscale.tgz" \
    "https://pkgs.tailscale.com/stable/tailscale_${TAILSCALE_VERSION}_${ARCH}.tgz"
  tar -xzf "$DEPS/dl/tailscale.tgz" -C "$DEPS/dl"
  cp "$DEPS/dl/tailscale_${TAILSCALE_VERSION}_${ARCH}/"{tailscale,tailscaled} "$DEPS/bin/"
fi

# nftables ve wireguard-tools: önce sisteme bak, yoksa Debian paketini aç
need_pkgs=()
command -v nft >/dev/null || [ -x /usr/sbin/nft ] || [ -x "$DEPS/sysroot/usr/sbin/nft" ] ||
  need_pkgs+=(nftables libnftables1 libnftnl11 libmnl0 libjansson4 libedit2 libxtables12 libgmp10 libbsd0 libmd0 libtinfo6)
command -v wg >/dev/null || [ -x "$DEPS/sysroot/usr/bin/wg" ] || need_pkgs+=(wireguard-tools)
for tool in unshare nsenter ip openssl python3 curl; do
  command -v "$tool" >/dev/null || { echo "Eksik araç: $tool  (Debian/Ubuntu: sudo apt install util-linux iproute2 openssl python3 curl)" >&2; exit 1; }
done
if ! unshare -Urn true 2>/dev/null; then
  echo "Kullanıcı ad alanı açılamıyor. Ubuntu 23.10+ için: sudo sysctl -w kernel.apparmor_restrict_unprivileged_userns=0" >&2
  exit 1
fi

if [ ${#need_pkgs[@]} -gt 0 ]; then
  say "Debian paketleri yerel klasöre açılıyor: ${need_pkgs[*]}"
  [ -f "$DEPS/dl/Packages" ] ||
    curl -fsSL "http://deb.debian.org/debian/dists/trixie/main/binary-${ARCH}/Packages.xz" | xz -dc > "$DEPS/dl/Packages"
  for p in "${need_pkgs[@]}"; do
    f=$(awk -v p="$p" 'BEGIN{RS="";FS="\n"} $1=="Package: "p {for(i=1;i<=NF;i++) if($i ~ /^Filename: /){sub(/^Filename: /,"",$i); print $i; exit}}' "$DEPS/dl/Packages")
    [ -n "$f" ] || { echo "Paket bulunamadı: $p" >&2; exit 1; }
    curl -fsSL -o "$DEPS/dl/$p.deb" "http://deb.debian.org/debian/$f"
    dpkg-deb -x "$DEPS/dl/$p.deb" "$DEPS/sysroot"
  done
fi

if [ -x "$DEPS/sysroot/usr/sbin/nft" ] && ! LD_LIBRARY_PATH="$DEPS/sysroot/usr/lib/$(uname -m)-linux-gnu" "$DEPS/sysroot/usr/sbin/nft" --version >/dev/null 2>&1; then
  echo "İndirilen nft bu dağıtımda çalışmadı. Şunu kurun: sudo apt install nftables wireguard-tools" >&2
  rm -rf "$DEPS/sysroot"; exit 1
fi
say "Hazır ✔  (bağımlılıklar: $DEPS)"
"$DEPS/bin/headscale" version | head -1
"$DEPS/bin/tailscale" version | head -1
