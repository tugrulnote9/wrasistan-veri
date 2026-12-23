#!/usr/bin/env python3
"""Resmî Türkçe yama notu sayfası → kayıt kayıt değişiklik satırları (README "Yama notundan güncelleme"; WRAsistan P2-10).

Kullanım: python3 not_sayfa.py SAYFA.html [--paket DOSYA]     (elle bakış; ağsız)
Satırın kaydı sayfanın başlıklarından okunur, metinden tahmin edilmez: başlığı tanınmayan satır önceki kayda yazılmaz.
Son satır: SONUÇ: not_sayfa ✓ …
"""

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import NamedTuple

BLOK = {"h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "td", "th", "div", "ul", "ol", "table", "tr", "br", "section"}
KAPANMAZ = {"img", "br", "hr", "input", "source", "meta", "link"}
SESSIZ = {"script", "style", "svg"}
BASLIK_BOYU = 60  # daha uzunu açıklamadır
METIN = 9  # başlık etiketi olmayan bloğun düzeyi
TABAN = "tabannitelikler"
_IS = r"(?=$|.*(?:değişiklik|düzenleme|dengele|güncelleme|ayarlama))"
TURLER = {t: re.compile(rf"(?:.*\b)?{ad}(?:l[ae]r[ıi]?)?\b{_IS}.*") for t, ad in (("hero", "şampiyon"), ("esya", "eşya"), ("run", "rün"))}
MOD = re.compile(r"\baram\b|\burf\b|oyun mod|macera mod|eklenti|arena")
OK = re.compile(r"\s*(?:→|⇒|➔|->)\s*")


class Satir(NamedTuple):
    """`tur`: hero, esya, run · `alt`: yetenek ya da pasif adı ("" kaydın kendisi) · `taban`: "Taban Nitelikler" altında."""
    tur: str
    id: str
    alt: str
    taban: bool
    metin: str


def kucult(ad):
    return ad.replace("İ", "i").replace("I", "ı").lower()


def sade(ad):
    """Karşılaştırma anahtarı; büyük harfli başlıkta ı ile i ayrılmaz ("IRELIA")."""
    return re.sub(r"[^a-zçğöşü0-9]", "", kucult(ad).replace("ı", "i").replace("î", "i").replace("â", "a").replace("û", "u"))


class _Blok(HTMLParser):
    """Sayfanın gövdesi → [(düzey, madde mi, metin)]; "İlgili Makaleler" bölümünde biter."""

    def __init__(self):
        super().__init__()
        self.bloklar, self.yigin, self.metin, self.sessiz, self.bitti = [], [], "", 0, False

    def _kes(self):
        metin = re.sub(r"\s+", " ", self.metin).strip().replace("’", "'")
        self.metin = ""
        if metin and not self.bitti:
            duzey = next((int(e[1]) for e in reversed(self.yigin) if re.fullmatch(r"h\d", e)), METIN)
            self.bloklar.append((duzey, "li" in self.yigin, metin))

    def handle_starttag(self, tag, attrs):
        if tag in BLOK:
            self._kes()
        if dict(attrs).get("id") == "related-articles":
            self.bitti = True
        self.sessiz += tag in SESSIZ
        if tag not in KAPANMAZ:
            self.yigin.append(tag)

    def handle_endtag(self, tag):
        if tag in BLOK:
            self._kes()
        self.sessiz -= tag in SESSIZ
        if tag in self.yigin:
            while self.yigin.pop() != tag:
                pass

    def handle_data(self, data):
        if not self.sessiz:
            self.metin += data


def bloklar(sayfa):
    b = _Blok()
    b.feed(sayfa[max(sayfa.find("<body"), 0):])
    b.close()
    return b.bloklar


def yetenek_yuvasi(hero, ad):
    """Nottaki yetenek adı → yuva: tam ad, iki biçimlinin tek adı ("Gazabı (Yüzeyde)") ya da adın içi ("Öz: Facia - …")."""
    if m := re.fullmatch(r"(?:yetenek )?\(?([1-4])\)?(?:\. yetenek)?", kucult(ad)):
        return m[1]
    ad = re.sub(r"\([^)]*\)", "", ad).strip(" :")
    aday = {sade(ad), *(sade(p) for p in re.split(r"\s[-–/]\s|: ", ad))} - {""}
    for yuva, bizde in hero["yetenek"].items():
        if aday & ({sade(bizde)} | {sade(p) for p in re.split(r"\s*/\s*|: ", bizde)}):
            return yuva
    return "I" if kucult(ad) == "pasif" else None


def pasif_adlari(kayit):
    return {sade(s.split(":")[0]) for s in (kayit["metin"] or "").split("\n") if ":" in s[:BASLIK_BOYU]}


def oku(sayfa, paket):
    """[Satir]: normal oyunun hero, eşya ve rün satırları; öteki bölümler ve oyun modları dışarıda."""
    adlar = {"hero": {sade(h["ad"]): h for h in paket["herolar"]}, "esya": {sade(x["ad"]): x for x in paket["esyalar"]},
             "run": {sade(x["ad"]): x for x in paket["runler"]}}
    sonuc = []
    bolum, mod, acik, tur, kayit, alt, taban, yer = None, 0, True, None, None, "", False, 0
    yabanci = False  # son başlık ne kayıt ne kaydın yeteneği: tanımadığımız bir kayıt olabilir

    def bul(ad):
        for t in ([bolum] if bolum else TURLER):
            if ad in adlar[t]:
                return t, adlar[t][ad]
        return None

    for duzey, madde, metin in bloklar(sayfa):
        ad = metin.strip(" :")
        if not madde and len(metin) <= BASLIK_BOYU and not OK.search(metin):
            yeni = next((t for t, k in TURLER.items() if k.fullmatch(kucult(ad))), None)
            if mod and not (yeni and duzey <= mod):  # oyun modu, kendi düzeyinde yeni bir bölüm başlayana dek sürer
                continue
            if MOD.search(kucult(ad)):
                mod, kayit = duzey, None
            elif yeni:
                bolum, mod, acik, kayit = yeni, 0, True, None
            elif not acik and duzey > 3:
                continue
            elif sade(ad) == TABAN:
                kayit, alt, taban = None if yabanci else kayit, "", True
            elif kayit and (tur == "hero" and yetenek_yuvasi(kayit, ad) or tur != "hero" and sade(ad) in pasif_adlari(kayit)):
                alt, taban, yabanci = ad, False, False
            elif b := bul(sade(ad)):
                (tur, kayit), alt, taban, acik, yabanci, yer = b, "", False, True, False, duzey
            elif duzey <= 3:  # tanınmayan bölüm ("Sistemler", "Giderilen Hatalar")
                acik, kayit = False, None
            elif kayit:
                alt, taban, yabanci = ad, False, True
                if duzey <= yer < METIN:  # kaydın kendi düzeyinde tanınmayan başlık: başka bir kayıt
                    kayit = None
        elif kayit and not mod and OK.search(metin) and len(OK.split(metin)) == 2:
            sonuc.append(Satir(tur, kayit["id"], alt, taban, metin))
    return sonuc
