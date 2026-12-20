#!/usr/bin/env python3
"""Hero yetenek etiketleri: resmî yetenek metninden sinyal çıkarır; elle etiketi (etiket.json) denetler, mühürler.

Kullanım: python3 etiket.py [--kaynak DİZİN] ozet [-n SAYI] [HERO…] | metin HERO | denetle | muhurle [HERO…]
  ozet      etiketsiz heroların (ya da adı verilenlerin) yetenek yetenek sinyal özeti
  metin     heronun resmî yetenek metni (Çince; anlaşmazlıkta okunur)
  denetle   etiket.json: biçim, kaynak gösterilen yetenekte sinyal var mı, mühür güncel mi
  muhurle   denetimi geçen heroya o anki sinyalin izini yazar (adsız: izi olmayan ya da eskimiş hepsi)
Etiket yargıdır, oturumda elle yazılır; sinyal olgudur, betik çıkarır (README "Etiketler").
Son satır: SONUÇ: <komut> ✓|✗ …   Çıkış: 0 temiz · 1 ✗ var · 2 kullanım ya da kaynak hatası.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

DOSYA = Path(__file__).parent / "etiket.json"
SLOTLAR = "I1234+"  # pasif, dört yetenek, fazladan kayıt (ör. ikinci kullanım)
DUZ = ("ani", "surekli", "saldiri", "kritik", "dayanik", "menzil", "durtme")  # bütün kitin yargısı, hepsi yazılır
DUZ_UST = {"menzil": 2}  # ötekiler 0–3
KAYNAKLI = ("can_yuzde", "iyilesme", "kalkan", "gorunmez", "hareket")  # "<şiddet>:<yetenekler>"; yoksa yazılmaz
KK = {  # kitle kontrolü türü → resmî metindeki sözcükler
    "sersem": "眩晕|晕眩|击晕", "havaya": "击飞|击退|拖拽|拉向|拉至|拉近|拽|推向|撞开|聚拢|抓起|牵引|甩入|震开|强制位移", "kok": "禁锢|束缚|定身",
    "yavas": "减速|(?<!自身)(?<!自身的)(?<!自己的)(?:移动速度|移速)[^，。；]{0,8}降低|降低[^，。；自]{0,8}(?:移动速度|移速)"
             "|(?:移动速度|移速)衰减",
    "sustur": "沉默", "baski": "压制", "korku": "恐惧", "alay": "嘲讽", "buyule": "魅惑", "uyut": "睡|困倦", "kor": "致盲",
    "donustur": "变形", "yer": "缚地",
}
SINYAL = {
    **{f"kk.{tur}": ifade for tur, ifade in KK.items()},
    "iyilesme": "治疗|吸血|[回恢]复[^，。；]{0,14}生命", "kalkan": "护盾", "gorunmez": "隐形|隐身|伪装",
    "can_yuzde": "(?:最大|当前|已损失)生命值[^，。；]{0,20}伤害|伤害[^，。；]{0,14}(?:最大|当前|已损失)生命值",
    "hareket": "冲刺|突进|位移|跃|闪烁|闪现|传送|瞬移|(?<!弹)跳|冲向|冲锋|冲撞|猛扑|扑向|飞扑|翻滚|翻越|穿过(?:一名|目标)|突刺|猛冲|将自己拉向|飞至|飞向|跨越|腾空|将自身推向"
               "|(?:方向|向前)飞行|飞行一",
    "fiz": "物理伤害", "buyu": "魔法伤害", "gercek": "真实伤害",
}
OZET_EK = {"vurus": "普攻", "kritik": "暴击", "hiz": "移动速度|移速"}  # yalnız özette görünür; ize ve denetime girmez
# Geçici etiket (K-4): ilk role göre ani, surekli, saldiri, kritik, dayanik, menzil, durtme.
ROL_ONERI = {"assassin": (3, 1, 1, 0, 0, 0, 0), "fighter": (1, 2, 2, 0, 2, 0, 0), "mage": (2, 1, 0, 0, 0, 1, 1),
             "marksman": (1, 3, 3, 2, 0, 1, 1), "support": (0, 0, 0, 0, 1, 1, 1), "tank": (0, 1, 1, 0, 3, 0, 0)}


# ── sinyal ───────────────────────────────────────────────────────────────

def _metinler(hero_dosyasi):
    """[(slot, ad, metin, bekleme)]: açıklama ile son kademe ayrıntısı birlikte taranır."""
    sonuc = []
    for n, b in enumerate(hero_dosyasi["spells"]):
        ayrinti = b.get("detail") or [""]
        sonuc.append((SLOTLAR[min(n, 5)], b["name"], b["description"] + "\n" + ayrinti[-1], b.get("cdtime", "")))
    return sonuc


def sinyaller(hero_dosyasi):
    """Yetenek → sinyal adları (sıralı); boş yetenek yazılmaz. İz ve denetim bunun üstünden yürür."""
    sonuc = {}
    for slot, _, metin, _ in _metinler(hero_dosyasi):
        bulunan = {ad for ad, ifade in SINYAL.items() if re.search(ifade, metin)}
        if bulunan:
            sonuc[slot] = sorted(bulunan | set(sonuc.get(slot, ())))
    return sonuc


def iz(sinyal):
    return hashlib.sha1(json.dumps(sinyal, sort_keys=True).encode()).hexdigest()[:8]


def hero_oku(klasor, no):
    return json.loads((klasor / "hero" / f"{no}.json").read_text(encoding="utf-8"))


# ── etiket ───────────────────────────────────────────────────────────────

def coz(ham, sinyal):
    """Elle yazılan kayıt → (paket biçimi, hatalar). Kaynak gösterilen yetenekte sinyal yoksa hata (ya da `ek`)."""
    hata, e = [], {}
    fazla = set(ham) - {"hasar", "kk", "ek", "iz", *DUZ, *KAYNAKLI}
    if fazla:
        hata.append(f"bilinmeyen alan {sorted(fazla)}")
    h = ham.get("hasar")
    if not (isinstance(h, list) and len(h) == 3 and all(type(x) is int and x >= 0 for x in h) and sum(h) == 10):
        hata.append(f"hasar {h!r}: [fiziksel, büyü, gerçek] toplamı 10 olmalı")
    e["hasar"] = h
    for ad in DUZ:
        v, ust = ham.get(ad), DUZ_UST.get(ad, 3)
        if type(v) is not int or not 0 <= v <= ust:
            hata.append(f"{ad} {v!r}: 0–{ust} yazılmalı")
        e[ad] = v
    atif = []  # (sinyal adı, slot)
    for ad in KAYNAKLI:
        if ad in ham:
            m = re.fullmatch(r"([1-3]):([I1234+]+)", str(ham[ad]))
            if not m or not _sirali(m[2]):
                hata.append(f"{ad} {ham[ad]!r}: '<1–3>:<yetenekler>' (ör. 2:I3)")
                continue
            e[ad] = {"s": int(m[1]), "k": m[2]}
            atif += [(ad, s) for s in m[2]]
    if "kk" in ham:
        m = re.fullmatch(r"([1-3])((?: [a-z]+:[I1234+]+)+)", str(ham["kk"]))
        tur = dict(p.split(":") for p in m[2].split()) if m else {}
        if not m or set(tur) - set(KK) or not all(_sirali(k) for k in tur.values()) or len(tur) != len(m[2].split()):
            hata.append(f"kk {ham['kk']!r}: '<1–3> tür:yetenekler …'; türler {' '.join(KK)}")
        else:
            e["kk"] = {"s": int(m[1]), "tur": tur}
            atif += [(f"kk.{t}", s) for t, k in tur.items() for s in k]
    if isinstance(h, list) and len(h) == 3 and h[2]:
        atif.append(("gercek", None))
    ek = ham.get("ek", {})
    eksik = {f"{ad}:{slot}" if slot else ad for ad, slot in atif
             if not (ad in sinyal.get(slot, ()) if slot else any(ad in v for v in sinyal.values()))}
    for anahtar in sorted(eksik - set(ek)):
        hata.append(f"{anahtar}: resmî metinde sinyal yok (yanlışsa düzelt; doğruysa `ek`e gerekçesiyle yaz)")
    for anahtar in sorted(set(ek) - eksik):
        hata.append(f"ek {anahtar}: gereksiz (sinyal var ya da etikette geçmiyor)")
    if not all(isinstance(v, str) and v.strip() for v in ek.values()):
        hata.append("ek: her kaydın gerekçesi yazılmalı")
    return e, hata


def _sirali(slotlar):
    return [SLOTLAR.index(s) for s in slotlar] == sorted({SLOTLAR.index(s) for s in slotlar})


def etiketsiz(ham, sinyal):
    """Sinyali olup etikette kaynak gösterilmeyen (ad, yetenek) çiftleri: mühürden önce gözle bakılır."""
    e, _ = coz(ham, sinyal)
    atif = {(ad, s) for ad in KAYNAKLI if ad in e for s in e[ad]["k"]}
    atif |= {(f"kk.{t}", s) for t, k in e.get("kk", {}).get("tur", {}).items() for s in k}
    return sorted((ad, s) for s, adlar in sinyal.items() for ad in adlar
                  if ad not in ("fiz", "buyu", "gercek") and (ad, s) not in atif)


def oneri(roller, sinyal):
    """Etiketsiz hero için sinyalden ve rolden kaba etiket (elle yazım biçiminde); pakette `gecici` işaretlenir."""
    def slotlar(ad):
        return "".join(s for s in SLOTLAR if ad in sinyal.get(s, ()))
    rol = roller[0] if roller else "fighter"
    agirlik = [len(slotlar("fiz")) + {"marksman": 3, "mage": 0, "support": 0}.get(rol, 1), len(slotlar("buyu")),
               len(slotlar("gercek"))]
    ham = {"hasar": _onda(agirlik), **dict(zip(DUZ, ROL_ONERI[rol]))}
    for ad in KAYNAKLI:
        if slotlar(ad):
            ham[ad] = f"{min(3, len(slotlar(ad)))}:{slotlar(ad)}"
    tur = {t: slotlar(f"kk.{t}") for t in KK if slotlar(f"kk.{t}")}
    if tur:
        sert = len({s for t, k in tur.items() if t != "yavas" for s in k})
        ham["kk"] = f"{min(3, sert + 1)} " + " ".join(f"{t}:{k}" for t, k in tur.items())
    return ham


def _onda(agirlik):
    """Ağırlıkları toplamı 10 olan tam sayılara böler (en büyük kalan)."""
    toplam = sum(agirlik) or 1
    pay = [a * 10 / toplam for a in agirlik] if sum(agirlik) else [10.0, 0.0, 0.0]
    taban = [int(p) for p in pay]
    for i in sorted(range(3), key=lambda i: pay[i] - taban[i], reverse=True)[:10 - sum(taban)]:
        taban[i] += 1
    return taban


def paket_etiketleri(herolar, klasor, elle=None):
    """Her heroya `etiket` ve `gecici` ekler; (seviye, ileti) bulgularını döndürür (uret.py çağırır)."""
    elle = oku() if elle is None else elle
    bulgu, onerilen, degisen = [], [], []
    idler = {h["id"] for h in herolar}
    for ad in sorted(set(elle) - idler):
        bulgu.append(("✗", f"etiket.json: pakette olmayan hero {ad}"))
    for h in herolar:
        sinyal = sinyaller(hero_oku(klasor, h["no"]))
        ham = elle.get(h["id"])
        if ham is None:
            ham = oneri(h["roller"], sinyal)
            onerilen.append(h["id"])
        elif ham.get("iz") != iz(sinyal):
            degisen.append(h["id"])
        h["etiket"], hatalar = coz(ham, sinyal)
        h["gecici"] = "iz" not in ham or ham["iz"] != iz(sinyal)
        bulgu += [("✗", f"etiket {h['id']}: {x}") for x in hatalar] if h["id"] in elle else []
    for liste, neden in ((onerilen, "etiketsiz, sinyalden öneri"), (degisen, "yetenek sinyali değişti ya da mühürsüz")):
        if liste:
            bulgu.append(("⚠", f"geçici etiketli {len(liste)} hero ({neden}): {', '.join(liste)}"))
    return bulgu


# ── dosya ────────────────────────────────────────────────────────────────

def oku(dosya=None):
    dosya = dosya or DOSYA
    return {k: v for k, v in json.loads(dosya.read_text(encoding="utf-8")).items() if not k.startswith("_")}


def yaz(elle, dosya=None):
    """Hero başına bir satır, ada göre sıralı; `_` ile başlayan açıklama alanları korunur."""
    dosya = dosya or DOSYA
    bas = {k: v for k, v in json.loads(dosya.read_text(encoding="utf-8")).items() if k.startswith("_")}
    satirlar = [f" {json.dumps(k, ensure_ascii=False)}: {json.dumps(v, ensure_ascii=False, separators=(',', ':'))}"
                for k, v in [*bas.items(), *sorted(elle.items())]]
    dosya.write_text("{\n" + ",\n".join(satirlar) + "\n}\n", encoding="utf-8")


# ── komutlar ─────────────────────────────────────────────────────────────

def _herolar(klasor):
    liste = json.loads((klasor / "hero.json").read_text(encoding="utf-8"))
    return {h["id"]: h for h in liste if h.get("is_wr")}


class Kullanim(Exception):
    pass


def _sec(herolar, adlar):
    yok = [a for a in adlar if a not in herolar]
    if yok:
        raise Kullanim(f"bilinmeyen ya da etiketsiz hero: {', '.join(yok)}")
    return adlar


def ozet(klasor, adlar, en_cok):
    herolar, elle = _herolar(klasor), oku()
    secilen = _sec(herolar, adlar) or [a for a in sorted(herolar) if a not in elle][:en_cok]
    for ad in secilen:
        h = herolar[ad]
        d = hero_oku(klasor, h["hero_id"])
        print(f"{ad} · {','.join(h['roles'])} · {','.join(h['lanes'])} · " +
              " ".join(f"{k}{h.get(a, '?')}" for k, a in (("hasar", "damage"), ("dayan", "survive"), ("destek", "utility"))))
        for slot, _, metin, bekleme in _metinler(d):
            parca = []
            for sinyal, ifade in {**SINYAL, **OZET_EK}.items():
                if re.search(ifade, metin):
                    sure = re.search(rf"(?:{ifade})[^。；\n]{{0,14}}?(\d+(?:\.\d+)?)秒", metin) \
                        if sinyal.startswith("kk.") else None
                    parca.append(sinyal + (f"({sure[1]})" if sure else ""))
            print(f" {slot} {bekleme:>3} {' '.join(parca)}")
    print(f"SONUÇ: ozet ✓ {len(secilen)} hero · etiketsiz kalan {len([a for a in herolar if a not in elle])}")
    return 0


def metin(klasor, ad):
    h = _herolar(klasor)
    for slot, yetenek, yazi, _ in _metinler(hero_oku(klasor, h[_sec(h, [ad])[0]]["hero_id"])):
        print(f"{slot} {yetenek}: {yazi.split(chr(10))[1] or yazi}")
    return 0


def denetle(klasor, muhurlenecek=None):
    """muhurlenecek None: yalnız denetler; liste: geçenleri mühürler (boş liste: mühürsüz ya da eskimiş hepsi)."""
    herolar, elle = _herolar(klasor), oku()
    hatali, bekleyen, muhurlenen = 0, [], []
    for ad in sorted(set(elle) - set(herolar)):
        print(f"✗ {ad}: kaynakta böyle hero yok")
        hatali += 1
    hedef = _sec(elle, muhurlenecek) if muhurlenecek else None
    for ad in sorted(set(elle) & set(herolar)):
        sinyal = sinyaller(hero_oku(klasor, herolar[ad]["hero_id"]))
        _, hatalar = coz(elle[ad], sinyal)
        for x in hatalar:
            print(f"✗ {ad}: {x}")
        hatali += bool(hatalar)
        if elle[ad].get("iz") == iz(sinyal):
            continue
        if muhurlenecek is None or hatalar or (hedef and ad not in hedef):
            bekleyen.append(ad)
            if not hatalar:
                kalan = etiketsiz(elle[ad], sinyal)
                print(f"· {ad}: mühürsüz" + (" · etiketsiz sinyal " + " ".join(f"{a}:{s}" for a, s in kalan)
                                             if kalan else ""))
        else:
            elle[ad]["iz"] = iz(sinyal)
            muhurlenen.append(ad)
    if muhurlenen:
        yaz(elle)
    komut = "denetle" if muhurlenecek is None else "muhurle"
    print(f"SONUÇ: {komut} {'✗' if hatali else '✓'} {len(elle)}/{len(herolar)} hero etiketli · hatalı {hatali} · "
          f"mühür bekleyen {len(bekleyen)}" + (f" · mühürlenen {len(muhurlenen)}" if muhurlenecek is not None else ""))
    return 1 if hatali else 0


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--kaynak", type=Path, default=Path("kaynak"))
    a.add_argument("komut", choices=("ozet", "metin", "denetle", "muhurle"))
    a.add_argument("-n", type=int, default=36, help="ozet: en çok kaç etiketsiz hero")
    a.add_argument("hero", nargs="*")
    g = a.parse_args(argv)
    try:
        if g.komut == "ozet":
            return ozet(g.kaynak, g.hero, g.n)
        if g.komut == "metin":
            if len(g.hero) != 1:
                a.error("metin: tek hero adı")
            return metin(g.kaynak, g.hero[0])
        return denetle(g.kaynak, g.hero if g.komut == "muhurle" else None)
    except Kullanim as hata:
        print(f"SONUÇ: {g.komut} ✗ {hata}")
        return 2
    except (OSError, ValueError, KeyError) as hata:
        print(f"SONUÇ: {g.komut} ✗ kaynak okunamadı: {type(hata).__name__}: {hata}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
