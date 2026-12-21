"""Yetenek adı, açıklaması ve simgesi: Riot'un Wild Rift sitesinin Türkçe hero sayfalarından (README "Yetenekler";
uret.py kullanır)."""

import html as html_
import json
import re

SITE = "https://wildrift.leagueoflegends.com"
LISTE = "/tr-tr/champions/"
# Sayfadaki alt başlık → yetenek yuvası (etiketlerle aynı: I pasif, 1–4).
YUVALAR = {"PASİF": "I", "1": "1", "2": "2", "3": "3", "ULTİ": "4"}
ALANLAR = {"ad": "yetenek", "metin": "yetenek_metin", "resim": "yetenek_resim"}  # sayfadaki alan → paketteki alan
KUCUK = {"ve", "ile", "de", "da"}


def _sayfa(html):
    """Sayfanın gömülü verisindeki bölümler; biçim değişmişse ValueError."""
    gomulu = re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    try:
        return json.loads(gomulu[1])["props"]["pageProps"]["page"]["blades"]
    except (TypeError, KeyError) as hata:
        raise ValueError("Wild Rift sitesinin biçimi değişti") from hata


def adresler(html):
    """Hero listesinden sayfa yolları."""
    yollar = [i["action"]["payload"]["url"] for b in _sayfa(html) if b["type"] == "characterCardGrid" for i in b["items"]]
    if not yollar:
        raise ValueError("Wild Rift sitesinde hero listesi yok")
    return yollar


def temiz(govde):
    """Açıklama gövdesi sade metin: etiket, boş satır, kaçış artığı ve yineleyen "Ulti" başlığı düşer; satır sonu kalır."""
    duz = html_.unescape(re.sub(r"<br ?/?>|</p>", "\n", govde).replace("\\n", "\n"))
    satirlar = [" ".join(x.split()) for x in re.sub(r"<[^>]+>", "", duz).split("\n")]
    return "\n".join(x for n, x in enumerate(x for x in satirlar if x) if n or x != "Ulti")


def yetenekler(html):
    """Hero sayfasından yuva → {ad (sitedeki yazımıyla), metin, resim}; olmayan alan yazılmaz, bölüm yoksa boş."""
    for b in _sayfa(html):
        if b["type"] == "iconTab":
            sonuc = {}
            for g in b["groups"]:
                c = g["content"]
                if c.get("subtitle") in YUVALAR:
                    y = {"ad": (c.get("title") or g["label"]).strip(),
                         "metin": temiz((c.get("description") or {}).get("body") or ""),
                         "resim": ((g.get("thumbnail") or {}).get("url") or "").split("?")[0]}
                    sonuc[YUVALAR[c["subtitle"]]] = {k: v for k, v in y.items() if v}
            return sonuc
    return {}


def katla(ad):
    """Karşılaştırma anahtarı: büyük-küçük ve ı/i ayrımı, boşluk ve noktalama düşer."""
    return re.sub(r"[^a-z0-9çğöşü]", "", ad.replace("İ", "i").lower().replace("ı", "i"))


def baslik(ad):
    """Tümü büyük yazılmış adı Türkçe başlık yazımına çevirir ("ÖLÜMÜN ULAĞI" → "Ölümün Ulağı"); karışık ad değişmez."""
    if ad != ad.upper():
        return ad

    def sozcuk(s, ilk):
        kucuk = s.replace("I", "ı").replace("İ", "i").lower()
        if kucuk in KUCUK and not ilk:
            return kucuk
        # Kesme işaretinden sonrası ek ya da adın devamıdır, küçük kalır; tire ve parantez yeni sözcük açar.
        return re.sub(r"(^|[-(])(\w)", lambda m: m[1] + {"i": "İ", "ı": "I"}.get(m[2], m[2].upper()), kucuk)
    return " ".join(sozcuk(s, not n) for n, s in enumerate(ad.split()))


def _sayfasi(hero, site):
    """Heronun sayfası: adres adı id'yle ya da adla aynı, yoksa id'yle başlayan tek adres ("Nunu" → nunu-and-willump)."""
    kimlikler = [re.sub(r"[^a-z0-9]", "", x.lower()) for x in (hero["id"], hero["ad"])]
    for k in kimlikler:
        if k in site:
            return site[k]
    aday = [v for k, v in site.items() if k.startswith(kimlikler[0])]
    return aday[0] if len(aday) == 1 else {}


def uygula(herolar, site, pc=None, onceki=None):
    """Herolara `yetenek`, `yetenek_metin` ve `yetenek_resim` yazar (yuva → değer). Adın yazımı PC'den gelir (yoksa
    [baslik]). Alan beş yuvada tam değilse önceki paketinki kalır. Döner: bulgular."""
    site = {re.sub(r"[^a-z0-9]", "", k.lower()): v for k, v in site.items()}
    onceki = {h["id"]: h for h in onceki or ()}
    eksik = []
    for h in herolar:
        yazim = {katla(a): a for a in (pc or {}).get(h["id"].lower(), ())}
        sayfa, tam = _sayfasi(h, site), True
        for alan, hedef in ALANLAR.items():
            bulunan = {y: v[alan] for y, v in sayfa.items() if alan in v}
            if alan == "ad":
                bulunan = {y: yazim.get(katla(a)) or baslik(a) for y, a in bulunan.items()}
            if len(bulunan) < len(YUVALAR):
                tam = False
                bulunan = onceki.get(h["id"], {}).get(hedef) or bulunan
            h[hedef] = bulunan
        if not tam:
            eksik.append(h["id"])
    return [("⚠", f"yeteneği sitede eksik {len(eksik)}: {', '.join(eksik[:5])}"
             f"{'…' if len(eksik) > 5 else ''} (önceki paketteki kalır)")] if eksik else []
