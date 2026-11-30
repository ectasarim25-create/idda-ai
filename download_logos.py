# -*- coding: utf-8 -*-
"""Takım armalarını GitHub'dan indirir ve logos/index.json oluşturur."""
import json
import sys
from pathlib import Path
from urllib.parse import quote

import requests

ROOT = Path(__file__).parent
OUT = ROOT / "logos"
OUT.mkdir(exist_ok=True)
API = "https://api.github.com/repos/luukhopman/football-logos/contents/logos/"
LEAGUES = [
    "Türkiye - Süper Lig", "England - Premier League", "Spain - LaLiga",
    "Italy - Serie A", "Germany - Bundesliga", "France - Ligue 1",
    "Netherlands - Eredivisie", "Belgium - Jupiler Pro League",
    "Portugal - Liga Portugal", "Scotland - Scottish Premiership",
    "Greece - Super League 1", "Denmark - Superliga", "Austria - Bundesliga",
]

session = requests.Session()


def norm(s):
    import unicodedata
    import re
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


index = {}
count = 0
for league in LEAGUES:
    url = API + quote(league, safe="")
    try:
        items = session.get(url, timeout=40).json()
    except Exception as e:
        print("liste hatasi", league, e, file=sys.stderr)
        continue
    if not isinstance(items, list):
        print("liste yok", league, file=sys.stderr)
        continue
    for it in items:
        if it.get("name", "").lower().endswith(".png"):
            name = it["name"]
            dest = OUT / name
            if not dest.exists():
                try:
                    raw = session.get(it["download_url"], timeout=40).content
                    if len(raw) > 500:
                        dest.write_bytes(raw)
                except Exception as e:
                    print("indirme hatasi", name, e, file=sys.stderr)
                    continue
            if dest.exists():
                index[norm(name[:-4])] = name
                count += 1
    print(f"{league}: {len(items)} kayit", file=sys.stderr)

(OUT / "index.json").write_text(
    json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"TOPLAM {count} logo, index.json yazildi")
