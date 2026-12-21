#!/usr/bin/env python3
"""Hero sayıları (README "Sayılar"): taban değerler ve yeteneklerin bekleme süresi, hasarı, iyileştirmesi, kalkanı.

Kullanım: python3 sayi.py [--kaynak DİZİN] ozet [-n SAYI] [HERO…] | denetle
  ozet      okunamayan (ya da adı verilen heroların) yetenekleri: betiğin okuduğu, okunamayan (?), miktar sayılmayan (-), kaynak metin
  denetle   sayi.json kalıpları metinde duruyor mu, kaç yetenek okunuyor, hangi görünen sayı formülüyle tutmuyor
Sayılar resmî metindeki açık formülden okunur ("66物理伤害（40+40%攻击力）"); okunamayan uydurulmaz, `eksik` kalır.
Son satır: SONUÇ: <komut> ✓|✗ …   Çıkış: 0 temiz · 1 ✗ var · 2 kaynak hatası.
"""

import argparse
import json
import re
import sys
from pathlib import Path

DOSYA = Path(__file__).parent / "sayi.json"
KALIP_YOK = "kalıp metinde yok"
YUVALAR = "I1234"
EN_AZ_OKUNAN = 0.9  # altı: kaynağın yazımı değişmiştir, paket durur
SINIR = {"ad": (30, 100), "hp": (400, 1000), "zirh": (15, 80), "direnc": (15, 80)}  # birim değişirse durdurur
TURLER = ("fiz", "buyu", "gercek", "karma", "iyi", "kalkan")
# Yüzdenin neyin yüzdesi olduğu: hedefin canı, heronun kendi canı (`oz_`) ya da verilen hasar (`verilen`).
OLCULER = ("azami", "simdiki", "eksik", "oz_azami", "oz_simdiki", "oz_eksik", "verilen")
# Formüldeki özellik adı → oran anahtarı. Kaynağın iki kusuru: can simgesi düşmüş ("额外" = ek can, "最大" = azami can;
# görünen sayı doğruluyor) ve zırh çevrilmemiş ("armour_ratio"). `yuk`: birikim başına.
ORANLAR = {
    "法术强度": "ap", "攻击力": "ad", "总攻击力": "ad", "额外攻击力": "ad_ek",
    "最大生命值": "hp", "自身最大生命值": "hp", "最大": "hp", "自身最大": "hp",
    "额外生命值": "hp_ek", "自身额外生命值": "hp_ek", "额外最大生命值": "hp_ek", "额外": "hp_ek", "自身额外": "hp_ek",
    "目标最大生命值": "hedef_hp", "目标最大": "hedef_hp", "生命值": "hp", "法力值": "mana", "护甲": "zirh", "额外护甲": "zirh_ek", "魔法抗性": "direnc", "额外魔法抗性": "direnc_ek",
    "额外魔法抗性加成": "direnc_ek", "最大法力值": "mana", "暴击率": "kritik", "额外攻击速度": "hiz_ek",
    "额外移动速度": "yuru_ek", "穿甲": "delme", "星尘层数": "yuk", "印记层数": "yuk", "盛宴层数": "yuk", "": "?",
}
ORAN_ANAHTARLARI = sorted(set(ORANLAR.values()) - {"?"} | {"mana_ek"})
# Ryze'da düşen simge mananınki: yetenekleri PC'de de ek manayla ölçeklenir.
SIMGE = {"Ryze": {"hp_ek": "mana_ek"}}
# Seviye 1'de sıfır olmayan özellikler (resmî alan): görünen sayının sağlaması.
SEVIYE_1 = {"ad": "attack", "hp": "hp", "zirh": "armor", "direnc": "spellblock", "mana": "mp"}
HASAR = {"物理": "fiz", "魔法": "buyu", "真实": "gercek", "混合": "karma"}
# Paketteki taban alanı → resmî alan (seviye 1 değeri; seviye başına artışı `…perlevel`).
TABAN = {"ad": "attack", "hp": "hp", "zirh": "armor", "direnc": "spellblock", "mana": "mp", "can_yen": "hpregen",
         "mana_yen": "mpregen", "hiz": "attackspeed"}
SAYI = r"\d+(?:\.\d+)?"
MIKTAR = re.compile(rf"({SAYI})(%?)([^，。；：（）\d]{{0,18}})(?:（([^（）]*)）)?(?=([^，。；：（）]{{0,26}}))")
# Miktar olmayan sayılar: süre, kez, kat, kişi…
BIRIM = re.compile(r"秒|次|层|名|个|发|道|枚|码|级|只|颗|段|种")
# Miktarı değiştiren cümle (artış, azalış, çarpan) miktar değildir.
DEGISTIRIR = re.compile(r"提升|降低|减少|增加|减半|变为|强度|效率|冷却|(?:治疗|回复)(?:效果|量)")


def metin(ham):
    """Boşluksuz, ayraçları ve özellik adları tek yazıma inmiş metin."""
    t = re.sub(r"\s+", "", ham).replace("(", "（").replace(")", "）").replace("％", "%")
    t = t.replace("armour_ratio", "护甲").replace("&Smolder&", "星尘层数")
    # "80+（4~70）随等级成长" iç ayraçsız; "5%~10%（随等级成长）" aralığı ve "造成（2.5%+2%…）" sayısı formüle taşınır.
    t = re.sub(rf"（({SAYI}~{SAYI})）随等级成长", r"\1随等级成长", t)
    t = re.sub(rf"(造成|目标|附加)（({SAYI}%)(\+[^（）]*)）", r"\1\2（\2\3）", t)
    t = re.sub(rf"({SAYI}%?)~({SAYI}%?)（随等级成长）", r"\1（\1~\2随等级成长）", t)
    # Yüklenen yetenek: "79（F1）至187（F2）的物理伤害" ve "60至120物理伤害（F1至F2）" tek yazıma iner, iki uç da okunur.
    t = re.sub(rf"({SAYI})（([^（）]*)）[至到]{SAYI}（([^（）]*)）", r"\1（\2至\3）", t)
    return re.sub(rf"({SAYI})[至到]{SAYI}(?=[^（），。；]{{0,14}}（[^（）]*[至到])", r"\1", t)


def formul(f, yuzde):
    """Formül → (taban, {oran: çarpan}, seviye 15'e dek artış | "?" | None); tanınmayan terim varsa None. Yüzde miktarda
    taban ve çarpan yüzde puandır ("8%+0.02%法术强度": güç başına 0,02 puan; "8%+2%法术强度": 100 güç başına 2 puan)."""
    taban, oran, artar = 0.0, {}, None
    for n, p in enumerate(f.split("+")):
        if m := re.fullmatch(rf"({SAYI})%?[~\-]({SAYI})%?随等级成长", p):
            taban, artar = taban + float(m[1]), float(m[2]) - float(m[1])
        elif m := re.fullmatch(rf"({SAYI})%?\*?随等级成长", p):  # tabandan sonra gelirse seviye başına artıştır
            if n:
                artar = 14 * float(m[1])
            else:
                taban, artar = float(m[1]), "?"
        elif re.fullmatch(SAYI, p) or (yuzde and not n and re.fullmatch(rf"{SAYI}%", p)):
            taban += float(p.rstrip("%"))
        elif (m := re.fullmatch(rf"(?:额外(?=\d))?({SAYI})(%?)(\*?)([^\d%]*)", p)) and (m[2] or m[3]) and m[4] in ORANLAR:
            deger = float(m[1])
            if m[2]:
                deger /= 100 if not yuzde or (deger >= 0.3 and not m[3]) else 1  # iki yazım arasında boşluk var: 0,13 ve 0,4
            anahtar = ORANLAR[m[4]]
            if p.startswith("额外") and anahtar == "ad":
                anahtar = "ad_ek"
            oran[anahtar] = round(oran.get(anahtar, 0) + deger, 6)
        else:
            return None
    return taban, oran, artar


def _tur(once, ara, ard):
    """Miktarın türü: sayının ardındaki sözcükten; "50（…）外加9%最大生命值的物理伤害" gibi zincirde sondaki türden."""
    for kapsam in (ara, ard):
        if "护盾" in kapsam and not re.search("摧毁|打破", kapsam):
            return "kalkan"
        h = re.search("(物理|魔法|真实|混合)伤害", kapsam)
        if h and (not re.search(r"\d", kapsam[:h.start()]) or re.match(r"外加|加上|\+|和|至|到", kapsam)):
            return "kalkan" if re.search("吸收|抵挡|免受", once) else HASAR[h[1]]
    if re.search("吸收|抵挡|免受", once) and "伤害" in ara:
        return "kalkan"
    if re.search("治疗|[回恢]复", once[-16:] + ara + ard[:4]) and re.search("生命|治疗|^$", ara) and "法力" not in ara:
        return "iyi"
    return None


def _olcu(tur, once, ara, ard):
    baglam = once[-14:] + ara + "|" + ard[:14]
    for sozcuk, ad in (("损失", "eksik"), ("当前", "simdiki"), ("最大", "azami")):
        if sozcuk in baglam:
            return ("oz_" if tur in ("iyi", "kalkan") or "自身" in baglam else "") + ad
    if "所受" in once:  # alınan hasarın payı: rakibe bağlı, okunmaz
        return None
    return "verilen" if ("伤害" in baglam if tur == "iyi" else once.endswith("造成伤害")) else None


def miktarlar(ham):
    """Metindeki hasar, iyileştirme ve kalkan miktarları (sırayla) ve okunamayan parçalar."""
    t, sonuc, okunmayan, zincir = metin(ham), [], [], []
    for m in MIKTAR.finditer(t):
        sayi, yuzde, ara, f, ard = m.groups()
        once = re.split("[，。；：）]", t[:m.start()])[-1]
        parca = once[-12:] + m[0]
        if BIRIM.match(ara) or once.endswith(("每", "第", "-")) or t[:m.start()].endswith(("~", ".")):
            continue
        formullu = bool(f and re.search(r"\d", f))
        tur = _tur(once, ara, ard)
        if not tur and not yuzde and re.match(r"加上|外加|\+|和(?=\d)", ara or ard):
            zincir.append((m.end(), sayi, f if formullu else sayi, parca))  # "150加上…15%的真实伤害": tür sonda
            continue
        bagli = [z for z in zincir if not re.search("[，。；：]", t[z[0]:m.start()])]
        zincir = []
        if not tur or re.search("小兵|野怪|非英雄", once + ara) and "英雄" not in (once + ara).replace("非英雄", ""):
            continue
        # Çarpan, artış ya da sınır; "提升至100（100+60%…）" ise ikinci hâlin tam miktarıdır.
        if DEGISTIRIR.search(once[-6:] + ara) and not (formullu and re.search("[至为]", once[-4:])) \
                or not formullu and re.search("最多|最高|上限", once):
            continue
        olcu, gorunen = None, float(sayi)
        if yuzde and not formullu and (oz := re.match("星尘层数|额外攻击力|攻击力|法术强度", ara)):  # "30%星尘层数的魔法伤害"
            f, formullu, yuzde, gorunen = f"{sayi}%{oz[0]}", True, "", 0.0
        elif yuzde and not (olcu := _olcu(tur, once, ara, ard)):
            okunmayan.append(parca)
            continue
        if not formullu:  # "4%（随等级成长）": büyür, ama nereye kadar yazmıyor
            f = sayi + ("随等级成长" if (f or t[m.end():m.end() + 14]).lstrip("的（物理魔法真实额外伤害").startswith("随等级") else "")
        for g, f1, olcu1, p in [*((float(z[1]), z[2], None, z[3]) for z in bagli), (gorunen, f, olcu, parca)]:
            if p is parca and ard.startswith("*层数"):  # birikim başına miktar: birikim bilinmez
                continue
            for n, f2 in enumerate(re.split("[至到]", f1)):
                if c := formul(f2, bool(olcu1)):
                    sonuc.append({"tur": tur, "olcu": olcu1, "gorunen": 0.0 if n else g, "c": c, "parca": p})
                else:
                    okunmayan.append(p)
    # Türü geçen ama miktarı hiç okunamayan etki.
    bulunan = {s["tur"] for s in sonuc}
    t = re.sub("[^，。；]*(?:小兵|野怪)[^，。；]*", "", t)
    for ifade, tur in (("造成[^，。；]{0,40}物理伤害", "fiz"), ("造成[^，。；]{0,40}魔法伤害", "buyu"),
                       ("造成[^，。；]{0,40}真实伤害", "gercek"), ("(?:获得|提供|施加)[^，。；]{0,30}护盾", "kalkan"),
                       ("(?:治疗|[回恢]复)[^，。；]{0,14}生命", "iyi")):
        if tur not in bulunan and not okunmayan and (m := re.search(ifade, t)):
            okunmayan.append(m[0])
    return sonuc, okunmayan


# ── elle yazım ───────────────────────────────────────────────────────────

def oku(dosya=DOSYA):
    return json.loads(dosya.read_text(encoding="utf-8"))


def yeniden_yaz(ham, kurallar):
    """Kaynağın düzensiz cümlesini betiğin okuduğu yazıma çevirir (`N` = sayı; sayılar kaynaktan gelir, elle yazılmaz).
    Döner: (metin, metinde bulunmayan kalıplar)."""
    t, bulunmayan = metin(ham), []
    for kalip, yerine in kurallar:
        t, kac = re.subn(kalip.replace("N", f"({SAYI})"), yerine, t)
        if not kac:
            bulunmayan.append(kalip)
    return t, bulunmayan


# ── paket ────────────────────────────────────────────────────────────────

def _yalin(x):
    x = round(x, 4)
    return int(x) if x == int(x) else x


def _dizi(degerler):
    """Kademe değerleri; hepsi aynıysa tek sayı."""
    degerler = [_yalin(x) for x in degerler]
    return degerler[0] if len(set(degerler)) == 1 else degerler


def taban(hero):
    """Seviye 1 değerleri ve seviye başına artış: alan → [değer, artış]; saldırı hızı ve artışı yüzde (oran değil)."""
    sonuc = {k: [_yalin(int(hero[a]) / 10000), _yalin(int(hero[a + "perlevel"]) / 10000)] for k, a in TABAN.items()}
    sonuc["hiz"] = [_yalin(int(hero["attackspeed"]) / 100), _yalin(int(hero["attackspeedperlevel"]) / 100)]
    return {**{k: v for k, v in sonuc.items() if any(v)}, "yuru": _yalin(int(hero["movespeed"]) / 100)}


def _duzelt(m, stat, hero):
    """Görünen sayı (seviye 1, eşyasız) ile formülün sağlaması; kaynağın düşürdüğü simgeyi de o belirler.
    Döner: (oranlar, seviye 1 tabanı, tutuyor mu)."""
    t, oran, artar = m["c"]
    oran = {SIMGE.get(hero, {}).get(k, k): v for k, v in oran.items()}

    def uyar(o, ek=0.0):
        return abs(t + ek + sum(v * stat.get(k, 0) for k, v in o.items()) - m["gorunen"]) <= 1.01
    if "?" in oran:
        for aday in ("ap", "hp"):
            o = {aday if k == "?" else k: v for k, v in oran.items()}
            if uyar(o):
                return o, t, True
        return oran, t, False
    artis = artar / 14 if isinstance(artar, float) else 0
    if uyar(oran):
        return oran, t, True
    if artis and uyar(oran, artis):  # "16+2*seviye": seviye 1'de 18
        return oran, t + artis, True
    if "ad_ek" in oran and uyar(o := {"ad" if k == "ad_ek" else k: v for k, v in oran.items()}):
        return o, t, True  # "72（120%额外攻击力）": 72 yalnız toplam saldırı gücüyle çıkar
    return oran, t, False


def yetenek_sayisi(kayit, stat, hero="", kurallar=()):
    """Resmî yetenek kaydı → (paket biçimi, sorunlar, görünen sayısı tutmayan parçalar). Etki yazılamıyorsa `eksik`: uygulama etikete döner."""
    sorun, kademeler = [], []
    for ham in kayit.get("detail") or [""]:
        t, bulunmayan = yeniden_yaz(ham, kurallar)
        m, okunmayan = miktarlar(t)
        kademeler.append(m)
        sorun += [f"{KALIP_YOK}: {k}" for k in bulunmayan] + okunmayan
    ilk, etki, uymayan = kademeler[0], [], []
    if len({tuple((e["tur"], e["olcu"], tuple(e["c"][1])) for e in m) for m in kademeler}) > 1:
        sorun.append("kademelerin yazımı farklı")
        ilk = []
    for n, e in enumerate(ilk):
        oran, t1, tuttu = _duzelt(e, stat, hero)
        if "?" in oran:
            sorun.append(f"adsız oran: {e['parca']}")
            continue
        if not tuttu and e["gorunen"]:
            uymayan.append(e["parca"])
        dizi = [m[n]["c"] for m in kademeler]
        x = {"tur": e["tur"], "taban": _dizi([c[0] + t1 - e["c"][0] for c in dizi])}
        if e["olcu"]:
            x["olcu"] = e["olcu"]
        if oran:
            x["oran"] = {a: _dizi([c[1][k] for c in dizi]) for a, k in zip(oran, e["c"][1])}
        if e["c"][2] is not None:  # seviyeyle büyür; ne kadar, kaynak yazmıyorsa null
            x["artar"] = None if e["c"][2] == "?" else _yalin(e["c"][2])
        if x not in etki:
            etki.append(x)
    sonuc = {}
    alan = {kayit[f"variType{i}"]: kayit[f"variValue{i}"] for i in range(20, 0, -1) if kayit.get(f"variType{i}")}
    for ad, kaynak in (("cd", "cd"), ("dolum", "充能时间"), ("mana", "MP")):
        if degerler := [float(x) for x in re.findall(SAYI, alan.get(kaynak, ""))]:
            if any(degerler):
                sonuc[ad] = _dizi(degerler)
    # Kaynak bazı yeteneklerde yalnız ilk kademeyi yazmış: metin kademeyle değişirken alanların hepsi tek değer.
    if "cd" in sonuc and len(set(kayit["detail"])) > 1 and not any("/" in v for v in alan.values()):
        sonuc["ilk"] = True
    if etki:
        sonuc["etki"] = etki
    if sorun:
        sonuc["eksik"] = True
    return sonuc, sorun, uymayan


def buyume(hero):
    """Seviye 1–15'te artışın kaç katının eklendiği: değer = taban + artış × buyume[seviye − 1]."""
    sonuc, toplam = [], 0
    for n in range(1, 16):
        toplam += int(hero[f"growthfix{n}"])
        sonuc.append(_yalin(toplam / 10000))
    return sonuc


def _herolar(herolar, klasor, elle):
    """Resmî dosyası olan her hero: (hero, resmî kayıt, yuva → (sayılar, sorunlar, uymayanlar))."""
    for h in herolar:
        dosya = klasor / "hero" / f"{h['no']}.json"
        if dosya.exists():
            ham = json.loads(dosya.read_text(encoding="utf-8"))
            stat = {k: int(ham["hero"][a]) / 10000 for k, a in SEVIYE_1.items()}
            yield h, ham, {y: yetenek_sayisi(b, stat, h["id"], elle.get(h["id"], {}).get(y, ()))
                           for y, b in zip(YUVALAR, ham["spells"])}


def paket_sayilari(herolar, klasor, elle=None, yargi=None):
    """Herolara `taban` ve `sayi` (yuva → sayılar, kullanım sayısıyla) yazar; (büyüme eğrisi, bulgular) döner (uret.py çağırır)."""
    import kullanim  # döngüsel içe aktarma: kullanim metni bu modülle okur
    yargi, bekleyen = kullanim.oku() if yargi is None else yargi, []
    elle, bulgular, egriler, toplam, eksik, uymayan = oku() if elle is None else elle, [], {}, 0, [], []
    for h in herolar:
        h["taban"], h["sayi"] = None, {}
    for h, ham, yetenekler in _herolar(herolar, klasor, elle):
        h["taban"] = taban(ham["hero"])
        h["sayi"] = {y: s for y, (s, _, _) in yetenekler.items()}
        egriler.setdefault(tuple(buyume(ham["hero"])), []).append(h["id"])
        disi = [k for k, (a, u) in SINIR.items() if not a <= h["taban"].get(k, [0])[0] <= u]
        if disi:
            bulgular.append(("✗", f"sayi {h['id']}: taban değeri olağan dışı {disi} (kaynağın birimi değişti mi?)"))
        for (y, (s, sorunlar, uy)), kayit in zip(yetenekler.items(), ham["spells"]):
            toplam += 1
            if n := kullanim.isle(y, s, (kayit.get("detail") or [""])[0], yargi.get(h["id"], {}).get(y)):
                bekleyen.append(f"{h['id']} {y} ({n})")
            eksik += [f"{h['id']} {y}"] * bool(sorunlar)
            uymayan += [f"{h['id']} {y}"] * bool(uy)
            bulgular += [("⚠", f"sayi {h['id']} {y}: {x} (metin değişti: sayi.py ozet {h['id']})")
                         for x in sorunlar if x.startswith(KALIP_YOK)]
    if len(egriler) > 1:
        bulgular.append(("✗", f"sayi: büyüme eğrisi herolarda farklı: {sorted(v[0] for v in egriler.values())}"))
    if toplam and len(eksik) > (1 - EN_AZ_OKUNAN) * toplam:
        bulgular.append(("✗", f"sayi: {toplam} yeteneğin {len(eksik)} tanesi okunamadı (kaynağın yazımı değişti)"))
    if bekleyen:
        bulgular.append(("⚠", f"kullanım sayısı {len(bekleyen)}: {', '.join(bekleyen)} (kullanim.py ozet)"))
    yok = sorted(h["id"] for h in herolar if not h["taban"])
    if yok:
        bulgular.append(("⚠", f"resmî hero dosyası olmayan {len(yok)}: {', '.join(yok)} (sayısız)"))
    bulgular.append(("·", f"yetenek sayısı: {toplam - len(eksik)}/{toplam} okundu · eksik: {', '.join(eksik) or 'yok'}"
                          f" · görünen sayısı tutmayan: {', '.join(uymayan) or 'yok'}"))
    return list(next(iter(egriler), ())), bulgular


# ── komutlar ─────────────────────────────────────────────────────────────

def yaz(s):
    """Yetenek sayılarının tek satırlık okunur hâli."""
    def d(v):
        return "/".join(f"{x:g}" for x in v) if isinstance(v, list) else f"{v:g}"
    etki = [e["tur"] + (f"%{e['olcu']}" if "olcu" in e else "") + f" {d(e['taban'])}"
            + "".join(f" +{d(v)}{k}" for k, v in e.get("oran", {}).items())
            + ("" if "artar" not in e else " ↑" + ("?" if e["artar"] is None else d(e["artar"]))) for e in s.get("etki", ())]
    return " · ".join([f"{k} {d(s[k])}" for k in ("cd", "dolum", "mana") if k in s] + etki) or "sayı yok"


def atlanan(t):
    """Formülü olup miktar sayılmayan parçalar (hız, zırh, artış, sınır): gerçek bir miktar sessizce düşmesin diye okunur."""
    sonuc, okunmayan = miktarlar(t)
    alinan = {s["parca"] for s in sonuc} | set(okunmayan)
    return [p for m in MIKTAR.finditer(t) if m[4] and re.search(r"\d%", m[4])
            and (p := re.split("[，。；：）]", t[:m.start()])[-1][-12:] + m[0]) not in alinan]


def ozet(herolar, klasor, elle, adlar, en_cok):
    n = 0
    for h, ham, yetenekler in _herolar([x for x in herolar if not adlar or x["id"] in adlar], klasor, elle):
        for (y, (s, sorunlar, _)), kayit in zip(yetenekler.items(), ham["spells"]):
            if (sorunlar or adlar) and n < en_cok:
                n += 1
                print(f"{h['id']} {y} · {yaz(s)}" + "".join(f"\n  ? {x}" for x in dict.fromkeys(sorunlar))
                      + "".join(f"\n  - {x}" for x in atlanan(yeniden_yaz(kayit["detail"][0], elle.get(h["id"], {}).get(y, ()))[0]))
                      + f"\n  {metin(kayit['detail'][0])}")
    print(f"SONUÇ: ozet ✓ {n} yetenek")
    return 0


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--kaynak", type=Path, default=Path("kaynak"))
    a.add_argument("komut", choices=("ozet", "denetle"))
    a.add_argument("-n", type=int, default=20, help="ozet: en çok kaç yetenek")
    a.add_argument("hero", nargs="*")
    g = a.parse_args(argv)
    try:
        import uret  # döngüsel içe aktarma: uret bu modülü yükler
        def j(ad):
            return json.loads((g.kaynak / ad).read_text(encoding="utf-8"))
        herolar, elle = uret.herolar(j("hero.json"), j("cin.json")), oku()
        yabanci = sorted((set(elle) | set(g.hero)) - {h["id"] for h in herolar})
        if yabanci:
            print(f"SONUÇ: {g.komut} ✗ tanınmayan hero: {', '.join(yabanci)}")
            return 1
        if g.komut == "ozet":
            return ozet(herolar, g.kaynak, elle, g.hero, g.n)
        _, bulgular = paket_sayilari(herolar, g.kaynak, elle)
    except (OSError, ValueError, KeyError) as hata:
        print(f"SONUÇ: {g.komut} ✗ kaynak okunamadı: {type(hata).__name__}: {hata}")
        return 2
    for seviye, ileti in bulgular:
        print(seviye, ileti)
    kirik = sum(s != "·" for s, _ in bulgular)
    print(f"SONUÇ: denetle {'✗' if kirik else '✓'} {sum(map(len, elle.values()))} elle yazım · bulgu {kirik}")
    return 1 if kirik else 0


if __name__ == "__main__":
    sys.exit(main())
