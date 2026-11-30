from __future__ import annotations
import re
import requests
from urllib.parse import urlparse

URLS = [
    "https://www.facebook.com/share/g/1ABa5FN72n/",
    "https://www.facebook.com/share/g/1FUMFpR4sg/",
    "https://www.facebook.com/share/g/19GH5UKxRR/",
    "https://www.facebook.com/share/g/1EEA43Vtb7/",
    "https://www.facebook.com/share/g/1CJnMi9QBg/",
    "https://www.facebook.com/share/g/1Sr6fP883i/",
]
HOSTS = ("www.facebook.com", "m.facebook.com", "mbasic.facebook.com")
for original in URLS:
    print("\\nLINK", original)
    for host in HOSTS:
        url = re.sub(r"^https://www\\.facebook\\.com", "https://" + host, original)
        try:
            r = requests.get(url, allow_redirects=True, timeout=18, headers={
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36",
                "Accept-Language": "en-US,en;q=0.9",
            })
            body = r.text[:2_000_000]
            candidates = []
            for pattern in (
                r'<link[^>]+rel=["\\']canonical["\\'][^>]+href=["\\']([^"\\']+)',
                r'<meta[^>]+property=["\\']og:url["\\'][^>]+content=["\\']([^"\\']+)',
                r'"groupID"\\s*:\\s*"?(\\d+)',
                r'"group_id"\\s*:\\s*"?(\\d+)',
                r'/groups/(\\d+)',
            ):
                candidates.extend(re.findall(pattern, body, flags=re.I))
            print(" host=", host, "status=", r.status_code, "final=", r.url, "bytes=", len(r.content),
                  "groups=", list(dict.fromkeys(candidates))[:8])
        except Exception as e:
            print(" host=", host, "ERROR", type(e).__name__, str(e)[:180])
