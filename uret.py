#!/usr/bin/env python3
"""WRAsistan veri paketini üretir ve denetler (README: kaynaklar, şema, denetim).

Kullanım: python3 uret.py [--kaynak DİZİN] [--indir] [--cikis DİZİN]
  --indir   kaynakları internetten DİZİN'e indirir (yoksa var olanı okur)
Çıkış: 0 paket yazıldı · 1 denetim ✗ (paket yazılmaz) · 2 kaynak okunamadı.
Son satır: SONUÇ: uret ✓|✗ …  (⚠ satırları paketi durdurmaz, okunur.)
Yalnız standart kitaplık; yapay zekâ yok (K-4).
"""

import argparse
import hashlib
import http.client
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import etiket
import etki
import lua
import menzil
import metin as aciklama
import not_esle
import oyun
import pasif
import resmi
import sayi
import yetenek
import yetenek_metin
from ad_ara import yama_sirasi

SEMA = 15
WIKI = "https://wiki.leagueoflegends.com/en-us"
RAW = "https://raw.githubusercontent.com"
DD = "https://ddragon.leagueoflegends.com"
CIN = "https://game.gtimg.cn/images/lgamem/act/lrlib/js"
# PC'nin 2025 rün yenilemesinden önceki sürüm: WR'de duran eski rünlerin Türkçe adları burada.
DD_ESKI = "14.24.1"
YOLLAR = ("Keystone", "Domination", "Precision", "Resolve", "Sorcery")
KORIDORLAR = ("top", "jungle", "mid", "ad", "support")
ROLLER = ("assassin", "fighter", "mage", "marksman", "support", "tank")
CIN_KORIDOR = {"单人路": "top", "打野": "jungle", "中路": "mid", "射手": "ad", "辅助": "support"}
CIN_ROL = {"战士": "fighter", "法师": "mage", "射手": "marksman", "辅助": "support", "坦克": "tank", "刺客": "assassin"}
ESYA_TURLERI = ("physical", "magical", "defense", "support")
HASAR_OZELLIGI = {"physical": {"ad", "armpen", "armpenflat", "crit"}, "magical": {"ap", "mpen", "mpenflat"}}
# Wiki özellik kısaltmaları (README "Şema"); yenisi gelirse denetim durdurur, şema ve uygulama birlikte güncellenir.
OZELLIKLER = ("ad", "ah", "ap", "armor", "armpen", "armpenflat", "as", "crit", "hp", "hp5", "hsp", "lifesteal",
              "mana", "mp5", "mpen", "mpenflat", "mr", "ms", "msflat", "omnivamp", "tenacity")

# Çapraz kaynağın eskimiş kayıtları: farkı her üretimde yeniden göstermesin. Gerekçe yanında.
CAPRAZ_ESKI = {
    # Bot büyüleri oyundan kaldırıldı (wiki ve kullanıcı, 20 Aralık 2026).
    "Gargoyle Enchant", "Glorious Enchant", "Locket Enchant", "Meteor Enchant", "Protobelt Enchant",
    "Quicksilver Enchant", "Repulsor Enchant", "Stasis Enchant",
}

KAYNAKLAR = {
    "hero.json": f"{RAW}/ry2x/WildRift-Merged-Champion-Data/gh-pages/data_tr_TR.json",
    "istatistik.json": f"{RAW}/ry2x/WildRift-Merged-Stats-Data/gh-pages/heroStats.json",
    "cin.json": f"{CIN}/heroList/hero_list.js",
    "resmi-esya.json": f"{CIN}/equip/equip.js",
    "resmi-run.json": f"{CIN}/rune/rune.js",
    "esya.lua": f"{WIKI}/Module:WRItemData/data?action=raw",
    **{f"run-{y}.txt": f"{WIKI}/Template:WR_rune_path_infobox/{y}?action=raw" for y in YOLLAR},
    "capraz-esya.json": f"{RAW}/Nahilor/WRCalculator-/main/data/items/items.json",
    "capraz-run.json": f"{RAW}/Nahilor/WRCalculator-/main/data/runes/runes.json",
}


# ── indirme ──────────────────────────────────────────────────────────────

def getir(adres, deneme=4, bekle=time.sleep, sure=60):
    """Adresi okur; geçici ağ hatasında (bağlantı sıfırlama, zaman aşımı, 5xx) artan beklemeyle yeniden dener."""
    istek = urllib.request.Request(adres, headers={"User-Agent": "wrasistan-veri (github.com/tugrulnote9)"})
    for kalan in range(deneme - 1, -1, -1):
        try:
            with urllib.request.urlopen(istek, timeout=sure) as yanit:
                return yanit.read()
        except urllib.error.HTTPError as hata:
            if hata.code < 500 or not kalan:
                raise
        except (OSError, http.client.HTTPException):  # URLError ve zaman aşımı OSError'dır
            if not kalan:
                raise
        bekle(2 * (deneme - kalan))


def indir(klasor):
    klasor.mkdir(parents=True, exist_ok=True)
    for ad, adres in KAYNAKLAR.items():
        (klasor / ad).write_bytes(getir(adres))
    son = json.loads(getir(f"{DD}/api/versions.json"))[0]
    for surum in (son, DD_ESKI):
        for dil in ("en_US", "tr_TR", "zh_CN"):
            for tur in ("item", "runesReforged")[dil == "zh_CN":]:  # Çince yalnız rün eşlemesi için (K-13)
                (klasor / f"dd-{surum}-{dil}-{tur}.json").write_bytes(
                    getir(f"{DD}/cdn/{surum}/data/{dil}/{tur}.json"))
    (klasor / "dd-surumler.txt").write_text(f"{son}\n{DD_ESKI}\n")
    # Resmî hero dosyaları (yetenek metinleri): etiket sinyalinin kaynağı (K-9).
    nolar = list(json.loads((klasor / "cin.json").read_text(encoding="utf-8"))["heroList"])
    (klasor / "hero").mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as havuz:
        for no, veri in zip(nolar, havuz.map(lambda no: getir(f"{CIN}/hero/{no}.js"), nolar)):
            (klasor / "hero" / f"{no}.json").write_bytes(veri)
    yetenek_indir(klasor, son)
    menzil_indir(klasor)
    # Rün metinleri: etki sinyalinin kaynağı (K-10). Rün adı yol şablonlarından gelir.
    adlar = [x["ad_en"] for x in esya_run(klasor, {}, {})[2]]
    (klasor / "run").mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as havuz:
        adres = [f"{WIKI}/Template:WR_Rune_data_{urllib.parse.quote(a.replace(' ', '_'))}?action=raw" for a in adlar]
        for ad, veri in zip(adlar, havuz.map(getir, adres)):
            (klasor / "run" / f"{kimlik(ad)}.txt").write_bytes(veri)


def yetenek_indir(klasor, surum, getir=getir):
    """Yetenekler (yetenek.py). Site okunamazsa ya da biçimi değişirse paket durmaz: önceki paketinkiler kalır."""
    pc = json.loads(getir(f"{DD}/cdn/{surum}/data/tr_TR/championFull.json"))["data"]
    (klasor / "dd-yetenek.json").write_text(json.dumps(
        {k.lower(): [h["passive"]["name"], *(s["name"] for s in h["spells"])] for k, h in pc.items()}), encoding="utf-8")
    (klasor / "dd-menzil.json").write_text(json.dumps(
        {k.lower(): [int(h["stats"]["attackrange"]), *(int(s["range"][0]) for s in h["spells"])] for k, h in pc.items()
         if "stats" in h}), encoding="utf-8")
    (klasor / "yetenek.json").unlink(missing_ok=True)  # eski indirme taze sanılmasın
    try:
        yollar = yetenek.adresler(getir(yetenek.SITE + yetenek.LISTE).decode())
        with ThreadPoolExecutor(6) as havuz:
            sayfalar = list(havuz.map(lambda y: yetenek.yetenekler(getir(yetenek.SITE + y).decode()), yollar))
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError) as hata:
        print(f"⚠ yetenekler okunamadı: {type(hata).__name__}: {hata}")
        return
    (klasor / "yetenek.json").write_text(json.dumps(
        {y.rstrip("/").rsplit("/", 1)[-1]: s for y, s in zip(yollar, sayfalar)}, ensure_ascii=False), encoding="utf-8")


def menzil_indir(klasor, getir=getir):
    """Saldırı menzilleri ve yetenek şablonları (menzil.py). Okunamazsa paket durmaz: önceki paketinkiler kalır."""
    dosya, sonuc = klasor / "menzil.json", {}
    dosya.unlink(missing_ok=True)
    try:
        herolar = menzil.saldiri(getir(f"{WIKI}/{menzil.MODUL}?action=raw").decode())
        yeri = {menzil.sablon(ad, y): (no, y) for no, (ad, _) in herolar.items() for y in menzil.YUVALAR}
        sonuc = {no: {"v": m} for no, (_, m) in herolar.items()}
        for i in range(0, len(yeri), 50):
            sorgu = urllib.parse.urlencode({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                                            "format": "json", "redirects": 1, "titles": "|".join(list(yeri)[i:i + 50])})
            yanit = json.loads(getir(f"{WIKI}/api.php?{sorgu}"))["query"]
            asil = {r["to"]: r["from"] for r in yanit.get("redirects", ())}
            for s in yanit["pages"].values():
                if "revisions" in s:
                    no, y = yeri[asil.get(s["title"], s["title"])]
                    sonuc[no][y] = s["revisions"][0]["slots"]["main"]["*"]
    except (OSError, http.client.HTTPException, ValueError, KeyError) as hata:
        print(f"⚠ menziller okunamadı: {type(hata).__name__}: {hata}")
        return
    dosya.write_text(json.dumps(sonuc, ensure_ascii=False), encoding="utf-8")


def resim_adresleri(dosya_adlari):
    """Wiki dosya adı → gerçek adres (yalnız var olanlar); 50'şer sorgu."""
    sonuc, adlar = {}, sorted(set(dosya_adlari))
    for i in range(0, len(adlar), 50):
        basliklar = "|".join("File:" + a for a in adlar[i:i + 50])
        adres = f"{WIKI}/api.php?action=query&prop=imageinfo&iiprop=url&format=json&titles=" + \
            urllib.parse.quote(basliklar)
        sayfalar = json.loads(getir(adres))["query"]
        ad_esle = {n["to"]: n["from"] for n in sayfalar.get("normalized", [])}
        for s in sayfalar["pages"].values():
            if "imageinfo" in s:
                ad = ad_esle.get(s["title"], s["title"])[len("File:"):]
                sonuc[ad.replace(" ", "_")] = s["imageinfo"][0]["url"].split("?")[0]
    return sonuc


# ── çeviri ───────────────────────────────────────────────────────────────

def ceviri():
    return json.loads((Path(__file__).parent / "ceviri.json").read_text(encoding="utf-8"))


def turkce_adlar(klasor):
    """İngilizce ad (küçük harf) → Türkçe ad; ddragon'un iki sürümünden, yeni sürüm önce gelir."""
    surumler = (klasor / "dd-surumler.txt").read_text().split()
    esya, run = {}, {}
    for surum in surumler:
        def oku(dil, tur):
            return json.loads((klasor / f"dd-{surum}-{dil}-{tur}.json").read_text())
        en, tr = oku("en_US", "item")["data"], oku("tr_TR", "item")["data"]
        for k, v in en.items():
            if k in tr:
                esya.setdefault(v["name"].lower(), tr[k]["name"])
        for a, b in zip(oku("en_US", "runesReforged"), oku("tr_TR", "runesReforged")):
            for sa, sb in zip(a["slots"], b["slots"]):
                for x, y in zip(sa["runes"], sb["runes"]):
                    run.setdefault(x["name"].lower(), y["name"])
    elle = ceviri()
    esya.update({k.lower(): v for k, v in elle["esya"].items()})
    run.update({k.lower(): v for k, v in elle["run"].items()})
    return esya, run


def pc_adlari(klasor):
    """Data Dragon'un PC rün adları: Çince → İngilizce (resmî rün eşlemesinin bir tanığı, K-13)."""
    sonuc = {}
    for surum in (klasor / "dd-surumler.txt").read_text().split():
        zh = klasor / f"dd-{surum}-zh_CN-runesReforged.json"
        if not zh.exists():
            continue
        en = json.loads((klasor / f"dd-{surum}-en_US-runesReforged.json").read_text())
        for a, b in zip(en, json.loads(zh.read_text(encoding="utf-8"))):
            for sa, sb in zip(a["slots"], b["slots"]):
                for x, y in zip(sa["runes"], sb["runes"]):
                    sonuc.setdefault(y["name"], x["name"])
    return sonuc


def kimlik(ad):
    return re.sub(r"[^a-z0-9]+", "_", ad.lower().replace("'", "")).strip("_")


# ── tablolar ─────────────────────────────────────────────────────────────

def herolar(hero, cin, elle=None):
    """Hero listesi (ry2x). Onda henüz olmayan hero elle adıyla (ceviri.json `hero`: resmî no → id, ad, unvan) resmî
    listeden kurulur; ry2x eklediğinde elle kayıt kendiliğinden susar."""
    cin_liste = cin["heroList"]
    sonuc = []
    for h in hero:
        if not h.get("is_wr"):
            continue
        c = cin_liste.get(str(h["hero_id"]), {})
        sonuc.append({
            "id": h["id"], "ad": h["name"], "unvan": h["title"],
            "koridorlar": h["lanes"], "roller": h["roles"],
            "resim": c.get("avatar"), "no": h["hero_id"],
        })
    var = {str(x["no"]) for x in sonuc}
    for no, ad in (elle or {}).items():
        if no in cin_liste and no not in var:
            c = cin_liste[no]
            sonuc.append({
                **ad, "koridorlar": [CIN_KORIDOR.get(k, k) for k in c["lane"].split(";")],
                "roller": [CIN_ROL.get(r, r) for r in c["roles"]], "resim": c.get("avatar"), "no": int(no),
            })
    return sorted(sonuc, key=lambda x: x["id"])


def hero_listesi(klasor):
    """Kaynak klasöründeki hero listesi; paketi ve elle yazım betiklerini aynı liste besler."""
    hero, cin = (json.loads((klasor / ad).read_text(encoding="utf-8")) for ad in ("hero.json", "cin.json"))
    return herolar(hero, cin, ceviri()["hero"])


def esyalar(tablo, tr):
    def alan(e, ad, alt=None, derinlik=0):
        # Dönüşmüş eşya (Muramana) bir alanı ya da özelliği kaynağından alır: "=>Manamune".
        v = e.get(ad)
        if alt is not None and isinstance(v, dict):
            v = v.get(alt)
        if isinstance(v, str) and v.startswith("=>"):
            if derinlik >= 3 or v[2:] not in tablo:
                raise ValueError(f"{ad} yönlendirmesi çözülemedi: {v!r}")
            return alan(tablo[v[2:]], ad, alt, derinlik + 1)
        return v

    secilen = {ad: e for ad, e in tablo.items()
               if alan(e, "buy") and (e.get("modes") or {}).get("classic_5v5") is not False
               and e.get("type") != ["Trinket"]}
    # Wiki'nin sayısal id'si yinelenebiliyor (veri hatası): kimlik İngilizce addan türetilir.
    sonuc = []
    for ad, e in secilen.items():
        tur, menu = e.get("type"), alan(e, "menu") or {}
        if not isinstance(menu, dict) or not isinstance(alan(e, "buy"), int):
            raise ValueError(f"eşya {ad}: menü ya da fiyat biçimi tanınmadı")
        sonuc.append({
            "id": kimlik(ad), "ad": tr.get(ad.lower(), ad), "ad_en": ad, "fiyat": alan(e, "buy"),
            "kademe": e.get("tier"), "turler": [t for t in ESYA_TURLERI if menu.get(t)],
            "bot": tur == ["Boots"], "ozellik": {k: alan(e, "stats", k) for k in e.get("stats") or {}},
            "tarif": [kimlik(p) for p in e.get("recipe") or []],
            "sinir": [e[k] for k in ("itemlimit", "itemlimit2") if e.get(k)],
            "donusur": kimlik(tur[2:]) if isinstance(tur, str) and tur.startswith("=>") else None,
            "resim": f"{ad} WR item.png".replace(" ", "_"),
        })
    _duzelt(sonuc)
    return sorted(sonuc, key=lambda x: x["id"])


def hasar_turu(esyalar):
    """Hasar türü özellikten: wiki'nin dükkân menüsü yanlış ya da eksik yazabiliyor (yalnız yetenek gücü veren Ufukgetiren
    fiziksel, Hextech Füzekemer türsüz). Hasar özelliği olmayan eşyada menü esastır."""
    for x in esyalar:
        turler = {t for t, ozellikler in HASAR_OZELLIGI.items() if ozellikler & set(x["ozellik"])}
        if turler:
            x["turler"] = [t for t in ESYA_TURLERI if t in turler or t in x["turler"] and t not in HASAR_OZELLIGI]


def _duzelt(esyalar):
    """Wiki verisinin bilinen kusurlarını kuralla giderir (elle liste yok: yeni kayıtta da çalışır)."""
    # Sınır grubu iki yazımla gelebiliyor ("Anti-magic Resist", "Anti-magic resist"): en sık yazım esas alınır.
    yazimlar = Counter(s for x in esyalar for s in x["sinir"])
    esas = {}
    for yazim, _ in sorted(yazimlar.items(), key=lambda p: (-p[1], p[0])):
        esas.setdefault(yazim.lower(), yazim)
    kayit = {x["id"]: x for x in esyalar}
    for x in esyalar:
        x["sinir"] = [esas[s.lower()] for s in x["sinir"]]
        # Kademe 4 eşya tek parçalı tarifindeki eşyanın dönüşmüş hâlidir; wiki bunu her tabanda yazmıyor.
        if x["kademe"] == 4 and len(x["tarif"]) == 1 and x["tarif"][0] in kayit:
            kayit[x["tarif"][0]]["donusur"] = kayit[x["tarif"][0]]["donusur"] or x["id"]

    def bot_kademesi(x, yol=()):  # wiki bazı botların kademesini eksik yazıyor: kademe tarifteki bottan türer
        alt = [kayit[t] for t in x["tarif"] if t in kayit and kayit[t]["bot"] and t not in yol]
        return 1 + max((bot_kademesi(a, yol + (x["id"],)) for a in alt), default=0)
    for x in esyalar:
        if x["bot"]:
            x["kademe"] = bot_kademesi(x)


def runler(sablonlar, tr):
    sonuc = []
    for yol in YOLLAR:
        for yuva, liste in re.findall(r"^\|slot(\d)\s*=\s*(.*)$", sablonlar[yol], re.M):
            for ad in (a.strip() for a in liste.split(",") if a.strip()):
                sonuc.append({
                    "id": kimlik(ad), "ad": tr.get(ad.lower(), ad), "ad_en": ad,
                    "yol": yol.lower(), "yuva": 0 if yol == "Keystone" else int(yuva),
                    "resim": f"{ad.replace(':', '-')} WR rune.png".replace(" ", "_"),
                })
    return sonuc


def istatistik(ist):
    """Bütün rütbeler, koridor → hero id → [kazanma, seçilme, yasak] yüzde; güç sinyali (docs/40 §1)."""
    return {k: {e["id"]: [float(e["win_rate_percent"]), float(e["appear_rate_percent"]),
                          float(e["forbid_rate_percent"])] for e in liste}
            for k, liste in sorted(ist["data"]["all"].items())}


# ── denetim ──────────────────────────────────────────────────────────────

def denetle(p, cin, capraz_esya, capraz_run, tr_esya, tr_run):
    """(seviye, ileti) listesi; seviye ✗ paketi durdurur, ⚠ okunur."""
    b = []

    def kural(kosul, ileti, seviye="✗"):
        if not kosul:
            b.append((seviye, ileti))

    h, e, r = p["herolar"], p["esyalar"], p["runler"]
    for ad, liste, en_az in (("hero", h, 130), ("eşya", e, 100), ("rün", r, 45)):
        kural(len(liste) >= en_az, f"{ad} sayısı {len(liste)} < {en_az}")
        idler = [x["id"] for x in liste]
        cift = sorted({str(i) for i in idler if idler.count(i) > 1})
        kural(not cift, f"{ad}: yinelenen id {', '.join(cift)}: " +
              ", ".join(x.get("ad_en", x["ad"]) for x in liste if str(x["id"]) in cift))
    for x in h:
        kural(x["koridorlar"] and set(x["koridorlar"]) <= set(KORIDORLAR), f"hero {x['id']}: koridor {x['koridorlar']}")
        kural(x["roller"] and set(x["roller"]) <= set(ROLLER), f"hero {x['id']}: rol {x['roller']}")
        kural(x["unvan"], f"hero {x['id']}: unvan yok")
        kural(x["resim"], f"hero {x['id']}: resim yok", "⚠")
    yeni = [f"{v['name']} ({k})" for k, v in cin["heroList"].items() if k not in {str(x["no"]) for x in h}]
    kural(not yeni, f"Çin listesinde olup pakette olmayan hero: {', '.join(yeni)} (yeni hero, K-4 geçici etiket)", "⚠")

    esya_id = {x["id"] for x in e}
    for x in e:
        kural(x["donusur"] is None or x["donusur"] in esya_id, f"eşya {x['ad_en']}: dönüştüğü eşya yok ({x['donusur']})")
        kural(x["kademe"] != 4 or any(y["donusur"] == x["id"] for y in e), f"eşya {x['ad_en']}: kademe 4 ama tabanı yok")
        kural(x["fiyat"] > 0, f"eşya {x['ad_en']}: fiyat {x['fiyat']}")
        eksik = [t for t in x["tarif"] if t not in esya_id]
        kural(not eksik, f"eşya {x['ad_en']}: tarifte bilinmeyen {eksik}")
        tuhaf = {k: v for k, v in x["ozellik"].items() if k not in OZELLIKLER or not isinstance(v, (int, float))}
        kural(not tuhaf, f"eşya {x['ad_en']}: tanınmayan özellik {tuhaf}")
    kural(not _dongu(e), f"tarif döngüsü: {_dongu(e)}")
    kural(sum(x["bot"] for x in e) >= 5, "bot sayısı < 5")
    kural(len({x["ad_en"].lower() for x in e}) == len(e), "eşya: yinelenen ad")

    for yol in YOLLAR[1:]:
        for yuva in (1, 2, 3):
            kural(any(x["yol"] == yol.lower() and x["yuva"] == yuva for x in r), f"rün: {yol} yuva {yuva} boş")
    kural(sum(x["yol"] == "keystone" for x in r) >= 10, "anahtar rün sayısı < 10")

    hero_id = {x["id"] for x in h}
    for koridor, tablo in p["istatistik"].items():
        kural(koridor in KORIDORLAR, f"istatistik: bilinmeyen koridor {koridor}")
        kural(set(tablo) <= hero_id, f"istatistik {koridor}: bilinmeyen hero {sorted(set(tablo) - hero_id)}", "⚠")

    cevirisiz = [x["ad_en"] for x, tr in [(x, tr_esya) for x in e] + [(x, tr_run) for x in r]
                 if x["ad_en"].lower() not in tr]
    kural(not cevirisiz, f"Türkçe adı bulunamayan {len(cevirisiz)}: {', '.join(cevirisiz)} (ceviri.json)", "⚠")
    resimsiz = [x["ad_en"] for x in e + r if not x["resim"].startswith("http")]
    kural(not resimsiz, f"resmi bulunamayan {len(resimsiz)}: {', '.join(resimsiz)}", "⚠")

    # Çapraz denetim (lisanssız kaynak, yalnız karşılaştırma; docs/40 §1).
    paket_esya = {x["ad_en"] for x in e}
    for ad, fark in (("eşya", {i["name"] for i in capraz_esya["items"]} - paket_esya - CAPRAZ_ESKI),
                     ("rün", {i["name"] for i in capraz_run["runes"]} - {x["ad_en"] for x in r})):
        kural(not fark, f"çapraz kaynakta olup pakette olmayan {ad}: {', '.join(sorted(fark))}", "⚠")
    return b


def _dongu(esyalar):
    tarif = {x["id"]: x["tarif"] for x in esyalar}
    durum = {}

    def gez(i, yol):
        if durum.get(i) == 1:
            return yol + [i]
        if durum.get(i) == 2 or i not in tarif:
            return None
        durum[i] = 1
        for t in tarif[i]:
            bulunan = gez(t, yol + [i])
            if bulunan:
                return bulunan
        durum[i] = 2
        return None

    for i in tarif:
        bulunan = gez(i, [])
        if bulunan:
            return bulunan
    return None


# ── yazım ────────────────────────────────────────────────────────────────

def json_yaz(paket):
    """Kayıt başına bir satır: git farkı okunur, boyut küçük kalır."""
    satirlar = ["{"]
    anahtarlar = list(paket)
    for n, k in enumerate(anahtarlar):
        v = paket[k]
        son = "," if n < len(anahtarlar) - 1 else ""
        if isinstance(v, list) and v and isinstance(v[0], dict):
            satirlar.append(f" {json.dumps(k)}: [")
            satirlar += [f"  {json.dumps(x, ensure_ascii=False, separators=(',', ':'))}" +
                         ("," if i < len(v) - 1 else "") for i, x in enumerate(v)]
            satirlar.append(f" ]{son}")
        elif isinstance(v, dict) and k == "istatistik":
            satirlar.append(f" {json.dumps(k)}: {{")
            satirlar += [f"  {json.dumps(kk)}: {json.dumps(vv, ensure_ascii=False, separators=(',', ':'))}" +
                         ("," if i < len(v) - 1 else "") for i, (kk, vv) in enumerate(v.items())]
            satirlar.append(f" }}{son}")
        else:
            satirlar.append(f" {json.dumps(k)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}{son}")
    return "\n".join(satirlar + ["}"]) + "\n"


def esya_run(klasor, tr_esya, tr_run, okunan=None, notlar=not_esle.BOS):
    """(wiki eşya tablosu, eşyalar, rünler, resmî bulgular, rün eşlemesi); etki.py aynı kayıtları paketi üretmeden okur.
    Eşya fiyatı, özellikleri ve tarifi ile rün yeri resmî dosyadan yazılır (K-13), oyunda farklı okunan
    alan oyundakidir (K-56; `okunan`: oyun.json yerine); resmî dosya yoksa ✗."""
    sablonlar = {y: (klasor / f"run-{y}.txt").read_text(encoding="utf-8") for y in YOLLAR}
    tablo = lua.oku((klasor / "esya.lua").read_text(encoding="utf-8"))
    e, r = esyalar(tablo, tr_esya), runler(sablonlar, tr_run)
    if not (klasor / "resmi-esya.json").exists():
        return tablo, e, r, [("✗", "resmî eşya ve rün dosyası yok (uret.py --indir)")], {}
    def oku(ad):
        return json.loads((klasor / ad).read_text(encoding="utf-8"))
    bulgular = resmi.uygula(e, tablo, oku("resmi-esya.json")["equipList"])
    bulgular += oyun.uygula(e, okunan) + not_esle.esyaya(e, notlar) + not_esle.kaldir(e, r, notlar)
    hasar_turu(e)
    run_bulgu, run_esleme = resmi.run_uygula(r, oku("resmi-run.json")["runeList"], pc_adlari(klasor))
    return tablo, e, r, bulgular + run_bulgu, run_esleme


def uret(klasor, resim_bul=resim_adresleri, etiketler=None, etkiler=None, metinler=None, onceki=None, pasifler=None,
         notlar=not_esle.BOS):
    """onceki: son sağlam paket; kaynağı eksik kalan yetenek ve açıklama oradan sürer. notlar: not.json (yama notlarından)."""
    onceki = onceki or {}
    def j(ad, yoksa=None):
        dosya = klasor / ad
        return yoksa if yoksa is not None and not dosya.exists() else json.loads(dosya.read_text(encoding="utf-8"))
    cin = j("cin.json")
    tr_esya, tr_run = turkce_adlar(klasor)
    tablo, e, r, resmi_bulgu, run_esleme = esya_run(klasor, tr_esya, tr_run, notlar=notlar)
    adres = resim_bul([x["resim"] for x in e + r])
    for x in e + r:
        x["resim"] = adres.get(x["resim"], x["resim"])
    paket = {
        "sema": SEMA, "yama": yama_adi(str(cin.get("version", "")), notlar["yama"]),
        "herolar": hero_listesi(klasor), "esyalar": e, "runler": r,
        "istatistik": istatistik(j("istatistik.json")),
    }
    bulgular = resmi_bulgu + denetle(paket, cin, j("capraz-esya.json"), j("capraz-run.json"), tr_esya, tr_run)
    wiki = etki.metinleri_oku(klasor, tablo, e, r)
    bulgular += etki.paket_etkileri(e, r, wiki, etkiler)
    esya_esleme = resmi.esle(e, tablo, j("resmi-esya.json", {}).get("equipList", ()))
    kaynak = aciklama.kaynaklar(e, r, esya_esleme, run_esleme, wiki)
    metinler, not_bulgu = not_esle.metne(metinler or aciklama.oku(), kaynak, notlar)
    bulgular += not_bulgu
    bulgular += aciklama.uygula(e, "esya", kaynak, metinler, onceki.get("esyalar"))
    bulgular += aciklama.uygula(r, "run", kaynak, metinler, onceki.get("runler"))
    for liste, tur, alan in ((e, "esya", "esyalar"), (r, "run", "runler")):
        bulgular += pasif.uygula(liste, tur, kaynak, pasifler, metinler, onceki.get(alan))
    bulgular += resmi.run_sina(r, run_esleme)
    bulgular += yetenek.uygula(paket["herolar"], j("yetenek.json", {}), j("dd-yetenek.json", {}), onceki.get("herolar"))
    paket["buyume"], sayi_bulgu = sayi.paket_sayilari(paket["herolar"], klasor)
    menziller = j("menzil.json", {})
    bulgular += sayi_bulgu + oyun.taban_uygula(paket["herolar"], menziller) + oyun.yetenekler_uygula(paket["herolar"]) + \
        not_esle.heroya(paket["herolar"], notlar)
    bulgular += yetenek_metin.uygula(paket["herolar"], klasor, notlar)
    bulgular += menzil.uygula(paket["herolar"], menziller, j("dd-menzil.json", {}), onceki.get("herolar"))
    return paket, bulgular + etiket.paket_etiketleri(paket["herolar"], klasor, etiketler, {x["id"] for x in e},
                                                    paket["istatistik"], {x["id"] for x in r if x["yuva"] == 0})


def _surum_ozutu(dosya):
    try:
        return json.loads(dosya.read_text(encoding="utf-8")).get("sha256")
    except (OSError, ValueError, AttributeError):
        return None


def _onceki(dosya):
    try:
        paket = json.loads(dosya.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return paket if isinstance(paket, dict) else None


def yama_adi(kaynak, notta):
    """Kaynak küçük yamaları saymaz ("7.3"); işlenen son notun adı ondan yeniyse paket onun adını taşır ("7.3i")."""
    return notta if notta and yama_sirasi(kaynak) < yama_sirasi(notta) else kaynak


def onceki_yama(cikis, onceki, paket):
    """Yama ilerlediyse yerini bırakan paketi onceki.json'a alır; surum.json'un `onceki` alanını döndürür (yoksa None).
    Uygulama yama değişikliklerini bununla karşılaştırır: başka şemanın paketi okunamayacağı için duyurulmaz."""
    dosya = cikis / "onceki.json"
    if onceki and yama_sirasi(onceki["yama"]) < yama_sirasi(paket["yama"]):
        dosya.write_bytes((cikis / "veri.json").read_bytes())
    eski = _onceki(dosya)
    if not eski or eski.get("sema") != SEMA or eski["yama"] == paket["yama"]:
        return None
    return {"yama": eski["yama"], "sha256": hashlib.sha256(dosya.read_bytes()).hexdigest()}


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--kaynak", type=Path, default=Path("kaynak"))
    a.add_argument("--indir", action="store_true")
    a.add_argument("--cikis", type=Path, default=Path("paket"))
    g = a.parse_args(argv)
    try:
        if g.indir:
            indir(g.kaynak)
        onceki = _onceki(g.cikis / "veri.json")
        notlar = not_esle.oku()
        paket, bulgular = uret(g.kaynak, onceki=onceki, notlar=notlar)
        ilerledi = onceki and yama_sirasi(onceki["yama"]) < yama_sirasi(paket["yama"])
        paket["yama_notu"] = not_esle.yamada(notlar, (onceki if ilerledi else _onceki(g.cikis / "onceki.json") or {}).get("yama"), paket)
    except Exception as hata:  # noqa: BLE001 — kaynak biçimi değişti: paket yazılmaz, son sağlam paket kalır
        print(f"SONUÇ: uret ✗ kaynak okunamadı ya da biçimi değişti: {type(hata).__name__}: {hata}")
        return 2
    if onceki and yama_sirasi(paket["yama"]) < yama_sirasi(onceki.get("yama", "")):
        bulgular.append(("✗", f"yama geriledi: {onceki['yama']} → {paket['yama']}"))
    for seviye, ileti in bulgular:
        print(seviye, ileti)
    hatalar = sum(s == "✗" for s, _ in bulgular)
    ozet = f"{len(paket['herolar'])} hero · {len(paket['esyalar'])} eşya · {len(paket['runler'])} rün · yama {paket['yama']}"
    if hatalar:
        print(f"SONUÇ: uret ✗ {hatalar} denetim hatası · paket yazılmadı · {ozet}")
        return 1
    metin = json_yaz(paket)
    veri, surum_dosyasi = g.cikis / "veri.json", g.cikis / "surum.json"
    # İçerik aynıysa dosyalara dokunulmaz: günlük iş yalnız üretim saati değişti diye yeni sürüm yayımlamaz.
    ozut = hashlib.sha256(metin.encode()).hexdigest()
    ayni = veri.exists() and veri.read_text(encoding="utf-8") == metin and _surum_ozutu(surum_dosyasi) == ozut
    if not ayni:
        g.cikis.mkdir(parents=True, exist_ok=True)
        eski = onceki_yama(g.cikis, onceki, paket)
        veri.write_text(metin, encoding="utf-8")
        surum = {"sema": SEMA, "yama": paket["yama"], "uretim": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                 "sha256": ozut, "boyut": len(metin.encode()), **({"onceki": eski} if eski else {})}
        surum_dosyasi.write_text(json.dumps(surum, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    uyari = sum(s == "⚠" for s, _ in bulgular)
    print(f"SONUÇ: uret ✓ {ozet} · {len(metin.encode()) // 1024} KB · ⚠ {uyari}" + (" · değişmedi" if ayni else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
