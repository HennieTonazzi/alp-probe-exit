#!/usr/bin/env python3
# i090 二阶段：runner 内 Tor 出口 + 公开 CORS/转发代理 批测
import json, time, base64, gzip, subprocess, urllib.parse, socket

MARK = "I090TOR"
OUT = {"probe": "i090-tor-cors", "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

def sh(cmd, timeout=90):
    try:
        p = subprocess.run(cmd, shell=True, capture_output=True, timeout=timeout)
        return {"rc": p.returncode, "out": p.stdout.decode("utf-8", "replace")[:800],
                "err": p.stderr.decode("utf-8", "replace")[:400]}
    except Exception as e:
        return {"err": str(e)[:300]}

def curl(url, extra="", timeout=45):
    r = sh("curl -sS -m %d -o /tmp/b.out -w '%%{http_code}|%%{size_download}' %s %s" % (timeout, extra, json.dumps(url)), timeout)
    body = ""
    try:
        body = open("/tmp/b.out", "rb").read()[:300].decode("utf-8", "replace")
    except Exception:
        pass
    return {"code": r.get("out", "").strip(), "err": r.get("err", "")[:200], "body": body}

# ---------- 1) Tor ----------
OUT["tor_install"] = sh("sudo apt-get update -qq && sudo apt-get install -y -qq tor", 300)
OUT["tor_start"] = sh("sudo service tor start || (tor --daemon --SocksPort 9050 &) ; sleep 1; ss -lntp | grep 9050 || true", 60)
ok = False
for i in range(20):
    s = socket.socket()
    s.settimeout(2)
    try:
        s.connect(("127.0.0.1", 9050))
        ok = True
        s.close()
        break
    except Exception:
        time.sleep(3)
OUT["tor_socks_up"] = ok
if ok:
    for i in range(20):
        r = curl("https://check.torproject.org/api/ip", "--socks5-hostname 127.0.0.1:9050", 40)
        if r.get("code", "").startswith("200"):
            OUT["tor_ip"] = r
            break
        time.sleep(5)
        OUT.setdefault("tor_ip_tries", []).append(r.get("code") + "|" + r.get("err", "")[:80])
    OUT["tor_targets"] = {
        "robots": curl("https://www.alp.com/robots.txt", "--socks5-hostname 127.0.0.1:9050"),
        "web_rates": curl("https://www.alp.com/api/web/currency-rates", "--socks5-hostname 127.0.0.1:9050"),
        "v3_rates": curl("https://www.alp.com/api/v3/currency-rates", "--socks5-hostname 127.0.0.1:9050"),
        "v3_auth": curl("https://www.alp.com/api/v3/auth", "--socks5-hostname 127.0.0.1:9050 -X POST -H 'Content-Type: application/json' -d '{\"api_key\":\"test\",\"api_secret\":\"test\"}'"),
        "mobile_cfg": curl("https://www.alp.com/api/mobile/internal/config", "--socks5-hostname 127.0.0.1:9050"),
    }

# ---------- 2) 公开 CORS 代理 ----------
T = "https://www.alp.com/api/web/currency-rates"
T2 = "https://www.alp.com/robots.txt"
proxies = {
    "allorigins_raw": "https://api.allorigins.win/raw?url=" + urllib.parse.quote(T, safe=""),
    "codetabs": "https://api.codetabs.com/v1/proxy?quest=" + urllib.parse.quote(T, safe=""),
    "corsproxy_io": "https://corsproxy.io/?url=" + urllib.parse.quote(T, safe=""),
    "thingproxy": "https://thingproxy.freeboard.io/fetch/" + T,
    "cors_lol": "https://api.cors.lol/?url=" + urllib.parse.quote(T, safe=""),
    "corsfix": "https://proxy.corsfix.com/?" + T,
    "cors_eu_org": "https://cors.eu.org/" + T,
    "cors_workers_dev": "https://test.cors.workers.dev/?" + T,
    "whateverorigin": "https://whateverorigin.org/get?url=" + urllib.parse.quote(T, safe=""),
    "jina": "https://r.jina.ai/" + T,
    "allorigins_robots": "https://api.allorigins.win/raw?url=" + urllib.parse.quote(T2, safe=""),
    "codetabs_robots": "https://api.codetabs.com/v1/proxy?quest=" + urllib.parse.quote(T2, safe=""),
    "jina_robots": "https://r.jina.ai/" + T2,
}
OUT["cors"] = {}
for k, u in proxies.items():
    OUT["cors"][k] = curl(u, "", 40)
    time.sleep(0.5)

print("tor_socks_up", ok, "tor_ip", OUT.get("tor_ip", {}).get("body", "")[:120], flush=True)
raw = gzip.compress(json.dumps(OUT, ensure_ascii=False).encode())
print(MARK + base64.b64encode(raw).decode(), flush=True)
