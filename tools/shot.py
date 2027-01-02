#!/usr/bin/env python3
"""글 페이지를 휴대폰 너비(390px)로 찍어 /tmp/shot-{slug}.png 로 저장합니다. 표·그림 확인용.

  python3 tools/shot.py funnel-five-stages
"""
import functools, http.server, sys, threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
slug = sys.argv[1] if len(sys.argv) > 1 else sys.exit("사용법: python3 tools/shot.py {slug}")
width = int(sys.argv[2]) if len(sys.argv) > 2 else 390
path = f"/blog/{slug}/" if slug not in ("home", "list") else ("/" if slug == "home" else "/blog/")

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


handler = functools.partial(Quiet, directory=str(ROOT))
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()

from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": width, "height": 800}, device_scale_factor=1.5)
    pg.goto(f"http://127.0.0.1:{srv.server_address[1]}{path}", wait_until="load")
    pg.wait_for_timeout(800)
    out = f"/tmp/shot-{slug}.png"
    target = pg.locator("main") if slug != "home" else pg.locator("#blog")
    target.screenshot(path=out)
    over = pg.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")
    print(out, "· 가로로 넘치는 요소 있음: 확인 필요" if over else "· 가로 넘침 없음")
    b.close()
srv.shutdown()
