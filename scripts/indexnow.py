#!/usr/bin/env python3
"""Tell Bing and the other IndexNow search engines about new or changed pages.

  python3 scripts/indexnow.py https://zemna.net/blog/<slug>/ [more URLs]
  python3 scripts/indexnow.py --all-posts      every post in the live sitemap

Run it after the pages are live. The key is public by design: it is served as /<key>.txt.
"""
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

HOST = "zemna.net"
STATIC = Path(__file__).resolve().parents[1] / "static"


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode()


def main():
    keys = [p.stem for p in STATIC.glob("*.txt") if re.fullmatch(r"[0-9a-f]{32}", p.stem)]
    if len(keys) != 1:
        sys.exit(f"expected one IndexNow key file in static/, found {len(keys)}")
    key = keys[0]
    if sys.argv[1:] == ["--all-posts"]:
        urls = re.findall(rf"<loc>(https://{HOST}/blog/[^<]+/)</loc>", fetch(f"https://{HOST}/sitemap.xml"))
    else:
        urls = sys.argv[1:]
    if not urls or any(not u.startswith(f"https://{HOST}/") for u in urls):
        sys.exit(__doc__)
    if fetch(f"https://{HOST}/{key}.txt").strip() != key:
        sys.exit("the key file is not live yet")
    body = json.dumps({"host": HOST, "key": key, "keyLocation": f"https://{HOST}/{key}.txt", "urlList": urls}).encode()
    request = urllib.request.Request(
        "https://api.indexnow.org/indexnow", data=body, headers={"Content-Type": "application/json; charset=utf-8"}
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            status = response.status
    except urllib.error.HTTPError as error:
        sys.exit(f"IndexNow refused: HTTP {error.code} {error.read().decode()[:300]}")
    print(f"IndexNow accepted {len(urls)} URL(s): HTTP {status}")


if __name__ == "__main__":
    main()
