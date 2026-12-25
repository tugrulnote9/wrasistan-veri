"""Heronun menzili (README "Menzil"): temel saldırının ve her yeteneğin ulaştığı uzaklık, oyun birimiyle."""

import re

ALANLAR = ("range", "target range")
YUVALAR = "1234"
DUNYA = 25000  # bütün harita ("Global"); PC verisinin de yazdığı sayı
EN_AZ = 100  # altı menzil değil, işaret ya da genişliktir
UZAK = 3000
MENZILLI = 350  # temel saldırısı bundan uzağa giden hero menzillidir
MODUL = "Module:ChampionDataWR/data"

# Kaynağın yazdığı sayı kullanma uzaklığıdır; bu yetenekler başka yerden vurur (WRAsistan K-74): topun, taretin ya da atılmanın
# vardığı yerden, uzayan ışınla ya da güçlenen temel saldırıyla. Hero → yuva → vurabildiği uzaklık; kaynakla büyüğü kalır.
UZAKTAN = {
    "Ahri": {"4": 600}, "Ashe": {"1": 625}, "Ezreal": {"3": 750}, "Heimerdinger": {"1": 875}, "Kindred": {"1": 500, "3": 500},
    "Orianna": {"2": 1050, "4": 1235}, "TwistedFate": {"2": 550}, "Viktor": {"3": 1025},
}


def saldiri(modul):
    """Wiki hero tablosu (Lua) → {resmî no: (wiki adı, saldırı menzili)}."""
    return {int(no): (ad, int(m)) for ad, no, m in re.findall(
        r'^  \["([^\n]+?)"\]\s*=\s*\{\n\s+\["id"\]\s*=\s*(\d+)(?:(?!\n  \}).)*?\["range"\]\s*=\s*(\d+)', modul, re.M | re.S)}


def sablon(ad, yuva):
    return f"Template:WR Data {ad}/{yuva}"


def _sayi(deger):
    if "global" in deger.lower():
        return DUNYA
    sade = re.sub(r"<!--.*?(-->|$)|\{\{WRtip\|[^{}]*\}\}", "", deger, flags=re.I)
    return next((int(s) for s in re.findall(r"(?<![\d.-])\d+", sade) if int(s) >= EN_AZ), None)


def yetenek(metin):
    """Yetenek şablonunun menzili; yoksa kendi çevresine etkisinin yarıçapı; o da yoksa None. İkincisi: kesin mi."""
    alan = {k.strip(): v for k, v in re.findall(r"^\s*\|\s*([a-z ]+?)\s*=[ \t]*(\S.*)$", metin, re.M)}
    m = next((s for a in ALANLAR if (s := _sayi(alan.get(a, "")))), None)
    return (m, True) if m else (_sayi(alan.get("effect radius", "")), False)


def uygula(herolar, wiki, pc, onceki=None):
    """Herolara `menzil` yazar: `v` temel saldırı, `1`–`4` yetenekler. Sıra: wiki menzili, PC menzili, wiki yarıçapı, temel
    saldırı. [wiki]: {resmî no: {"v": sayı, yuva: şablon}}; [pc]: {id: [saldırı, 1–4]}. PC'nin [UZAK] üstü sayısı çoğu kez
    "menzilsiz" demektir: yalnız menzilli heronun son yeteneğinde menzildir. Kaynağı olmayan heroda önceki paketinki kalır."""
    onceki = {h["id"]: h.get("menzil", {}) for h in onceki or ()}
    eksik = []
    for h in herolar:
        w, p = wiki.get(str(h["no"]), {}), pc.get(h["id"].lower())
        v = next((m for m in (w.get("v", 0), p[0] if p else 0) if m >= EN_AZ), None)
        if not v or not p:
            h["menzil"] = onceki.get(h["id"], {})
            if not h["menzil"]:
                eksik.append(h["id"])
            continue
        h["menzil"] = {"v": v}
        for y, m_pc in zip(YUVALAR, p[1:]):
            m, kesin = yetenek(w.get(y, ""))
            gecerli = EN_AZ <= m_pc < UZAK or m_pc >= UZAK and y == YUVALAR[-1] and v >= MENZILLI
            m = m if kesin else min(m_pc, DUNYA) if gecerli else m or v
            h["menzil"][y] = max(m, UZAKTAN.get(h["id"], {}).get(y, 0))
    return [("⚠", f"menzili bilinmeyen {len(eksik)} hero: {', '.join(eksik)}")] if eksik else []
