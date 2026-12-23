#!/usr/bin/env python3
# i090 独占出口探针：仅用标准库。结果以 I090MARK + base64(gzip(json)) 单行输出。
import sys, json, urllib.request, urllib.error, ssl, gzip, base64, time, socket

MARK = "I090MARK"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

def req(url, method="GET", body=None, headers=None, timeout=25):
    h = {"User-Agent": UA, "Accept": "*/*", "Accept-Language": "en-US,en;q=0.9"}
    if headers:
        h.update(headers)
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h.setdefault("Content-Type", "application/json")
    r = urllib.request.Request(url, data=data, headers=h, method=method)
    t0 = time.time()
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            raw = resp.read()
            return {"status": resp.status, "ct": resp.headers.get("content-type"),
                    "cf_mitigated": resp.headers.get("cf-mitigated"),
                    "cf_ray": resp.headers.get("cf-ray"),
                    "server": resp.headers.get("server"),
                    "len": len(raw), "ms": int((time.time()-t0)*1000),
                    "body": raw[:500].decode("utf-8", "replace")}
    except urllib.error.HTTPError as e:
        raw = e.read()
        return {"status": e.code, "ct": e.headers.get("content-type"),
                "cf_mitigated": e.headers.get("cf-mitigated"),
                "cf_ray": e.headers.get("cf-ray"),
                "server": e.headers.get("server"),
                "len": len(raw), "ms": int((time.time()-t0)*1000),
                "body": raw[:500].decode("utf-8", "replace")}
    except Exception as e:
        return {"error": "%s: %s" % (type(e).__name__, e), "ms": int((time.time()-t0)*1000)}

def main():
    out = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "probe": "i090-a"}
    out["ip"] = req("https://api.ipify.org?format=json")
    out["ipinfo"] = req("https://ipinfo.io/json")
    tests = [
        ("robots", "https://www.alp.com/robots.txt", "GET", None),
        ("sitemap", "https://www.alp.com/sitemap.xml", "GET", None),
        ("v3_rates", "https://www.alp.com/api/v3/currency-rates", "GET", None),
        ("v3_auth_post", "https://www.alp.com/api/v3/auth", "POST", {"api_key": "test", "api_secret": "test"}),
        ("v3_terminal_init", "https://www.alp.com/api/v3/terminal/init?symbol=BTC_USDT", "GET", None),
        ("web_rates", "https://www.alp.com/api/web/currency-rates", "GET", None),
        ("web_debug_console", "https://www.alp.com/api/web/debug-console", "GET", None),
        ("web_export_all_users", "https://www.alp.com/api/web/export-all-users", "GET", None),
        ("mobile_internal_config", "https://www.alp.com/api/mobile/internal/config", "GET", None),
    ]
    res = {}
    for name, url, m, b in tests:
        res[name] = req(url, m, b)
        time.sleep(0.6)
    out["results"] = res
    raw = gzip.compress(json.dumps(out).encode())
    b64 = base64.b64encode(raw).decode()
    print("I090 base64 len=%d" % len(b64))
    print(MARK + b64)

if __name__ == "__main__":
    main()
