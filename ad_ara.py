#!/usr/bin/env python3
"""Eşya ve rünün oyundaki Türkçe adını Wild Rift'in resmî yama notlarından arar (İngilizce ve Türkçe sayfa satır satır eşlenir).

Kullanım: python3 ad_ara.py [-n SAYI] [AD…]      (adsız: pakette Türkçesi bulunmayanlar)
Ağ ister, dosya yazmaz: bulunan ad okunur, `ceviri.json`a elle geçer (eşleme satır kaydırabilir, en az iki satır tutmalı).
Son satır: SONUÇ: ad_ara ✓|✗ …   Çıkış: 0 hepsi bulundu · 1 bulunamayan var · 2 site okunamadı.
"""

import argparse
import difflib
import html
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SITE = "https://wildrift.leagueoflegends.com/%s/news/game-updates/"
DILLER = ("tr-tr", "en-us")


def indir(adres):
    istek = urllib.request.Request(adres, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(istek, timeout=60).read().decode("utf-8", "replace")


def yamalar(liste):
    """Liste sayfası → yama ("7.3a") → sayfa adı; Türkçe eski sayfaların adı `…-yama-notlari` ile biter."""
    sonuc = {}
    for s in re.findall(r"news/game-updates/([a-z0-9-]+)", liste):
        if m := re.search(r"wild-rift-(?:patch-(?:notes-)?)?(\d)(?:-(\d{1,2})|(\d))([a-z]?)(?:-yama-notlari)?$", s):
            sonuc[f"{m[1]}.{m[2] or m[3]}{m[4]}"] = s
    return sonuc


def yama_sirasi(yama):
    """Uygulamadaki YamaArsivi.YAMA_SIRASI'nın karşılığı: 7.3 < 7.3a < 7.4 < 7.10."""
    return [(1, int(x), "") if x.isdigit() else (0, 0, x) for x in re.findall(r"\d+|[a-z]+", yama)]


def satirlar(sayfa):
    t = re.sub(r"<(script|style).*?</\1>", "", sayfa, flags=re.S)
    t = re.sub(r"</?(?:p|div|h\d|li|ul|tr|td|br|section|table|strong|b)\b[^>]*>", "\n", t)
    t = html.unescape(re.sub("<[^>]+>", "", t)).replace("’", "'")
    return [s for s in (re.sub(r"\s+", " ", x).strip() for x in t.split("\n")) if s]


def esle(en, tr):
    """İngilizce satır → Türkçe satır: iki sayfa sayılarının sırasıyla hizalanır (sayı çevrilmez)."""
    iz = [[re.findall(r"\d+(?:[.,]\d+)?", s) and " ".join(re.findall(r"\d+", s)) or "#" for s in x] for x in (en, tr)]
    return {en[i + d]: tr[j + d] for i, j, n in difflib.SequenceMatcher(None, *iz, autojunk=False).get_matching_blocks()
            for d in range(n)}


def eksikler():
    p = json.loads((Path(__file__).parent / "paket/veri.json").read_text(encoding="utf-8"))
    return [x["ad_en"] for x in p["esyalar"] + p["runler"] if x["ad"] == x["ad_en"]]


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("-n", type=int, default=3, help="ad başına en çok kaç satır")
    a.add_argument("ad", nargs="*")
    g = a.parse_args(argv)
    adlar, bulunan = g.ad or eksikler(), {}
    try:
        tr, en = (yamalar(indir(SITE % d)) for d in DILLER)
        ortak = sorted(set(tr) & set(en), key=yama_sirasi, reverse=True)
        with ThreadPoolExecutor(6) as havuz:
            sayfalar = list(havuz.map(lambda k: [satirlar(indir(SITE % d + s[k] + "/")) for d, s in zip(DILLER, (tr, en))], ortak))
    except OSError as hata:
        print(f"SONUÇ: ad_ara ✗ site okunamadı: {type(hata).__name__}: {hata}")
        return 2
    for yama, (t, e) in zip(ortak, sayfalar):
        if any(ad.lower() in s.lower() for ad in adlar for s in e):
            for s, karsi in esle(e, t).items():
                for ad in adlar:
                    if ad.lower() in s.lower() and len(bulunan.setdefault(ad, [])) < g.n:
                        bulunan[ad].append(f"  {yama} {s[:90]} → {karsi[:110]}")
    for ad in adlar:
        print(f"{ad}\n" + "\n".join(bulunan.get(ad) or ["  ✗ bulunamadı"]))
    yok = sum(not bulunan.get(ad) for ad in adlar)
    print(f"SONUÇ: ad_ara {'✗' if yok else '✓'} {len(adlar) - yok}/{len(adlar)} ad · {len(ortak)} yama")
    return 1 if yok else 0


if __name__ == "__main__":
    sys.exit(main())
