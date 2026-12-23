#!/usr/bin/env python3
"""Eşya ve rün etki etiketleri: wiki metninden sinyal çıkarır; elle etiketi (etki.json) denetler, mühürler.

Kullanım: python3 etki.py [--kaynak DİZİN] ozet [-n SAYI] [AD…] | metin AD | denetle | muhurle [AD…]
  ozet      etiketsiz eşya ve rünlerin (ya da adı verilenlerin) sinyali ve sade metni
  metin     tek eşya ya da rünün sade metni (anlaşmazlıkta okunur)
  denetle   etki.json: biçim, etiketin sinyali var mı, mühür güncel mi
  muhurle   denetimi geçen kayda o anki sinyalin izini yazar (adsız: izi olmayan ya da eskimiş hepsi)
AD eşya ya da rün id'sidir. Etiket yargıdır, oturumda elle yazılır; sinyal olgudur (README "Etkiler").
Son satır: SONUÇ: <komut> ✓|✗ …   Çıkış: 0 temiz · 1 ✗ var · 2 kullanım ya da kaynak hatası.
"""

import argparse
import json
import re
import sys
from pathlib import Path

import lua
from etiket import Kullanim, iz

DOSYA = Path(__file__).parent / "etki.json"
TURLER = ("esya", "run")
# Etki anahtarı → wiki metnindeki (sadeleşmiş, küçük harf) karşılığı. Anahtarların anlamı README "Etkiler"de.
ESYA = {
    # rakibe karşı
    "yara": r"grievous wounds", "kalkan_kir": r"reducing their active shield", "buyu_kalkani": r"spell shield",
    "durgunluk": r"stasis", "arin": r"(?:cleanse|remove) all crowd control", "dirilis": r"resurrect",
    "can_simidi": r"would reduce you below|is instead dealt as",
    "buyu_emer": r"magic damage shield|absorbs [^.]*magic damage|taking ability damage",
    "kritik_kes": r"damage from critical strikes",
    "saldiri_kes": r"reduce attack speed of enemy|reduces damage from champion attacks", "diken": r"damage to the attacker",
    "zirh_del": r"armor (?:reduction|penetration)",
    "direnc_del": r"magic (?:resistance reduction|penetration)|reduces their magic resistance"
                  r"|magic damage against enemy champions[^.]*is increased",
    "can_yuzde": r"target's (?:current|maximum) health", "yavaslat": r"\bslow(?:s|ing)?\b(?! resist)",
    # kendi build'ine
    "kilic": r"using an ability(?:,| causes) your next (?:basic )?attack",
    "isabet": r"on-hit|on-attack|basic attacks? (?:against (?:champions|a certain target) )?(?:deal|will generate)",
    "kritik_guc": r"critical(?:ly)? str", "buyu_guc": r"increases ability power by \d+%",
    "taban_sald": r"bonus attack damage equal to \d+% base ad", "yakma": r"\bburn|every (?:0\.5 )?seconds?\b|per second|for each second in combat",
    "ani_vurus": r"your next (?:basic attack|damaging ability)|execute|below \d+% health|with lightning|missiles"
                 r"|consume them all to deal",
    "durtme": r"cast from at least|damaging ability|bonus attack range",
    "mana_guc": r"\bmana\b", "can_guc": r"bonus health|maximum health\)",
    "calma": r"omnivamp|lifesteal|\bheal(?:s|ing)? (?:you|for)|heals? you|restores? [^.]*health",
    "hiz": r"haste|cooldowns", "takim": r"\ball(?:y|ies|ied)\b", "atilma": r"\bdash|move(?:ment)? speed",
    "saglam": r"bonus armor|shield|maximum health by|regenerate|tenacity|healing for",
    "kontrol": r"immobiliz|crowd control abilities",
}
RUN = {
    # kendi oyununa
    "ani": r"within \d seconds will consume|below \d+% (?:maximum )?health|within the first|next two attacks|true damage"
           r"|ultimate|takedown within",
    "surekli": r"stacking up to|stacks every|increased damage", "saldiri": r"basic attack|attack speed",
    "durtme": r"abilit(?:y|ies)|above \d+% health", "hasar": r"damage|adaptive force",
    "dayanik": r"maximum health|bonus health|\barmor\b|regenerate|shield", "takim": r"\ball(?:y|ies|ied)\b|sight|granted heals",
    "hareket": r"move(?:ment)? speed|\bblink", "mana": r"\bmana\b", "hiz": r"haste|cooldown",
    "calma": r"omnivamp|\bheal(?:s|ing)?\b", "kontrol": r"immobiliz|crowd control", "atilma": r"\bdash|stealth",
    # rakibe karşı
    "ani_karsi": r"would reduce you below|reduced post-mitigation|lethal damage",
    "durtme_karsi": r"regenerate|\bheal you", "kk_karsi": r"tenacity|slow resist",
    "dayanik_karsi": r"against champions above \d+% health",
}
ANAHTARLAR = {"esya": ESYA, "run": RUN}
# Metinde geçmeyen, sayısal veriden okunan sinyal (yalnız eşya): özellik ya da sınır grubu.
OZELLIK = {"zirh_del": ("armpen",), "direnc_del": ("mpen",), "calma": ("lifesteal", "omnivamp"), "takim": ("hsp",)}
SINIR = {"kilic": "spellblade", "can_simidi": "lifeline", "mana_guc": "tear of the goddess"}
# Yük biriktiren tamamlanmış eşya: süreyle ya da olayla (öldürme, vuruş) kalıcı büyüyen metin; anlamı README "Biriken eşya".
BIRIKIR = r"permanent|every \d+ seconds,"
BIRIKIR_TURLERI = ("zaman", "olay")
YAN_ALANLAR = ("ek", "iz", "birikir")  # etki anahtarı olmayan alanlar
ONERI_GUCU = 2  # etiketsiz kaydın sinyalden önerilen etkisi (K-4); pakette `gecici`


# ── metin ve sinyal ──────────────────────────────────────────────────────

def duz(metin):
    """Wiki işaretlemesini sade metne çevirir (şablonlar içten dışa çözülür)."""
    metin, onceki = metin.replace("'''", "").replace("''", ""), None
    while onceki != metin:
        onceki, metin = metin, re.sub(r"\{\{([^{}]*)\}\}", _sablon, metin)
    metin = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", re.sub(r"<[^>]+>", " ", metin))
    return re.sub(r"\s+", " ", metin).strip()


def _sablon(e):
    parca = [p.strip() for p in e[1].split("|")]
    ad, deger = parca[0].lower(), [p for p in parca[1:] if "=" not in p]
    if ad == "pp":
        return deger[0].replace(" to ", "–").split(" for ")[0] if deger else ""
    if ad == "rd":
        return "/".join(deger)
    if ad == "wrtip":
        return deger[-1] if deger else ""
    if ad == "adaptive":  # uyarlanabilir güç simgesi: sözcüğü şablon adında
        return "adaptive force " + " ".join(deger)
    return deger[0] if deger and ad in ("as", "sbc", "fd", "wri", "wrs", "tt") else " ".join(deger)


def esya_metinleri(tablo, esyalar):
    """Eşya id → sade etki metni. Dönüşen eşyanın tabanı, dönüştüğü eşyanın metnini de taşır (taban alınır)."""
    def tek(ad):
        etkiler = tablo[ad].get("effects") or {}
        parca = []
        for anahtar, v in etkiler.items():
            if isinstance(v, str) and v.startswith("=>"):  # etki başka eşyadan: "=>Plated Steelcaps"
                v = (tablo.get(v[2:], {}).get("effects") or {}).get(anahtar)
            if isinstance(v, dict):
                parca += [str(v[k]) for k in sorted(v) if k.startswith("description")]
        return duz(" ".join(parca))
    ad_en = {x["id"]: x["ad_en"] for x in esyalar}
    return {x["id"]: (tek(x["ad_en"]) + (" " + tek(ad_en[x["donusur"]]) if x["donusur"] in ad_en else "")).strip()
            for x in esyalar}


def run_metni(sayfa):
    """`Template:WR Rune data <ad>` sayfasının description alanları, sade."""
    alanlar = re.findall(r"^\|\s*(description\d*)\s*=(.*?)(?=^\||^\}\}|\Z)", sayfa, re.M | re.S)
    return duz(" ".join(v for _, v in alanlar))


def sinyaller(tur, metin, kayit=None):
    """Kaydın sinyal adları (sıralı): metindeki sözcükler, eşyada özellik ve sınır grubu da. İz bunun üstünden."""
    kucuk = metin.lower()
    bulunan = {ad for ad, ifade in ANAHTARLAR[tur].items() if re.search(ifade, kucuk)}
    if tur == "esya" and re.search(BIRIKIR, kucuk):
        bulunan.add("birikir")
    if tur == "esya" and kayit:
        bulunan |= {ad for ad, ozellikler in OZELLIK.items() if any(kayit["ozellik"].get(o) for o in ozellikler)}
        bulunan |= {ad for ad, grup in SINIR.items() if grup in (s.lower() for s in kayit["sinir"])}
    return sorted(bulunan)


def kapsamda(esya):
    """Etiketlenen eşyalar: tamamlanmış (kademe ≥ 3) ve botlar; ara parçalar etiketlenmez."""
    return esya["kademe"] >= 3 or esya["bot"]


# ── etiket ───────────────────────────────────────────────────────────────

def coz(tur, ham, sinyal):
    """Elle yazılan kayıt → (etki sözlüğü, hatalar). Sinyali olmayan anahtar hata (ya da gerekçeli `ek`)."""
    hata, ek = [], ham.get("ek", {})
    etki = {k: v for k, v in ham.items() if k not in YAN_ALANLAR}
    fazla = sorted(set(etki) - set(ANAHTARLAR[tur]))
    if fazla:
        hata.append(f"bilinmeyen anahtar {fazla}")
    if len(etki) > 3:
        hata.append(f"{len(etki)} etki: en çok 3 (en belirginler)")
    for k, v in etki.items():
        if type(v) is not int or not 1 <= v <= 3:
            hata.append(f"{k} {v!r}: 1–3 yazılmalı")
        elif k in ANAHTARLAR[tur] and k not in sinyal and k not in ek:
            hata.append(f"{k}: metinde sinyali yok (metin yanlış okunduysa düzelt, gerçekse `ek`e gerekçesiyle yaz)")
    if not isinstance(ek, dict) or set(ek) - set(etki):
        hata.append(f"ek {ek!r}: yalnız etiketteki anahtarlar için yazılır")
    elif not all(isinstance(v, str) and v.strip() for v in ek.values()):
        hata.append("ek: her kaydın gerekçesi yazılmalı")
    return {k: v for k, v in etki.items() if k in ANAHTARLAR[tur] and type(v) is int}, hata


def birikim(ham, sinyal, metin):
    """Elle `birikir` → (paket alanı ya da None, hatalar). Biçim: "yok" (sinyali var ama erken almaya değmez) ya da
    {"tur": "zaman"|"olay", <özellik>: tam yükte kazandırdığı}; her sayı metinde geçmeli."""
    deger = ham.get("birikir")
    if "birikir" not in sinyal:
        return None, [] if deger is None else ["birikir: metinde sinyali yok"]
    if deger is None:
        return None, ["birikir: metinde yük sinyali var, alan yazılmamış (zaman, olay ya da yok)"]
    if deger == "yok":
        return None, []
    if not isinstance(deger, dict) or deger.get("tur") not in BIRIKIR_TURLERI:
        return None, [f"birikir {deger!r}: tur zaman ya da olay olmalı"]
    ozellik = {k: v for k, v in deger.items() if k != "tur"}
    hata = [f"birikir {k} {v!r}: pozitif sayı olmalı" for k, v in ozellik.items()
            if type(v) not in (int, float) or v <= 0]
    hata = hata or [f"birikir {k} {v}: sayı metinde yok (yama değiştirdiyse düzelt)" for k, v in ozellik.items()
                    if not re.search(rf"(?<![\d.]){re.escape(str(v))}(?![\d]|\.\d)", metin)]
    return None if hata and "pozitif" in hata[0] else {"tur": deger["tur"], "ozellik": ozellik}, hata


def oneri(tur, sinyal):
    return {ad: ONERI_GUCU for ad in sinyal if ad in ANAHTARLAR[tur]}


def paket_etkileri(esyalar, runler, metinler, elle=None):
    """Her eşya ve rüne `etki` ve `gecici` ekler; (seviye, ileti) bulgularını döndürür (uret.py çağırır).

    metinler: {"esya": id → metin, "run": id → metin}. Kapsam dışı eşyanın (ara parça) etkisi boştur."""
    elle = oku() if elle is None else elle
    bulgu = []
    for tur, liste in (("esya", esyalar), ("run", runler)):
        onerilen, degisen = [], []
        kapsam = {x["id"] for x in liste if tur == "run" or kapsamda(x)}
        if kalkan := sorted(set(elle[tur]) - kapsam):  # yama eşyayı kaldırınca günlük iş durmasın; `denetle` ✗ verir
            bulgu.append(("⚠", f"etki.json {tur}: pakette olmayan ya da kapsam dışı {', '.join(kalkan)}"))
        for x in liste:
            if x["id"] not in kapsam:
                x["etki"], x["gecici"] = {}, False
                if tur == "esya":
                    x["birikir"] = None
                continue
            sinyal = sinyaller(tur, metinler[tur].get(x["id"], ""), x)
            ham = elle[tur].get(x["id"])
            if ham is None:
                ham = oneri(tur, sinyal)
                onerilen.append(x["id"])
            elif ham.get("iz") != iz(sinyal):
                degisen.append(x["id"])
            x["etki"], hatalar = coz(tur, ham, sinyal)
            x["gecici"] = ham.get("iz") != iz(sinyal)
            if hatalar and "iz" in ham and x["gecici"]:  # yazıldıktan sonra kaynak değişti: sinyali kalmayan etki düşer
                x["etki"] = {k: v for k, v in x["etki"].items() if k in sinyal or k in ham.get("ek", {})} or oneri(tur, sinyal)
            bulgu += [("⚠" if "iz" in ham and x["gecici"] else "✗", f"etki {x['id']}: {h}") for h in hatalar] if x["id"] in elle[tur] else []
            if tur == "esya":  # yeni yük ya da değişen sayı günlük işi durdurmaz: geçici kalır, oturumda `denetle` ✗ verir
                x["birikir"], hatalar = birikim(ham, sinyal, metinler[tur].get(x["id"], ""))
                x["gecici"] |= bool(hatalar)
                bulgu += [("⚠", f"etki {x['id']}: {h}") for h in hatalar]
        for kume, neden in ((onerilen, "etiketsiz, sinyalden öneri"), (degisen, "metin sinyali değişti ya da mühürsüz")):
            if kume:
                bulgu.append(("⚠", f"geçici etkili {len(kume)} {tur} ({neden}): {', '.join(kume)}"))
    return bulgu


# ── dosya ────────────────────────────────────────────────────────────────

def oku(dosya=None):
    veri = json.loads((dosya or DOSYA).read_text(encoding="utf-8"))
    return {tur: veri.get(tur, {}) for tur in TURLER}


def yaz(elle, dosya=None):
    """Kayıt başına bir satır, id'ye göre sıralı; `_` ile başlayan açıklama alanları korunur."""
    dosya = dosya or DOSYA
    def satir(k, v):
        return f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}"
    bas = [" " + satir(k, v) for k, v in json.loads(dosya.read_text(encoding="utf-8")).items() if k.startswith("_")]
    bolum = [f' "{tur}": {{\n' + ",\n".join("  " + satir(k, v) for k, v in sorted(elle[tur].items())) + "\n }"
             for tur in TURLER]
    dosya.write_text("{\n" + ",\n".join(bas + bolum) + "\n}\n", encoding="utf-8")


# ── komutlar ─────────────────────────────────────────────────────────────

def metinleri_oku(klasor, tablo, esyalar, runler):
    return {"esya": esya_metinleri(tablo, esyalar),
            "run": {x["id"]: run_metni((klasor / "run" / f"{x['id']}.txt").read_text(encoding="utf-8"))
                    for x in runler}}


def kaynak_oku(klasor):
    """(kapsamdaki kayıtlar {tur: {id: kayıt}}, metinler {tur: {id: metin}}); paketi üretmeden, ağsız."""
    import uret  # döngüsel içe aktarma: uret bu modülü yükler
    tablo, esyalar, runler, *_ = uret.esya_run(klasor, {}, {})
    return ({"esya": {x["id"]: x for x in esyalar if kapsamda(x)}, "run": {x["id"]: x for x in runler}},
            metinleri_oku(klasor, tablo, esyalar, runler))


def _sec(kayitlar, adlar):
    bilinmeyen = [a for a in adlar if not any(a in kayitlar[tur] for tur in TURLER)]
    if bilinmeyen:
        raise Kullanim(f"kaynakta böyle eşya ya da rün yok: {', '.join(bilinmeyen)}")
    return adlar


def ozet(klasor, adlar, en_cok):
    kayitlar, metinler = kaynak_oku(klasor)
    elle = oku()
    etiketsiz = [(tur, ad) for tur in TURLER for ad in kayitlar[tur] if ad not in elle[tur]]
    secilen = [(tur, ad) for tur in TURLER for ad in _sec(kayitlar, adlar) if ad in kayitlar[tur]] if adlar \
        else etiketsiz[:en_cok]
    for tur, ad in secilen:
        x = kayitlar[tur][ad]
        baslik = f"k{x['kademe']}{' bot' if x['bot'] else ''} {x['fiyat']} " + \
            " ".join(f"{k}{v}" for k, v in x["ozellik"].items()) if tur == "esya" else f"{x['yol']} {x['yuva']}"
        print(f"{ad} · {baslik} · sinyal: {' '.join(sinyaller(tur, metinler[tur][ad], x)) or '—'}\n  {metinler[tur][ad]}")
    print(f"SONUÇ: ozet ✓ {len(secilen)} kayıt · etiketsiz kalan {len(etiketsiz)}")
    return 0


def metin(klasor, ad):
    kayitlar, metinler = kaynak_oku(klasor)
    _sec(kayitlar, [ad])
    print("\n".join(metinler[tur][ad] for tur in TURLER if ad in kayitlar[tur]))
    return 0


def denetle(klasor, muhurlenecek=None):
    """muhurlenecek None: yalnız denetler; liste: geçenleri mühürler (boş liste: mühürsüz ya da eskimiş hepsi)."""
    kayitlar, metinler = kaynak_oku(klasor)
    elle = oku()
    hedef = set(_sec(kayitlar, muhurlenecek)) if muhurlenecek else None
    hatali, bekleyen, muhurlenen, etiketli, toplam = 0, 0, 0, 0, 0
    for tur in TURLER:
        toplam += len(kayitlar[tur])
        for ad in sorted(set(elle[tur]) - set(kayitlar[tur])):
            print(f"✗ {ad}: kaynakta böyle {tur} yok ya da kapsam dışı")
            hatali += 1
        for ad in sorted(set(elle[tur]) & set(kayitlar[tur])):
            etiketli += 1
            sinyal = sinyaller(tur, metinler[tur][ad], kayitlar[tur][ad])
            etki, hatalar = coz(tur, elle[tur][ad], sinyal)
            if tur == "esya":
                hatalar += birikim(elle[tur][ad], sinyal, metinler[tur][ad])[1]
            for h in hatalar:
                print(f"✗ {ad}: {h}")
            hatali += bool(hatalar)
            if elle[tur][ad].get("iz") == iz(sinyal):
                continue
            if muhurlenecek is None or hatalar or (hedef and ad not in hedef):
                bekleyen += 1
                kalan = [s for s in sinyal if s in ANAHTARLAR[tur] and s not in etki]
                if not hatalar:
                    print(f"· {ad}: mühürsüz" + (" · etiketsiz sinyal " + " ".join(kalan) if kalan else ""))
            else:
                elle[tur][ad]["iz"] = iz(sinyal)
                muhurlenen += 1
    if muhurlenen:
        yaz(elle)
    komut = "denetle" if muhurlenecek is None else "muhurle"
    print(f"SONUÇ: {komut} {'✗' if hatali else '✓'} {etiketli}/{toplam} kayıt etiketli · hatalı {hatali} · "
          f"mühür bekleyen {bekleyen}" + (f" · mühürlenen {muhurlenen}" if muhurlenecek is not None else ""))
    return 1 if hatali else 0


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--kaynak", type=Path, default=Path("kaynak"))
    a.add_argument("komut", choices=("ozet", "metin", "denetle", "muhurle"))
    a.add_argument("-n", type=int, default=40, help="ozet: en çok kaç etiketsiz kayıt")
    a.add_argument("ad", nargs="*")
    g = a.parse_args(argv)
    try:
        if g.komut == "ozet":
            return ozet(g.kaynak, g.ad, g.n)
        if g.komut == "metin":
            if len(g.ad) != 1:
                a.error("metin: tek eşya ya da rün id'si")
            return metin(g.kaynak, g.ad[0])
        return denetle(g.kaynak, g.ad if g.komut == "muhurle" else None)
    except Kullanim as hata:
        print(f"SONUÇ: {g.komut} ✗ {hata}")
        return 2
    except (OSError, ValueError, KeyError) as hata:
        print(f"SONUÇ: {g.komut} ✗ kaynak okunamadı: {type(hata).__name__}: {hata}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
