#!/usr/bin/env python3
"""Büyük yamanın provası (README "Büyük yama provası"; WRAsistan P2-10). Dosya değiştirmez.

Kullanım: python3 prova.py [--kaynak DİZİN] [--paket DOSYA] [--notlar DİZİN]
1. Notlar: paket, kaynağın yamasından bugüne notların öncesine alınır, notlar baştan işlenir: her değer yerine dönmeli, başka
   yere yazılmamalı. Notlar siteden iner; --notlar verilirse DİZİN/7.3a.html dosyalarından okunur.
2. Kaynak: hero, eşya ve rünü kalkan, eklenen, metni ve koridoru değişen bir kaynakla paket üretilir: denetim durdurmamalı.
Son satır: SONUÇ: prova ✓|✗ …   Çıkış: 0 · 1 prova geçmedi · 2 kaynak okunamadı.
"""

import argparse
import copy
import json
import shutil
import sys
import tempfile
from pathlib import Path
from unittest import mock

import not_esle
import not_sayfa
import uret
import yama_notu

ALAN = {"hero": "herolar", "esya": "esyalar", "run": "runler"}


def geri_al(notlar, paket, metinler):
    """Paketi notların öncesine çeker → (paket, metinler, {(kayıt, yer): bugünkü değer}). Notun tutmadığı yere dokunulmaz."""
    d = not_esle.Defter(paket, metinler)
    for _, satirlar in reversed(notlar):
        d.bu_not = {}
        for s in reversed(satirlar):
            d.isle(s)
        d.eskitilen |= d.bu_not
    bugun = {(a, yer): d.deger(a, yer) for a, yer in d.eskitilen}
    for (a, yer), deger in d.eskitilen.items():
        d.yaz(a, yer, deger)
    return {**paket, **{alan: [d.kayit[t, x["id"]] for x in paket[alan]] for t, alan in ALAN.items()}}, d.metin, bugun


def not_provasi(notlar, paket, metinler):
    """(yetişen, yazılmayan, yanlış): yanlış, bugünkünden başka değer yazılan ya da hiç dokunulmamış yer."""
    # Kaynağın bugün geride kaldığı değer önce yerine konur: karşılaştırma son hâlle yapılır.
    simdi, _ = not_esle.isle(notlar, paket, metinler)
    d = not_esle.Defter(paket, metinler)
    for a, yerler in simdi.items():
        for yer, (_, son) in yerler.items():
            d.yaz(a, yer, son)
    paket = {**paket, **{alan: [d.kayit[t, x["id"]] for x in paket[alan]] for t, alan in ALAN.items()}}
    eski, eski_metin, bugun = geri_al(notlar, paket, d.metin)
    yazilan, _ = not_esle.isle(notlar, eski, eski_metin)
    yazilan = {(a, yer): son for a, yerler in yazilan.items() for yer, (_, son) in yerler.items()}
    yanlis = [k for k, son in yazilan.items() if k not in bugun or not not_esle.ayni(son, bugun[k]) and son != bugun[k]]
    yazilmayan = [k for k in bugun if k not in yazilan]
    return len(yazilan) - len(yanlis), yazilmayan, yanlis


def buyuk_yama(klasor, paket):
    """Kaynağın kopyasını büyük yamadaki hâline getirir → (eşya tablosunu değiştiren işlev, beklenenler)."""
    def degistir(ad, islev):
        dosya = klasor / ad
        veri = json.loads(dosya.read_text(encoding="utf-8"))
        islev(veri)
        dosya.write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")

    kalkan_hero, degisen, koridoru_degisen = (h for h in paket["herolar"][3:6])
    asil = paket["herolar"][10]

    def hero(liste):
        liste[:] = [h for h in liste if h["id"] != kalkan_hero["id"]]
        for h in liste:
            if h["id"] == koridoru_degisen["id"]:
                h["lanes"] = [next(k for k in uret.KORIDORLAR if k not in h["lanes"])]
        liste.append({**next(h for h in liste if h["id"] == asil["id"]), "id": "Prova", "name": "Prova", "hero_id": 99999})
    degistir("hero.json", hero)
    degistir("cin.json", lambda c: c["heroList"].update({"99999": {**c["heroList"][str(asil["no"])], "heroId": "99999"}}))
    shutil.copy(klasor / "hero" / f"{asil['no']}.json", klasor / "hero" / "99999.json")

    def yetenek(veri):
        for y in veri["spells"][1:]:
            y["description"] = y["detail"] = "对敌人造成伤害"
    degistir(f"hero/{degisen['no']}.json", yetenek)

    parca = {t for x in paket["esyalar"] for t in x["tarif"]} | {x["donusur"] for x in paket["esyalar"]}
    bitmis = [x for x in paket["esyalar"] if x["kademe"] == 3 and not x["bot"] and x["id"] not in parca and not x["donusur"] and x["etki"]]
    kalkan, degisen_esya = {x["ad_en"] for x in bitmis[:5]}, bitmis[6]["ad_en"]

    def esya(tablo):
        tablo = {ad: x for ad, x in copy.deepcopy(tablo).items() if ad not in kalkan}
        tablo["Prova Blade"] = {**copy.deepcopy(tablo[bitmis[7]["ad_en"]]), "id": 99999}
        tablo[degisen_esya]["effects"] = {"pass": {"name": "New", "description": "Heals you for {{as|20 health}}."}}
        return tablo
    return esya, {"esya": len(paket["esyalar"]) - 5 + 1, "hero": len(paket["herolar"])}


def kaynak_provasi(kaynak, paket, notlar):
    """Değişmiş kaynakla üretim → sorunlar."""
    with tempfile.TemporaryDirectory() as k:
        klasor = Path(k) / "kaynak"
        shutil.copytree(kaynak, klasor)
        esya, beklenen = buyuk_yama(klasor, paket)
        asil = uret.lua.oku
        # Rün yama notuyla kalkar (kaynak daha yazıyor), eşya kaynaktan.
        run = next(r["id"] for r in paket["runler"] if r["yuva"])
        with mock.patch.object(uret.lua, "oku", lambda yazi: esya(asil(yazi))):
            yeni, bulgular = uret.uret(klasor, resim_bul=lambda adlar: {}, onceki=paket, notlar={**notlar, "kalkan": {"run": [run]}})
    sorun = [ileti for seviye, ileti in bulgular if seviye == "✗"]
    gecici = {x["id"] for alan in ALAN.values() for x in yeni[alan] if x["gecici"]}
    if (len(yeni["esyalar"]), len(yeni["herolar"])) != (beklenen["esya"], beklenen["hero"]) or run in {r["id"] for r in yeni["runler"]}:
        sorun.append(f"kayıt sayısı: eşya {len(yeni['esyalar'])}, hero {len(yeni['herolar'])}, beklenen {beklenen}")
    if not {"Prova", "prova_blade"} <= gecici:
        sorun.append("yeni hero ya da eşya geçici işaretlenmedi")
    return sorun


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--kaynak", type=Path, default=Path("kaynak"))
    a.add_argument("--paket", type=Path, default=Path("paket/veri.json"))
    a.add_argument("--notlar", type=Path)
    g = a.parse_args(argv)
    try:
        paket = json.loads(g.paket.read_text(encoding="utf-8"))
        yama = json.loads((g.kaynak / "cin.json").read_text(encoding="utf-8"))["version"]
        sayfalar = yama_notu.notlar(yama) if not g.notlar else sorted((d.stem, d.read_text(encoding="utf-8")) for d in g.notlar.glob("*.html"))
        ham, _ = uret.uret(g.kaynak, resim_bul=lambda adlar: {}, onceki=paket)
        notlar, _ = yama_notu.satirlari([(k, not_sayfa.oku(s, ham)) for k, s in sayfalar], ham)
        yetisen, yazilmayan, yanlis = not_provasi(notlar, ham, yama_notu.aciklamalar(g.kaynak))
        sorun = kaynak_provasi(g.kaynak, paket, not_esle.oku())
    except (OSError, ValueError, KeyError) as hata:
        print(f"SONUÇ: prova ✗ okunamadı: {type(hata).__name__}: {hata}")
        return 2
    for (tur, i), yer in yazilmayan:
        print(f"· yazılmadı {tur} {i} {yer}")
    for (tur, i), yer in yanlis:
        print(f"✗ yanlış yazıldı {tur} {i} {yer}")
    for s in sorun:
        print("✗ kaynak provası:", s)
    kotu = bool(yanlis or sorun or not yetisen)
    print(f"SONUÇ: prova {'✗' if kotu else '✓'} {len(sayfalar)} not: {yetisen} değer yetişti, {len(yazilmayan)} yazılmadı, {len(yanlis)} yanlış · "
          f"değişmiş kaynak: {len(sorun)} sorun")
    return 1 if kotu else 0


if __name__ == "__main__":
    sys.exit(main())
