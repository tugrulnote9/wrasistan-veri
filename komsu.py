#!/usr/bin/env python3
"""Yeni ya da değişen hero, eşya ya da rün için sinyalce en yakın üç mühürlü kaydı etiketleriyle yan yana basar.

Kullanım: python3 komsu.py [--kaynak DİZİN] [AD…]      (adsız: pakette geçici olanlar)
Etiketi yazmaz: elle yazılacak şiddetin ölçüsünü verir (WRAsistan docs/42 R-1, R-2). Ağsız.
Son satır: SONUÇ: komsu ✓|✗ …   Çıkış: 0 · 2 kaynak okunamadı ya da bilinmeyen ad.
"""

import argparse
import json
import sys
from pathlib import Path

import etiket
import etki

KAC = 3


def hero_ozellikleri(roller, sinyal, olcu):
    """Heronun sinyal vektörü: rolleri, oranlarının yönü, sinyal başına kaç yetenek, yapı ölçüsünün bayrakları."""
    v = {f"rol.{r}": 1 for r in roller}
    toplam = olcu["ad"] + olcu["ap"]
    v["buyu_payi"] = olcu["ap"] / toplam if toplam else .5
    v |= {f"olcu.{k}": 1 for k, x in olcu.items() if x is True}
    for adlar in sinyal.values():
        for ad in adlar:
            v[ad] = v.get(ad, 0) + 1
    return v


def esya_ozellikleri(tur, kayit, sinyal):
    v = {f"sinyal.{s}": 1 for s in sinyal}
    if tur == "esya":
        return v | {f"ozellik.{k}": x for k, x in kayit["ozellik"].items()} | {f"tur.{t}": 1 for t in kayit["turler"]} | \
            ({"bot": 1} if kayit["bot"] else {})
    return v | {"anahtar" if kayit["yuva"] == 0 else f"yol.{kayit['yol']}": 1}


def en_yakin(ad, vektorler, adaylar, kac=KAC):
    """[(uzaklık, ad)], yakından uzağa. Her özellik en büyük değerine bölünür: birimler (can 500, zırh 50) eşit tartılır."""
    en = {}
    for v in vektorler.values():
        for k, x in v.items():
            en[k] = max(en.get(k, 0), abs(x))
    a = vektorler[ad]

    def uzaklik(b):
        return sum(((a.get(k, 0) - b.get(k, 0)) / en[k]) ** 2 for k in a.keys() | b.keys() if en[k]) ** .5
    return sorted((round(uzaklik(vektorler[b]), 2), b) for b in adaylar if b != ad)[:kac]


def _satir(elle):
    return json.dumps({k: v for k, v in elle.items() if k not in ("iz", "ek")}, ensure_ascii=False, separators=(",", ":"))


def oku(klasor):
    """[(tür, vektörler, etiketler, mühürlüler)]: hero, eşya, rün."""
    elle, herolar = etiket.oku(), etiket._herolar(klasor)
    vektor, muhurlu = {}, set()
    for ad, h in herolar.items():
        d = etiket.hero_oku(klasor, h["hero_id"])
        sinyal = etiket.sinyaller(d)
        vektor[ad] = hero_ozellikleri(h["roles"], sinyal, etiket.yapi_olcusu(d))
        if ad in elle and elle[ad].get("iz") == etiket.iz(sinyal):
            muhurlu.add(ad)
    sonuc = [("hero", vektor, elle, muhurlu)]
    kayitlar, metinler = etki.kaynak_oku(klasor)
    elle = etki.oku()
    for tur in etki.TURLER:
        sinyal = {ad: etki.sinyaller(tur, metinler[tur][ad], x) for ad, x in kayitlar[tur].items()}
        sonuc.append((tur, {ad: esya_ozellikleri(tur, x, sinyal[ad]) for ad, x in kayitlar[tur].items()}, elle[tur],
                      {ad for ad, s in sinyal.items() if elle[tur].get(ad, {}).get("iz") == etiket.iz(s)}))
    return sonuc


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--kaynak", type=Path, default=Path("kaynak"))
    a.add_argument("ad", nargs="*")
    g = a.parse_args(argv)
    try:
        tablolar = oku(g.kaynak)
    except (OSError, ValueError, KeyError) as hata:
        print(f"SONUÇ: komsu ✗ kaynak okunamadı: {type(hata).__name__}: {hata}")
        return 2
    bilinmeyen = [ad for ad in g.ad if not any(ad in v for _, v, _, _ in tablolar)]
    if bilinmeyen:
        print(f"SONUÇ: komsu ✗ kaynakta böyle kayıt yok: {', '.join(bilinmeyen)}")
        return 2
    sayi = 0
    for tur, vektorler, elle, muhurlu in tablolar:
        for ad in [x for x in g.ad if x in vektorler] if g.ad else sorted(set(vektorler) - muhurlu):
            sayi += 1
            print(f"{ad} ({tur}) · {_satir(elle[ad]) if ad in elle else 'etiketsiz'}")
            for uzaklik, b in en_yakin(ad, vektorler, muhurlu):
                print(f"  {uzaklik:.2f} {b} · {_satir(elle[b])}")
    print(f"SONUÇ: komsu ✓ {sayi} kayıt" + ("" if g.ad or sayi else " · geçici kayıt yok"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
