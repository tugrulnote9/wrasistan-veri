#!/usr/bin/env python3
"""Eşya ve rün açıklamalarının Türkçesi (metin.json): sayılar yer tutucu, kaynak mühürlü (README "Açıklama metinleri")."""

import argparse
import hashlib
import itertools
import json
import re
import sys
from pathlib import Path

DOSYA = Path(__file__).parent / "metin.json"
TURLER = ("esya", "run")
SAYI = re.compile(r"\d+(?:\.\d+)?")
YER = re.compile(r"\{([^{}]*)\}")

# Kaynak terimi → Türkçede geçmesi gereken karşılıklardan biri. Sıra önemli: uzun terim önce, bulunan terim metinden düşer.
TERIM = (
    ("移动速度降低|降低[^，。]*移动速度", ("yavaşla",)), ("护甲穿透", ("zırh delme",)), ("法术穿透", ("büyü nüfuzu",)), ("减速抗性", ("yavaşlatma direnci",)),
    ("魔法抗性|魔抗|双抗", ("büyü direnci",)), ("护甲", ("zırh",)), ("法术强度", ("yetenek gücü",)),
    ("攻击力", ("saldırı gücü",)), ("攻击速度|攻速", ("saldırı hızı",)), ("终极技能急速", ("ulti hızı",)),
    ("技能急速", ("yetenek hızı",)), ("移动速度|移速", ("hareket hızı",)), ("重伤", ("ağır yara",)),
    ("护盾", ("kalkan",)), ("真实伤害", ("gerçek hasar",)), ("魔法伤害", ("büyü hasarı",)),
    ("物理伤害", ("fiziksel hasar",)), ("自适应", ("değişken",)), ("全能吸血", ("mutlak sömürü",)),
    ("生命偷取", ("can çalma",)), ("韧性", ("sıvışma",)), ("暴击", ("kritik",)), ("金币", ("altın",)),
    ("冷却", ("bekleme süresi",)), ("法力", ("mana",)), ("终极技能", ("ulti",)), ("召唤师技能", ("büyü",)),
    ("防御塔|建筑", ("kule", "yapı")), ("小兵", ("minyon",)), ("野怪", ("canavar",)), ("减速", ("yavaşla",)),
    ("攻击距离", ("menzil",)), ("体型", ("boyut",)), ("盈能", ("enerji dolu",)), ("定身", ("hareketsiz",)),
    ("处决", ("infaz",)), ("永久", ("kalıcı",)), ("（主动）", ("aktif",)),
    ("远程", ("menzilli",)), ("近战", ("yakın dövüş",)),
)
# Wiki kaynaklı kayıtta aynı sınama.
TERIM_WIKI = (
    ("magic resist", ("büyü direnci",)), ("armor", ("zırh",)), ("ability power", ("yetenek gücü",)),
    ("attack damage", ("saldırı gücü",)), ("ability haste", ("yetenek hızı",)), ("movement? speed", ("hareket hızı",)),
    ("shield", ("kalkan",)), ("omnivamp", ("mutlak sömürü",)), ("physical damage", ("fiziksel hasar",)),
    ("magic damage", ("büyü hasarı",)), ("maximum health", ("azami can",)), ("on-hit", ("isabet halinde",)),
)
# Oyunun Türkçesinde olmayan yazımlar: aynı şeyin iki adı olmasın.
YASAK = re.compile(r"\b(ap|ad|stun|cooldown|minion|müttefik|nihai|maksimum|temel saldırı|büyü gücü|büyü delme"
                   r"|her yönlü|aktif olarak)\b")


class Kullanim(Exception):
    pass


# ── kaynak metin ─────────────────────────────────────────────────────────

def resmi_esya(kayit):
    """Resmî açıklamanın özellik bloğundan sonrası; satır başına bir etki."""
    govde = kayit["description"][0].split("\n\n")[1:] if kayit["description"] else ()
    return "\n".join(s.strip() for s in "\n".join(govde).split("\n") if s.strip())


def resmi_run(kayit):
    return (kayit.get("detailInfo") or kayit["description"]).strip()


def kaynaklar(esyalar, runler, esya_esleme, run_esleme, wiki):
    """tür → id → (resmî metin, wiki metni); açıklaması olmayan kayıt (yalnız özellik veren parça) yoktur."""
    ikili = {"esya": {x["id"]: (resmi_esya(c) if (c := esya_esleme.get(x["id"])) else "", wiki["esya"].get(x["id"], ""))
                      for x in esyalar},
             "run": {x["id"]: (resmi_run(c) if (c := run_esleme.get(x["id"])) else "", wiki["run"].get(x["id"], ""))
                     for x in runler}}
    return {tur: {k: v for k, v in kayitlar.items() if any(v)} for tur, kayitlar in ikili.items()}


def iz(kaynak):
    """Sayılar dışındaki kaynağın özeti: yamada yalnız sayı değişirse mühür tutar, metin yeni sayıyla dolar."""
    return hashlib.sha256(re.sub(r"\s+", "", SAYI.sub("#", kaynak)).encode()).hexdigest()[:8]


def sec(ham, ikili):
    """Kaydın kaynak metni, oyundan okunanla düzeltilmiş (K-56). `duzelt`: n → [kaynaktaki yanlış, oyundaki]; kaynak o
    sayıyı sonra değiştirirse düzeltme düşer (`dusen`). `ek`: kaynağın hiç yazmadığı sayılar, sona eklenir."""
    kaynak, duzelt, sira = ikili[1 if ham.get("wiki") else 0], ham.get("duzelt", {}), itertools.count(1)

    def yeni(m):
        eski, oyunda = duzelt.get(str(next(sira)), (None, None))
        return str(oyunda) if m[0] == str(eski) else m[0]
    return "\n".join([SAYI.sub(yeni, kaynak) if duzelt else kaynak, *map(str, ham.get("ek", ()))])


def dusen(ham, ikili):
    """Kaynağı oyundaki okumadan sonra değişen düzeltmeler."""
    sayilar = SAYI.findall(ikili[1 if ham.get("wiki") else 0])
    return [f"{n}. {eski} → {sayilar[int(n) - 1]}" for n, (eski, _) in ham.get("duzelt", {}).items()
            if int(n) <= len(sayilar) and sayilar[int(n) - 1] != str(eski)]


# ── doldurma ve denetim ──────────────────────────────────────────────────

def doldur(tr, kaynak):
    sayilar = SAYI.findall(kaynak)
    return YER.sub(lambda m: sayilar[int(m[1]) - 1].replace(".", ","), tr)


def kucult(metin):
    return metin.replace("İ", "i").replace("I", "ı").lower()


def hatalar(ham, kaynak):
    """Metnin kaynakla tutmayan yanları; boş liste: sağlam."""
    tr, sayilar = ham["tr"], SAYI.findall(kaynak)
    if bos := re.search(r"\{\d+\}", kaynak):
        return [f"kaynakta sayısı boş yer var ({bos[0]}): wiki metni kullanılır"]
    kullanilan = [int(y) if y.isdigit() else 0 for y in YER.findall(tr)]
    atlanan = ham.get("atla", [])
    sonuc = []
    if yanlis := [n for n in kullanilan + atlanan if not 1 <= n <= len(sayilar)]:
        sonuc.append(f"kaynakta olmayan yer tutucu {yanlis}")
    if eksik := [f"{n}. ({sayilar[n - 1]})" for n in range(1, len(sayilar) + 1) if n not in kullanilan + atlanan]:
        sonuc.append(f"kaynaktaki sayı ne metinde ne `atla`da: {', '.join(eksik)}")
    if ortak := sorted(set(kullanilan) & set(atlanan)):
        sonuc.append(f"hem metinde hem `atla`da {ortak}")
    if re.search(r"\d", YER.sub("", tr)):
        sonuc.append("metinde elle yazılmış sayı var")
    if ham.get("oyun"):  # oyunun kendi yazısı: terim ve biçim ölçüsü odur
        return sonuc
    kalan, sade = kaynak if not ham.get("wiki") else kaynak.lower(), kucult(tr)
    for terim, karsilik in TERIM_WIKI if ham.get("wiki") else TERIM:
        if re.search(terim, kalan):
            kalan = re.sub(terim, " ", kalan)
            if not any(k in sade for k in karsilik):
                sonuc.append(f"terim eksik {terim} → {' | '.join(karsilik)}")
    if yasak := YASAK.search(sade):
        sonuc.append(f"sözlük dışı sözcük {yasak[0]!r}")
    if any(not s.endswith((".", ")")) or s != s.strip() or "  " in s for s in tr.split("\n")):
        sonuc.append("satır noktayla bitmiyor ya da boşluğu bozuk")
    return sonuc


def uygula(kayitlar, tur, kaynak, elle=None, onceki=None):
    """Kayıtlara `metin` ve `metin_eski` yazar. Mührü kırılan kayıtta önceki paketin metni "eski" işaretiyle kalır
    (yeri kayan sayı yanlış yere düşmesin), yoksa metin null olur. Döner: bulgular."""
    elle = (elle if elle is not None else oku())[tur]
    onceki = {x["id"]: x.get("metin") for x in onceki or ()}
    metinsiz, eski, bozuk, duzelmez = [], [], [], []
    for x in kayitlar:
        ham, ikili = elle.get(x["id"]), kaynak[tur].get(x["id"])
        x["metin"], x["metin_eski"] = None, False
        if not ikili:
            continue
        if not ham:
            metinsiz.append(x["id"])
        elif ham.get("iz") != iz(k := sec(ham, ikili)):
            eski.append(x["id"])
            x["metin"] = onceki.get(x["id"])
            x["metin_eski"] = x["metin"] is not None
        elif hatalar(ham, k):
            bozuk.append(x["id"])
        else:
            x["metin"] = doldur(ham["tr"], k)
            duzelmez += [f"{x['id']} {d}" for d in dusen(ham, ikili)]
    ad = {"esya": "eşya", "run": "rün"}[tur]
    return ([("✗", f"{ad} metni kaynakla tutmuyor: {', '.join(bozuk)} (metin.py denetle)")] if bozuk else []) + \
        ([("⚠", f"kaynağı değişen {len(eski)} {ad} metni (eski metin kaldı): {', '.join(eski)}")] if eski else []) + \
        ([("⚠", f"oyunda okunandan sonra kaynağı değişen {ad} sayısı: {', '.join(duzelmez)} (oyunda yeniden okunur)")]
         if duzelmez else []) + \
        ([("⚠", f"Türkçe metni olmayan {len(metinsiz)} {ad}: {', '.join(metinsiz)}")] if metinsiz else [])


# ── metin.json ───────────────────────────────────────────────────────────

def oku(dosya=None):
    dosya = dosya or DOSYA
    veri = json.loads(dosya.read_text(encoding="utf-8")) if dosya.exists() else {}
    return {tur: veri.get(tur, {}) for tur in TURLER}


def yaz(elle, dosya=None):
    """Kayıt başına bir satır, id'ye göre sıralı."""
    def satir(k, v):
        return f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}"
    bolum = [f' "{tur}": {{\n' + ",\n".join(satir(k, v) for k, v in sorted(elle[tur].items())) + "\n }" for tur in TURLER]
    (dosya or DOSYA).write_text("{\n" + ",\n".join(bolum) + "\n}\n", encoding="utf-8")


def yerlestir(govde, kaynak):
    """Elle yazılan `{değer}` ya da `{değer#kaçıncı}` → kaynaktaki sıra numarası; değer yoksa ya da belirsizse hata."""
    sayilar = SAYI.findall(kaynak)

    def sira(ham):
        deger, _, kacinci = ham.partition("#")
        yerler = [n for n, s in enumerate(sayilar, 1) if s == deger]
        if not yerler or kacinci and int(kacinci) > len(yerler):
            raise Kullanim(f"{ham} kaynakta yok")
        if len(yerler) > 1 and not kacinci:
            raise Kullanim(f"{deger} kaynakta {len(yerler)} kez geçiyor: {{{deger}#kaçıncı}} yazılır")
        return yerler[int(kacinci or 1) - 1]
    tr, _, atla = govde.partition("|")
    tr = "\n".join(s.strip() for s in tr.strip().split(" / "))
    kayit = {"tr": YER.sub(lambda m: "{%d}" % sira(m[1]), tr)}
    if atla.split():
        kayit["atla"] = sorted(sira(a) for a in atla.split())
    return kayit


# ── komutlar ─────────────────────────────────────────────────────────────

def kaynak_oku(klasor):
    import etki  # döngüsel içe aktarma: uret bu modülleri yükler
    import resmi
    import uret
    tablo, esyalar, runler, _, run_esleme = uret.esya_run(klasor, {}, {})
    liste = json.loads((klasor / "resmi-esya.json").read_text(encoding="utf-8"))["equipList"]
    return kaynaklar(esyalar, runler, resmi.esle(esyalar, tablo, liste), run_esleme,
                     etki.metinleri_oku(klasor, tablo, esyalar, runler))


def ozet(kaynak, elle, adlar, en_cok):
    """Çevrilecekler (metinsiz ve mührü kırık) ya da adı verilenler: kaynak ve varsa eldeki metin."""
    bekleyen = [(t, k) for t in TURLER for k, i in kaynak[t].items()
                if k not in elle[t] or elle[t][k].get("iz") != iz(sec(elle[t][k], i))]
    secilen = [(t, a) for a in adlar for t in TURLER if a in kaynak[t]] if adlar else bekleyen[:en_cok]
    for t, k in secilen:
        resmi, wiki = kaynak[t][k]
        print(f"{k}\n  R {resmi}\n  W {wiki}" + (f"\n  T {elle[t][k]['tr']}" if k in elle[t] else ""))
    print(f"SONUÇ: ozet ✓ {len(secilen)} kayıt · çeviri bekleyen {len(bekleyen)}")
    return 0


def ekle(kaynak, elle, satirlar):
    """`[w:]id | metin | atlanan sayılar` satırlarını sınar, mühürler, yazar. Hatalı satır yazılmaz, ötekiler yazılır."""
    yazilan, hatali = 0, 0
    for satir in (s.strip() for s in satirlar if s.strip() and not s.startswith("#")):
        ad, _, govde = satir.partition("|")
        wiki, ad = ad.startswith("w:"), ad.strip().removeprefix("w:")
        tur = next((t for t in TURLER if ad in kaynak[t]), None)
        try:
            if not tur:
                raise Kullanim("açıklaması olan böyle eşya ya da rün yok")
            k = kaynak[tur][ad][wiki]
            kayit = {**({"wiki": True} if wiki else {}), **yerlestir(govde, k)}
            if h := hatalar(kayit, k):
                raise Kullanim("; ".join(h))
        except Kullanim as hata:
            print(f"✗ {ad}: {hata}")
            hatali += 1
            continue
        elle[tur][ad] = {**kayit, "iz": iz(k)}
        yazilan += 1
    yaz(elle)
    print(f"SONUÇ: ekle {'✗' if hatali else '✓'} yazılan {yazilan} · hatalı {hatali}")
    return 1 if hatali else 0


def denetle(kaynak, elle):
    hatali, eski = 0, 0
    for tur in TURLER:
        for ad, ham in elle[tur].items():
            k = kaynak[tur].get(ad)
            if k and ham.get("iz") != iz(sec(ham, k)):
                print(f"⚠ {ad}: kaynak metin değişti (metin.py ozet {ad})")
                eski += 1
            elif h := hatalar(ham, sec(ham, k)) if k else ["kaynakta açıklaması olan böyle kayıt yok"]:
                print(f"✗ {ad}: {'; '.join(h)}")
                hatali += 1
    toplam, var = sum(map(len, kaynak.values())), sum(map(len, elle.values()))
    print(f"SONUÇ: denetle {'✗' if hatali else '✓'} {var}/{toplam} metin · hatalı {hatali} · kaynağı değişen {eski}")
    return 1 if hatali else 0


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--kaynak", type=Path, default=Path("kaynak"))
    a.add_argument("komut", choices=("ozet", "ekle", "denetle"))
    a.add_argument("-n", type=int, default=20, help="ozet: en çok kaç kayıt")
    a.add_argument("ad", nargs="*", help="ozet: id'ler · ekle: satır dosyası (yoksa standart girdi)")
    g = a.parse_args(argv)
    try:
        kaynak, elle = kaynak_oku(g.kaynak), oku()
        if g.komut == "ozet":
            return ozet(kaynak, elle, g.ad, g.n)
        if g.komut == "ekle":
            return ekle(kaynak, elle, (Path(g.ad[0]).read_text(encoding="utf-8") if g.ad else sys.stdin.read()).split("\n"))
        return denetle(kaynak, elle)
    except (OSError, ValueError, KeyError) as hata:
        print(f"SONUÇ: {g.komut} ✗ kaynak okunamadı: {type(hata).__name__}: {hata}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
