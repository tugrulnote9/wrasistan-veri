#!/usr/bin/env python3
"""Hero etiketleri (yetenek ve yapı): resmî yetenek metninden sinyal çıkarır; elle etiketi (etiket.json) denetler, mühürler.

Kullanım: python3 etiket.py [--kaynak DİZİN] ozet [-n SAYI] [HERO…] | metin HERO | denetle | muhurle [HERO…]
  ozet      etiketsiz heroların (ya da adı verilenlerin) yetenek yetenek sinyal özeti ve yapı ölçüsü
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
# Hero yapısı (kendi build'inin temeli, K-10): sınıf → uyduğu roller; uymayan sınıf `ek` gerekçesi ister.
SINIFLAR = {
    "nisanci": ("marksman",), "suikastci": ("assassin",), "duellocu": ("fighter", "assassin"), "dalici": ("fighter",),
    "dev": ("fighter", "tank"), "oncu": ("tank",), "gardiyan": ("tank", "support"),
    "ani_buyucu": ("mage", "assassin"), "savas_buyucusu": ("mage", "fighter"), "topcu": ("mage", "marksman"),
    "buyuleyici": ("support",), "yakalayici": ("support", "tank", "mage"),
}
OLCEKLER = ("fiz", "buyu", "karma")
# Sapma → dayandığı ölçü (yapi_olcusu); None: ölçüsüz, serbest.
EK_KORIDOR_PAYI = 1  # elle eklenen koridorun istatistikteki en az seçilme payı (yüzde)
SAPMALAR = {"mana": ("mana",), "hiz": None, "isabet": ("vurus",), "kilic": ("vurus",), "can": ("can",),
            "calma": ("iyilesme",), "takim": ("iyilesme", "kalkan")}
ROL_SINIF = {"assassin": "suikastci", "fighter": "dalici", "mage": "ani_buyucu", "marksman": "nisanci",
             "support": "buyuleyici", "tank": "oncu"}  # etiketsiz heronun geçici sınıfı (K-4)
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


def yapi_olcusu(hero_dosyasi):
    """Yapı etiketinin sınandığı ölçü: oran toplamları (fiziksel, büyü) ve sapmaların dayanakları."""
    metin = "\n".join(m for _, _, m, _ in _metinler(hero_dosyasi))
    def toplam(ad):
        return round(sum(float(x) for x in re.findall(rf"(\d+(?:\.\d+)?)%(?:额外|总)?{ad}", metin)))
    h, sinyal = hero_dosyasi["hero"], {s for v in sinyaller(hero_dosyasi).values() for s in v}
    return {"ad": toplam("攻击力"), "ap": toplam("法术强度"),
            "mana": float(h.get("mp") or 0) > 0 and float(h.get("mpperlevel") or 0) > 0,
            "vurus": bool(re.search("普攻|普通攻击", metin)), "can": bool(re.search("额外生命值|自身(?:最大)?生命值", metin)),
            "iyilesme": "iyilesme" in sinyal, "kalkan": "kalkan" in sinyal}


def yapi_coz(ham, koridorlar, roller, olcu, esya_idleri=None, anahtarlar=None):
    """Elle yazılan `yapi` → (paket biçimi, hatalar, uyarılar). Koridor başına
    '<sınıf> <ölçek> [sapma…] [+imza…] [@anahtar]'."""
    yapi, ek = ham.get("yapi"), {k[5:]: v for k, v in ham.get("ek", {}).items() if k.startswith("yapi.")}
    if not isinstance(yapi, dict) or set(yapi) != set(koridorlar):
        return {}, [f"yapi {yapi!r}: heronun koridorları yazılmalı ({' '.join(koridorlar)})"], []
    hata, uyari, e, gereken = [], [], {}, set()
    for koridor in koridorlar:
        parca = str(yapi[koridor]).split()
        imza, anahtar = ([p[1:] for p in parca if p.startswith(im)] for im in "+@")
        parca = [p for p in parca if p[0] not in "+@"]
        sinif, olcek, sapma = (parca + ["", ""])[0], (parca + ["", ""])[1], parca[2:]
        if sinif not in SINIFLAR or olcek not in OLCEKLER or set(sapma) - set(SAPMALAR) or len(sapma) > 3 \
                or len(set(sapma)) != len(sapma) or len(imza) > 2 or len(anahtar) > 1:
            hata.append(f"yapi {koridor} {yapi[koridor]!r}: '<sınıf> <ölçek> [en çok 3 sapma] [+imza +imza] [@anahtar]'; "
                        f"sınıflar {' '.join(SINIFLAR)}; ölçekler {' '.join(OLCEKLER)}; sapmalar {' '.join(SAPMALAR)}")
            continue
        if not set(roller) & set(SINIFLAR[sinif]):
            gereken.add("sinif")
        if (olcek == "fiz" and olcu["ap"] > olcu["ad"]) or (olcek == "buyu" and olcu["ad"] > olcu["ap"]):
            gereken.add("olcek")
        gereken |= {s for s in sapma if SAPMALAR[s] and not any(olcu[o] for o in SAPMALAR[s])}
        if esya_idleri is not None:
            uyari += [f"yapi {koridor}: imza eşyası pakette yok, yok sayıldı ({i})" for i in imza if i not in esya_idleri]
            imza = [i for i in imza if i in esya_idleri]
        if anahtarlar is not None and set(anahtar) - set(anahtarlar):
            uyari.append(f"yapi {koridor}: anahtar rün pakette yok, yok sayıldı ({anahtar[0]})")
            anahtar = []
        e[koridor] = {"sinif": sinif, "olcek": olcek, "sapma": sapma, "imza": imza, **dict(zip(["anahtar"], anahtar))}
    if not hata:
        neden = {"sinif": f"sınıf role uymuyor ({','.join(roller)})",
                 "olcek": f"ölçek oran yönüne uymuyor (fiziksel {olcu['ad']}, büyü {olcu['ap']})"}
        for anahtar in sorted(gereken - set(ek)):
            hata.append(f"yapi.{anahtar}: {neden.get(anahtar, 'sapmanın metinde dayanağı yok')} "
                        "(yanlışsa düzelt; doğruysa `ek`e gerekçesiyle yaz)")
        for anahtar in sorted(set(ek) - gereken):
            hata.append(f"ek yapi.{anahtar}: gereksiz (ölçüyle uyumlu ya da yapıda geçmiyor)")
    return e, hata, uyari


def yapi_oneri(koridorlar, roller, olcu):
    """Etiketsiz hero için rolden ve oran yönünden kaba yapı (elle yazım biçiminde); pakette `gecici`."""
    sinif = ROL_SINIF[roller[0] if roller else "fighter"]
    return {k: f"{sinif} {'buyu' if olcu['ap'] > olcu['ad'] else 'fiz'}" for k in koridorlar}


def iz(sinyal):
    return hashlib.sha1(json.dumps(sinyal, sort_keys=True).encode()).hexdigest()[:8]


def hero_oku(klasor, no):
    return json.loads((klasor / "hero" / f"{no}.json").read_text(encoding="utf-8"))


# ── etiket ───────────────────────────────────────────────────────────────

def coz(ham, sinyal):
    """Elle yazılan kayıt → (paket biçimi, hatalar). Kaynak gösterilen yetenekte sinyal yoksa hata (ya da `ek`)."""
    hata, e = [], {}
    fazla = set(ham) - {"hasar", "kk", "ek", "iz", "yapi", *DUZ, *KAYNAKLI}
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
    ek = {k: v for k, v in ham.get("ek", {}).items() if not k.startswith("yapi.")}  # yapı gerekçeleri yapi_coz'da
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


def ek_koridor(h, yapi, istatistik):
    """Kaynağın koridor listesinde olmayan ama elle yapısı yazılan koridor: istatistikte seçilme payı yeterse heroya
    eklenir (rehberde oynanan çift, P2-0 (8)); yetmezse o gün düşer, ⚠."""
    bulgu = []
    for k in [k for k in yapi if k not in h["koridorlar"]]:
        pay = (istatistik.get(k, {}).get(h["id"]) or [0, 0])[1]
        if pay >= EK_KORIDOR_PAYI:
            h["koridorlar"].append(k)
        else:
            bulgu.append(("⚠", f"etiket {h['id']}: ek koridor {k}: seçilme payı %{pay:g} (en az %{EK_KORIDOR_PAYI:g})"))
    return bulgu


def paket_etiketleri(herolar, klasor, elle=None, esya_idleri=None, istatistik=None, anahtarlar=None):
    """Her heroya `etiket`, `yapi`, `gecici` ve `kaynak` (`mana` | `yok`, resmî `mp`) ekler; (seviye, ileti) bulgularını döndürür (uret.py çağırır)."""
    elle = oku() if elle is None else elle
    bulgu, onerilen, degisen = [], [], []
    idler = {h["id"] for h in herolar}
    for ad in sorted(set(elle) - idler):
        bulgu.append(("⚠", f"etiket.json: pakette olmayan hero {ad}"))
    for h in herolar:
        dosya = hero_oku(klasor, h["no"])
        sinyal, olcu = sinyaller(dosya), yapi_olcusu(dosya)
        ham, eksik = elle.get(h["id"]), []
        if ham is None:
            ham = {**oneri(h["roller"], sinyal), "yapi": yapi_oneri(h["koridorlar"], h["roller"], olcu)}
            onerilen.append(h["id"])
        elif ham.get("iz") != iz(sinyal):
            degisen.append(h["id"])
        if h["id"] in elle and isinstance(ham.get("yapi"), dict):
            bulgu += ek_koridor(h, ham["yapi"], istatistik or {})
            if eksik := [k for k in h["koridorlar"] if k not in ham["yapi"]]:  # kaynak yeni koridor açtı
                bulgu.append(("⚠", f"etiket {h['id']}: {', '.join(eksik)} yapısı yazılmamış, rolden önerildi"))
            ham = {**ham, "yapi": yapi_oneri(eksik, h["roller"], olcu) | {k: v for k, v in ham["yapi"].items() if k in h["koridorlar"]}}
        h["etiket"], hatalar = coz(ham, sinyal)
        h["yapi"], yapi_hatalari, uyarilar = yapi_coz(ham, h["koridorlar"], h["roller"], olcu, esya_idleri,
                                                     anahtarlar)
        # Mühürden sonra kaynağın değiştirdiği (sinyal, rol, koridor) günlük işi durdurmaz: geçici kalır, oturumda `denetle` ✗ verir.
        degisti = "iz" in ham and ham["iz"] != iz(sinyal)
        tam = set(h["yapi"]) == set(h["koridorlar"])
        h["gecici"] = "iz" not in ham or degisti or bool(eksik) or bool(yapi_hatalari)
        h["kaynak"] = "mana" if olcu["mana"] else "yok"  # motorda kesin kısıt: manasıza mana eşyası yok
        if h["id"] in elle:
            bulgu += [("⚠" if degisti else "✗", f"etiket {h['id']}: {x}") for x in hatalar]
            bulgu += [("⚠" if tam and "iz" in ham else "✗", f"etiket {h['id']}: {x}") for x in yapi_hatalari]
        bulgu += [("⚠", f"etiket {h['id']}: {x}") for x in uyarilar]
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
    from uret import hero_listesi  # döngüsel içe aktarmayı önler (uret etiket'i içe aktarır)
    ek = {h["id"]: {"hero_id": h["no"], "lanes": h["koridorlar"], "roles": h["roller"]} for h in hero_listesi(klasor)}
    return {**ek, **{h["id"]: h for h in liste if h.get("is_wr")}}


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
        olcu = yapi_olcusu(d)
        print(f" yapı ölçüsü: fiziksel {olcu['ad']} · büyü {olcu['ap']} · " +
              (" ".join(k for k, v in olcu.items() if v is True) or "—"))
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
    from uret import istatistik  # döngüsel içe aktarmayı önler (uret etiket'i içe aktarır)
    ist = istatistik(json.loads((Path(klasor) / "istatistik.json").read_text(encoding="utf-8")))
    for ad in sorted(set(elle) & set(herolar)):
        dosya = hero_oku(klasor, herolar[ad]["hero_id"])
        sinyal = sinyaller(dosya)
        h = {"id": ad, "koridorlar": list(herolar[ad]["lanes"])}
        ek = ek_koridor(h, elle[ad]["yapi"], ist) if isinstance(elle[ad].get("yapi"), dict) else []
        hatalar = coz(elle[ad], sinyal)[1] + [i for _, i in ek] + \
            yapi_coz(elle[ad], h["koridorlar"], herolar[ad]["roles"], yapi_olcusu(dosya))[1]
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
