#!/usr/bin/env python3
"""Geçit · Sıfır Güven erişim laboratuvarı yöneticisi (root GEREKTİRMEZ).

Linux kullanıcı/ağ ad alanlarıyla gerçek, izole makineler kurar:
  control (Headscale) · admin-pc · web-srv · db-srv · yetkisiz cihaz
  + karşılaştırma için klasik WireGuard VPN geçidi ve iç ağ sunucuları.

Kullanım:
  python3 lab/gecit.py up                 laboratuvarı kur (arka planda çalışır)
  python3 lab/gecit.py status             düğümleri listele
  python3 lab/gecit.py test               tüm senaryoları çalıştır -> sonuclar/
  python3 lab/gecit.py probe admin db 5432 [--yol mesh|fiziksel|vpn]
  python3 lab/gecit.py remove admin       düğümü ağdan çıkar
  python3 lab/gecit.py join admin         yeni anahtarla yeniden ekle
  python3 lab/gecit.py down               laboratuvarı kapat
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import os
import platform
import re
import select
import shutil
import signal
import socket
import socketserver
import ssl
import subprocess
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parent
PROJECT = LAB_DIR.parent
DEPS = Path(os.environ.get("GECIT_DEPS", Path.home() / ".cache/gecit"))
STATE = Path(os.environ.get("GECIT_STATE", "/tmp/gecit-lab"))
CTL = STATE / "ctl.sock"
RESULTS = PROJECT / "sonuclar"

HS = str(DEPS / "bin/headscale")
TS = str(DEPS / "bin/tailscale")
TSD = str(DEPS / "bin/tailscaled")
SYSROOT = DEPS / "sysroot"
NFT = shutil.which("nft") or ("/usr/sbin/nft" if Path("/usr/sbin/nft").exists() else str(SYSROOT / "usr/sbin/nft"))
WG = shutil.which("wg") or str(SYSROOT / "usr/bin/wg")

CONTROL_URL = "https://10.10.0.10"

MACHINES = {
    "control": {"host": "headscale", "ip": "10.10.0.10", "role": "Kontrol düzlemi (Headscale)"},
    "admin": {"host": "admin-pc", "ip": "10.10.0.11", "ports": [22], "user": "ayse", "tags": [],
              "role": "Yönetici dizüstü bilgisayarı"},
    "web": {"host": "web-srv", "ip": "10.10.0.12", "ports": [22, 80, 443, 9100], "tags": ["tag:web"],
            "role": "Web sunucusu"},
    "db": {"host": "db-srv", "ip": "10.10.0.13", "ports": [22, 5432, 9100], "tags": ["tag:db"],
           "role": "Veritabanı sunucusu"},
    "rogue": {"host": "bilinmeyen-cihaz", "ip": "10.10.0.66", "role": "Yetkisiz cihaz"},
    "vpngw": {"host": "vpn-gw", "ip": "10.10.0.20", "lan": "192.168.50.1", "role": "Klasik VPN geçidi"},
    "lweb": {"host": "klasik-web", "lan": "192.168.50.12", "ports": [22, 80, 443, 9100], "role": "İç ağ web"},
    "ldb": {"host": "klasik-db", "lan": "192.168.50.13", "ports": [22, 5432, 9100], "role": "İç ağ veritabanı"},
}
MESH = ["admin", "web", "db"]

PROBE_SNIPPET = (
    "import socket,sys\n"
    "s=socket.socket();s.settimeout(float(sys.argv[3]))\n"
    "s.connect((sys.argv[1],int(sys.argv[2])));print(s.recv(120).decode().strip())\n"
)


# ───────────────────────── yardımcılar ─────────────────────────

def base_env() -> dict:
    env = os.environ.copy()
    arch = platform.machine()
    triplet = f"{arch}-linux-gnu" if arch in ("x86_64", "aarch64") else "x86_64-linux-gnu"
    libs = [str(SYSROOT / f"usr/lib/{triplet}"), str(SYSROOT / f"lib/{triplet}")]
    env["LD_LIBRARY_PATH"] = ":".join(libs + [env.get("LD_LIBRARY_PATH", "")]).strip(":")
    return env


def parse_hujson(text: str):
    """Yorum ve sondaki virgülleri temizleyerek HuJSON okur."""
    out, i, n, in_str = [], 0, len(text), False
    while i < n:
        c = text[i]
        if in_str:
            out.append(c)
            if c == "\\":
                out.append(text[i + 1])
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
            out.append(c)
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
            continue
        elif text.startswith("/*", i):
            i = text.index("*/", i) + 2
            continue
        else:
            out.append(c)
        i += 1
    cleaned = re.sub(r",(\s*[}\]])", r"\1", "".join(out))
    return json.loads(cleaned)


def selector_matches(sel: str, node: str, policy: dict) -> bool:
    m = MACHINES[node]
    if sel == "*":
        return True
    if sel.startswith("tag:"):
        return sel in m.get("tags", [])
    if sel.startswith("group:"):
        return any(selector_matches(x, node, policy) for x in policy.get("groups", {}).get(sel, []))
    if sel.endswith("@"):
        return not m.get("tags") and m.get("user") == sel[:-1]
    return sel in (m.get("ip"), m.get("host"))


def port_matches(spec: str, port: int) -> bool:
    for part in spec.split(","):
        if part == "*":
            return True
        lo, _, hi = part.partition("-")
        if int(lo) <= port <= int(hi or lo):
            return True
    return False


def evaluate(policy: dict, src: str, dst: str, port: int, proto: str = "tcp") -> int | None:
    """Politikayı Headscale ile aynı mantıkla değerlendirir. Eşleşen kural indeksini döner.

    Not: Tailscale/Headscale paket filtresi, kaynağın hedefte herhangi bir porta
    izni varsa ICMP (ping) paketlerine de izin verir (örtük ICMP).
    """
    rules = policy.get("acls", [])

    def matching(rule):
        if not any(selector_matches(s, src, policy) for s in rule["src"]):
            return None
        return [d.rpartition(":") for d in rule["dst"] if selector_matches(d.rpartition(":")[0], dst, policy)]

    for idx, rule in enumerate(rules):
        if rule.get("proto") and rule["proto"] != proto:
            continue
        if any(proto == "icmp" or port_matches(ports, port) for _, _, ports in matching(rule) or []):
            return idx
    if proto == "icmp":
        for idx, rule in enumerate(rules):
            if matching(rule):
                return idx
    return None


def read_first_line(fd: int, timeout: float) -> str:
    buf, end = b"", time.monotonic() + timeout
    while b"\n" not in buf:
        left = end - time.monotonic()
        if left <= 0:
            break
        r, _, _ = select.select([fd], [], [], left)
        if not r:
            break
        chunk = os.read(fd, 256)
        if not chunk:
            break
        buf += chunk
    return buf.split(b"\n")[0].decode(errors="replace")


# ───────────────────────── süpervizör ─────────────────────────

class Lab:
    def __init__(self) -> None:
        self.procs: dict[str, subprocess.Popen] = {}
        self.lock = threading.RLock()
        self.events: list[dict] = []
        self.transcript: list[dict] = []
        self.policy_text = (LAB_DIR / "policy.hujson").read_text(encoding="utf-8")
        self.policy = parse_hujson(self.policy_text)
        self.disabled: set[int] = set()
        self.keys: dict[str, str] = {}
        self.phase = "kurulum"

    # —— süreç yardımcıları ——
    def run(self, args, ns=None, check=True, timeout=60, env_extra=None, input_text=None):
        if ns:
            args = ["nsenter", f"--net=/run/netns/gc-{ns}", "--", *args]
        env = base_env()
        env.update(env_extra or {})
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout, env=env, input=input_text)
        if check and r.returncode != 0:
            raise RuntimeError(f"{' '.join(args)} -> {r.returncode}: {(r.stderr or r.stdout).strip()}")
        return r

    def spawn(self, name, args, ns=None, env_extra=None):
        if ns:
            args = ["nsenter", f"--net=/run/netns/gc-{ns}", "--", *args]
        env = base_env()
        env.update(env_extra or {})
        log = open(STATE / f"{name}.log", "ab")
        self.procs[name] = subprocess.Popen(args, stdout=log, stderr=log, stdin=subprocess.DEVNULL, env=env)

    def kill(self, name):
        p = self.procs.pop(name, None)
        if p:
            p.terminate()
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()

    def hs(self, *args, check=True):
        return self.run([HS, "-c", str(STATE / "headscale.yaml"), *args], check=check)

    def ts_sock(self, m):
        return str(STATE / f"ts-{m}.sock")

    def ts(self, m, *args, check=True, timeout=60):
        return self.run([TS, f"--socket={self.ts_sock(m)}", *args], check=check, timeout=timeout)

    def log_event(self, kind, text):
        self.events.append({"t": time.time(), "kind": kind, "text": text})
        del self.events[:-200]
        print(f"[{dt.datetime.now():%H:%M:%S}] {kind}: {text}", flush=True)

    def note(self, cmd, output="", status="ok"):
        """Gerçek çıktıları laboratuvar kaydına ekler (anahtarlar maskelenir)."""
        mask = lambda s: re.sub(r"(hskey-(?:auth-|authreq-)?[A-Za-z0-9_-]{8})[A-Za-z0-9_-]+\**", r"\1…••••", s)
        output = re.sub(r"\x1b\[[0-9;]*m", "", output)
        output = mask(output).replace(str(STATE) + "/", "").strip()
        self.transcript.append({"phase": self.phase, "cmd": mask(cmd), "output": output, "status": status})

    # —— ağ altyapısı ——
    def build_network(self):
        self.run(["mount", "-t", "tmpfs", "tmpfs", "/run"])
        os.makedirs("/run/netns", exist_ok=True)
        self.run(["ip", "link", "set", "lo", "up"])
        for br in ("br-wan", "br-lan"):
            self.run(["ip", "link", "add", br, "type", "bridge"])
            self.run(["ip", "link", "set", br, "up"])
        self.run(["ip", "addr", "add", "10.10.0.1/24", "dev", "br-wan"])
        for key, m in MACHINES.items():
            self.run(["ip", "netns", "add", f"gc-{key}"])
            self.run(["ip", "link", "set", "lo", "up"], ns=key)
            if "ip" in m:
                self.run(["ip", "link", "add", f"w-{key}", "type", "veth", "peer", "name", "eth0", "netns", f"gc-{key}"])
                self.run(["ip", "link", "set", f"w-{key}", "master", "br-wan", "up"])
                self.run(["ip", "addr", "add", f"{m['ip']}/24", "dev", "eth0"], ns=key)
                self.run(["ip", "link", "set", "eth0", "up"], ns=key)
                self.run(["ip", "route", "add", "default", "via", "10.10.0.1"], ns=key)
            if "lan" in m:
                ifname = "lan0" if key == "vpngw" else "eth0"
                self.run(["ip", "link", "add", f"l-{key}", "type", "veth", "peer", "name", ifname, "netns", f"gc-{key}"])
                self.run(["ip", "link", "set", f"l-{key}", "master", "br-lan", "up"])
                self.run(["ip", "addr", "add", f"{m['lan']}/24", "dev", ifname], ns=key)
                self.run(["ip", "link", "set", ifname, "up"], ns=key)
                if key != "vpngw":
                    self.run(["ip", "route", "add", "default", "via", "192.168.50.1"], ns=key)

    def start_services(self):
        for key, m in MACHINES.items():
            if m.get("ports"):
                self.spawn(f"svc-{key}", [sys.executable, str(LAB_DIR / "services.py"), m["host"],
                                          ",".join(map(str, m["ports"]))], ns=key)

    def apply_firewall(self, m):
        rules = "kontrol.nft" if m == "control" else "dugum.nft"
        self.run([NFT, "-f", str(LAB_DIR / "firewall" / rules)], ns=m)

    def setup_classic_vpn(self):
        """Karşılaştırma: tek geçit + düz iç ağ (klasik uzaktan erişim VPN'i)."""
        keys = {}
        for who in ("gw", "client"):
            priv = self.run([WG, "genkey"]).stdout.strip()
            pub = self.run([WG, "pubkey"], input_text=priv + "\n").stdout.strip()
            path = STATE / f"wg-{who}.key"
            path.write_text(priv + "\n")
            path.chmod(0o600)
            keys[who] = (str(path), pub)
        self.run(["sh", "-c", "echo 1 > /proc/sys/net/ipv4/ip_forward"], ns="vpngw")
        self.run(["ip", "link", "add", "wg0", "type", "wireguard"], ns="vpngw")
        self.run([WG, "set", "wg0", "private-key", keys["gw"][0], "listen-port", "51820",
                  "peer", keys["client"][1], "allowed-ips", "10.99.0.2/32"], ns="vpngw")
        self.run(["ip", "addr", "add", "10.99.0.1/24", "dev", "wg0"], ns="vpngw")
        self.run(["ip", "link", "set", "wg0", "up"], ns="vpngw")
        self.run(["ip", "link", "add", "wg0", "type", "wireguard"], ns="admin")
        self.run([WG, "set", "wg0", "private-key", keys["client"][0], "peer", keys["gw"][1],
                  "endpoint", "10.10.0.20:51820", "allowed-ips", "192.168.50.0/24,10.99.0.0/24"], ns="admin")
        self.run(["ip", "addr", "add", "10.99.0.2/32", "dev", "wg0"], ns="admin")
        self.run(["ip", "link", "set", "wg0", "up"], ns="admin")
        self.run(["ip", "route", "add", "192.168.50.0/24", "dev", "wg0"], ns="admin")

    def make_certs(self):
        s = str(STATE)
        ec = ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes"]
        self.run(["openssl", "req", "-x509", *ec, "-days", "365", "-keyout", f"{s}/ca.key",
                  "-out", f"{s}/ca.crt", "-subj", "/CN=Gecit Lab CA",
                  "-addext", "keyUsage=critical,keyCertSign,cRLSign"])
        self.run(["openssl", "req", *ec, "-keyout", f"{s}/tls.key", "-out", f"{s}/tls.csr", "-subj", "/CN=10.10.0.10"])
        (STATE / "ext.cnf").write_text("subjectAltName=IP:10.10.0.10,DNS:headscale.gecit.lab\n"
                                        "basicConstraints=CA:FALSE\nkeyUsage=critical,digitalSignature\n"
                                        "extendedKeyUsage=serverAuth\nauthorityKeyIdentifier=keyid\n")
        self.run(["openssl", "x509", "-req", "-in", f"{s}/tls.csr", "-CA", f"{s}/ca.crt", "-CAkey", f"{s}/ca.key",
                  "-CAcreateserial", "-out", f"{s}/tls.crt", "-days", "365", "-extfile", f"{s}/ext.cnf"])

    # —— Headscale & düğümler ——
    def start_headscale(self):
        cfg = (LAB_DIR / "headscale.yaml").read_text(encoding="utf-8").replace("__STATE__", str(STATE))
        (STATE / "headscale.yaml").write_text(cfg, encoding="utf-8")
        self.spawn("headscale", [HS, "serve", "-c", str(STATE / "headscale.yaml")], ns="control")
        ctx = ssl.create_default_context(cafile=str(STATE / "ca.crt"))
        for _ in range(100):
            try:
                with urllib.request.urlopen(f"{CONTROL_URL}/health", context=ctx, timeout=1) as r:
                    self.note("curl --cacert ca.crt https://10.10.0.10/health", r.read().decode())
                    return
            except Exception:
                time.sleep(0.2)
        raise RuntimeError("Headscale başlamadı; headscale.log dosyasına bakın")

    def user_id(self, name):
        users = json.loads(self.hs("users", "list", "-o", "json").stdout) or []
        for u in users:
            if u.get("name") == name:
                return int(u["id"])
        self.hs("users", "create", name)
        return self.user_id(name)

    def preauth(self, m, note=True):
        info = MACHINES[m]
        args = ["preauthkeys", "create", "--expiration", "1h"]
        if info.get("tags"):
            args += ["--tags", ",".join(info["tags"])]
        else:
            args += ["--user", str(self.user_id(info["user"]))]
        out = self.hs(*args, "-o", "json").stdout
        key = json.loads(out)["key"]
        if note:
            self.note("headscale " + " ".join(args), key)
        self.keys[m] = key
        return key

    def start_tailscaled(self, m):
        statedir = STATE / f"ts-{m}"
        statedir.mkdir(exist_ok=True)
        self.spawn(f"tsd-{m}", [TSD, "--tun=userspace-networking", f"--statedir={statedir}",
                                f"--socket={self.ts_sock(m)}", "--port=41641", "--no-logs-no-support"],
                   ns=m, env_extra={"SSL_CERT_FILE": str(STATE / "ca.crt"), "TS_NO_LOGS_NO_SUPPORT": "true"})
        for _ in range(100):
            if os.path.exists(self.ts_sock(m)) and self.ts(m, "version", "--daemon", check=False).returncode == 0:
                return
            time.sleep(0.1)
        raise RuntimeError(f"tailscaled ({m}) başlamadı")

    def enroll(self, m, note=True):
        key = self.preauth(m, note=note)
        self.start_tailscaled(m)
        args = ["up", f"--login-server={CONTROL_URL}", f"--auth-key={key}",
                f"--hostname={MACHINES[m]['host']}", "--accept-dns=false", "--timeout=40s"]
        r = self.ts(m, *args, check=False)
        if note:
            self.note(f"[{MACHINES[m]['host']}] tailscale " + " ".join(args[:-1]),
                      (r.stdout + r.stderr) or "✔ kayıt başarılı", "ok" if r.returncode == 0 else "err")
        if r.returncode != 0:
            raise RuntimeError(f"{m} katılamadı: {(r.stderr or r.stdout).strip()}")

    def nodes_raw(self) -> list[dict]:
        return json.loads(self.hs("nodes", "list", "-o", "json").stdout or "[]") or []

    def nodes_table(self) -> str:
        rows = [f"{'ID':<3} {'AD':<9} {'SAHİP / ETİKET':<15} {'IPv4':<11} {'IPv6':<19} BAĞLANTI"]
        for n in sorted(self.nodes_raw(), key=lambda x: int(x["id"])):
            owner = ",".join(n.get("tags") or []) or f"{(n.get('user') or {}).get('name', '-')}@"
            ips = n.get("ip_addresses", ["-", "-"])
            rows.append(f"{n['id']:<3} {n.get('given_name', n.get('name')):<9} {owner:<15} {ips[0]:<11} "
                        f"{ips[-1]:<19} {'online' if n.get('online') else 'offline'}")
        return "\n".join(rows)

    def preauth_table(self) -> str:
        """`headscale preauthkeys list` çıktısının dar özeti (anahtarları Headscale maskeler)."""
        rows = [f"{'ID':<3} {'ANAHTAR (ön ek)':<28} {'TEKRAR':<7} {'KULLANILDI':<11} {'SON GEÇERLİLİK (UTC)':<21} SAHİP / ETİKET"]
        for k in json.loads(self.hs("preauthkeys", "list", "-o", "json").stdout or "[]") or []:
            exp = dt.datetime.fromtimestamp(k["expiration"]["seconds"], dt.timezone.utc)
            owner = ",".join(k.get("acl_tags") or []) or (k.get("user") or {}).get("name", "-")
            rows.append(f"{k['id']:<3} {k['key']:<28} {'evet' if k.get('reusable') else 'hayır':<7} "
                        f"{'evet' if k.get('used') else 'hayır':<11} {exp:%Y-%m-%d %H:%M:%S}   {owner}")
        return "\n".join(rows)

    def public_keys(self, m) -> str:
        n = self.node_record(m) or {}
        short = lambda v: (v[:28] + "…") if v else v
        pak = n.get("pre_auth_key") or {}
        return json.dumps({
            "given_name": n.get("given_name"),
            "machine_key": short(n.get("machine_key")),
            "node_key": short(n.get("node_key")),
            "disco_key": short(n.get("disco_key")),
            "ip_addresses": n.get("ip_addresses"),
            "tags": n.get("tags"),
            "pre_auth_key": {"id": pak.get("id"), "used": pak.get("used")},
        }, indent=2, ensure_ascii=False)

    def register_log(self, ip) -> str:
        text = re.sub(r"\x1b\[[0-9;]*m", "", (STATE / "headscale.log").read_text(errors="replace"))
        hits = [ln for ln in text.splitlines() if "/machine/register" in ln and f"remote={ip}:" in ln]
        return re.sub(r"\s(bytes|elapsed|proto)=\S+", "", hits[0]) if hits else ""

    def record_identity(self):
        """Kimlik doğrulama akışında gösterilen gerçek çıktılar."""
        web = MACHINES["web"]
        self.note("grep /machine/register headscale.log   # web-srv'nin kayıt isteği", self.register_log(web["ip"]))
        self.note("headscale preauthkeys list   # özet sütunlar", self.preauth_table())
        self.note("headscale nodes list -o json   # web-srv: sunucuda tutulan AÇIK anahtarlar", self.public_keys("web"))
        self.note("[admin-pc] tailscale status", self.ts("admin", "status", check=False).stdout)
        self.note("[web-srv] tailscale ping db-srv",
                  self.ts("web", "ping", "--c=3", "--timeout=5s", "db-srv", check=False, timeout=30).stdout)
        self.note("[web-srv] tailscale status", self.ts("web", "status", check=False).stdout)

    def node_record(self, m):
        host = MACHINES[m]["host"]
        for n in self.nodes_raw():
            if n.get("given_name") == host or n.get("name") == host:
                return n
        return None

    def node_ip(self, m):
        n = self.node_record(m)
        return n["ip_addresses"][0] if n else None

    def wait_mesh(self, timeout=30):
        """Her mesh düğümü diğerlerini netmap'te görene kadar bekle."""
        end = time.time() + timeout
        while time.time() < end:
            ok = True
            for m in MESH:
                if not self.node_record(m):
                    continue
                st = json.loads(self.ts(m, "status", "--json").stdout)
                if st.get("BackendState") != "Running":
                    ok = False
            if ok:
                return
            time.sleep(0.3)

    def policy_for(self, disabled: set[int]):
        """Kapatılan kurallar hariç politika."""
        pol = copy.deepcopy(self.policy)
        pol["acls"] = [r for i, r in enumerate(pol["acls"]) if i not in disabled]
        return self.fit_tests(pol)

    def fit_tests(self, pol):
        """'deny' testleri (güvenlik değişmezleri) daima korunur; yalnızca artık
        izin verilmeyen 'accept' iddiaları çıkarılır."""
        tests = []
        for t in self.policy.get("tests", []):
            src = next((m for m in MESH if selector_matches(t["src"], m, pol)), None)
            kept = []
            for d in t.get("accept", []):
                sel, _, port = d.rpartition(":")
                dst = next((m for m in MESH if selector_matches(sel, m, pol)), None)
                if src and dst and evaluate(pol, src, dst, int(port), t.get("proto", "tcp")) is not None:
                    kept.append(d)
            t2 = {k: v for k, v in t.items() if k != "accept"}
            if kept:
                t2["accept"] = kept
            if t2.get("accept") or t2.get("deny"):
                tests.append(t2)
        pol["tests"] = tests
        return pol

    def set_policy(self, policy_obj=None, text=None, name="policy.json"):
        path = STATE / name
        path.write_text(text if text is not None else json.dumps(policy_obj, indent=2, ensure_ascii=False),
                        encoding="utf-8")
        return self.hs("policy", "set", "-f", str(path), check=False)

    def up(self):
        STATE.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        self.log_event("kurulum", "sanal ağ kuruluyor (bridge, veth, ad alanları)")
        self.build_network()
        self.start_services()
        for m in ["control", *MESH]:
            self.apply_firewall(m)
        self.note("nft -f firewall/kontrol.nft   # kontrol sunucusu",
                  self.run([NFT, "list", "ruleset"], ns="control").stdout)
        self.note("nft -f firewall/dugum.nft      # admin-pc, web-srv, db-srv",
                  self.run([NFT, "list", "ruleset"], ns="db").stdout)
        self.setup_classic_vpn()
        self.make_certs()
        self.log_event("kurulum", "Headscale başlatılıyor")
        self.start_headscale()
        self.note("headscale version", self.hs("version").stdout)
        self.user_id("ayse")
        self.note("headscale users create ayse", self.hs("users", "list").stdout)
        r = self.set_policy(text='{"acls": []}', name="deny-all.json")
        self.note("headscale policy set -f deny-all.json   # önce her şeyi reddet", r.stdout or r.stderr)
        for m in MESH:
            self.log_event("kayıt", f"{MACHINES[m]['host']} ağa katılıyor")
            self.enroll(m)
        self.wait_mesh()
        r = self.set_policy(text=self.policy_text, name="policy.hujson")
        self.note("headscale policy set -f policy.hujson   # tests bloğu otomatik doğrulanır",
                  (r.stdout + r.stderr) or "Policy updated.", "ok" if r.returncode == 0 else "err")
        if r.returncode != 0:
            raise RuntimeError(f"Politika uygulanamadı: {r.stderr}")
        time.sleep(1.5)
        self.note("headscale nodes list   # özet sütunlar", self.nodes_table())
        self.record_identity()
        self.log_event("hazır", f"laboratuvar {time.time() - t0:.1f} sn'de kuruldu")

    # —— ölçümler ——
    def probe_mesh(self, src, dst_ip, port, proto="tcp", timeout=2.0):
        t0 = time.monotonic()
        if proto == "icmp":
            r = self.ts(src, "ping", "--icmp", "--c=1", f"--timeout={int(timeout)}s", dst_ip, check=False,
                        timeout=timeout + 8)
            ok = r.returncode == 0 and "pong" in r.stdout
            m = re.search(r" in ([0-9.]+)(ms|s)\b", r.stdout)
            ms = round(float(m.group(1)) * (1 if m.group(2) == "ms" else 1000), 1) if m and ok else None
            return {"ok": ok, "ms": ms, "detail": r.stdout.strip()}
        p = subprocess.Popen([TS, f"--socket={self.ts_sock(src)}", "nc", dst_ip, str(port)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=base_env())
        line = read_first_line(p.stdout.fileno(), timeout)
        ms = (time.monotonic() - t0) * 1000
        p.kill()
        p.wait()
        ok = line.startswith("GECIT")
        return {"ok": ok, "ms": round(ms) if ok else None, "detail": line if ok else "zaman aşımı (paket düşürüldü)"}

    def probe_ip(self, src_ns, ip, port, timeout=1.2):
        r = self.run([sys.executable, "-c", PROBE_SNIPPET, ip, str(port), str(timeout)], ns=src_ns, check=False)
        ok = r.stdout.startswith("GECIT")
        detail = r.stdout.strip() if ok else (r.stderr.strip().splitlines() or ["zaman aşımı"])[-1]
        return {"ok": ok, "detail": detail}

    def probe(self, src, dst, port, proto="tcp", path="mesh"):
        if path == "mesh":
            ip = self.node_ip(dst)
            if not ip:
                return {"ok": False, "detail": f"{MACHINES[dst]['host']} ağda kayıtlı değil", "ip": None}
            res = self.probe_mesh(src, ip, port, proto)
        elif path == "fiziksel":
            ip = MACHINES[dst]["ip"]
            if proto == "icmp":
                r = self.run(["ping", "-c1", "-W1", ip], ns=src, check=False)
                res = {"ok": r.returncode == 0, "detail": "yanıt geldi" if r.returncode == 0 else "zaman aşımı"}
            else:
                res = self.probe_ip(src, ip, port)
        else:  # vpn
            ip = MACHINES["l" + dst]["lan"] if dst in ("web", "db") else None
            if not ip:
                return {"ok": False, "detail": "klasik VPN'de yalnızca iç sunucular hedeflenir", "ip": None}
            res = self.probe_ip(src if src == "admin" else "l" + src, ip, port)
        res["ip"] = ip
        return res

    def stream(self, src, ip, port):
        p = subprocess.Popen([TS, f"--socket={self.ts_sock(src)}", "nc", ip, str(port)],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=base_env())
        p.stdin.write(b"STREAM\n")
        p.stdin.flush()
        ticks: list[float] = []

        def reader():
            for line in iter(p.stdout.readline, b""):
                if line.startswith(b"tick"):
                    ticks.append(time.monotonic())

        threading.Thread(target=reader, daemon=True).start()
        return p, ticks

    # —— yönetim işlemleri ——
    def remove(self, m):
        n = self.node_record(m)
        if not n:
            return {"ok": False, "error": "düğüm zaten ağda değil"}
        r = self.hs("nodes", "delete", "-i", str(n["id"]), "--force")
        self.log_event("iptal", f"{MACHINES[m]['host']} ağdan çıkarıldı")
        return {"ok": True, "output": r.stdout.strip()}

    def join(self, m, note=False):
        if self.node_record(m):
            return {"ok": False, "error": "düğüm zaten ağda"}
        self.ts(m, "logout", check=False, timeout=20)
        self.kill(f"tsd-{m}")
        shutil.rmtree(STATE / f"ts-{m}", ignore_errors=True)
        self.enroll(m, note=note)
        self.wait_mesh()
        time.sleep(1.0)
        self.log_event("kayıt", f"{MACHINES[m]['host']} yeni anahtarla yeniden katıldı")
        return {"ok": True}

    def status(self):
        records = {n.get("given_name"): n for n in self.nodes_raw()}
        nodes = []
        for key in MESH:
            info = MACHINES[key]
            n = records.get(info["host"])
            state = None
            try:
                state = json.loads(self.ts(key, "status", "--json", timeout=10).stdout).get("BackendState")
            except Exception:
                pass
            nodes.append({
                "key": key, "host": info["host"], "role": info["role"], "underlay": info["ip"],
                "ports": info["ports"], "tags": info.get("tags", []), "user": info.get("user"),
                "registered": bool(n), "online": bool(n and n.get("online")),
                "id": n.get("id") if n else None,
                "ipv4": n["ip_addresses"][0] if n else None,
                "ipv6": n["ip_addresses"][1] if n and len(n["ip_addresses"]) > 1 else None,
                "expiry": n.get("expiry") if n else None,
                "client": state,
            })
        return {"nodes": nodes, "disabled": sorted(self.disabled), "events": self.events[-40:]}

    def apply_rules(self, disabled):
        self.disabled = set(disabled)
        r = self.set_policy(self.policy_for(self.disabled), name="policy-live.json")
        ok = r.returncode == 0
        self.log_event("politika", f"{len(self.policy['acls']) - len(self.disabled)} kural yüklendi" if ok
                       else "politika reddedildi")
        return {"ok": ok, "error": None if ok else r.stderr.strip()}

    def try_bad_policy(self):
        bad = copy.deepcopy(self.policy)
        bad["acls"].append({"action": "accept", "src": ["*"], "dst": ["*:*"]})
        r = self.set_policy(bad, name="hatali-politika.json")
        self.log_event("politika", "hatalı politika testlere takıldı" if r.returncode else "hatalı politika KABUL EDİLDİ")
        return {"rejected": r.returncode != 0, "error": (r.stderr or r.stdout).strip()}

    def measure_change(self, policy_obj, ip, port, name):
        """Politika değişince yeni bağlantıların ne zaman reddedildiğini ve açık
        TCP oturumunun sürüp sürmediğini ölçer (admin-pc → web-srv)."""
        stream, ticks = self.stream("admin", ip, port)
        time.sleep(1.2)
        probes: list[tuple[float, bool]] = []
        stop = threading.Event()

        def fire():
            start = time.monotonic()
            probes.append((start, self.probe_mesh("admin", ip, port, timeout=1.0)["ok"]))

        def poller():
            while not stop.is_set():
                threading.Thread(target=fire, daemon=True).start()
                time.sleep(0.1)

        th = threading.Thread(target=poller, daemon=True)
        th.start()
        time.sleep(0.5)
        t_change = time.monotonic()
        r = self.set_policy(policy_obj, name=name)
        time.sleep(3.0)
        stop.set()
        th.join()
        time.sleep(1.2)
        after = sorted((t, ok) for t, ok in probes if t >= t_change)
        first_deny = next((t for i, (t, ok) in enumerate(after) if not ok and not any(o for _, o in after[i:])), None)
        survived = bool(ticks) and time.monotonic() - ticks[-1] < 1.0
        stream.kill()
        return {"uygulandi": r.returncode == 0, "acik_oturum_surdu": survived,
                "yayilim_ms": round((first_deny - t_change) * 1000) if first_deny else None}

    @staticmethod
    def res_ip(res, key):
        return next(n["ipv4"] for n in res["nodes_baslangic"] if n["key"] == key)

    # —— tam test senaryosu ——
    def full_test(self):
        with self.lock:
            return self._full_test()

    def _full_test(self):
        self.transcript = [t for t in self.transcript if t["phase"] == "kurulum"]
        if self.disabled:
            self.apply_rules([])
        for m in MESH:
            if not self.node_record(m):
                self.join(m)
        res = {"meta": {
            "tarih": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "headscale": self.hs("version").stdout.split()[2],
            "tailscale": self.run([TS, "version"]).stdout.split()[0],
            "kernel": os.uname().release,
        }}
        pool = ThreadPoolExecutor(max_workers=8)
        res["nodes_baslangic"] = self.status()["nodes"]

        # 1) Firewall öncesi/sonrası: fiziksel ağdaki yetkisiz cihaz
        self.phase = "firewall"
        self.log_event("test", "fiziksel ağ taraması (firewall öncesi/sonrası)")
        targets = [(d, p) for d in ("web", "db") for p in MACHINES[d]["ports"]]
        underlay = {}
        for label in ("once", "sonra"):
            for d in ("web", "db"):
                if label == "once":
                    self.run([NFT, "flush", "ruleset"], ns=d)
                else:
                    self.apply_firewall(d)
            rows = list(pool.map(lambda t: {"dst": t[0], "port": t[1], **self.probe("rogue", *t, path="fiziksel")}, targets))
            underlay[label] = rows
            title = "firewall KAPALI" if label == "once" else "firewall AÇIK"
            self.note(f"[bilinmeyen-cihaz] fiziksel ağ taraması — {title}", "\n".join(
                f"{MACHINES[r['dst']]['ip']}:{r['port']:<5} {'AÇIK   ' if r['ok'] else 'KAPALI '} {r['detail']}" for r in rows),
                "err" if label == "once" else "ok")
        res["underlay"] = underlay

        # 2) Mesh ACL matrisi
        self.phase = "acl"
        self.log_event("test", "ACL izin/red matrisi (mesh)")
        cases = [(s, d, p, "tcp") for s in MESH for d in MESH if s != d for p in MACHINES[d]["ports"]]
        cases += [(s, d, 0, "icmp") for s in MESH for d in MESH if s != d]

        def one(c):
            s, d, p, proto = c
            rule = evaluate(self.policy, s, d, p, proto)
            r = self.probe(s, d, p, proto)
            return {"src": s, "dst": d, "port": p, "proto": proto, "expected": rule is not None,
                    "rule": None if rule is None else rule + 1, "ok": r["ok"], "ms": r.get("ms")}

        res["mesh"] = list(pool.map(one, cases))
        for s in MESH:
            lines = []
            for r in [r for r in res["mesh"] if r["src"] == s]:
                tgt = f"{MACHINES[r['dst']]['host']}:{r['port']}" if r["proto"] == "tcp" else f"{MACHINES[r['dst']]['host']} (ping)"
                verdict = "İZİN ✔" if r["ok"] else "RED ✘ "
                why = f"K{r['rule']}" if r["rule"] else "varsayılan red"
                if r["proto"] == "icmp" and r["rule"]:
                    why += ", örtük ICMP"
                lines.append(f"{tgt:<24} {verdict}  ({why})")
            self.note(f"[{MACHINES[s]['host']}] tailscale nc <hedef> <port>   # ACL testleri", "\n".join(lines))
        mismatches = [r for r in res["mesh"] if r["ok"] != r["expected"]]
        res["mesh_uyumsuz"] = len(mismatches)

        # 3) Klasik VPN matrisi
        self.phase = "vpn"
        self.log_event("test", "klasik VPN (WireGuard geçidi) matrisi")
        vcases = [(s, d, p) for s, ds in (("admin", ("web", "db")), ("web", ("db",)), ("db", ("web",)))
                  for d in ds for p in MACHINES["l" + d]["ports"]]
        res["vpn"] = list(pool.map(lambda c: {"src": c[0], "dst": c[1], "port": c[2],
                                              "ok": self.probe(*c, path="vpn")["ok"]}, vcases))
        show = self.run([WG, "show"], ns="vpngw").stdout
        show = re.sub(r"(private key: ).*", r"\1(gizli)", show)
        self.note("[vpn-gw] wg show   # klasik VPN geçidi", show)
        self.note("[admin-pc] WireGuard VPN üzerinden iç ağ taraması", "\n".join(
            f"{MACHINES['l' + r['dst']]['lan']}:{r['port']:<5} {'ERİŞİLDİ' if r['ok'] else 'kapalı'}"
            for r in res["vpn"] if r["src"] == "admin"), "err")

        # 4) Politika testleri: hatalı politika reddedilmeli
        self.phase = "politika"
        bad = self.try_bad_policy()
        res["hatali_politika"] = bad
        self.note('headscale policy set -f hatali.hujson   # ek kural: {"src":["*"],"dst":["*:*"]}',
                  bad["error"], "ok" if bad["rejected"] else "err")

        # 5) Politika değişikliğinin yayılma süresi + açık oturum davranışı
        self.log_event("test", "politika değişikliği yayılımı")
        web_ip = self.node_ip("web")
        partial = copy.deepcopy(self.policy)
        partial["acls"][0]["dst"] = ["tag:web:22,443"]
        a = self.measure_change(self.fit_tests(partial), web_ip, 80, "k1-port80-kapali.json")
        self.set_policy(text=self.policy_text, name="policy.hujson")
        time.sleep(1.5)
        b = self.measure_change(self.policy_for({0}), web_ip, 80, "k1-kapali.json")
        b["admin_gorunur"] = "admin-pc" in self.ts("web", "status").stdout
        self.set_policy(text=self.policy_text, name="policy.hujson")
        time.sleep(1.5)
        res["politika_degisikligi"] = {"port": a, "tum_kural": b}
        session = lambda x: "SÜRÜYOR (filtre yalnızca yeni SYN paketlerini süzer)" if x else "KESİLDİ (eş netmap'ten çıktı)"
        self.note("headscale policy set -f k1-port80-kapali.json   # K1'den yalnızca 80 çıkarıldı",
                  f"Policy updated.\nweb-srv:80 yeni bağlantılar ≈{a['yayilim_ms']} ms içinde REDDEDİLDİ\n"
                  f"önceden açık web-srv:80 oturumu: {session(a['acik_oturum_surdu'])}")
        self.note("headscale policy set -f k1-kapali.json   # K1 tamamen kaldırıldı",
                  f"Policy updated.\nyeni bağlantılar ≈{b['yayilim_ms']} ms içinde REDDEDİLDİ\n"
                  f"önceden açık oturum: {session(b['acik_oturum_surdu'])}\n"
                  f"[web-srv] tailscale status → admin-pc {'hâlâ görünüyor' if b['admin_gorunur'] else 'artık GÖRÜNMÜYOR'}")

        # Kontrol düzlemi kesintisi: Headscale durunca ne olur?
        self.phase = "kontrol"
        self.log_event("test", "Headscale durduruluyor (kontrol düzlemi kesintisi)")
        self.kill("headscale")
        time.sleep(3)
        keep = self.probe_mesh("admin", web_ip, 80, timeout=3.0)["ok"]
        deny = self.probe_mesh("admin", self.res_ip(res, "db"), 5432)["ok"]
        res["kontrol_kesintisi"] = {"izinli_yol_calisiyor": keep, "yasak_yol_kapali": not deny}
        self.note("pkill headscale   # kontrol sunucusu kapalı",
                  f"[admin-pc] → web-srv:80   {'İZİN ✔ (mevcut tünel ve politika sürüyor)' if keep else 'erişilemedi'}\n"
                  f"[admin-pc] → db-srv:5432  {'İZİN (!)' if deny else 'RED ✘ (filtre düğümde uygulanmaya devam ediyor)'}",
                  "ok" if keep and not deny else "err")
        self.start_headscale()
        self.wait_mesh()
        time.sleep(2)

        # 6) Düğüm çıkarma: çalınan dizüstü senaryosu
        self.phase = "iptal"
        self.log_event("test", "çalınan cihaz senaryosu: admin-pc siliniyor")
        stream, ticks = self.stream("admin", web_ip, 22)
        time.sleep(2.0)
        n_before = len(ticks)
        rec = self.node_record("admin")
        t_del = time.monotonic()
        dr = self.hs("nodes", "delete", "-i", str(rec["id"]), "--force")
        t_cmd = time.monotonic()
        time.sleep(5.0)
        late = [t for t in ticks if t > t_del]
        cut_ms = round((late[-1] - t_del) * 1000) if late else 0
        stalled = bool(ticks) and (time.monotonic() - ticks[-1]) > 2.0
        stream.kill()
        after_probe = self.probe("admin", "web", 22)
        after_db = self.probe("admin", "db", 22)
        web_peers = self.ts("web", "status").stdout
        adm_status = self.ts("admin", "status", check=False)
        res["iptal"] = {
            "dugum": "admin-pc", "onceki_tick": n_before, "oturum_kesildi": stalled, "kesilme_ms": cut_ms,
            "komut_ms": round((t_cmd - t_del) * 1000),
            "yeni_baglanti_web": after_probe["ok"], "yeni_baglanti_db": after_db["ok"],
            "netmap_temiz": "admin-pc" not in web_peers,
            "admin_logged_out": "Logged out" in (adm_status.stdout + adm_status.stderr),
        }
        self.note("[admin-pc] tailscale nc web-srv 22   # açık oturum (0.2 sn'de bir veri)",
                  f"{n_before} paket alındı, oturum canlı…")
        self.note(f"headscale nodes delete -i {rec['id']} --force   # dizüstü çalındı!", dr.stdout)
        self.note("[admin-pc] açık oturum + yeni bağlantılar",
                  f"açık oturum: {'KESİLDİ ✘' if stalled else 'sürüyor'} (silmeden {cut_ms} ms sonra veri akışı durdu)\n"
                  f"web-srv:22 yeni bağlantı: {'İZİN' if after_probe['ok'] else 'RED ✘'}\n"
                  f"db-srv:22  yeni bağlantı: {'İZİN' if after_db['ok'] else 'RED ✘'}", "err")
        self.note("[web-srv] tailscale status   # admin-pc artık eşler arasında yok", web_peers)
        self.note("[admin-pc] tailscale status", (adm_status.stdout + adm_status.stderr), "err")
        self.note("headscale nodes list   # özet sütunlar", self.nodes_table())
        self.join("admin", note=True)
        back = self.probe("admin", "web", 22)
        res["iptal"]["yeniden_katilim"] = back["ok"]
        self.note("[admin-pc] yeniden kayıt sonrası web-srv:22", "İZİN ✔" if back["ok"] else "RED")

        # 7) Yetkisiz cihaz
        self.phase = "yetkisiz"
        self.log_event("test", "yetkisiz cihaz kayıt denemesi")
        self.kill("tsd-rogue")
        shutil.rmtree(STATE / "ts-rogue", ignore_errors=True)
        self.start_tailscaled("rogue")
        used = self.keys.get("web")
        r1 = self.ts("rogue", "up", f"--login-server={CONTROL_URL}", f"--auth-key={used}",
                     "--hostname=bilinmeyen-cihaz", "--accept-dns=false", "--timeout=8s", check=False, timeout=20)
        out1 = (r1.stdout + r1.stderr).strip()
        self.note("[bilinmeyen-cihaz] tailscale up --auth-key=<web-srv'nin kullanılmış anahtarı>", out1, "err")
        self.kill("tsd-rogue")
        shutil.rmtree(STATE / "ts-rogue", ignore_errors=True)
        self.start_tailscaled("rogue")
        r2 = self.ts("rogue", "up", f"--login-server={CONTROL_URL}", "--hostname=bilinmeyen-cihaz",
                     "--accept-dns=false", "--timeout=6s", check=False, timeout=20)
        out2 = (r2.stdout + r2.stderr).strip()
        self.note("[bilinmeyen-cihaz] tailscale up   # anahtarsız, onay bekler", out2, "err")
        m = re.search(r"/register/(\S+)", out2)
        rejected = None
        if m:
            rj = self.hs("auth", "reject", "--auth-id", m.group(1), check=False)
            rejected = rj.returncode == 0
            self.note(f"headscale auth reject --auth-id {m.group(1)}", rj.stdout + rj.stderr)
        rogue_in_list = any(n.get("given_name") == "bilinmeyen-cihaz" for n in self.nodes_raw())
        res["yetkisiz"] = {
            "kullanilmis_anahtar_reddedildi": r1.returncode != 0,
            "anahtarsiz_beklemede": r2.returncode != 0,
            "yonetici_reddi": rejected,
            "dugum_listesinde": rogue_in_list,
        }
        self.kill("tsd-rogue")
        self.note("headscale nodes list   # yetkisiz cihaz listede yok", self.nodes_table())

        # firewall sayaçları
        counters = {}
        for d in ("web", "db"):
            rules = json.loads(self.run([NFT, "-j", "list", "ruleset"], ns=d).stdout)["nftables"]
            drop = 0
            for obj in rules:
                expr = obj.get("rule", {}).get("expr", [])
                if any("drop" in e for e in expr):
                    drop += sum(e["counter"]["packets"] for e in expr if "counter" in e)
            counters[d] = drop
        res["firewall_dusurulen"] = counters
        res["nodes"] = self.status()["nodes"]
        res["transcript"] = self.transcript
        pool.shutdown()
        RESULTS.mkdir(exist_ok=True)
        (RESULTS / "lab.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
        text = "\n\n".join(f"$ {t['cmd']}\n{t['output']}" for t in self.transcript)
        (RESULTS / "lab-kaydi.txt").write_text(
            f"Geçit laboratuvar kaydı — {res['meta']['tarih']} · headscale {res['meta']['headscale']}\n\n{text}\n",
            encoding="utf-8")
        self.log_event("test", "tüm senaryolar tamamlandı")
        return res

    # —— RPC ——
    def handle(self, req):
        cmd = req.get("cmd")
        if cmd == "ping":
            return {"ok": True}
        with self.lock:
            if cmd == "status":
                return self.status()
            if cmd == "probe":
                src, dst = req["src"], req["dst"]
                port, proto, path = int(req.get("port", 0)), req.get("proto", "tcp"), req.get("path", "mesh")
                if src not in MACHINES or dst not in MACHINES:
                    return {"ok": False, "error": "bilinmeyen düğüm"}
                if src == "rogue":
                    path = "fiziksel"   # tailnet'te değil; yalnızca fiziksel IP'yi deneyebilir
                res = self.probe(src, dst, port, proto, path)
                policy = self.policy_for(self.disabled)
                idx = evaluate(policy, src, dst, port, proto) if src in MESH else None
                if idx is not None:
                    res["rule"] = self.policy["acls"].index(policy["acls"][idx]) + 1
                self.log_event("erişim", f"{MACHINES[src]['host']} → {MACHINES[dst]['host']}:{port or 'ping'} "
                               f"{'İZİN' if res['ok'] else 'RED'}")
                return res
            if cmd == "remove" and req["node"] in MESH:
                return self.remove(req["node"])
            if cmd == "join" and req["node"] in MESH:
                return self.join(req["node"])
            if cmd == "policy":
                # Biçimi doğrula: bozuk istek sessizce tüm kuralları AÇMASIN.
                disabled = req.get("disabled")
                n = len(self.policy["acls"])
                if (not isinstance(disabled, list)
                        or any(not isinstance(i, int) or isinstance(i, bool)
                               or not 0 <= i < n for i in disabled)):
                    return {"ok": False,
                            "error": f"geçersiz 'disabled' listesi; 0..{n - 1} aralığında tam sayılar gerekli"}
                return self.apply_rules(disabled)
            if cmd == "bad_policy":
                r = self.try_bad_policy()
                self.apply_rules(self.disabled)
                return r
            if cmd == "test":
                return self.full_test()
        return {"ok": False, "error": f"bilinmeyen komut: {cmd}"}


def supervise():
    lab = Lab()
    lab.up()

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            try:
                req = json.loads(self.rfile.readline())
                if req.get("cmd") == "down":
                    (STATE / "ready").unlink(missing_ok=True)
                    self.wfile.write(b'{"ok": true}\n')
                    self.wfile.flush()
                    threading.Thread(target=self.server.shutdown, daemon=True).start()
                    return
                res = lab.handle(req)
            except Exception as e:  # istemciye hatayı ilet
                res = {"ok": False, "error": str(e)}
                print("HATA", e, flush=True)
            self.wfile.write((json.dumps(res, ensure_ascii=False) + "\n").encode())

    class Server(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
        daemon_threads = True

    CTL.unlink(missing_ok=True)
    with Server(str(CTL), Handler) as srv:
        (STATE / "ready").write_text("ok")
        srv.serve_forever()


# ───────────────────────── istemci (CLI) ─────────────────────────

def rpc(req: dict, timeout: float = 180) -> dict:
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout)
    s.connect(str(CTL))
    s.sendall((json.dumps(req) + "\n").encode())
    buf = b""
    while not buf.endswith(b"\n"):
        chunk = s.recv(65536)
        if not chunk:
            break
        buf += chunk
    s.close()
    return json.loads(buf)


def is_running() -> bool:
    try:
        return rpc({"cmd": "ping"}, 3).get("ok", False)
    except (OSError, ValueError):
        return False


def cmd_up():
    if is_running():
        print("Laboratuvar zaten çalışıyor.")
        return
    missing = [p for p in (HS, TS, TSD, NFT, WG) if not Path(p).exists()]
    if missing:
        sys.exit(f"Eksik bağımlılık: {missing}\nÖnce: bash lab/kur.sh")
    shutil.rmtree(STATE, ignore_errors=True)
    STATE.mkdir(parents=True)
    log = open(STATE / "lab.log", "ab")
    proc = subprocess.Popen(
        ["unshare", "--user", "--map-root-user", "--net", "--mount", "--pid", "--fork", "--mount-proc",
         "--kill-child", sys.executable, str(Path(__file__).resolve()), "_supervise"],
        stdout=log, stderr=log, stdin=subprocess.DEVNULL, start_new_session=True)
    print("Laboratuvar kuruluyor", end="", flush=True)
    for _ in range(300):
        if proc.poll() is not None:
            break
        if (STATE / "ready").exists():
            print(" hazır ✔")
            cmd_status()
            return
        print(".", end="", flush=True)
        time.sleep(0.5)
    print("\n" + (STATE / "lab.log").read_text(errors="replace")[-4000:])
    sys.exit("Kurulum başarısız.")


def cmd_status():
    st = rpc({"cmd": "status"})
    print(f"{'DÜĞÜM':<10} {'TAILNET IP':<14} {'FİZİKSEL':<12} {'KİMLİK':<12} DURUM")
    for n in st["nodes"]:
        ident = ",".join(n["tags"]) or f"{n['user']}@"
        state = "çevrimiçi" if n["online"] else ("kayıtlı" if n["registered"] else "KAYITLI DEĞİL")
        print(f"{n['host']:<10} {n['ipv4'] or '-':<14} {n['underlay']:<12} {ident:<12} {state}")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "_supervise":
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
        supervise()
        return
    ap = argparse.ArgumentParser(description="Geçit Sıfır Güven laboratuvarı")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("up", "status", "test", "down"):
        sub.add_parser(c)
    p = sub.add_parser("probe")
    p.add_argument("src")
    p.add_argument("dst")
    p.add_argument("port", type=int)
    p.add_argument("--proto", default="tcp", choices=["tcp", "icmp"])
    p.add_argument("--yol", default="mesh", choices=["mesh", "fiziksel", "vpn"])
    for c in ("remove", "join"):
        sub.add_parser(c).add_argument("node", choices=MESH)
    a = ap.parse_args()

    if a.cmd == "up":
        cmd_up()
        return
    if not is_running():
        sys.exit("Laboratuvar çalışmıyor. Önce: python3 lab/gecit.py up")
    if a.cmd == "status":
        cmd_status()
    elif a.cmd == "down":
        rpc({"cmd": "down"})
        print("Laboratuvar kapatıldı.")
    elif a.cmd == "probe":
        r = rpc({"cmd": "probe", "src": a.src, "dst": a.dst, "port": a.port, "proto": a.proto, "path": a.yol})
        print(f"{'İZİN ✔' if r['ok'] else 'RED ✘'}  {r.get('detail') or r.get('error', '')}")
    elif a.cmd in ("remove", "join"):
        print(rpc({"cmd": a.cmd, "node": a.node}))
    elif a.cmd == "test":
        print("Tüm senaryolar çalıştırılıyor (≈1 dk)…")
        r = rpc({"cmd": "test"}, 400)
        if "mesh" not in r:
            sys.exit(f"Test hatası: {r}")
        ok = sum(x["ok"] for x in r["mesh"])
        print(f"Mesh ACL: {ok}/{len(r['mesh'])} izinli, beklenenle uyumsuz: {r['mesh_uyumsuz']}")
        print(f"Klasik VPN: {sum(x['ok'] for x in r['vpn'])}/{len(r['vpn'])} yol açık")
        print(f"Düğüm iptali: {r['iptal']}")
        print(f"Sonuçlar: {RESULTS}/lab.json, lab-kaydi.txt")


if __name__ == "__main__":
    main()
