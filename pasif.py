#!/usr/bin/env python3
"""Eşya ve rün pasiflerinin sayısı (README "Pasifler"): açıklamanın her satırı ya hesaba girer ya da nedeniyle dışarıda kalır.

Kullanım: python3 pasif.py [--kaynak DİZİN] ozet [-n SAYI] [ID…] | ekle [DOSYA] | denetle
  ozet      yargısı olmayan ya da anlatımı değişen (ya da adı verilen) kayıtlar: açıklama satırları ve elle yazım
  ekle      `id | satır | satır…` satırlarını sınar, mühürler, pasif.json'a yazar
  denetle   pasif.json açıklama satırlarıyla ve kaynağın bugünkü metniyle tutuyor mu
Son satır: SONUÇ: <komut> ✓|✗ …   Çıkış: 0 temiz · 1 bulgu var · 2 kaynak hatası.
"""

import argparse
import json
import re
import sys
from pathlib import Path

import metin

DOSYA = Path(__file__).parent / "pasif.json"

# Sayıya dökülmeyen satırın nedeni: etkisi etikette (`etki`) sayılır ya da ölçü dövüşünün dışındadır.
DISARIDA = ("yara", "kalkan_kir", "buyu_kalkani", "arin", "yavaslat", "takim", "metanet", "hareket", "gorus", "mana", "altin",
            "menzil", "sihirdar", "yenilenme", "orman", "kule", "yan", "sinir", "bagli")
OZELLIK = ("ad", "ap", "hp", "zirh", "direnc", "mana", "as", "ah", "ah_temel", "ah_ulti", "krit", "hsp", "calma", "kritik_hasari")
HASAR = ("fiz", "buyu", "gercek", "uyum")
OTEKI = ("iyi", "kalkan", "kalkan_fiz", "kalkan_buyu", "artis", "artis_buyu", "artis_yetenek", "artis_saldiri", "artis_ulti",
         "kir_zirh", "kir_direnc", "kir_direnc_duz", "azalt", "azalt_saldiri", "azalt_kritik", "kes_as", "ulas", "durgun", "can_gucu", "yinele")
TURLER = OZELLIK + HASAR + OTEKI
ORAN = ("ad", "ad_ek", "ad_taban", "ap", "hp", "hp_ek", "hp_taban", "zirh", "zirh_ek", "direnc", "direnc_ek", "mana", "kritik")
OLCU = ("azami", "simdiki", "eksik", "oz_azami", "oz_eksik")
TETIK = ("saldiri", "yetenek", "isabet", "kilic", "ulti", "kk", "destek", "atilma", "aktif", "az", "darbe", "vurulunca", "sn",
         "yak", "dol", "yigin", "bir", "esik", "hedef_alt", "hedef_ust", "uzak", "hedef_can", "oldur", "dolu", "oz_alt", "oz_ust",
         "vurus", "vurus_tam", "yigin_tam", "yet_yigin")
KIM = {"y": "yakin", "m": "menzilli", "f": "fiz", "b": "buyu"}

SAYI = r"(?:\{\d+\}|\d+(?:\.\d+)?)"
TERIM = re.compile(rf"({SAYI})(?:-({SAYI}))?(%?)([a-z_]*)")
PARCA = re.compile(rf"(?:([ymfb]):)?([a-z_]+) (\S+)((?: \S+)*)")
EK = re.compile(rf"\*(?P<kat>-?{SAYI}%?)|@(?P<tetik>[a-z_]+)(?::(?P<n>{SAYI}))?(?::(?P<pencere>{SAYI}))?(?:/(?P<cd>{SAYI})(?:-(?P<cd2>{SAYI}))?)?"
                rf"|~(?P<sure>{SAYI})|(?P<birikim>birikim)")


class Bozuk(ValueError):
    pass


def coz(yazim, sayilar):
    """Bir pasif ("buyu {3}+{4}ap @yetenek/{5}") → paketteki kaydı; `{n}` kaynağın n. sayısıdır, çıplak sayı yargıdır."""
    if not (m := PARCA.fullmatch(yazim)):
        raise Bozuk(f"yazım {yazim!r}")

    def sayi(s):
        d = float(sayilar[int(s[1:-1]) - 1] if s[0] == "{" else s)
        return int(d) if d == int(d) else d
    kim, tur, deger, ekler = m.groups()
    if tur not in TURLER:
        raise Bozuk(f"bilinmeyen tür {tur!r}")
    x = {"tur": tur, **({"kim": KIM[kim]} if kim else {})}
    for t in deger.split("+"):
        if not (d := TERIM.fullmatch(t)):
            raise Bozuk(f"değer {t!r}")
        a, b, yuzde, olcek = d.groups()
        if yuzde and olcek in OLCU and "taban" not in x:
            x.update(taban=sayi(a), olcu=olcek)
        elif olcek in ORAN and not yuzde and not b:
            x.setdefault("oran", {})[olcek] = round(sayi(a) / 100, 6)
        elif not olcek and not yuzde and "taban" not in x:
            x["taban"] = [sayi(a), sayi(b)] if b else sayi(a)
        else:
            raise Bozuk(f"değer {t!r}")
    def kat(s):  # `*3` üç katı · `*{4}%` yüzde dördüncü sayısı · `*-{4}%` o kadar azı
        k = sayi(s.strip("-%")) / (100 if s[-1] == "%" else 1)
        return 1 - k if s[0] == "-" else k
    for e in ekler.split():
        if not (d := EK.fullmatch(e)):
            raise Bozuk(f"ek {e!r}")
        g = {k: v for k, v in d.groupdict().items() if v}
        if "kat" in g:
            k = round(x.get("kat", 1) * kat(g.pop("kat")), 6)
            x["kat"] = int(k) if k == int(k) else k
        if g.get("tetik", TETIK[0]) not in TETIK:
            raise Bozuk(f"bilinmeyen tetik {g['tetik']!r}")
        if "cd2" in g:
            g["cd"] = [sayi(g["cd"]), sayi(g.pop("cd2"))]
        x.update({k: True if k == "birikim" else sayi(v) if k != "tetik" and isinstance(v, str) else v for k, v in g.items()})
    return x


def satirlari_coz(satirlar, kaynak):
    """Açıklama satırı başına yazım → paketin `pasif` listesi. Satır ya pasifler (`;` ile) ya da `-neden`."""
    sayilar, sonuc = metin.SAYI.findall(kaynak), []
    for s in satirlar:
        if s.startswith("-"):
            if s[1:] not in DISARIDA:
                raise Bozuk(f"bilinmeyen neden {s!r}")
        else:
            sonuc += [coz(p.strip(), sayilar) for p in s.split(";")]
    return sonuc


def sorun(ham, aciklama, kaynak):
    """None: sağlam; yoksa kaydın kaynakla tutmayan yanı."""
    if ham.get("iz") != metin.iz(kaynak):
        return "anlatım değişti"
    if len(ham["satir"]) != len(aciklama["tr"].split("\n")):
        return f"{len(ham['satir'])} satır yargı, açıklama {len(aciklama['tr'].splitlines())} satır"
    try:
        satirlari_coz(ham["satir"], kaynak)
    except (Bozuk, IndexError) as hata:
        return str(hata)
    return None


def kapsamda(x):
    """Ara parçanın pasifi sayılmaz: bitmiş eşya, bot ve rün."""
    return x.get("kademe", 3) >= 3 or x.get("bot", False)


def uygula(kayitlar, tur, kaynak, elle=None, metinler=None, onceki=None):
    """Kayıtlara `pasif` yazar. Yargısı olmayan ya da anlatımı değişen kayıtta önceki paketinki sürer. Döner: bulgular."""
    elle = (elle if elle is not None else oku())[tur]
    metinler = (metinler if metinler is not None else metin.oku())[tur]
    onceki = {x["id"]: x.get("pasif", []) for x in onceki or ()}
    bekleyen = []
    for x in kayitlar:
        ikili, ham, aciklama = kaynak[tur].get(x["id"]), elle.get(x["id"]), metinler.get(x["id"])
        x["pasif"] = []
        if not ikili or not kapsamda(x):
            continue
        if ham and aciklama and not sorun(ham, aciklama, k := metin.sec(aciklama, ikili)):
            x["pasif"] = satirlari_coz(ham["satir"], k)
        else:
            bekleyen.append(x["id"])
            x["pasif"] = onceki.get(x["id"], [])
    ad = {"esya": "eşya", "run": "rün"}[tur]
    return [("⚠", f"pasifi sayılmayan {len(bekleyen)} {ad}: {', '.join(bekleyen)} (pasif.py ozet)")] if bekleyen else []


# ── pasif.json ───────────────────────────────────────────────────────────

def oku(dosya=DOSYA):
    veri = json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else {}
    return {tur: veri.get(tur, {}) for tur in metin.TURLER}


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--kaynak", type=Path, default=Path("kaynak"))
    a.add_argument("komut", choices=("ozet", "ekle", "denetle"))
    a.add_argument("-n", type=int, default=20, help="ozet: en çok kaç kayıt")
    a.add_argument("ad", nargs="*", help="ozet: id'ler · ekle: satır dosyası (yoksa standart girdi)")
    g = a.parse_args(argv)
    try:
        import uret  # döngüsel içe aktarma: uret bu modülü yükler
        kaynak, elle, metinler = metin.kaynak_oku(g.kaynak), oku(), metin.oku()
        _, esyalar, runler, _, _ = uret.esya_run(g.kaynak, {}, {})
    except (OSError, ValueError, KeyError) as hata:
        print(f"SONUÇ: {g.komut} ✗ kaynak okunamadı: {type(hata).__name__}: {hata}")
        return 2
    kapsam = {x["id"]: (t, metinler[t][x["id"]], metin.sec(metinler[t][x["id"]], kaynak[t][x["id"]]))
              for t, liste in zip(metin.TURLER, (esyalar, runler)) for x in liste
              if kapsamda(x) and x["id"] in kaynak[t] and x["id"] in metinler[t]}
    return {"ozet": ozet, "ekle": ekle, "denetle": denetle}[g.komut](kapsam, elle, g)


def _bulgular(kapsam, elle):
    sonuc = {i: sorun(elle[t][i], m, k) if i in elle[t] else "yargı bekliyor" for i, (t, m, k) in kapsam.items()}
    sonuc.update({i: "kapsamda böyle kayıt yok" for t in elle for i in elle[t] if i not in kapsam})
    return {i: s for i, s in sonuc.items() if s}


def ozet(kapsam, elle, g):
    bulgu = _bulgular(kapsam, elle)
    for i in [i for i in g.ad if i in kapsam] or [i for i in bulgu if i in kapsam][:g.n]:
        t, m, k = kapsam[i]
        print(f"{i}\n  K {k}\n  T {metin.doldur(m['tr'], k)}" + (f"\n  P {' | '.join(elle[t][i]['satir'])}" if i in elle[t] else ""))
    print(f"SONUÇ: ozet ✓ {len(kapsam)} kayıt · bekleyen {len(bulgu)}")
    return 0


def ekle(kapsam, elle, g):
    satirlar = (Path(g.ad[0]).read_text(encoding="utf-8") if g.ad else sys.stdin.read()).splitlines()
    hatali = yazilan = 0
    for ad, *govde in ([p.strip() for p in s.split("|")] for s in satirlar if s.strip() and not s.startswith("#")):
        try:
            if ad not in kapsam:
                raise Bozuk("kapsamda böyle kayıt yok")
            t, m, k = kapsam[ad]
            kayit = {"satir": [metin.yerlestir(s, k)["tr"] if s else s for s in govde], "iz": metin.iz(k)}
            if s := sorun(kayit, m, k):
                raise Bozuk(s)
        except (Bozuk, metin.Kullanim) as hata:
            print(f"✗ {ad}: {hata}")
            hatali += 1
            continue
        elle[t][ad] = kayit
        yazilan += 1
    metin.yaz(elle, DOSYA)
    print(f"SONUÇ: ekle {'✗' if hatali else '✓'} yazılan {yazilan} · hatalı {hatali}")
    return 1 if hatali else 0


def denetle(kapsam, elle, g):
    bulgu = _bulgular(kapsam, elle)
    for i, s in list(bulgu.items())[:g.n]:
        print(f"✗ {i}: {s}")
    print(f"SONUÇ: denetle {'✗' if bulgu else '✓'} {len(kapsam) - len(bulgu)}/{len(kapsam)} kayıt · bulgu {len(bulgu)}")
    return 1 if bulgu else 0


if __name__ == "__main__":
    sys.exit(main())
