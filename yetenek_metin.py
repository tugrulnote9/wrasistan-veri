#!/usr/bin/env python3
"""Hero yeteneklerinin açıklaması: oyunun tam metni, sayıları canlı (README "Yetenek açıklamaları"; WRAsistan P2-10).

Kullanım: python3 yetenek_metin.py [--kaynak DİZİN] al DOSYA --yama YAMA | ozet HERO… | denetle
  al        oyundan okunan metni (WRAsistan docs/ham/oyun/hero-metin.txt) sayılara bağlayıp yetenek_metin.json'a yazar
  ozet      adı verilen heroların bugünkü metni
  denetle   her metin bugünkü kaynakla doluyor mu
Son satır: SONUÇ: <komut> ✓|✗ …   Çıkış: 0 temiz · 1 bulgu var · 2 kaynak hatası.

Kayıt: hero → yuva → {iz, tr, sayi}. `tr`de {n}, `sayi`nin n. ögesidir: yol ("etki.0.taban": paketteki yetenek sayısı) ya da
oyundan okunan sayı veya kademe dizisi (hesabın saymadığı süre, yavaşlatma…; yama notu değiştirir, not_esle.py)."""

import argparse
import json
import re
import sys
from pathlib import Path

import kullanim
import not_esle
import oyun
from metin import kucult as _k

DOSYA = Path(__file__).parent / "yetenek_metin.json"
YUVALAR = "I1234"
SAYI = re.compile(r"%?\d+(?:,\d+)?")
YER = re.compile(r"\{(\d+)\}")
PARANTEZ = re.compile(r"\([^()]*(?:\([^()]*\)[^()]*)*\)")
AD_OBEGI = re.compile(r"(?:(?:[A-ZÇĞİÖŞÜ]\S*|ilave|ve)(?: |$))*")
TUR = (("fiziksel", ("fiz", "karma")), ("büyü hasar", ("buyu", "karma")), ("gerçek", ("gercek",)), ("hasar", ("fiz", "buyu", "gercek", "karma", "kalkan")),
       ("kalkan", ("kalkan",)), ("soğur", ("kalkan",)), ("can", ("iyi", "kalkan")), ("iyileş", ("iyi",)))

# not_esle.ORAN'ın bilmediği özellikler; oyunun metninde geçer, notunkinde geçmez.
EK_ORAN = (("zırh delme", ("delme",)), ("ilave hareket hızı", ("yuru_ek",)), ("saldırı hızı", ("hiz_ek",)), ("yük", ("yuk",)), ("ruh", ("yuk",)))

# Kademe satırının metindeki yeri değerinden bulunur; değeri rastlantıyla tutan ya da iki satıra uyan sayı burada seçilir:
# hero, yuva, sayı → metindeki her geçişine satır adı (None: her kademede aynı).
KADEME = {
    ("Yunara", "1", "5"): [None], ("Yunara", "1", "%30"): ["SH", None], ("Olaf", "1", "%20"): ["Yavaşlatma", None],
    ("Olaf", "4", "%20"): [None, "Hareket Hızı"], ("Warwick", "3", "%35"): ["Hasar Azaltma", None], ("Hecarim", "3", "5"): [None, None],
    ("Mordekaiser", "2", "%35"): [None, "İyileşme"], ("Gnar", "1", "5"): [None], ("Sivir", "4", "2"): [None, "İlave SG"],
    ("Sivir", "4", "8"): ["Süre", None], ("Lissandra", "4", "%30"): ["Yavaşlatma", None], ("Vayne", "2", "%10"): ["SH", None],
    ("Vayne", "4", "8"): ["Süre", None], ("Kennen", "3", "%50"): ["SH", None], ("Teemo", "3", "3"): ["Süre", "SH Süresi"],
    ("Teemo", "4", "3"): [None, None], ("Kalista", "3", "12"): ["Mana Yenilenmesi"], ("Volibear", "2", "8"): [None],
    ("Heimerdinger", "1", "25"): [None], ("Hwei", "3", "1,25"): ["Karanlığın Gözü|Sabitleme Süresi", None], ("Galio", "2", "%8"): [None],
}


# ── okuma dosyası ────────────────────────────────────────────────────────

def coz(yazi):
    """hero-metin.txt → {hero adı: {yuva: (yetenek adı, metin, [(satır adı, yüzde mi, kademeler)])}}; "1b" ikinci biçimdir."""
    sonuc, hero = {}, None
    for s in yazi.split("\n"):
        if s.startswith("#"):
            hero = sonuc.setdefault(s[1:], {})
        elif s.startswith("="):
            _, yuva, *satirlar = s.split(";")
            for ad, dizi in (x.rsplit(": ", 1) for x in satirlar):
                hero[yuva][2].append((ad, "%" in dizi, [_say(x) for x in dizi.split()]))
        elif s and not s.startswith("!"):
            _, ad, _, _, govde, *yuva = s.split("|")
            hero[yuva[0] if yuva else YUVALAR[len(hero)]] = (ad, govde.replace("//", "\n"), [])
    return sonuc


def _say(yazi):
    d = float(re.sub(r"\.(?=\d{3})", "", yazi.strip("%")).replace(",", "."))
    return int(d) if d == int(d) else d


# ── metin ────────────────────────────────────────────────────────────────

def _formul_mu(ic):
    """Oyunun hesapladığı toplamın ardındaki formül mü: "40 + %40 [SG]", "%30 [mana]", "azami canının %13 kadarı"."""
    if re.match(r"\d+ (?:İlave )?\[\w+\] başına", ic):
        return False
    return bool(re.match(r"(?:\+\s*)?%?\d", ic) and (" + " in ic or re.search(r"\[(?!sv)", ic)) or ic.startswith("azami canının"))


def formulle(metin):
    """Oyunun o anki seviye ve eşyayla hesapladığı toplam düşer, formülü kalır: "Fiziksel Hasar (40 + %40 [SG])". Toplamla formülün
    arasında ad öbeğinden fazlası varsa formül toplamın yerine geçer."""
    metin = re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", metin)
    metin = re.sub(r"% İlave (\d+)", r"%\1 İlave", metin)
    bas = 0
    while m := PARANTEZ.search(metin, bas):
        once, ic = metin[:m.start()], m[0][1:-1]
        if not _formul_mu(ic):
            bas = m.end()
            continue
        uclar = re.split(r" ila (?=\d|%)", ic)
        if len(uclar) == 2 and "[" in uclar[0] and uclar[0].count("(") == uclar[0].count(")"):  # "35 ila 175 Büyü Hasarı (35 + … ila 175 + …)"
            if aralik := re.search(rf"{SAYI.pattern} ila {SAYI.pattern} ?(?=[^\d\n]*$)", once):
                once = once[:aralik.start()] + once[aralik.end():]
            uclar = [_yuzdeli(u, aralik) for u in uclar]
            metin = once + "(" + " ila ".join(uclar) + ")" + metin[m.end():]
            bas = len(once) + 1
            continue
        t = _toplam(once, ic)
        if not t:
            bas = m.end()
            continue
        ara, yeni = once[t.end():], "(" + _yuzdeli(ic, t) + ")"
        if ara.strip() and AD_OBEGI.fullmatch(ara.strip()) and not re.search(r" ila $", once[:t.start()]):
            on = once[:t.start()] + ara.lstrip() + yeni
        else:
            on = once[:t.start()] + yeni + ara.rstrip()
        metin, bas = on + metin[m.end():], len(on)
    return metin


def _yuzdeli(ic, toplam):
    """Toplamı yüzde olan formülün yüzdesiz yazılmış tabanı: "%30 … (30 + %3 [YG])"."""
    return "%" + ic if toplam and "%" in toplam[0] and re.match(r"\d", ic) else ic


def _toplam(once, ic):
    bas = max(once.rfind("\n"), once.rfind(". "), once.rfind(")"), 0)
    adaylar = [m for m in SAYI.finditer(once, bas)][::-1]
    ilk = re.match(rf"\+?\s*({SAYI.pattern})((?: \+ \d+(?:,\d+)?(?= |$)(?! ×))*)(.?)", ic)
    if not adaylar:
        return None
    if not ilk:  # "82 Hasar soğuran bir kalkan (azami canının %13 kadarı)"
        return adaylar[0] if "%" not in adaylar[0][0] and len(once[adaylar[0].end():].split()) < 5 else None
    taban = _say(ilk[1]) + sum(_say(x) for x in re.findall(r"\d+(?:,\d+)?", ilk[2]))
    ara = once[adaylar[0].end():].strip()
    if AD_OBEGI.fullmatch(ara):
        return adaylar[0]
    # Yalnız oranlı ya da toplam saldırı gücüyle büyüyen formülün toplamı tabanından büyüktür.
    buyur = re.match(r"%\d+(?:,\d+)? ?(?:İlave |Azami )?\[", ic) or re.search(r"%[\d,]+ (?:Azami )?\[(?:SG|can|zırh|BD)\]|canının", ic)
    for m in adaylar:
        d, ayni_birim = _say(m[0]), ("%" in m[0]) == ("%" in ilk[1])
        if d == taban and (ayni_birim or "%" in m[0]) or buyur and m is adaylar[0] and ("%" not in m[0] or ayni_birim and d >= taban):
            return m
    return None


def simgesiz(metin):
    metin = re.sub(r"× ?\[sv\]", "× seviye", metin)
    metin = re.sub(r"(?<!\()\[sv\]", "(seviyeye göre)", metin)
    return re.sub(r"[ \t]+\n", "\n", oyun.sade(metin)).strip()


def _oranlar(soz):
    return next((o for ad, o in EK_ORAN if ad in soz), None) or not_esle._oranlar(soz) or (("hp",) if re.search(r"\bcan\b", soz) else ())


# ── bağlama ──────────────────────────────────────────────────────────────

def _ilk(deger):
    return deger[0] if isinstance(deger, list) else deger


def _tutar(a, b):
    return abs(a - b) < 1e-6


def _turler(yazi):
    yazi = _k(yazi)
    return next((t for soz, t in TUR if soz in yazi), ())


def _formul_yollari(terimler, cevre, etkiler, kullanilan):
    """Formülün terimleri [(değer, yüzde mi, sözü)] → yolları (bulunamayan None): en çok terimi tutan miktar."""
    en, turler = (0, None, None), _turler(cevre)
    for i, m in enumerate(etkiler):
        yollar = []
        for d, yuzde, soz in terimler:
            yol, oranlar = None, _oranlar(soz)
            for k in oranlar:
                if k in m.get("oran", {}):
                    o = _ilk(m["oran"][k])
                    yol = f"etki.{i}.oran.{k}*100" if _tutar(round(o * 100, 6), d) else f"etki.{i}.oran.{k}" if _tutar(o, d) else None
                    break
            if not yol and (not oranlar or m.get("olcu") in oranlar) and yuzde == ("olcu" in m) and _tutar(_ilk(m["taban"]), d):
                yol = f"etki.{i}.taban"
            yollar.append(yol)
        tutan = sum(y is not None for y in yollar)
        puan = tutan + (.5 if m["tur"] in turler else 0) - (.25 if i in kullanilan else 0)
        if tutan and (m["tur"] in turler or tutan == len(terimler) or tutan > 1 or not turler) and puan > en[0]:
            en = (puan, i, yollar)
    if en[1] is not None:
        kullanilan.add(en[1])
    return en[2]


def _parcalar(metin):
    """Metindeki sayılar ve hangi formülün kaçıncı terimi oldukları: [(eşleşme, (formül başı, bitişi) ya da None)]."""
    alan = [m.span() for m in PARANTEZ.finditer(metin) if "+" in m[0] or re.fullmatch(r"\((?:%[^+]*|azami canının.*)\)", m[0])]
    return [(m, next((a for a in alan if a[0] < m.start() < a[1]), None)) for m in SAYI.finditer(metin)]


def bagla(metin, tablo, s, secim=None):
    """Sayıları yer tutucuya çevirir. [tablo]: oyunun kademe satırları; [s]: yeteneğin paketteki sayıları;
    [secim]: bu yeteneğin KADEME satırları (sayı → ad listesi). Döner: (tr, sayi, iki yere birden uyanlar)."""
    etkiler, kullanilan, yol = s.get("etki", []), set(), {}
    parcalar = _parcalar(metin)
    gruplar = {}
    for n, (m, alan) in enumerate(parcalar):
        if alan:
            uc = metin[alan[0]:m.start()].count(" ila ")
            bas = max(metin.rfind(a, alan[0], m.start()) for a in ("+", "(", " ila "))
            son = min((k for a in ("+", " ila ") if (k := metin.find(a, m.end(), alan[1])) > 0), default=alan[1])
            gruplar.setdefault((alan, uc), []).append((n, _say(m[0]), "%" in m[0], _k(metin[bas + 1:son])))
    for (alan, _), terimler in gruplar.items():
        cumle = metin[max(metin.rfind("\n", 0, alan[0]), metin.rfind(". ", 0, alan[0]), 0):alan[0]]
        cevre = " ".join(cumle.split()[-3:]) if not re.search(r"(?:için|artı|canının|ila)$", cumle.strip()) else ""
        cevre = cevre if _turler(cevre) else metin[alan[1]:alan[1] + 45]
        yollar = _formul_yollari([t[1:] for t in terimler], cevre, etkiler, kullanilan)
        for (n, *_), y in zip(terimler, yollar or ()):
            if y:
                yol[n] = y
    for n, (m, _) in enumerate(parcalar):
        if n in yol:
            continue
        d, yuzde, sonra, once = _say(m[0]), "%" in m[0], _k(metin[m.end():m.end() + 45]), _k(metin[max(0, m.start() - 40):m.start()])
        if "dolum" in s and _tutar(_ilk(s["dolum"]), d) and re.match(r" saniyede bir (?:\S+ )?(?:yük|kazan)", sonra):
            yol[n] = "dolum"
            continue
        if re.match(r" (?:artı|\+) ", sonra):  # "50 artı hedefin azami canının … kadarına eşdeğer miktarda fiziksel hasar"
            sonra = " " + re.sub(r".*?eşdeğer (?:miktarda )?(?:ilave |fazladan )?", "", _k(metin[m.end():m.end() + 170]), count=1)
        for i, e in enumerate(etkiler):
            olcu = "olcu" in e
            yeri = "kadar" in sonra and ("hasar" if e.get("olcu") == "verilen" else "can") in once[-30:] if olcu else re.match(
                r" (?:(?:ilave|fazladan) )?(?:fiziksel|büyü|gerçek|hasar|can\b|canını)", sonra)
            if yuzde and sonra.startswith(" yük ") and i not in kullanilan and _tutar(round(e.get("oran", {}).get("yuk", 0) * 100, 6), d):
                yol[n] = f"etki.{i}.oran.yuk*100"  # Smolder: "%30 yük Büyü Hasarı"
                kullanilan.add(i)
                break
            if yuzde == olcu and yeri and i not in kullanilan and _tutar(_ilk(e["taban"]), d) and (olcu or not e.get("oran")) and \
                    (olcu or e["tur"] in (_turler(sonra) or (e["tur"],))):
                yol[n] = f"etki.{i}.taban"
                kullanilan.add(i)
                break
    sayi, belirsiz, gecis = [], [], {}
    # Bir yolun zaten yazdığı satır ("SG: %40 %45") başka bir %40'a verilmez.
    yazilan = [[round(x * (100 if y.endswith("*100") else 1), 6) for x in v] for y in yol.values()
               if isinstance(v := not_esle._al(s, y.removesuffix("*100")), list)]
    tablo = [t for t in tablo if not t[0].startswith("Bekleme Süresi") and len({*t[2]}) > 1]
    for n, (m, _) in enumerate(parcalar):
        d, yuzde = _say(m[0]), "%" in m[0]
        if n in yol:
            sayi.append(yol[n])
            continue
        uyan = [t for t in tablo if _tutar(t[2][0], d)]
        gecis[m[0]] = k = gecis.get(m[0], -1) + 1
        if m[0] in (secim or {}):
            uyan = [t for t in uyan if [t[0]] == secim[m[0]][k:k + 1]]
        else:
            # Kademe tablosu hız ve yavaşlatmanın yüzdesini kimi zaman yazmaz.
            uyan = [t for t in uyan if t[2] not in yazilan and (t[1] == yuzde or yuzde and re.search("Hız|^SH|Yavaşlatma$", t[0]))]
            uyan = [] if re.match(r"/\d", metin[m.end():]) or metin[m.start() - 1:m.start()] == "/" else uyan
            if len({*map(str, (t[2] for t in uyan))}) > 1 or uyan and k:
                belirsiz.append((m[0], [t[0] for t in uyan], metin[max(0, m.start() - 45):m.end() + 30].replace("\n", " ⏎ ")))
        sayi.append(uyan[0][2] if uyan else d)
    say = iter(range(1, len(parcalar) + 1))
    tr = SAYI.sub(lambda m: ("%" if "%" in m[0] else "") + "{%d}" % next(say), metin)
    return tr, sayi, belirsiz


def bicimlere(yuvalar, sayilar, hero=""):
    """Bir heronun okunan metinleri → (yuva → {tr, sayi}, bağlanan yol sayısı, gözle bakılacaklar). İkinci biçim ilkinin ardına
    adıyla eklenir; sayıları pakette olmadığı için hepsi okunan değerdir."""
    kayit, bagli, bakilacak = {}, 0, []
    for yuva, (ad, govde, tablo) in sorted(yuvalar.items(), key=lambda k: (YUVALAR.index(k[0][0]), k[0])):
        ilk, metin = yuva[0], simgesiz(formulle(govde))
        secim = {d: adlar for (h, y, d), adlar in KADEME.items() if (h, y) == (hero, yuva)}
        tr, sayi, kuskulu = bagla(metin, tablo, sayilar.get(yuva, {}), secim)
        if yuva != ilk:
            once, tr = kayit[ilk], tr if tr.startswith(ad) else f"{ad}:\n{tr}"
            tr = once["tr"] + "\n" + YER.sub(lambda m: "{%d}" % (int(m[1]) + len(once["sayi"])), tr)
            sayi = once["sayi"] + sayi
        kayit[ilk] = {"tr": tr, "sayi": sayi}
        bagli += sum(isinstance(x, str) for x in sayi)
        bakilacak += [f"{hero} {yuva}: {d} {' | '.join(adlar) or '-'} · {cevre}" for d, adlar, cevre in kuskulu]
    return kayit, bagli, bakilacak


# ── doldurma ─────────────────────────────────────────────────────────────

def _yaz(d):
    if isinstance(d, list):
        return "/".join(map(_yaz, d if len({*d}) > 1 else d[:1]))
    return f"{round(d, 4):g}".replace(".", ",")


def deger(sayi, s):
    """`sayi` ögesinin bugünkü değeri; yolu pakette yoksa None."""
    if not isinstance(sayi, str):
        return sayi
    d = not_esle._al(s, sayi.removesuffix("*100"))
    if d is None or not sayi.endswith("*100"):
        return d
    return [round(x * 100, 4) for x in d] if isinstance(d, list) else round(d * 100, 4)


def doldur(kayit, s):
    """Metin, bugünkü sayılarla; yolu kalmamış sayı varsa None (yetenek baştan yazılmış)."""
    tr, degerler = kayit["tr"], [deger(x, s) for x in kayit["sayi"]]
    if None in degerler:
        return None

    def yaz(m):
        n, sonra = int(m[2]) - 1, tr[m.end():]
        yazi, yol = m[1] + _yaz(degerler[n]), kayit["sayi"][n]
        # Seviyeyle büyüyen sayı aralığıyla yazılır: "30 ila 226 Can (seviyeye göre)".
        if isinstance(yol, str) and yol.endswith(".taban") and re.match(r"[^{\n]{0,60}\(seviyeye göre\)", sonra) and \
                (artar := not_esle._al(s, yol.removesuffix("taban") + "artar")) and not isinstance(degerler[n], list):
            yazi += f" ila {m[1]}{_yaz(degerler[n] + artar)}"
        return yazi
    return re.sub(r"(%?)\{(\d+)\}", yaz, tr)


def uygula(herolar, klasor, notlar=not_esle.BOS, elle=None):
    """Herolara oyunun tam metnini yazar. Kaynağın anlatımı okunandan sonra değişmişse ya da sayının yeri kalmamışsa sitenin
    kısa özeti kalır: eski anlatım yeni yeteneğin üstünde durmasın. Döner: bulgular."""
    elle, eski, yazilan = notla(oku() if elle is None else elle, notlar), [], 0
    for h in herolar:
        izler = _izler(klasor, h) if h["id"] in elle else {}
        for yuva, kayit in elle.get(h["id"], {}).get("yetenek", {}).items():
            metin = doldur(kayit, h["sayi"].get(yuva, {})) if izler.get(yuva, kayit["iz"]) == kayit["iz"] else None
            if metin is None:
                eski.append(f"{h['id']} {yuva}")
            else:
                h["yetenek_metin"][yuva] = metin
                yazilan += 1
    metinsiz = [h["id"] for h in herolar if h["id"] not in elle]
    return ([("⚠", f"anlatımı değişen {len(eski)} yetenek (sitenin özeti yazıldı): {', '.join(eski)} (oyunda yeniden okunur)")] if eski else []) + \
        ([("⚠", f"oyunun tam metni olmayan {len(metinsiz)} hero: {', '.join(metinsiz)} (sitenin özeti)")] if metinsiz else []) + \
        ([("·", f"oyunun tam metniyle {yazilan} yetenek")] if yazilan else [])


def _izler(klasor, h):
    """yuva → kaynak metnin sayılar dışındaki özeti; resmî dosyası olmayan heroda boş."""
    dosya = klasor / "hero" / f"{h['no']}.json"
    ham = json.loads(dosya.read_text(encoding="utf-8"))["spells"] if dosya.exists() else ()
    return {y: kullanim.iz((b.get("detail") or [""])[0]) for y, b in zip(YUVALAR, ham)}


# ── yama notu ────────────────────────────────────────────────────────────

def notla(elle, notlar):
    """Yama notunun değiştirdiği okunan sayılar ("1.metin.3": [önceki, son]) yerine konmuş kopya."""
    sonuc = dict(elle)
    for hero, yerler in notlar["deger"].get("hero", {}).items():
        for yer, (ilk, son) in yerler.items():
            yuva, _, n = yer.partition(".metin.")
            kayit = sonuc.get(hero, {}).get("yetenek", {}).get(yuva)
            if not n or not kayit or int(n) > len(kayit["sayi"]) or not not_esle.ayni(kayit["sayi"][int(n) - 1], ilk):
                continue
            sayi = [son if k == int(n) else x for k, x in enumerate(kayit["sayi"], 1)]
            sonuc[hero] = {**sonuc[hero], "yetenek": {**sonuc[hero]["yetenek"], yuva: {**kayit, "sayi": sayi}}}
    return sonuc


# ── yetenek_metin.json ───────────────────────────────────────────────────
# {"Garen": {"yama": "7.3h", "yetenek": {"I": {"iz", "tr", "sayi"}}}}

def oku(dosya=None):
    dosya = dosya or DOSYA
    return json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else {}


def yaz(elle, dosya=None):
    """Yetenek başına bir satır, heroya göre sıralı."""
    def satir(x):
        return json.dumps(x, ensure_ascii=False, separators=(",", ":"))
    kayit = [f' {satir(h)}: {{"yama": {satir(v["yama"])}, "yetenek": {{\n' +
             ",\n".join(f"  {satir(y)}: {satir(k)}" for y, k in sorted(v["yetenek"].items(), key=lambda k: YUVALAR.index(k[0]))) + "}}"
             for h, v in sorted(elle.items())]
    (dosya or DOSYA).write_text("{\n" + ",\n".join(kayit) + "\n}\n", encoding="utf-8")


# ── komutlar ─────────────────────────────────────────────────────────────

def al(dosya, yama, klasor, adlar=()):
    """Adı verilen heroları (yoksa dosyadakilerin hepsini) yeniden bağlar; ötekiler olduğu gibi kalır."""
    import uret  # döngüsel içe aktarma: uret bu modülü yükler
    okunan, elle, bulgu, bakilacak, n = coz(dosya.read_text(encoding="utf-8")), oku(), [], [], [0, 0]
    # Metin notlardan önce de sonra da okunmuş olabilir: hangi hâl daha çok sayıyı tutuyorsa o esastır.
    haller = [{h["ad"]: h for h in uret.uret(klasor, resim_bul=lambda _: {}, notlar=notlar)[0]["herolar"]} for notlar in (not_esle.BOS, not_esle.oku())]
    for ad, yuvalar in okunan.items():
        h = haller[0].get(ad)
        if adlar and ad not in adlar and (not h or h["id"] not in adlar):
            continue
        if not h or {y[0] for y in yuvalar} != set(YUVALAR):
            bulgu.append(f"{ad}: " + ("pakette yok" if not h else "beş yeteneği tam değil"))
            continue
        kayit, bagli, kuskulu = max((bicimlere(yuvalar, hal[ad]["sayi"], ad) for hal in haller), key=lambda k: k[1])
        izler = _izler(klasor, h)
        elle[h["id"]] = {"yama": yama, "yetenek": {y: {"iz": izler.get(y, ""), **k} for y, k in kayit.items()}}
        bakilacak += kuskulu
        n = [n[0] + bagli, n[1] + sum(len(k["sayi"]) for k in kayit.values())]
    yaz(elle)
    for b in bakilacak:
        print("· bakılacak", b)
    for b in bulgu:
        print("✗", b)
    print(f"SONUÇ: al {'✗' if bulgu else '✓'} {len(elle)} hero · {n[1]} sayının {n[0]} tanesi paketten · bakılacak {len(bakilacak)}")
    return 1 if bulgu else 0


def denetle(paket, klasor):
    """Metinsiz hero ve anlatımı değişen yetenek ⚠; yarım dolmuş ya da simgesi kalmış metin ✗."""
    herolar = [{**h, "yetenek_metin": {}} for h in paket["herolar"]]
    bulgular = uygula(herolar, klasor, not_esle.oku())
    bulgular += [("✗", f"{h['id']} {y}: {m[0]!r}") for h in herolar for y, t in h["yetenek_metin"].items()
                 if (m := re.search(r"[{}\[\]]|//|\n\n|  | ,|\d/(?!\d)|(?<!\d)/\d", t))]
    for seviye, ileti in bulgular:
        print(seviye, ileti)
    kotu = sum(s != "·" for s, _ in bulgular)
    print(f"SONUÇ: denetle {'✗' if kotu else '✓'} {sum(len(h['yetenek_metin']) for h in herolar)} metin · bulgu {kotu}")
    return 1 if kotu else 0


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--kaynak", type=Path, default=Path("kaynak"))
    a.add_argument("--paket", type=Path, default=Path("paket/veri.json"))
    a.add_argument("--yama")
    a.add_argument("komut", choices=("al", "ozet", "denetle"))
    a.add_argument("arg", nargs="*", help="al: okuma dosyası ve istenirse herolar · ozet: herolar")
    g = a.parse_args(argv)
    if g.komut == "al" and not (g.arg and g.yama):
        a.error("al: okuma dosyası ve --yama gerekir")
    try:
        if g.komut == "al":
            return al(Path(g.arg[0]), g.yama, g.kaynak, g.arg[1:])
        paket = json.loads(g.paket.read_text(encoding="utf-8"))
        if g.komut == "denetle":
            return denetle(paket, g.kaynak)
    except (OSError, ValueError, KeyError) as hata:
        print(f"SONUÇ: {g.komut} ✗ kaynak okunamadı: {type(hata).__name__}: {hata}")
        return 2
    secilen = [h for h in paket["herolar"] if h["id"] in g.arg or h["ad"] in g.arg]
    for h in secilen:
        for y, t in h["yetenek_metin"].items():
            print(f"{h['id']} {y} · {h['yetenek'].get(y)}\n{t}")
    print(f"SONUÇ: ozet ✓ {len(secilen)} hero")
    return 0


if __name__ == "__main__":
    sys.exit(main())
