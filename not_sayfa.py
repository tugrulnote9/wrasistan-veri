#!/usr/bin/env python3
"""Resmî Türkçe yama notu sayfası → kayıt kayıt değişiklik satırları (README "Yama notundan güncelleme"; WRAsistan P2-10).

Kullanım: python3 not_sayfa.py SAYFA.html [--paket DOSYA]     (elle bakış; ağsız)
Satırın kaydı sayfanın başlıklarından okunur, metinden tahmin edilmez: başlığı tanınmayan satır önceki kayda yazılmaz,
`kacan` listesine girer (günlük iş yeni yamada haber verir).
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
TABAN = {"tabannitelikler", "basestats"}  # notun çevrilmemiş başlıkları da okunur
_IS = r"değişiklik|düzenleme|dengele|güncelleme|yenileme|ayarlama|change|adjust|balance"
TURLER = {t: re.compile(rf"(?:.*\b)?{ad}|(?=.*(?:{_IS})).*\b{ad}\b.*") for t, ad in (
    ("hero", r"(?:şampiyon\w*|champ[iı]ons?)"), ("esya", r"(?:(?:eşya|çizme)\w*|[iı]tems?)"), ("run", r"(?:rün\w*|runes?)"))}
MOD = re.compile(r"\baram\b|\burf\b|oyun mod|macera mod|^modlar$|eklenti|arena|karnaval|dizginsiz|turbo vadi|^örs$")
# Oyun modu bölümünü ancak bunlar ya da yeni bir kayıt bölümü bitirir: araya giren tanınmaz başlık moda aittir.
SISTEM = re.compile(r"^(?:yeni )?(?:sistem|ek bilgi|giderilen|kostüm|etkinlik|sihirdar vadisi)")
BITIR = re.compile(SISTEM.pattern + r"|^oynanış değişiklikleri$")
# Mod duyurusunun ("Yeni" › "Oyun Modları") içine düşen kalın bölüm adı; modun kendi bölümleri başlık etiketi taşır.
KALIN = re.compile(r"(?:şampiyon|eşya|rün) değişiklikleri|champ[iı]on changes|[iı]tem changes")
# Oyunun, uygulamanın hesaba katmadığı bölümleri: buradaki satır kaçmış sayılmaz.
DISI = re.compile(SISTEM.pattern + r"|savaş alan|merkez$|oynanış$|baron|yapı|harita|vadi|orman|kule|minyon|nashor|ejder|totem|görüş|büyüler|arayüz|görsel|altın|ödül"
                  r"|derece|tempo|mekanik|unvan|lonca|sığınak|büyülü (?:geçit|mantar|grup)|çalı|canavar|akreb|renk")
BASLIGI = re.compile(r"yama not")  # sayfanın kendi adı; içinde "Macera Modları" geçebilir
UNVANLI = re.compile(r"([^,:!.]+), ([^,:!.]+)")  # yeni şampiyonun duyurusu: "KAYIP HALKA, GNAR"
KALKAN, YENI = re.compile(r"kaldırılan (?:eşya|rün)"), re.compile(r"yeni (?:eşya|rün|çizme)")
KALKTI = re.compile(r"\s*[\[(](?:(kald[ıI]r[ıI]ld[ıI])|yen[iİ]|düzenleme|DÜZENLEME)[\])]\s*", re.I)
YALNIZ = re.compile(rf"(?:yalnızca|sadece) [^.]*(?:{MOD.pattern})[^.]*geçerli")
SOZLE = {"pasif": "I", "passive": "I", "ultimate": "4"}
# Notun kayda verdiği başka ad → id. Eşyanınki değerinden de tanınır (not_esle.tani).
NOT_ADI = {"bicdevir": "cut_down"}
TEK = re.compile(r"[^:]{3,40}:\s*%?\d[\d.,]*%?")  # "Taban Saldırı Hızı: 0,658": eski değeri yazılmamış
OK = re.compile(r"\s*(?:→|⇒|➔|->)\s*")


class Satir(NamedTuple):
    """`tur`: hero, esya, run · `alt`: yetenek ya da pasif adı ("" kaydın kendisi) · `taban`: "Taban Nitelikler" altında."""
    tur: str
    id: str
    alt: str
    taban: bool
    metin: str


class Okuma(NamedTuple):
    """`kacan`: kaydı bulunamayan değişiklik [Satir], id'si nottaki başlığı · `kalkan`: {(tür, id): oyundan kalktı mı (değilse döndü)} ·
    `yeni`: notun yeni dediği, pakette olmayan hero, eşya ve rünler."""
    satirlar: list
    kacan: list
    kalkan: dict
    yeni: list


def kucult(ad):
    return ad.replace("İ", "i").replace("I", "ı").lower()


def baslik(ad):
    """"RUH AKTARIMI" → "Ruh Aktarımı"."""
    return " ".join(s[:1] + kucult(s[1:]) for s in ad.split()) if ad.isupper() else ad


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
    if sade(ad) in SOZLE:
        return SOZLE[sade(ad)]
    ad = re.sub(r"\([^)]*\)", "", ad).strip(" :")
    aday = {sade(ad), *(sade(p) for p in re.split(r"\s[-–/]\s|: ", ad))} - {""}
    for yuva, bizde in hero["yetenek"].items():
        if aday & ({sade(bizde)} | {sade(p) for p in re.split(r"\s*/\s*|: ", bizde)}):
            return yuva
    return None


def pasif_adlari(kayit):
    return {sade(s.split(":")[0]) for s in (kayit["metin"] or "").split("\n") if ":" in s[:BASLIK_BOYU]}


def parcala(metin):
    """"Taban Can: 600 → 630; Seviye Başına Can: 125 → 140" → iki satır; "25 → 15 (500 → 300)"ün ayracı düşer."""
    metin = re.sub(r"\s*\([^()]*→[^()]*\)", "", metin)
    parcalar = re.split(r"\s*[;]\s*", metin.rstrip(" ;."))
    if len(parcalar) > 1 and all(":" in p and len(OK.split(p)) == 2 for p in parcalar):
        return parcalar
    return [metin]


def oku(sayfa, paket):
    """Normal oyunun hero, eşya ve rün satırları; öteki bölümler ve oyun modları dışarıda."""
    adlar = {"hero": {sade(h["ad"]): h for h in paket["herolar"]}, "esya": {sade(x["ad"]): x for x in paket["esyalar"]},
             "run": {sade(x["ad"]): x for x in paket["runler"]}}
    for liste, t in ((paket["esyalar"], "esya"), (paket["runler"], "run")):
        adlar[t] |= {ad: x for ad, i in NOT_ADI.items() for x in liste if x["id"] == i}
    o = Okuma([], [], {}, [])
    bolum, derin, mod, acik, disi = None, 0, 0, True, True  # derin: bölüm başlığının düzeyi · mod: oyun modunun düzeyi
    tur, kayit, alt, taban, yer, son = None, None, "", False, 0, ("", 0)
    suphe = False  # modun ardından tanınmayan bir büyük başlık geldi
    durum = None  # "Kaldırılan Eşyalar" altında True, "Yeni Eşyalar" altında False
    aday = ("", METIN)  # tanınmayan son kayıt başlığı ve düzeyi
    yabanci = False  # son başlık ne kayıt ne kaydın yeteneği: tanımadığımız bir kayıt olabilir

    def bul(ad):
        for aranan in (sade(ad), sade(ad.split(": ")[-1])):  # "İsabet: Zafer", "Anahtar Rün: Yenilmez"
            for t in ([bolum] if bolum else TURLER):
                if aranan in adlar[t]:
                    return t, adlar[t][aranan]
        return None

    for duzey, madde, metin in bloklar(sayfa):
        etiket = KALKTI.search(metin)
        ad = KALKTI.sub("", metin).strip(" :")
        if durum is not None and madde and not mod and (b := bul(ad)):
            o.kalkan[b[0], b[1]["id"]] = durum
        if 1 < duzey < METIN and not mod and len(ad) <= BASLIK_BOYU and (m := UNVANLI.fullmatch(ad)) and \
                not {sade(m[1]), sade(m[2])} & set(adlar["hero"]):
            o.yeni.append(m[2])
        if not madde and len(metin) <= BASLIK_BOYU and not OK.search(metin) and not metin.endswith(".") and not BASLIGI.search(kucult(metin)):
            k = kucult(ad)
            yeni = next((t for t, kalip in TURLER.items() if kalip.fullmatch(k) and sade(ad) not in adlar[t]), None)  # "Ionia Çizmeleri" kayıttır
            if MOD.search(k):
                mod, kayit, durum, suphe = min(mod or duzey, duzey), None, None, False
                continue
            if mod and not (duzey <= mod and (yeni or BITIR.search(k)) or duzey == METIN and KALIN.fullmatch(k)):
                if duzey <= min(mod, 3):  # mod bitmiş olabilir: altındaki değişiklik okunmaz, haber verilir
                    suphe, son = True, (ad, duzey)
                continue
            mod, suphe = 0, False
            if yeni:
                bolum, derin, acik, disi, kayit = yeni, duzey, True, False, None
                durum = True if KALKAN.search(k) else False if YENI.search(k) else None
            elif not acik and duzey > 3:
                son, disi = (ad, duzey), disi or bool(DISI.search(k))
                continue
            elif sade(ad) in TABAN:
                if yabanci and durum is False:
                    o.yeni.append(aday[0])
                kayit, alt, taban = None if yabanci else kayit, "", True
                continue
            elif kayit and (tur == "hero" and yetenek_yuvasi(kayit, ad) or tur != "hero" and sade(ad) in pasif_adlari(kayit)):
                alt, taban, yabanci = ad, False, False
            elif b := bul(ad):
                (tur, kayit), alt, taban, acik, disi, yabanci, yer = b, "", False, True, False, False, duzey
                if etiket or durum is not None:
                    o.kalkan[tur, kayit["id"]] = bool(etiket[1]) if etiket else durum
            elif duzey <= 3 and duzey <= (derin or duzey) or duzey < METIN and DISI.search(k):  # "Sistemler", "Giderilen Hatalar"
                acik, kayit, durum, yabanci, disi = False, None, None, False, bool(DISI.search(k))
                if k in ("yeni", "new"):  # duyuru bölümü; yenilenen kahramanın değişiklikleri burada da yazılır
                    bolum, derin, acik = None, duzey, True
            else:
                if not (yabanci and duzey > aday[1]):  # tanınmayan kaydın altındaki başlık onun pasifidir
                    aday = (ad, duzey)
                alt, taban, yabanci = ad, False, True
                if duzey <= 3 or duzey <= yer < METIN:  # kaydın kendi düzeyinde tanınmayan başlık: başka bir kayıt ya da ara başlık
                    kayit = None
            son = (ad, duzey)
        elif not OK.search(metin) and YALNIZ.search(kucult(metin)):
            mod, kayit, suphe = mod or son[1] or duzey, None, False
        elif mod and suphe and OK.search(metin):
            o.kacan.append(Satir("", son[0], "", False, metin))
        elif not mod and kayit and taban and tur == "hero" and madde and TEK.fullmatch(metin):
            o.satirlar.append(Satir(tur, kayit["id"], "", True, metin))
        elif not mod and OK.search(metin):
            for p in parcala(metin):
                if kayit and len(OK.split(p)) == 2:
                    o.satirlar.append(Satir(tur, kayit["id"], alt, taban, p))
                elif not disi:
                    ad = aday[0] if yabanci else son[0]
                    o.kacan.append(Satir(bolum or "", ad, "" if alt == ad else alt, taban, p))
    return o
