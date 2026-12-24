"""Yama notunun satırı → verideki yeri, düzeltme katmanı not.json (README "Yama notundan güncelleme"; WRAsistan P2-10). Ağsız.

Satırın yeri adından tahmin edilip yazılmaz: nottaki eski ya da yeni değer o yerde duruyorsa yer odur. Bir satıra iki yer
uyuyorsa yazılmaz (BELIRSIZ)."""

import copy
import json
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import NamedTuple

import ad_ara
import metin
import not_sayfa

DOSYA = Path(__file__).parent / "not.json"

GUNCEL, YAZILDI = "güncel", "yazıldı"
DISARIDA, BELIRSIZ, UYUSMAZ = "hesapta yok", "belirsiz", "uyuşmuyor"

SAYI = r"\d+(?:[.,]\d+)?"
DIZI = re.compile(rf"%?\s*{SAYI}(?:\s*/\s*%?\s*{SAYI})*")
TERIM = re.compile(rf"({DIZI.pattern})(?:\s*(?:-|–|ila)\s*(%?\s*{SAYI}))?")
# Sözün oranı: ilk tutan geçer. Can sözü hem orana hem yetenek ölçüsüne (hedefin azami canı) uyar.
ORAN = (("ilave saldırı gücü", ("ad_ek",)), ("saldırı gücü", ("ad", "ad_ek")), ("yetenek gücü", ("ap",)),
        ("ilave can", ("hp_ek",)), ("azami can", ("azami", "oz_azami", "hedef_hp", "hp")), ("mevcut can", ("simdiki",)),
        ("eksik can", ("eksik", "oz_eksik")), ("ilave zırh", ("zirh_ek",)), ("zırh", ("zirh", "zirh_ek")),
        ("ilave büyü direnci", ("direnc_ek",)), ("büyü direnci", ("direnc", "direnc_ek")), ("ilave mana", ("mana_ek",)),
        ("mana", ("mana", "mana_ek")))
TUR = (("iyileş", ("iyi",)), ("yenile", ("iyi",)), ("kalkan", ("kalkan",)), ("hasar", ("fiz", "buyu", "gercek", "karma")))
# Yetenek hesabının saymadığı durumlar: sayısı tutsa da yeri değildir.
SAYILMAZ = re.compile(r"canavar|minyon|kule|kritik|azami yük|süre(?!si)|menzil|yavaşlat|hareket hızı|saldırı hızı|eşi[kğ]|öfke|altın")
OZELLIK = {
    "saldırı gücü": "ad", "yetenek gücü": "ap", "can": "hp", "azami can": "hp", "mana": "mana", "azami mana": "mana", "zırh": "armor",
    "büyü direnci": "mr", "saldırı hızı": "as", "yetenek hızı": "ah", "kritik vuruş ihtimali": "crit", "kritik vuruş oranı": "crit",
    "can çalma": "lifesteal", "iyileştirme ve kalkan gücü": "hsp", "mana yenilenmesi": "mp5", "can yenilenmesi": "hp5", "sıvışma": "tenacity",
}
IKILI = {"hareket hızı": ("ms", "msflat"), "zırh delme": ("armpen", "armpenflat"), "zırh nüfuzu": ("armpen", "armpenflat"),
         "büyü nüfuzu": ("mpen", "mpenflat"), "büyü delme": ("mpen", "mpenflat")}  # (yüzde, düz)


class Terim(NamedTuple):
    """`dizi`: kademeler · `son`: "3 ila 18"in 18'i · `soz`: sayının yanındaki yazı."""
    dizi: tuple
    yuzde: bool
    son: float | None
    soz: str


def _sayi(yazi):
    yazi = re.sub(r"[%\s]", "", yazi)
    return float(re.sub(r"\.(?=\d{3}$)", "", yazi).replace(",", "."))


def terimler(yan):
    """"50/85 + %30 Yetenek Gücü" → terimler; sayısız parça varsa None (sözle anlatılmış: okunmaz)."""
    sonuc = []
    for parca in re.split(r"\s*\+\s*", re.sub(r"\([^)]*\)", " ", yan)):
        bulunan = list(TERIM.finditer(re.sub(r"\b\d+\. seviye\w*|\b\d+ yük\w*", "", parca)))
        if len(bulunan) != 1:
            return None
        m = bulunan[0]
        sonuc.append(Terim(tuple(_sayi(x) for x in m[1].split("/")), "%" in m[0], _sayi(m[2]) if m[2] else None,
                           not_sayfa.kucult(m.string[:m.start()] + " " + m.string[m.end():]).strip()))
    return sonuc


def ayni(a, b):
    """Kademeler eşit mi; tek sayı her kademedir. Not iki basamağa yuvarlar."""
    if a is None or b is None:
        return False
    a, b = (list(x) if isinstance(x, (list, tuple)) else [x] for x in (a, b))
    if any(isinstance(x, str) for x in a + b):  # tarif: parçaların sırası önemsiz
        return sorted(a) == sorted(b)
    if None in a or None in b or len(a) > 1 and len(b) > 1 and len(a) != len(b):
        return False
    n = max(len(a), len(b))
    return all(abs(x - y) < 0.0051 for x, y in zip(a * (n // len(a)), b * (n // len(b))))


def _yaz(dizi):
    if any(isinstance(x, str) for x in dizi):
        return sorted(dizi)
    d = [int(x) if x == int(x) else round(x, 4) for x in dizi]
    return d[0] if len(set(d)) == 1 else d


# ── yetenek ──────────────────────────────────────────────────────────────

def _al(kap, yol):
    for p in yol.split("."):
        try:
            kap = kap[int(p) if isinstance(kap, list) else p]
        except (KeyError, IndexError):
            return None
    return kap


def _koy(kap, yol, deger):
    *ara, son = yol.split(".")
    for p in ara:
        kap = kap[int(p) if isinstance(kap, list) else p]
    kap[son] = deger


def _oranlar(soz):
    return next((o for ad, o in ORAN if ad in soz), ())


def _etki_yerleri(i, m, ad, terim):
    """Bir terimin i. etkideki yeri: [(yol, çarpan)]; not yüzdeyi 30 yazar, veri 0,3 tutar."""
    olcu, soz = m.get("olcu"), _oranlar(terim.soz) or _oranlar(ad)
    if soz:
        if olcu in soz and terim.yuzde:
            return [(f"etki.{i}.taban", 1)]
        return [(f"etki.{i}.oran.{k}", .01) for k in soz if k in m.get("oran", {})][:1]
    if terim.yuzde and olcu is None and not m["taban"] and len(m.get("oran", {})) == 1:  # yalnız oran: adı yazılmamış
        return [(f"etki.{i}.oran.{next(iter(m['oran']))}", .01)]
    return [(f"etki.{i}.taban", 1)] if terim.yuzde == (olcu is not None) else []


def yetenek_yerleri(sayi, ad, eski, yeni):
    """Satırın uyabileceği yerler: her aday [(yol, eski, yeni)]."""
    ad = not_sayfa.kucult(ad).replace("base damage", "taban hasar")  # notun çevrilmemiş satırı
    if len(eski) != len(yeni):
        return []
    if "bekleme süresi" in ad:
        if len(eski) > 1 or eski[0].yuzde or re.search(r"azal|iade|hedef baş|yük baş", ad):
            return []
        return [[(k, eski[0].dizi, yeni[0].dizi)] for k in ("cd", "dolum") if k in sayi]
    if re.fullmatch(r"(mana|enerji)( bedeli)?|bedel", ad):
        return [[("mana", eski[0].dizi, yeni[0].dizi)]] if "mana" in sayi else []
    turler = next((t for soz, t in TUR if soz in ad), None)
    if SAYILMAZ.search(ad) or not turler and not any(t.yuzde and (_oranlar(ad) or _oranlar(t.soz)) for t in eski):
        return []
    adaylar = []
    for i, m in enumerate(sayi.get("etki", ())):
        if turler and m["tur"] not in turler:
            continue
        aday, degisen = [], 0
        for e, y in zip(eski, yeni):
            yer = _etki_yerleri(i, m, ad if len(eski) == 1 else "", e)
            farkli = (e.dizi, e.son) != (y.dizi, y.son)
            if not yer or (e.son is None) != (y.son is None) or e.son is not None and "artar" not in m:
                if farkli:
                    break
                continue
            yol, kat = yer[0]
            aday.append((yol, tuple(x * kat for x in e.dizi), tuple(x * kat for x in y.dizi)))
            if e.son is not None:
                aday.append((f"etki.{i}.artar", (e.son - e.dizi[0],), (y.son - y.dizi[0],)))
            degisen += farkli
        else:
            if degisen:
                adaylar.append(aday)
    return adaylar


# ── eşya, rün ────────────────────────────────────────────────────────────

def _sozcukler(yazi):
    return {s[:5] for s in re.findall(r"[a-zçğıöşü]{3,}", not_sayfa.kucult(yazi))}


def esya_alani(ad, yuzde):
    """Taban nitelik satırının adı → eşyanın alanı ("fiyat", "ozellik.hp"); yoksa None."""
    soz = not_sayfa.kucult(ad).removeprefix("taban ").strip()
    if soz in ("bedel", "toplam bedel", "fiyat"):
        return "fiyat"
    return f"ozellik.{OZELLIK[soz]}" if soz in OZELLIK else f"ozellik.{IKILI[soz][not yuzde]}" if soz in IKILI else None


def _taban_satiri(s):
    """Eşyanın bedel ya da özellik satırı → (alan, eski, yeni); değilse None."""
    if s.tur != "esya" or s.alt and not s.taban:
        return None
    eski, yeni = not_sayfa.OK.split(s.metin)
    ad, _, eski = eski.rpartition(": ")
    te, ty = terimler(eski), terimler(yeni)
    if not te or not ty or len(te) != 1 or len(ty) != 1 or not (alan := esya_alani(ad, te[0].yuzde)):
        return None
    return alan, te[0].dizi, ty[0].dizi


def tarif(yan, adlar):
    """"Nişancı Yayı (900 Altın) + Hançer (400) + 600" → parça id'leri; tanınmayan parça varsa None. Yalnız sayı, birleştirme bedelidir."""
    parcalar = [not_sayfa.sade(re.sub(r"\([^)]*\)", "", p)) for p in yan.split("+")]
    idler = [adlar.get(p) for p in parcalar if not re.fullmatch(r"\d*(altin)?", p)]
    return tuple(sorted(idler)) if idler and None not in idler else None


def tani(kacan, esyalar):
    """Notun başka adla andığı eşya ("Kurtuluş" = Kefaret) değerlerinden bulunur: bütün satırlarının eski ya da yeni değeri tek
    bir eşyada duruyorsa odur. En az üç satır ister; adı da benziyorsa biri yeter. {nottaki ad: id}"""
    gruplar, sonuc = {}, {}
    for s in kacan:
        if len(not_sayfa.OK.split(s.metin)) == 2 and (yer := _taban_satiri(s)):
            gruplar.setdefault(s.id, []).append(yer)
    for ad, yerler in gruplar.items():
        uyan = [x for x in esyalar if all(any(ayni(x["fiyat"] if yer == "fiyat" else x["ozellik"].get(yer[8:], 0), y) for y in degerler)
                                          for yer, *degerler in yerler)]
        benzer = [x for x in uyan if SequenceMatcher(None, not_sayfa.sade(ad), not_sayfa.sade(x["ad"])).ratio() > .8]
        secilen = benzer or (uyan if len(yerler) >= 3 else [])
        if len(secilen) == 1:
            sonuc[ad] = secilen[0]["id"]
    return sonuc


def metin_yerleri(tr, sayilar, alt):
    """Açıklamanın sayıları: [(n, değer, yüzde mi, çevresindeki sözcükler)]; pasifin adı varsa yalnız onun bölümü."""
    satirlar, bolum = [], None
    for s in tr.split("\n"):
        bas = s.split(":")[0] if ":" in s[:not_sayfa.BASLIK_BOYU] else None
        bolum = not_sayfa.sade(bas) if bas else bolum
        satirlar.append((bolum, s))
    secili = [s for b, s in satirlar if alt and b == not_sayfa.sade(alt)] or [s for _, s in satirlar]
    yerler = []
    for s in secili:
        for m in re.finditer(r"\{(\d+)\}", s):
            if int(m[1]) <= len(sayilar):
                once, sonra = re.sub(r"\{\d+\}", "", s[max(0, m.start() - 45):m.start()]), re.sub(r"\{\d+\}", "", s[m.end():m.end() + 45])
                yuzde = s[:m.start()].rstrip().endswith("%")
                bitisik = _sozcukler(" ".join(s[m.end():].split()[:1]))
                yakin = _sozcukler(s[max(0, m.start() - 18):m.start()]) | _sozcukler(s[m.end():m.end() + 25])
                yerler.append((int(m[1]), float(sayilar[int(m[1]) - 1]), yuzde, _sozcukler(once) | _sozcukler(sonra), yakin, bitisik))
    return yerler


def _metin_yeri(yerler, deger, yuzde, sozler, bekleme):
    """Değeri ve birimi tutan sayılardan sözü en çok uyan: (n, puan); eşitlik varsa n None."""
    puan = {}
    for n, d, y, uzak, yakin, bitisik in yerler:
        if y == yuzde and ayni(d, deger) and ("bekle" in yakin) == bekleme:
            puan[n] = max(puan.get(n, 0), len(sozler & uzak) + 2 * len(sozler & yakin) + 2 * len(sozler & bitisik))
    en = max(puan.values(), default=0)
    if not en:  # sözü tutmuyor: bütün açıklamada tek yerse yine odur
        return (next(iter(puan)), .5) if len(puan) == 1 else (None, 0)
    iyiler = [n for n, p in puan.items() if p == en]
    return (iyiler[0] if len(iyiler) == 1 else None), en


# ── işleyiş ──────────────────────────────────────────────────────────────

class Defter:
    """Verinin bugünkü hâli ve nottan gelen düzeltmeler. `ilk`: düzeltmeden önceki değer."""

    def __init__(self, paket, metinler, okunan=frozenset()):
        self.okunan = okunan  # {(tür, id)}: bu nottan sonra oyunda okunan kayıt, notun yazısından üstündür
        self.kayit = {("hero", h["id"]): copy.deepcopy(h) for h in paket["herolar"]}
        self.kayit |= {(t, x["id"]): copy.deepcopy(x) for t, a in (("esya", "esyalar"), ("run", "runler")) for x in paket[a]}
        self.adlar = {not_sayfa.sade(x["ad"]): x["id"] for x in paket["esyalar"]}
        self.metin = copy.deepcopy(metinler)  # tür → id → (şablon, sayılar); hero → id → yetenek_metin.json kaydı
        self.yama = None  # işlenen notun yaması; yeteneğin metni ondan sonra okunmuşsa not o metne yazamaz
        self.ilk = {}
        self.yazilan = 0
        self.beklenen = {}
        self.eskitilen, self.bu_not = {}, {}  # bir not bitince geçer: aynı değeri iki satır yazabilir (pasif ve aktif hasar)

    def _kap(self, anahtar, yer):
        if yer.startswith("metin."):
            return self.metin[anahtar[0]][anahtar[1]][1], int(yer[6:]) - 1
        return None, None

    def deger(self, anahtar, yer):
        kap, n = self._kap(anahtar, yer)
        if kap is not None:
            return float(kap[n])
        x = self.kayit[anahtar]
        if anahtar[0] == "hero":
            yuva, yol = yer.split(".", 1)
            if yol.startswith("metin."):
                return self._okunan(anahtar[1], yuva)["sayi"][int(yol[6:]) - 1]
            return _al(x["sayi"].get(yuva, {}), yol)
        return x[yer] if yer in ("fiyat", "tarif") else x["ozellik"].get(yer[8:], 0)

    def yaz(self, anahtar, yer, deger):
        self.ilk.setdefault((anahtar, yer), self.deger(anahtar, yer))
        self.yazilan += 1
        kap, n = self._kap(anahtar, yer)
        x = self.kayit[anahtar]
        if kap is not None:
            kap[n] = str(deger)
        elif anahtar[0] == "hero":
            yuva, yol = yer.split(".", 1)
            if yol.startswith("metin."):
                self._okunan(anahtar[1], yuva)["sayi"][int(yol[6:]) - 1] = deger
            else:
                _koy(x["sayi"][yuva], yol, deger)
        elif yer in ("fiyat", "tarif"):
            x[yer] = deger
        elif deger:
            x["ozellik"][yer[8:]] = deger
        else:  # "Can: 100 → 0": özellik kalktı
            x["ozellik"].pop(yer[8:], None)

    def simdi(self, anahtar, yer):
        """Geriye yürürken: sonraki notların değiştirdiği yerin o günkü değeri."""
        return self.eskitilen.get((anahtar, yer), self.deger(anahtar, yer))

    def _surer(self, anahtar, yer, yeni):
        return (anahtar, yer) not in self.beklenen or ayni(yeni, self.beklenen[anahtar, yer])

    def _tutar(self, anahtar, yer, deger, yan):
        simdi = self.simdi(anahtar, yer)
        if simdi is None and yer.endswith(".artar"):  # kaynak artışı yazmıyor: not yazıyorsa öğrenilir
            return yan == 0
        return ayni(simdi, deger)

    def adaylar(self, s):
        """Satırın uyabileceği yerler; None: hesapta karşılığı yok."""
        eski, yeni = not_sayfa.OK.split(s.metin)
        ad, _, eski = eski.rpartition(": ")
        x, anahtar = self.kayit[s.tur, s.id], (s.tur, s.id)
        te, ty = terimler(eski), terimler(yeni)
        if s.tur == "hero":
            yuva = not_sayfa.yetenek_yuvasi(x, s.alt) if s.alt else None
            if not (te and ty and yuva):
                return []
            return [[(f"{yuva}.{yol}", e, y) for yol, e, y in a] for a in yetenek_yerleri(x["sayi"].get(yuva, {}), ad, te, ty)]
        if s.tur == "esya" and not_sayfa.kucult(ad or s.alt).startswith("tarif"):
            e, y = tarif(eski, self.adlar), tarif(yeni, self.adlar)
            return [[("tarif", e or ("?",), y)]] if y else []  # eski tarifteki parça oyundan kalkmış olabilir
        if yer := _taban_satiri(s):
            return [[yer]]
        if s.taban or anahtar[1] not in self.metin.get(s.tur, {}):
            return []
        return self._metin_adaylari(anahtar, s, ad, eski, yeni)

    def _metin_adaylari(self, anahtar, s, ad, eski, yeni):
        kalip = [[(m[1] == "%", _sayi(m[2])) for m in re.finditer(rf"(%?)\s*({SAYI})", y)] for y in (eski, yeni)]
        if len(kalip[0]) != len(kalip[1]) or [y for y, _ in kalip[0]] != [y for y, _ in kalip[1]]:
            return []
        tr, sayilar = self.metin[anahtar[0]][anahtar[1]]
        gunun = [self.simdi(anahtar, f"metin.{n + 1}") for n in range(len(sayilar))]
        yerler, aday, sozler = metin_yerleri(tr, gunun, s.alt), [], _sozcukler(ad + " " + eski)
        bekleme = "bekleme" in not_sayfa.kucult(ad)
        for (yuzde, e), (_, y) in zip(*kalip):
            if e == y:
                continue
            (ny, py), (ne, pe) = (_metin_yeri(yerler, d, yuzde, sozler, bekleme) for d in (y, e))
            if py == pe == .5 and ny != ne:
                return [None, None]
            n = ny if py >= pe else ne  # yenisi de eskisi de varsa sözü daha çok uyan
            if n is None:
                if max(py, pe):
                    return [None, None]  # iki yer birden
                return []
            aday.append((f"metin.{n}", (e,), (y,)))
        return [aday] if aday else []

    def _okunan(self, hero, yuva):
        return self.metin.get("hero", {}).get(hero, {}).get("yetenek", {}).get(yuva)

    def _yetenek_metni(self, s):
        """Yeteneğin açıklamasındaki, hesabın saymadığı sayı (yavaşlatma, süre…): sözü ve nottaki eski ya da yeni değeri tutan tek yer.
        Satırın durumunu değiştirmez: liste onu notun yazısıyla göstermeyi sürdürür."""
        yuva = s.alt and not_sayfa.yetenek_yuvasi(self.kayit["hero", s.id], s.alt)
        kayit = yuva and self._okunan(s.id, yuva)
        if not kayit:
            return
        eski, yeni = not_sayfa.OK.split(s.metin)
        ad, _, eski = eski.rpartition(": ")
        e, y = ([("%" in m[0], tuple(_sayi(x) for x in m[0].split("/"))) for m in DIZI.finditer(yan)] for yan in (eski, yeni))
        if [x for x, _ in e] != [x for x, _ in y] or len({re.sub(r"\s+", "", DIZI.sub("#", yan)) for yan in (eski, yeni)}) > 1:
            return  # yalnız sayısı değişmiş satır: "%120 → %60 × Kritik Vuruş Hasarı" başka bir anlatımdır
        # Yolu olan sayı paketten gelir, buradan yazılmaz.
        yerler = [k for k in metin_yerleri(kayit["tr"], ["0"] * len(kayit["sayi"]), "") if not isinstance(kayit["sayi"][k[0] - 1], str)]
        anahtar, sozler, yazilacak = ("hero", s.id), _sozcukler(ad), []
        for (yuzde, once), (_, sonra) in zip(e, y):
            if once == sonra:
                continue
            for yan, deger in ((1, sonra), (0, once)):
                puan = {n: len(sozler & uzak) + 2 * len(sozler & yakin) + 2 * len(sozler & bitisik) for n, _, birim, uzak, yakin, bitisik in yerler
                        if birim == yuzde and ayni(self.simdi(anahtar, f"{yuva}.metin.{n}"), deger)}
                en = [n for n, p in puan.items() if p and p == max(puan.values())]
                if en:
                    break
            if len(en) != 1:
                return
            yazilacak.append((f"{yuva}.metin.{en[0]}", yan, once, sonra))
        if self.yama and any(not yan for _, yan, *_ in yazilacak) and ad_ara.yama_sirasi(self.yama) <= ad_ara.yama_sirasi(self.metin["hero"][s.id]["yama"]):
            return
        for yer, yan, once, sonra in yazilacak:
            if not yan:
                self.yaz(anahtar, yer, _yaz(sonra))
            self.bu_not[anahtar, yer] = _yaz(once)

    def isle(self, s):
        """Bir satır: durumu; gerekiyorsa değeri yazar."""
        if s.tur == "hero" and not s.taban:
            self._yetenek_metni(s)
        adaylar = self.adaylar(s)
        if not adaylar:
            return DISARIDA
        if None in adaylar:
            return BELIRSIZ
        anahtar = (s.tur, s.id)

        def tutan(yan):
            return [a for a in adaylar if all(self._tutar(anahtar, yer, (e, y)[yan], yan) for yer, e, y in a)]
        for yan, durum in ((1, GUNCEL), (0, YAZILDI)):
            uyan = tutan(yan)
            if len(uyan) > 1:
                return BELIRSIZ
            if uyan and (yan == 0 and anahtar in self.okunan or not all(self._surer(anahtar, yer, y) for yer, _, y in uyan[0])):
                return UYUSMAZ
            if uyan:
                for yer, e, y in uyan[0]:
                    if e != y:
                        if yan == 0:
                            self.yaz(anahtar, yer, _yaz(y))
                        self.bu_not[anahtar, yer] = _yaz(e)
                return durum
        # Değer daha da geride olabilir: önceki not, bu notun eski değerine varıyorsa yazar. Varmıyorsa arada bilmediğimiz bir
        # değişiklik vardır, eski not bu yere yazamaz.
        for yer, e, y in (x for a in adaylar for x in a):
            self.beklenen[anahtar, yer] = e if self._surer(anahtar, yer, y) else None
        return UYUSMAZ


def isle(notlar, paket, metinler, oyunda=None):
    """notlar: [(ad, [Satir])] yama sırasıyla; oyunda: (yama, {(tür, id)}) oyun.json'un okunduğu yama ve kayıtları → (düzeltmeler {(tür, id): {yer: [ilk, son]}}, durumlar [(ad, Satir, durum)]).

    Sondan başa yürünür: her not kendinden sonrakilerin eski değerini görür, böylece yer değerinden bulunur. Geride kalan
    değer yazılınca baştan yürünür; iki yama geride kalan değer de böyle yetişir."""
    d = Defter(paket, metinler)
    yama, okunan = oyunda or ("", set())
    for _ in range(len(notlar) + 1):
        d.eskitilen, d.beklenen, d.yazilan, durumlar = {}, {}, 0, []
        for ad, satirlar in reversed(notlar):
            d.bu_not, d.yama, d.okunan = {}, yama and ad, okunan if yama and ad_ara.yama_sirasi(ad) <= ad_ara.yama_sirasi(yama) else set()
            durumlar += [(ad, s, d.isle(s)) for s in reversed(satirlar)]
            d.eskitilen |= d.bu_not
        if not d.yazilan:
            break
    duzeltme = {}
    for (anahtar, yer), ilk in d.ilk.items():
        if not ayni(ilk, son := d.deger(anahtar, yer)):
            duzeltme.setdefault(anahtar, {})[yer] = [x if x is None else _yaz(x if isinstance(x, list) else [x]) for x in (ilk, son)]
    return duzeltme, durumlar[::-1]


# ── not.json ─────────────────────────────────────────────────────────────
# {"yama": "7.3i", "deger": {tür: {id: {yer: [ilk, son]}}}, "satir": [{yama, tur, id, alt, metin, durum}]}
# "kacan": [{yama, tur, ad, alt, metin}], "kalkan": {tür: [id]}, "yeni": [ad]
# `satir`: sayıya işlenmeyen satırlar; uygulama onları notun kendi yazısıyla gösterir. `kacan`: kaydı bizde bulunamayan satırlar ·
# `kalkan`: oyundan kalkan eşya ve rünler, paketten düşer · `yeni`: notta olup veride olmayan kayıtlar; ikisi de günlük işin haberine girer.

BOS = {"yama": "", "deger": {}, "satir": [], "kacan": [], "kalkan": {}, "yeni": []}


def oku(dosya=None):
    dosya = dosya or DOSYA
    return BOS | json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else BOS


def yaz(veri, dosya=None):
    def satir(x):
        return json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    deger = ",\n".join(f'  "{t}": {{\n' + ",\n".join(f"   {satir(i)}: {satir(y)}" for i, y in sorted(k.items())) + "\n  }"
                       for t, k in sorted(veri["deger"].items()))
    def liste(ad):
        return f' "{ad}": [\n' + ",\n".join("  " + satir(x) for x in veri[ad]) + "\n ]"
    (dosya or DOSYA).write_text(f'{{\n "yama": {satir(veri["yama"])},\n "deger": {{\n{deger}\n }},\n "kalkan": {satir(veri["kalkan"])},\n '
                                f'"yeni": {satir(veri["yeni"])},\n{liste("satir")},\n{liste("kacan")}\n}}\n', encoding="utf-8")


def yamada(notlar, sonra, paket):
    """[sonra]ki yamalarda değişip sayıya işlenmeyen satırlar, pakete: yama, tür, id, satır (yeteneğin bizdeki adıyla)."""
    herolar = {h["id"]: h for h in paket["herolar"]}

    def yazi(x):
        yuva = x["alt"] and x["tur"] == "hero" and not_sayfa.yetenek_yuvasi(herolar[x["id"]], x["alt"])
        ad = herolar[x["id"]]["yetenek"].get(yuva, x["alt"]) if yuva else x["alt"]
        return f"{ad}: {x['metin']}" if ad else x["metin"]
    return [{"yama": x["yama"], "tur": x["tur"], "id": x["id"], "satir": yazi(x)} for x in notlar["satir"]
            if sonra and ad_ara.yama_sirasi(sonra) < ad_ara.yama_sirasi(x["yama"]) <= ad_ara.yama_sirasi(paket["yama"])]


def topla(okumalar, paket):
    """[(yama, Okuma)] → not.json'un `kacan`, `kalkan`, `yeni` alanları. Kalkıp sonraki yamada dönen eşya kalkmış sayılmaz."""
    kalkan, yeni = {}, {}
    for _, o in okumalar:
        kalkan |= o.kalkan
        yeni |= dict.fromkeys(not_sayfa.baslik(x) for x in o.yeni)
    sonuc = {}
    for tur, i in sorted(k for k, dustu in kalkan.items() if dustu):
        sonuc.setdefault(tur, []).append(i)
    return {"kacan": [{"yama": ad, "tur": s.tur, "ad": s.id, "alt": s.alt, "metin": s.metin} for ad, o in okumalar for s in o.kacan],
            "kalkan": sonuc, "yeni": list(yeni)}


def kaldir(esyalar, runler, notlar):
    """Oyundan kalkan kaydı listeden düşürür; kaynak birkaç gün daha satıyor yazabilir. Başka eşyanın tarifinde duran kalır."""
    bulgu = []
    for tur, liste in (("esya", esyalar), ("run", runler)):
        kalkan = {x["id"] for x in liste} & set(notlar["kalkan"].get(tur, ()))
        while tutulan := {t for x in liste if x["id"] not in kalkan for t in x.get("tarif", ())} & kalkan:
            kalkan -= tutulan
            bulgu.append(("⚠", f"notta kalkmış, başka eşyanın tarifinde duruyor: {', '.join(sorted(tutulan))}"))
        liste[:] = [x for x in liste if x["id"] not in kalkan]
        for x in liste:
            if x.get("donusur") in kalkan:
                x["donusur"] = None
        if kalkan:
            bulgu.append(("·", f"yama notuyla kalkan {len(kalkan)}: {', '.join(sorted(kalkan))}"))
    return bulgu


def kayda(notlar, yama, ek=None):
    """`isle`nin sonucu → not.json biçimi."""
    duzeltme, durumlar = notlar
    deger = {}
    for (tur, i), yerler in duzeltme.items():
        deger.setdefault(tur, {})[i] = dict(sorted(yerler.items()))
    return {**BOS, **(ek or {}), "yama": yama, "deger": deger,
            "satir": [{"yama": ad, "tur": s.tur, "id": s.id, "alt": s.alt, "metin": s.metin, "durum": d}
                      for ad, s, d in durumlar if d not in (GUNCEL, YAZILDI)]}


def _degis(simdi, ilk, son, ad, dusen):
    """Yazılacak değer; veri nottan önceki değerde değilse (kaynak yetişti ya da değişti) elindeki kalır."""
    if ayni(simdi, ilk) or simdi is None and ilk is None:
        return son
    if not ayni(simdi, son):
        dusen.append(f"{ad}: {ilk} → {son}, şimdi {simdi}")
    return simdi


def _bulgu(dusen, sayi):
    return ([("⚠", f"yama notundan sonra değişen {len(dusen)} değer: {'; '.join(dusen)} (sonraki günlük iş yeniler)")] if dusen else []) + (
        [("·", sayi)] if sayi else [])


def esyaya(esyalar, notlar):
    """Fiyat, tarif ve özellik."""
    dusen, n = [], 0
    for x in esyalar:
        for yer, (ilk, son) in notlar["deger"].get("esya", {}).get(x["id"], {}).items():
            if yer.startswith("metin."):
                continue
            kap, alan = (x, yer) if yer in ("fiyat", "tarif") else (x["ozellik"], yer[8:])
            yeni = _degis(kap.get(alan, 0), ilk, son, f"{x['id']} {yer}", dusen)
            n += yeni != kap.get(alan, 0)
            if yeni or kap is x:
                kap[alan] = yeni
            else:
                kap.pop(alan, None)
        x["ozellik"] = dict(sorted(x["ozellik"].items()))
    return _bulgu(dusen, n and f"yama notundan {n} eşya değeri")


def metne(elle, kaynak, notlar):
    """Açıklama sayıları: metin.json'un bellekteki kopyasına yazılır, böylece açıklama da pasif de yeni sayıyı okur."""
    elle, dusen, n = copy.deepcopy(elle), [], 0
    for tur in metin.TURLER:
        for i, yerler in notlar["deger"].get(tur, {}).items():
            ham, ikili = elle[tur].get(i), kaynak[tur].get(i)
            if not ham or not ikili:
                continue
            asil = metin.SAYI.findall(ikili[1 if ham.get("wiki") else 0])
            simdi = metin.SAYI.findall(metin.sec(ham, ikili))
            for yer, (ilk, son) in yerler.items():
                if not yer.startswith("metin."):
                    continue
                k = int(yer[6:])
                yeni = _degis(float(simdi[k - 1]) if k <= len(simdi) else None, ilk, son, f"{i} {yer}", dusen)
                if k > len(simdi) or ayni(yeni, float(simdi[k - 1])):
                    continue
                n += 1
                if k <= len(asil):
                    ham.setdefault("duzelt", {})[str(k)] = [asil[k - 1], yeni]
                else:
                    ham["ek"][k - 1 - len(asil)] = yeni
    return elle, _bulgu(dusen, n and f"yama notundan {n} açıklama sayısı")


def heroya(herolar, notlar):
    """Yetenek sayıları."""
    dusen, n = [], 0
    for h in herolar:
        for yer, (ilk, son) in notlar["deger"].get("hero", {}).get(h["id"], {}).items():
            yuva, yol = yer.split(".", 1)
            if yol.startswith("metin."):  # okunan metnin sayısı: yetenek_metin.py yazar
                continue
            if yuva not in h["sayi"] or ("." in yol and _al(h["sayi"][yuva], yol.rsplit(".", 1)[0]) is None):
                dusen.append(f"{h['id']} {yer}: {ilk} → {son}, yeri yok")
                continue
            simdi = _al(h["sayi"][yuva], yol)
            yeni = _degis(simdi, ilk, son, f"{h['id']} {yer}", dusen)
            if yeni != simdi:
                _koy(h["sayi"][yuva], yol, yeni)
                n += 1
    return _bulgu(dusen, n and f"yama notundan {n} yetenek değeri")
