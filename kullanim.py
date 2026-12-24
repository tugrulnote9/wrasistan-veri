#!/usr/bin/env python3
"""Yetenek miktarının dövüşte kaç kez işlediği (README "Kullanım sayısı"): `sayi` miktarlarına `kez`, `nasil`, `yerine`, `surer`, `ulti` yazar.

Kullanım: python3 kullanim.py [--kaynak DİZİN] ozet [-n SAYI] [HERO…] | denetle | muhurle
  ozet      yargı bekleyen (ya da adı verilen heroların) yetenekleri: miktarlar, elle yazım, kaynak metin
  denetle   kullanim.json miktarlarla ve kaynağın bugünkü metniyle tutuyor mu
  muhurle   elle yazılmış yargılara metnin izini işler (metin yeniden okunduktan sonra)
Betik yalnız sorulacak yeri bulur; kaç kez sayılacağı elle yazılır. Yargısı olmayan yetenek temkinli sayılır.
Son satır: SONUÇ: <komut> ✓|✗ …   Çıkış: 0 temiz · 1 bulgu var · 2 kaynak hatası.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

import sayi

DOSYA = Path(__file__).parent / "kullanim.json"
BIRIM = re.compile(r"([vt]?)(\d+(?:\.\d+)?|\.\d+)(?:\+(\d+)u)?([ay]?)")
EK = {"a": "yerine", "y": "surer"}
NASIL = {"v": "saldiri", "t": "tum"}
TEKRAR = re.compile(r"每[\d.]*秒|每次|每[颗枚支道层根把发块片段]|每第|每隔|第[二三四]|\d+(?:次|段|发|枚|道|层)|再次|多次|两次")
KUME = {"iyi": "iyi", "kalkan": "kalkan"}  # ötekiler hasar


def oku(dosya=DOSYA):
    return json.loads(dosya.read_text(encoding="utf-8"))


def coz(yazim):
    """"1,v.33,2a" → miktar başına {kez, nasil, yerine}; olağan değer (bir kez) yazılmaz. Biçim bozuksa None."""
    sonuc = []
    for p in yazim.split(","):
        if not (m := BIRIM.fullmatch(p)):
            return None
        x, kez = {}, float(m[2])
        if kez != 1:
            x["kez"] = int(kez) if kez == int(kez) else kez
        if m[1]:
            x["nasil"] = NASIL[m[1]]
        if m[3]:
            x["ulti"] = int(m[3])
        if m[4]:
            x[EK[m[4]]] = True
        sonuc.append(x)
    return sonuc


def iz(ham):
    """Metnin sayılar dışındaki özeti: yamada yalnız sayı değişirse yargı geçerli kalır."""
    return hashlib.sha256(re.sub(r"[\d.]+", "", sayi.metin(ham)).encode()).hexdigest()[:6]


def belirsiz(yuva, s, ham):
    """Bir kullanımda her miktarın bir kez işlediği kesin değil: yargı ister."""
    kumeler = [KUME.get(e["tur"], "hasar") for e in s.get("etki", ())]
    cumleler = "，".join(c for c in re.split("[，。；;]", sayi.metin(ham)) if not re.search("野怪|小兵", c))
    return bool(kumeler) and (yuva == "I" or "cd" not in s or len(set(kumeler)) < len(kumeler) or bool(TEKRAR.search(cumleler)))


def temkinli(yuva, s):
    """Yargısız yetenek: pasif sayılmaz, etkin yetenekte her türün ilk miktarı bir kez."""
    sonuc, gorulen = [], set()
    for e in s["etki"]:
        k = KUME.get(e["tur"], "hasar")
        sonuc.append({"kez": 0} if yuva == "I" or k in gorulen else {})
        gorulen.add(k)
    return sonuc


def isle(yuva, s, ham, kayit):
    """[s]'nin miktarlarına yazar; sorun iletisi ya da None döner. [kayit]: "yazım@iz" ya da None."""
    if not s.get("etki"):
        return "miktarı olmayan yetenekte yargı" if kayit else None
    yazim, _, muhur = (kayit or "").partition("@")
    birimler, sorun = coz(yazim) if yazim else None, None
    if birimler is None or len(birimler) != len(s["etki"]):
        sorun = "yazım miktarlarla tutmuyor" if yazim else "yargı bekliyor" if belirsiz(yuva, s, ham) else None
        birimler = temkinli(yuva, s) if sorun else [{}] * len(s["etki"])
    elif muhur != iz(ham):
        sorun = "metin değişti"
    for e, b in zip(s["etki"], birimler):
        e.update(b)
    return sorun


def _satirlar(kaynak, adlar=()):
    """(hero, yuva, sayılar, kaynak metin) her yetenek için."""
    import uret  # döngüsel içe aktarma: uret bu modülü yükler

    herolar = [h for h in uret.hero_listesi(kaynak) if not adlar or h["id"] in adlar]
    for h, ham, yetenekler in sayi._herolar(herolar, kaynak, sayi.oku()):
        for (y, (s, _, _)), k in zip(yetenekler.items(), ham["spells"]):
            yield h["id"], y, s, (k.get("detail") or [""])[0]


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--kaynak", type=Path, default=Path("kaynak"))
    a.add_argument("komut", choices=("ozet", "denetle", "muhurle"))
    a.add_argument("-n", type=int, default=20, help="ozet: en çok kaç yetenek")
    a.add_argument("hero", nargs="*")
    g = a.parse_args(argv)
    try:
        elle, satirlar = oku(), list(_satirlar(g.kaynak, g.hero))
    except (OSError, ValueError, KeyError) as hata:
        print(f"SONUÇ: {g.komut} ✗ kaynak okunamadı: {type(hata).__name__}: {hata}")
        return 2
    n = bulgu = 0
    for hero, y, s, ham in satirlar:
        kayit = elle.get(hero, {}).get(y)
        if g.komut == "muhurle" and kayit:
            kayit = elle[hero][y] = kayit.partition("@")[0] + "@" + iz(ham)
        gorunen = sayi.yaz(s)
        sorun = isle(y, s, ham, kayit)
        bulgu += bool(sorun)
        if n < g.n and (sorun or g.komut == "ozet" and g.hero):
            n += 1
            print(f"{hero} {y} · {gorunen} · {kayit or '-'}" + (f" · ✗ {sorun}" if sorun else "")
                  + (f"\n  {sayi.metin(ham)}" if g.komut == "ozet" else ""))
    fazla = [] if g.hero else sorted(f"{h} {y}" for h, ys in elle.items() for y in ys if (h, y) not in {x[:2] for x in satirlar})
    if fazla:
        print("✗ pakette olmayan: " + ", ".join(fazla))
    if g.komut == "muhurle":
        yaz(elle)
    kirik = bulgu + len(fazla)
    print(f"SONUÇ: {g.komut} {'✗' if kirik else '✓'} {sum(map(len, elle.values()))} yargı · bulgu {kirik}")
    return 1 if kirik else 0


def yaz(elle, dosya=DOSYA):
    dosya.write_text("{\n" + ",\n".join(f" {json.dumps(h)}: {json.dumps(ys)}" for h, ys in sorted(elle.items())) + "\n}\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
