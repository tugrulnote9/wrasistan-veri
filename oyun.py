#!/usr/bin/env python3
"""Oyunun kendi ekranından okunan eşya, rün ve yetenek değerleri (README "Oyundan okunan değerler"): esas kaynak (WRAsistan K-56).

Kullanım: python3 oyun.py [--kaynak DİZİN] al DOSYA --yama YAMA | denetle
  al        okuma dosyasını oyun.json'a yazar; oyundaki metni kaynağın sayılarına bağlayıp metin.json'a koyar
  denetle   paketteki fiyat, özellik, metin ve düzeltilen yetenek değerleri oyundakiyle aynı mı
Son satır: SONUÇ: <komut> ✓|✗ …   Çıkış: 0 temiz · 1 bulgu var · 2 kaynak hatası.
"""

import argparse
import json
import re
import sys
from pathlib import Path

import metin

DOSYA = Path(__file__).parent / "oyun.json"
SIMGE = {"can": "Can", "SG": "Saldırı Gücü", "YG": "Yetenek Gücü", "mana": "Mana", "zırh": "Zırh", "BD": "Büyü Direnci", "SH": "Saldırı Hızı",
         "HH": "Hareket Hızı", "KV": "Kritik Vuruş İhtimali", "ZD": "Zırh Delme", "yük": "yük"}
SAYI = re.compile(r"\d+(?:,\d+)?")
YETENEK = "yetenek"
TABAN = "taban"  # yama notundan (yama_notu.py yazar)
HIZ_TABAN = 0.625


def oku(dosya=None):
    dosya = dosya or DOSYA
    veri = json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else {}
    return {"yama": veri.get("yama", ""), **{tur: veri.get(tur, {}) for tur in (*metin.TURLER, YETENEK, TABAN)}}


def sade(ham):
    """Oyundaki yazı, simgeleri sözcüğe çevrilmiş: yanında adı zaten geçen simge düşer; binlik noktası kalkar."""
    ham = re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", ham.replace("(Kırmızı not) ", "").replace("([sv])", "(seviyeye göre)"))

    def simge(m):
        ad = SIMGE[m[1]]
        once = re.split(r"[+.:(\n]|\bartı\b", ham[:m.start()].rstrip(" )"))[-1].split()[-4:]
        sonra = re.split(r"[+.:()\n]|\bartı\b", ham[m.end():])[0].split()[:3]
        if any(re.search(rf"\b{metin.kucult(" ".join(ad.split()[:2]))}", metin.kucult(" ".join(p))) for p in (once, sonra)):
            return ""
        return metin.kucult(ad) if sonra and sonra[0].startswith("değer") and not once[-1:] == ["İlave"] else ad
    ham = re.sub(r"\[([^\]\s]+)\]", simge, ham)
    ham = re.sub(r"\. , (\w)", lambda m: ". " + m[1].upper(), ham)  # oyunun kendi yazısında düşmüş sözcük (Efsane: Hız)
    return re.sub(r" +(?=[ .,)\n])", "", ham)


# ── fiyat ve özellik ─────────────────────────────────────────────────────

def _alanlar(kayit):
    """Bir eşyanın sınanan alanları: `fiyat` ve özellik anahtarları. Dönüşen eşyanın fiyatı oyunda yazmaz (null)."""
    return {**({"fiyat": kayit["fiyat"]} if kayit["fiyat"] is not None else {}), **kayit["ozellik"]}


def uygula(esyalar, okunan=None):
    """Kaynağın yanlış yazdığı alana oyundaki değeri yazar. `kaynak` okuma günündeki kaynak değeridir: kaynak sonra
    değişirse (yeni yama) oyundaki değer düşer, kaynağınki geçer ve ⚠ çıkar."""
    okunan, dusen, duzelen = okunan or oku(), [], 0
    for x in esyalar:
        kayit = okunan["esya"].get(x["id"], {})
        for alan, eski in kayit.get("kaynak", {}).items():
            yeni, yer = _alanlar(kayit).get(alan), x if alan == "fiyat" else x["ozellik"]
            if yer.get(alan) != eski:
                dusen.append(f"{x['id']} {alan} {eski} → {yer.get(alan)}")
            elif yeni is None:
                del yer[alan]
            else:
                yer[alan] = yeni
                duzelen += 1
        x["ozellik"] = dict(sorted(x["ozellik"].items()))
    return ([("⚠", f"oyunda okunandan sonra kaynağı değişen {len(dusen)} değer: {', '.join(dusen)} (oyunda yeniden okunur)")]
            if dusen else []) + ([("·", f"oyundan düzeltilen {duzelen} eşya değeri")] if duzelen else [])


# ── yetenek ──────────────────────────────────────────────────────────────

def _yer(s, yol):
    """"etki.0.oran.ad_ek" → (değerin durduğu kap, anahtarı); yol kaynakta yoksa (None, …)."""
    *ara, son = yol.split(".")
    for p in ara:
        try:
            s = s[int(p) if isinstance(s, list) else p]
        except (KeyError, IndexError):
            return None, son
    return s, son


def deger(s, yol):
    kap, son = _yer(s, yol)
    return None if kap is None else kap.get(son)


def _tamsayisi(simdi, yeni):
    """[simdi], [yeni]nin ondalığı atılmış hâli mi: kaynak 25.12.2026'da ondalığı atmaya başladı (Tryndamere 1: 10,5 → 10 sn.)."""
    def l(x):
        return x if isinstance(x, list) else [x]
    a, b = l(simdi), l(yeni)
    return len(a) == len(b) and a != b and all(isinstance(x, (int, float)) and isinstance(y, (int, float)) and x == int(y) for x, y in zip(a, b))


def _duzelt(kap, son, eski, yeni):
    """Kaynağın değeri [eski] ya da oyundakinin tam sayısıysa [yeni]yi yazar (null: siler). Döner: yazdı mı; None: kaynak başka bir
    değere geçmiş."""
    simdi = None if kap is None else kap.get(son)
    if simdi == yeni:  # kaynak yetişmiş
        return False
    if _tamsayisi(simdi, yeni):
        kap[son] = yeni
        return True
    if kap is None or simdi != eski:
        return None
    if yeni is None:
        del kap[son]
    else:
        kap[son] = yeni
    return yeni is not None


def yetenek_uygula(hero, sayi, ad, okunan=None):
    """Heronun yetenek sayılarına (`sayi`: yuva → sayılar) ve adlarına oyundakini yazar. Kayıt: yuva → alan → [okuma
    günündeki kaynak, oyundaki]; null: yok. Kaynak artık başka bir değer yazıyorsa oyundaki düşer.
    Döner: (düşenler, düzelen sayısı)."""
    dusen, duzelen = [], 0
    for yuva, alanlar in (okunan or oku())[YETENEK].get(hero, {}).items():
        for yol, (eski, yeni) in alanlar.items():
            kap, son = (ad, yuva) if yol == "ad" else _yer(sayi.get(yuva, {}), yol)
            yazdi = _duzelt(kap, son, eski, yeni)
            duzelen += bool(yazdi)
            if yazdi is None:
                dusen.append(f"{hero} {yuva} {yol} {eski} → {None if kap is None else kap.get(son)}")
    return dusen, duzelen


def yetenekler_uygula(herolar, okunan=None):
    okunan, dusen, duzelen = okunan or oku(), [], 0
    for h in herolar:
        d, n = yetenek_uygula(h["id"], h["sayi"], h["yetenek"], okunan)
        dusen, duzelen = dusen + d, duzelen + n
    return ([("⚠", f"oyunda okunandan sonra kaynağı değişen {len(dusen)} yetenek değeri: {', '.join(dusen)} (oyunda yeniden okunur)")]
            if dusen else []) + ([("·", f"oyundan düzeltilen {duzelen} yetenek değeri")] if duzelen else [])


# ── taban değer ──────────────────────────────────────────────────────────

def taban_uygula(herolar, menziller, okunan=None):
    """Yama notunun düzelttiği taban değerleri yazar. Kayıt: hero → alan → [kaynak, nottaki]; `menzil` wiki tablosuna
    ([menziller]: resmî no → {"v": saldırı menzili}) yazılır ki menzil.py ondan sürsün. Kaynak artık başka bir değer
    yazıyorsa nottaki düşer. Notlarda taban saldırı hızı olmayan heroda oyunun en yaygın değeri kalır."""
    okunan, dusen, duzelen, hizsiz = (okunan or oku())[TABAN], [], 0, []
    for h in herolar:
        for alan, (eski, yeni) in okunan.get(h["id"], {}).items():
            kap, son = (menziller.get(str(h["no"])), "v") if alan == "menzil" else (h["taban"], alan)
            if alan == "menzil" and not kap:  # wiki okunamadı: önceki paketin menzili sürer
                continue
            yazdi = _duzelt(kap, son, eski, yeni)
            duzelen += bool(yazdi)
            if yazdi is None:
                dusen.append(f"{h['id']} {alan} {eski} → {None if kap is None else kap.get(son)}")
        if h["taban"] and "hiz_taban" not in h["taban"]:
            h["taban"]["hiz_taban"] = HIZ_TABAN
            hizsiz.append(h["id"])
    return ([("⚠", f"yama notundan sonra kaynağı değişen {len(dusen)} taban değer: {', '.join(dusen)} (yama_notu.py yeniden)")]
            if dusen else []) + ([("⚠", f"taban saldırı hızı bilinmeyen {len(hizsiz)} hero {HIZ_TABAN} sayıldı: {', '.join(hizsiz)}")]
                                 if hizsiz else []) + ([("·", f"yama notundan düzeltilen {duzelen} taban değer")] if duzelen else [])


# ── al ───────────────────────────────────────────────────────────────────

def birim(yazi, m):
    """Sayının yanındaki birim: yüzde, saniye ya da başka (iki dilde de)."""
    once, sonra = yazi[max(0, m.start() - 1):m.start()], yazi[m.end():m.end() + 9].lstrip()
    return "%" if once == "%" or sonra[:1] == "%" else "sn" if sonra.startswith(("秒", "sn", "san", "sec")) else ""


def bagla(yazi, kaynak, eski=""):
    """Oyundaki yazının sayıları → kaynaktaki yerleri. Aynı değer birkaç yerdeyse önce birimi tutan, sonra eldeki
    açıklamanın sırası seçilir; bütün yerleri dolan değer yinelenir. Döner: (metin kaydı, kaynakta olmayan sayılar)."""
    yerler = [(float(m[0]), birim(kaynak, m)) for m in metin.SAYI.finditer(kaynak)]
    sira = list(dict.fromkeys([n for y in metin.YER.findall(eski) if (n := int(y)) <= len(yerler)] + [*range(1, len(yerler) + 1)]))
    kullanilan, bos = set(), []

    def yer(m):
        adaylar = [n for n in sira if yerler[n - 1][0] == float(m[0].replace(",", "."))]
        if not adaylar:
            bos.append(m[0])
            return m[0]
        n = min(adaylar, key=lambda n: (n in kullanilan, yerler[n - 1][1] != birim(yazi, m)))
        kullanilan.add(n)
        return "{%d}" % n
    tr = SAYI.sub(yer, yazi)
    atla = [n for n in range(1, len(yerler) + 1) if n not in kullanilan]
    return {"tr": tr, **({"atla": atla} if atla else {})}, bos


def al(dosya, yama, esyalar, kaynak, elle):
    """Okuma dosyası: {"esyalar": [{id, fiyat, ozellik, metin}], "runler": [{id, metin}]}. `esyalar`: kaynağın ham değerleri."""
    ham, bulgu = json.loads(dosya.read_text(encoding="utf-8")), []
    sonuc = {"yama": yama, "esya": {}, "run": {}, **{b: oku()[b] for b in (YETENEK, TABAN)}}  # bu ikisi bu dosyayla gelmez, kalır
    paket = {x["id"]: x for x in esyalar}
    for tur, liste in (("esya", ham["esyalar"]), ("run", ham["runler"])):
        for x in liste:
            i = x["id"]
            kayit = {**({"fiyat": x["fiyat"], "ozellik": x["ozellik"]} if tur == "esya" else {}), "metin": x["metin"].strip()}
            if tur == "esya" and i in paket:
                oyunda, elde = _alanlar(kayit), _alanlar(paket[i])
                if fark := {k: elde.get(k) for k in {**oyunda, **elde} if oyunda.get(k) != elde.get(k) and (k != "fiyat" or k in oyunda)}:
                    kayit["kaynak"] = fark
            sonuc[tur][i] = kayit
            if not kayit["metin"]:
                continue
            if not (ikili := kaynak[tur].get(i)):
                bulgu.append(f"{i}: kaynakta açıklaması yok")
                continue
            eski = elle[tur].get(i, {})
            govde = {k: eski[k] for k in ("wiki", "duzelt", "ek") if k in eski}
            k = metin.sec(govde, ikili)
            yeni, bos = bagla(sade(kayit["metin"]), k, eski.get("tr", ""))
            if bos:
                bulgu.append(f"{i}: kaynakta olmayan sayı {', '.join(bos)} · boşta "
                             f"{ {n: metin.SAYI.findall(k)[n - 1] for n in yeni.get('atla', [])} } (metin.json `duzelt` ya da `ek`)")
                continue
            elle[tur][i] = {**govde, "oyun": True, **yeni, "iz": metin.iz(k)}
    return sonuc, bulgu


def yaz(veri):
    def bolum(tur):
        return f' "{tur}": {{\n' + ",\n".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}"
                                             for k, v in sorted(veri[tur].items())) + "\n }"
    DOSYA.write_text(f'{{\n "yama": {json.dumps(veri["yama"])},\n' + ",\n".join(map(bolum, (*metin.TURLER, YETENEK, TABAN))) + "\n}\n", encoding="utf-8")


# ── denetle ──────────────────────────────────────────────────────────────

def farklar(paket, okunan):
    """Oyunda okunanla paketin tutmayan yanları."""
    for tur, alan in (("esya", "esyalar"), ("run", "runler")):
        elde = {x["id"]: x for x in paket[alan]}
        for i in sorted(okunan[tur].keys() | elde.keys()):
            o, x = okunan[tur].get(i), elde.get(i)
            if not o or not x:
                yield f"{i}: {'oyunda var, pakette yok' if o else 'pakette var, oyunda okunmadı'}"
                continue
            if tur == "esya":
                oyunda, var = _alanlar(o), _alanlar(x)
                if o["fiyat"] is None:
                    del var["fiyat"]
                for k in sorted(oyunda.keys() | var.keys()):
                    if oyunda.get(k) != var.get(k):
                        yield f"{i} {k}: oyunda {oyunda.get(k)}, pakette {var.get(k)}"
            if sade(o["metin"]) != (x["metin"] or ""):
                yield f"{i} metin: oyunda {sade(o['metin'])!r}, pakette {x['metin']!r}"
    herolar = {h["id"]: h for h in paket["herolar"]}
    for i, yuvalar in sorted(okunan[YETENEK].items()):
        for yuva, alanlar in yuvalar.items():
            for yol, (_, oyunda) in alanlar.items():
                h = herolar.get(i, {"sayi": {}, "yetenek": {}})
                var = h["yetenek"].get(yuva) if yol == "ad" else deger(h["sayi"].get(yuva, {}), yol)
                if var != oyunda:
                    yield f"{i} {yuva} {yol}: oyunda {oyunda}, pakette {var}"
    for i, alanlar in sorted(okunan[TABAN].items()):
        h = herolar.get(i, {"taban": {}, "menzil": {}})
        for alan, (_, notta) in alanlar.items():
            var = h["menzil"].get("v") if alan == "menzil" else h["taban"].get(alan)
            if var != notta:
                yield f"{i} {alan}: notta {notta}, pakette {var}"


def denetle(paket, okunan):
    """Aynı yamada her fark hatadır; paket yeni yamadaysa fark o yamanın değişikliğidir, yeniden okunacakların listesidir."""
    fark, yeni_yama = list(farklar(paket, okunan)), paket["yama"] != okunan["yama"]
    for f in fark:
        print("⚠" if yeni_yama else "✗", f)
    toplam = len(okunan["esya"]) + len(okunan["run"]) + sum(len(a) for y in okunan[YETENEK].values() for a in y.values()) + sum(
        map(len, okunan[TABAN].values()))
    print(f"SONUÇ: denetle {'✗' if fark and not yeni_yama else '✓'} {toplam} kayıt · fark {len(fark)} · okunan yama "
          f"{okunan['yama']}, paket {paket['yama']}")
    return 1 if fark and not yeni_yama else 0


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--kaynak", type=Path, default=Path("kaynak"))
    a.add_argument("--paket", type=Path, default=Path("paket/veri.json"))
    a.add_argument("--yama")
    a.add_argument("komut", choices=("al", "denetle"))
    a.add_argument("dosya", nargs="?", type=Path)
    g = a.parse_args(argv)
    if g.komut == "al" and not (g.dosya and g.yama):
        a.error("al: okuma dosyası ve --yama gerekir")
    try:
        if g.komut == "denetle":
            return denetle(json.loads(g.paket.read_text(encoding="utf-8")), oku())
        import uret  # döngüsel içe aktarma: uret bu modülü yükler
        elle = metin.oku()
        ham = uret.esya_run(g.kaynak, {}, {}, okunan={"esya": {}})[1]
        veri, bulgu = al(g.dosya, g.yama, ham, metin.kaynak_oku(g.kaynak), elle)
    except (OSError, ValueError, KeyError) as hata:
        print(f"SONUÇ: {g.komut} ✗ kaynak okunamadı: {type(hata).__name__}: {hata}")
        return 2
    yaz(veri)
    metin.yaz(elle)
    for b in bulgu:
        print("✗", b)
    print(f"SONUÇ: al {'✗' if bulgu else '✓'} {len(veri['esya'])} eşya · {len(veri['run'])} rün · yama {g.yama} · kaynağı farklı "
          f"{sum('kaynak' in v for v in veri['esya'].values())} eşya · bağlanamayan {len(bulgu)}")
    return 1 if bulgu else 0


if __name__ == "__main__":
    sys.exit(main())
