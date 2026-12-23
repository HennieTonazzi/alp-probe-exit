#!/usr/bin/env python3
# i090 浏览器过 CF 挑战探针（运行在 GitHub Actions runner，配合 xvfb-run + headed chromium）
import json, time, base64, gzip, sys, traceback

MARK = "I090BR"
OUT = {"probe": "i090-browser", "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "steps": []}

def log(msg):
    print("[*] " + msg, flush=True)

def emit():
    raw = gzip.compress(json.dumps(OUT, ensure_ascii=False).encode())
    print(MARK + base64.b64encode(raw).decode(), flush=True)

try:
    from playwright.sync_api import sync_playwright
except Exception as e:
    OUT["fatal"] = "import playwright failed: %s" % e
    emit()
    sys.exit(0)

STEALTH = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
window.chrome = { runtime: {} };
Object.defineProperty(navigator, 'languages', {get: () => ['en-US','en']});
Object.defineProperty(navigator, 'plugins', {get: () => [1,2,3,4,5]});
"""

def run(headless):
    res = {"mode": "headless" if headless else "headed"}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless, args=[
            "--no-sandbox", "--disable-dev-shm-usage", "--disable-blink-features=AutomationControlled",
            "--window-size=1920,1080"])
        ctx = browser.new_context(viewport={"width": 1920, "height": 1080},
                                  locale="en-US",
                                  user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
        ctx.add_init_script(STEALTH)
        page = ctx.new_page()
        try:
            r = page.goto("https://www.alp.com/", wait_until="domcontentloaded", timeout=60000)
            res["home_status"] = r.status if r else None
        except Exception as e:
            res["goto_err"] = str(e)[:300]
        res["title0"] = page.title()
        ok = False
        for i in range(30):  # 最多 90s
            time.sleep(3)
            t = page.title()
            if "Just a moment" not in t and "moment" not in t.lower():
                ok = True
                res["passed_at"] = (i + 1) * 3
                break
            if i % 5 == 4:
                log("still challenge at %ds title=%s" % ((i + 1) * 3, t))
        res["title_final"] = page.title()
        res["ok"] = ok
        cookies = ctx.cookies()
        res["cookies"] = [{"name": c["name"], "domain": c["domain"], "path": c["path"],
                           "expires": c.get("expires"), "len": len(c.get("value", "")),
                           "httpOnly": c.get("httpOnly"), "sameSite": c.get("sameSite"),
                           "secure": c.get("secure")} for c in cookies]
        res["has_cf_clearance"] = any(c["name"] == "cf_clearance" for c in cookies)
        # 同源 fetch 测试
        probes = [
            ("web_rates", "GET", "/api/web/currency-rates", None),
            ("v3_rates", "GET", "/api/v3/currency-rates", None),
            ("v3_auth_post", "POST", "/api/v3/auth", {"api_key": "test", "api_secret": "test"}),
            ("web_debug_console", "GET", "/api/web/debug-console", None),
            ("mobile_internal_config", "GET", "/api/mobile/internal/config", None),
            ("robots", "GET", "/robots.txt", None),
        ]
        fr = {}
        for name, m, path, body in probes:
            try:
                js = """async () => {
                    const opts = {method: %s, credentials: 'include', headers: {}};
                    %s
                    const r = await fetch(%s, opts);
                    const t = await r.text();
                    return {status: r.status, ct: r.headers.get('content-type'), len: t.length, head: t.slice(0, 300)};
                }""" % (json.dumps(m), ("opts.headers['Content-Type']='application/json'; opts.body=JSON.stringify(%s);" % json.dumps(body)) if body else "", json.dumps(path))
                fr[name] = page.evaluate(js)
            except Exception as e:
                fr[name] = {"error": str(e)[:200]}
        res["fetches"] = fr
        browser.close()
    return res

try:
    OUT["steps"].append(run(headless=False))
except Exception as e:
    OUT["headed_err"] = str(e)[:500]
    OUT["tb"] = traceback.format_exc()[-1500:]
try:
    if not any(s.get("ok") for s in OUT["steps"]):
        OUT["steps"].append(run(headless=True))
except Exception as e:
    OUT["headless_err"] = str(e)[:500]

emit()
