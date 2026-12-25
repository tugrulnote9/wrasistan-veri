#!/usr/bin/env python3
"""Veriyi resmî Türkçe yama notlarından günceller (README "Yama notundan güncelleme"; WRAsistan K-59, P2-10).

Kullanım: python3 yama_notu.py [--dene] [--kaynak DİZİN] [--paket DOSYA]      (--dene: dosya yazmaz; bütün satırları durumuyla basar)
Ağ ister. Kaynağın yamasından bugüne bütün notları (7.3, 7.3a…) sırayla okur; resmî dosyanın gerisinde kaldığı taban değerleri
oyun.json'un `taban` bölümüne, yetenek, eşya ve rün sayılarını not.json'a yazar (ikisi de her seferinde baştan kurulur).
Kararsız kaldığı satıra dokunmaz: taban satırı "bakılacak" diye yazılır, ötekiler not.json'un `satir` listesine girer.
Son satır: SONUÇ: yama_notu ✓|✗ …   Çıkış: 0 temiz · 2 kaynak hatası.
"""

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import ad_ara
import metin
import not_esle
import not_sayfa
import oyun
import sayi
import uret
import yetenek_metin

BASLIK = "tabannitelikler"
# Satır adı ("Taban …" sözcüğü bazı notlarda düşer) → (paketteki alan, sırası, çarpan): 0 seviye 1 değeri, 1 seviye başına
# artış, None tek sayı.
ALAN = {
    "tabancan": ("hp", 0, 1), "seviyebaşınacan": ("hp", 1, 1),
    "tabanmana": ("mana", 0, 1), "seviyebaşınamana": ("mana", 1, 1),
    "tabanzırh": ("zirh", 0, 1), "seviyebaşınazırh": ("zirh", 1, 1),
    "tabanbüyüdirenci": ("direnc", 0, 1), "seviyebaşınabüyüdirenci": ("direnc", 1, 1),
    "tabansaldırıgücü": ("ad", 0, 1), "seviyebaşınasaldırıgücü": ("ad", 1, 1), "saldırıgücübüyümeoranı": ("ad", 1, 1),
    "tabancanyenilenmesi": ("can_yen", 0, 1), "tabanmanayenilenmesi": ("mana_yen", 0, 1),
    "tabansaldırıhızı": ("hiz_taban", None, 1),
    "tabanilavesaldırıhızı": ("hiz", 0, 100), "seviyebaşınasaldırıhızı": ("hiz", 1, 100),
    "harekethızı": ("yuru", None, 1), "tabansaldırımenzili": ("menzil", None, 100),
}
KISA = {a.removeprefix("taban"): a for a in ("tabancan", "tabanmana", "tabanzırh", "tabanbüyüdirenci", "tabansaldırıgücü")}
# Taban saldırı hızıyla aynı sayı: ayrı alanı yok.
AYNI = {"saldırıhızıoranı"}
# Notun yanlış yazdığı satır (hero, satır) → doğrusu.
YAZIM = {
    ("Shyvana", "Seviye Başına Can Yenilenmesi: 9 → 12"): "Taban Can Yenilenmesi: 9 → 12",  # artış değil: kaynakta taban 12, artış 0,81
    ("RekSai", "Seviye Başına Saldırı Hızı: 0,1 → 0,2"): "Seviye Başına Saldırı Hızı: 0,01 → 0,02",  # kaynak %1 yazıyor; %10 olamaz
    ("Graves", "Taban İlave Saldırı Hızı: 0"): "Taban İlave Saldırı Hızı: 0,15",  # oyunda 0,83 → 1,04: kaynağın %15'i doğru
}
# Notun hiç yazmadığı ya da yanlış bıraktığı değer, oyunun hero ekranından (seviye 1 ve 15): okunduğu sıradaki son not →
# değişiklikler. Sonraki notlar üstüne yazar.
OYUNDAN = {
    "7.3h": [("Hwei", "hiz_taban", None, None, 0.658), ("Sylas", "hiz_taban", None, None, 0.645),
            ("RekSai", "hiz_taban", None, None, 0.667), ("RekSai", "hp", 1, 128, 134)],
    "7.3i": [("Vladimir", "zirh", 0, 34, 32)],  # hiçbir not yazmadı
}
SATIR = re.compile(r"([^:→]+?)\s*:\s*(?:(\d+(?:,\d+)?)\s*→\s*)?(\d+(?:,\d+)?)")
YUVARLAMA = {"hiz": 0.051}  # not üç basamak yazar: kaynağın %1,59'u notta 0,016


def sade(ad):
    return re.sub(r"[^a-zçğıöşü0-9]", "", ad.replace("İ", "i").replace("I", "ı").lower())


def hero_adi(ad):
    """Büyük harfli başlıkta ı ile i ayrılmaz ("IRELIA")."""
    return sade(ad).replace("ı", "i")


def _sayi(yazi, kat):
    return sayi._yalin(round(float(yazi.replace(",", ".")) * kat, 4))


def taban_mi(s):
    """Heronun taban değer satırı mı; bazı notlar "Taban Nitelikler" başlığını atlayıp adın altına yazar."""
    return s.tur == "hero" and (s.taban or not s.alt and _alan(s.metin.split(":")[0]) is not None)


def _alan(ad):
    ad = sade(ad)
    return ALAN.get(KISA.get(ad, ad))


def degisiklikler(satirlar):
    """Notun satırları (not_sayfa.Satir) → ([(hero, alan, sıra, eski | None, yeni)], tanınmayan satırlar)."""
    sonuc, tanimsiz = [], []
    for s in filter(taban_mi, satirlar):
        m = SATIR.fullmatch(YAZIM.get((s.id, s.metin), s.metin))
        if alan := m and _alan(m[1]):
            ad, sira, kat = alan
            if ad == "yuru" and float(m[3].replace(",", ".")) < 10:  # "3,45 → 3,5": aynı birim, yüzde biri
                kat = 100
            sonuc.append((s.id, ad, sira, _sayi(m[2], kat) if m[2] else None, _sayi(m[3], kat)))
        elif not m or sade(m[1]) not in AYNI:
            tanimsiz.append(f"{s.id}: {s.metin}")
    return sonuc, tanimsiz


def _ayni(a, b, alan):
    return a == b or None not in (a, b) and abs(a - b) < YUVARLAMA.get(alan, 0.001)  # kaynak 629,9999 da yazar


def karsilastir(zincir, kaynak):
    """Bütün notların değişiklikleri (yama sırasıyla) ve kaynağın değerleri (hero → alan → değer) → (düzeltmeler, bakılacaklar).
    Kaynak son değerdeyse iş yok; notun eski ya da ara değerindeyse son değer yazılır; hiçbiri değilse dokunulmaz."""
    alanlar = {}
    for hero, alan, sira, eski, yeni in zincir:
        gecmis = alanlar.setdefault((hero, alan, sira), [])
        gecmis += [eski, yeni] if eski is not None else [yeni]
    sonuc, bakilacak = {}, []
    for (hero, alan, sira), gecmis in alanlar.items():
        ham = kaynak[hero].get(alan)
        simdi, son = ham if sira is None or ham is None else ham[sira], gecmis[-1]
        if _ayni(simdi, son, alan):
            continue
        if alan != "hiz_taban" and not any(_ayni(simdi, g, alan) for g in gecmis):  # taban saldırı hızını kaynak hiç yazmaz
            bakilacak.append(f"{hero} {alan}{'' if sira is None else f'.{sira}'}: notta {' → '.join(map(str, gecmis))}, kaynakta {simdi}")
            continue
        kayit = sonuc.setdefault(hero, {}).setdefault(alan, [ham, ham if sira is None else [*ham]])
        if sira is None:
            kayit[1] = son
        else:
            kayit[1][sira] = son
    return sonuc, bakilacak


def kaynak_degerleri(klasor, herolar):
    """Hero → resmî dosyanın taban değerleri ve wiki'nin saldırı menzili (düzeltme uygulanmamış)."""
    menziller = json.loads((klasor / "menzil.json").read_text(encoding="utf-8"))
    return {h["id"]: {**sayi.taban(json.loads((klasor / "hero" / f"{h['no']}.json").read_text(encoding="utf-8"))["hero"]),
                      "menzil": menziller.get(str(h["no"]), {}).get("v")} for h in herolar}


def yayinda(sayfa, simdi):
    """Not yamadan önce yayımlanabilir: günü gelmemiş yama oyunda yoktur. Tarihsiz sayfa yayında sayılır."""
    m = re.search(r'dateTime="([0-9T:.-]+)Z"', sayfa)
    return not m or datetime.fromisoformat(m[1]).replace(tzinfo=timezone.utc) <= simdi


def notlar(yama, simdi=None):
    """Kaynağın yamasından bugüne notlar, yama sırasıyla: [(ad, sayfa)]. Not kaynaktan önce de çıkar: 7.4'ün notu, kaynak
    daha 7.3 derken işlenir."""
    adres, simdi = ad_ara.SITE % "tr-tr", simdi or datetime.now(timezone.utc)
    adlar = ad_ara.yamalar(ad_ara.indir(adres))
    secili = sorted((k for k in adlar if ad_ara.yama_sirasi(k) >= ad_ara.yama_sirasi(yama)), key=ad_ara.yama_sirasi)
    sayfalar = [(k, ad_ara.indir(f"{adres}{adlar[k]}/")) for k in secili]
    return [(k, s) for k, s in sayfalar if yayinda(s, simdi)]


def aciklamalar(klasor):
    """tür → id → (açıklama şablonu, sayıları)"""
    kaynak, elle = metin.kaynak_oku(klasor), metin.oku()
    return {t: {i: (k["tr"], metin.SAYI.findall(metin.sec(k, kaynak[t][i]))) for i, k in elle[t].items() if kaynak[t].get(i)}
            for t in metin.TURLER} | {"hero": yetenek_metin.oku()}


def satirlari(okunan, paket):
    """[(yama, Okuma)] → ([(yama, taban dışı satırlar)], [(yama, Okuma)]): notun başka adla andığı eşya değerinden tanınmış."""
    okumalar = []
    for k, o in okunan:
        adlar = not_esle.tani(o.kacan, paket["esyalar"])
        bulunan = [s._replace(id=adlar[s.id]) for s in o.kacan if s.id in adlar and len(not_sayfa.OK.split(s.metin)) == 2]
        okumalar.append((k, o._replace(satirlar=o.satirlar + bulunan, kacan=[s for s in o.kacan if s.id not in adlar])))
    return [(k, [s for s in o.satirlar if not taban_mi(s)]) for k, o in okumalar], okumalar  # taban değerin kendi tablosu var


def sayilar(klasor, paket, okunan):
    """Yetenek, eşya ve rün satırları → not.json. Dayanak, notsuz üretilen pakettir: kaynak + oyunda okunan."""
    ham, _ = uret.uret(klasor, resim_bul=lambda adlar: {}, onceki=paket)
    satirlar, okumalar = satirlari(okunan, ham)
    if len(satirlar) > 1 and not any(s for _, s in satirlar):  # biçimi değişen site bilinen düzeltmeleri silmesin
        raise ValueError(f"{len(satirlar)} notun hiçbirinde yetenek, eşya ya da rün satırı okunamadı")
    oyunda = oyun.oku()
    kayitlar = {(t, i) for t in ("esya", "run") for i in oyunda.get(t, ())}
    return not_esle.kayda(not_esle.isle(satirlar, ham, aciklamalar(klasor), (oyunda["yama"], kayitlar)), okunan[-1][0],
                          not_esle.topla(okumalar, ham))


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--kaynak", type=Path, default=Path("kaynak"))
    a.add_argument("--paket", type=Path, default=Path("paket/veri.json"))
    a.add_argument("--dene", action="store_true")
    g = a.parse_args(argv)
    try:
        paket = json.loads(g.paket.read_text(encoding="utf-8"))
        kaynak, bakilacak, veri = kaynak_degerleri(g.kaynak, paket["herolar"]), [], oyun.oku()
        # Taban saldırı hızının tek kaynağı eski notlardır: yeni yamanın notu yazmıyorsa bilinen değer kalır.
        zincir = [(h, "hiz_taban", None, None, k["hiz_taban"][1]) for h, k in veri[oyun.TABAN].items() if h in kaynak and "hiz_taban" in k]
        eldeki = len(zincir)
        okunan = notlar(json.loads((g.kaynak / "cin.json").read_text(encoding="utf-8"))["version"])
        if not okunan:
            raise ValueError(f"{paket['yama']} yamasının notu bulunamadı")
        okunan = [(ad, not_sayfa.oku(sayfa, paket)) for ad, sayfa in okunan]
        for ad, o in okunan:
            yeni, tanimsiz = degisiklikler(o.satirlar)
            zincir += yeni + [d for d in OYUNDAN.get(ad, []) if d[0] in kaynak]
            bakilacak += [f"{ad} {t} (satır tanınmadı)" for t in tanimsiz]
        if len(okunan) > 1 and len(zincir) == eldeki:  # bölüm baştan kurulur: biçimi değişen site bilinen düzeltmeleri silmesin
            raise ValueError(f"{len(okunan)} notun hiçbirinde taban değer okunamadı")
        islenen = sayilar(g.kaynak, paket, okunan)
    except (OSError, ValueError, KeyError) as hata:
        print(f"SONUÇ: yama_notu ✗ okunamadı: {type(hata).__name__}: {hata}")
        return 2
    duzeltme, ayrik = karsilastir(zincir, kaynak)
    veri[oyun.TABAN] = duzeltme
    if not g.dene:
        oyun.yaz(veri)
        not_esle.yaz(islenen)
    for hero, alanlar in sorted(duzeltme.items()):
        if degisen := [f"{k} {e} → {y}" for k, (e, y) in alanlar.items() if k != "hiz_taban"]:
            print("·", hero, " · ".join(degisen))
    for b in bakilacak + ayrik:
        print("⚠ bakılacak", b)
    for tur, kayitlar in islenen["deger"].items():
        for i, yerler in kayitlar.items():
            print("·", i, " · ".join(f"{yer} {ilk} → {son}" for yer, (ilk, son) in yerler.items()))
    son = [x for x in islenen["satir"] if g.dene or x["yama"] == islenen["yama"]]
    for x in son:
        print(f"⚠ sayıya işlenmedi {x['yama']} ({x['durum']}) {x['id']} {x['alt']} · {x['metin']}")
    for x in islenen["kacan"] if g.dene else ():
        print(f"⚠ kaydı bulunamadı {x['yama']} {x['ad']} {x['alt']} · {x['metin']}")
    if islenen["yeni"]:
        print("⚠ notta olup veride olmayan:", ", ".join(islenen["yeni"]))
    if islenen["kalkan"]:
        print("· oyundan kalkan:", ", ".join(i for k in islenen["kalkan"].values() for i in k))
    hizsiz = sorted(set(kaynak) - {h for h, k in duzeltme.items() if "hiz_taban" in k})
    if hizsiz:
        print("⚠ taban saldırı hızı bilinmiyor:", ", ".join(hizsiz))
    print(f"SONUÇ: yama_notu ✓ {len(okunan)} not ({okunan[0][0]}–{okunan[-1][0]}) · {len(zincir) - eldeki} değer okundu · düzeltilen "
          f"{sum(k != 'hiz_taban' for v in duzeltme.values() for k in v)} taban değer, {len(kaynak) - len(hizsiz)} saldırı hızı · "
          f"bakılacak {len(bakilacak) + len(ayrik)} · yetenek, eşya, rün {sum(len(y) for k in islenen['deger'].values() for y in k.values())} "
          f"değer, sayıya işlenmeyen {len(islenen['satir'])} satır (son notta "
          f"{sum(x['yama'] == islenen['yama'] for x in son)}) · kaydı bulunamayan {len(islenen['kacan'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
