"""Çin resmî veri kitaplığı (K-13): eşya fiyatı, özellikleri ve tarifi buradan; ad, sınır grubu ve etki metni wiki'den.

Eşleme: wiki'nin sayısal kimliği oyunun kimliğidir (`equipId`), ama wiki'de yinelenen ya da yanlış kimlik var. Kimlik
tek ve bir tanık tutuyorsa (fiyat, özellik anahtarları ya da tarif) eşlenir; kalanlar fiyat, özellik anahtarları ve tarifle
tek adaya inerse eşlenir. Eşlenmeyen eşya wiki değeriyle kalır, ⚠ ile listelenir.
"""

import re
from collections import defaultdict

# Açıklamanın ilk bloğundaki özellik satırı: "攻击力 +50 攻击力", "护甲穿透 +6% 护甲穿透率", " +100% 基础生命回复".
SATIR = re.compile(r"^(\S+) \+(\d+(?:\.\d+)?)(%?) \S+$")
YENILENME = re.compile(r"^\s*\+(\d+(?:\.\d+)?)% (基础生命回复|基础法力回复)$")
# Etiket → (düz anahtar, yüzde anahtarı); yüzdesi ya da düzü olmayan yazım biçim değişikliği sayılır.
ETIKET = {
    "攻击力": ("ad", None), "法术强度": ("ap", None), "生命值": ("hp", None), "冷却": ("ah", None),
    "法力值": ("mana", None), "护甲": ("armor", None), "魔法抗性": ("mr", None), "攻击速度": (None, "as"),
    "暴击率": (None, "crit"), "护甲穿透": ("armpenflat", "armpen"), "增加法术穿透": ("mpenflat", "mpen"),
    "移动速度": ("msflat", "ms"), "韧性": (None, "tenacity"),
}
YENILENME_ANAHTARI = {"基础生命回复": "hp5", "基础法力回复": "mp5"}
# Sayı alanları ikinci tanık: alan → (anahtar, bölen). Can çalma, her yönlü emicilik ve iyileştirme gücü resmî
# dosyada sayıyla yok: wiki'den kalır.
ALAN = {
    "ad": ("ad", 10000), "magicAttack": ("ap", 10000), "hp": ("hp", 10000), "mp": ("mana", 10000),
    "armor": ("armor", 10000), "magicBlock": ("mr", 10000), "armorPene": ("armpenflat", 10000),
    "magicPene": ("mpenflat", 10000), "attackSpeed": ("as", 100), "critRate": ("crit", 100),
    "armorPeneRate": ("armpen", 100), "magicPeneRate": ("mpen", 100), "moveSpeed": ("msflat", 100),
    "moveRate": ("ms", 100), "hpRegen": ("hp5", 100), "mpRegen": ("mp5", 100), "ductRate": ("tenacity", 100),
}
BILINMEYEN_ALAN = ("hpRegenRate", "critDamage", "healthPerAttack", "healthPerMagic", "cd")
RESMI_ANAHTAR = {a for d, y in ETIKET.values() for a in (d, y) if a} | set(YENILENME_ANAHTARI.values())
ATLA = {"Recommend"}  # iksirler: pakette yok


def _sayi(metin):
    s = float(metin)
    return int(s) if s.is_integer() else s


def ozellik(kayit):
    """Açıklamanın ilk bloğundan özellikler; tanınmayan etiket ValueError (kaynak biçimi değişti: paket yazılmaz)."""
    sonuc = {}
    for satir in kayit["description"][0].split("\n\n")[0].split("\n") if kayit["description"] else ():
        if m := YENILENME.match(satir):
            sonuc[YENILENME_ANAHTARI[m.group(2)]] = _sayi(m.group(1))
        elif m := SATIR.match(satir):
            if m.group(1) not in ETIKET:
                raise ValueError(f"resmî eşya {kayit['equipId']}: tanınmayan özellik {m.group(1)!r}")
            anahtar = ETIKET[m.group(1)][1 if m.group(3) else 0]
            if not anahtar:
                raise ValueError(f"resmî eşya {kayit['equipId']}: {m.group(1)} beklenmeyen biçimde: {satir!r}")
            sonuc[anahtar] = _sayi(m.group(2))
    return sonuc


def _alanlar(kayit):
    return {a: _sayi(int(kayit[k]) / b) for k, (a, b) in ALAN.items() if kayit.get(k, "0") != "0"}


def esle(esyalar, tablo, liste):
    """Paket id → resmî kayıt. Kimlik eşlemesi hiçbir tanıkla tutmuyorsa (wiki kimliği yanlış) bırakılır."""
    resmi, anahtarlar = {}, {}
    kimlikler = {str(e.get("id")) for e in tablo.values()}
    for c in liste:
        if c["type"] in ATLA:
            continue
        try:
            anahtarlar[c["equipId"]] = set(ozellik(c))
        except ValueError:
            # Eğlence kipinin eşyası (24.12.2026: 2902, bütün özellikler +%10 fiziksel emme): dükkânda yok, paketi durdurmaz.
            if c["equipId"] in kimlikler:
                raise
            continue
        resmi[c["equipId"]] = c
    kimlige = defaultdict(list)
    for e in esyalar:
        kimlige[str(tablo[e["ad_en"]].get("id"))].append(e)
    eslesme = {es[0]["id"]: resmi[i] for i, es in kimlige.items() if len(es) == 1 and i in resmi}

    def tarif(c, eslesme):  # resmî tarifin paket id'leri; eşlenmemiş parça varsa None
        ters = {v["equipId"]: k for k, v in eslesme.items()}
        parcalar = [ters.get(p) for p in c["from"]]
        return None if None in parcalar else sorted(parcalar)

    def tutar(e, c, eslesme):  # kimlik yanında bir tanık: fiyat, özellik anahtarları ya da tarif
        return (int(c["price"]) == e["fiyat"] or (set(e["ozellik"]) & RESMI_ANAHTAR) == anahtarlar[c["equipId"]]
                or bool((t := tarif(c, eslesme)) and t == sorted(e["tarif"])))  # boş tarif tanık değil

    kayit = {e["id"]: e for e in esyalar}
    eslesme = {k: c for k, c in eslesme.items() if tutar(kayit[k], c, eslesme)}
    while True:  # tarif üstteki eşyayı çocuklarından tanır: eşleme yayılana dek
        dolu = {c["equipId"] for c in eslesme.values()}
        puan = {}  # (paket id, resmî id) → 2 boş olmayan tarif aynı + 1 fiyat aynı; özellik anahtarları şart
        for e in (e for e in esyalar if e["id"] not in eslesme):
            ek = set(e["ozellik"]) & RESMI_ANAHTAR
            for i in (i for i in resmi if i not in dolu and anahtarlar[i] == ek):
                t = tarif(resmi[i], eslesme)
                p = 2 * bool(t and t == sorted(e["tarif"])) + (int(resmi[i]["price"]) == e["fiyat"])
                if p:
                    puan[e["id"], i] = p
        # Karşılıklı teklik: adayın en iyisi o eşya, eşyanın en iyisi o aday olmalı (Muramana, Manamune'nin
        # resmî kaydını yalnız fiyatla kapamaz: Manamune tarifle daha yüksek puan alır).
        yeni = {}
        for (k, i), p in puan.items():
            pk = [q for (k2, _), q in puan.items() if k2 == k]
            pi = [q for (_, i2), q in puan.items() if i2 == i]
            if p == max(pk) == max(pi) and pk.count(p) == pi.count(p) == 1:
                yeni[k] = resmi[i]
        if not yeni:
            return eslesme
        eslesme.update(yeni)


def uygula(esyalar, tablo, liste):
    """Eşlenen eşyaya resmî fiyat, özellik ve tarif yazar; (seviye, ileti) listesi döner."""
    eslesme = esle(esyalar, tablo, liste)
    ters = {c["equipId"]: k for k, c in eslesme.items()}
    bulgular, degisen = [], []
    for e in esyalar:
        c = eslesme.get(e["id"])
        if not c:
            continue
        oz = ozellik(c)
        tanik = _alanlar(c)
        fark = sorted(k for k in tanik.keys() & oz.keys() if tanik[k] != oz[k]) + sorted(tanik.keys() - oz.keys())
        if fark:
            bulgular.append(("⚠", f"resmî {e['ad_en']}: açıklama ile sayı alanı ayrışıyor {fark} (açıklama esas)"))
        yabanci = [k for k in BILINMEYEN_ALAN if c.get(k, "0") != "0"]
        if yabanci:
            bulgular.append(("⚠", f"resmî {e['ad_en']}: tanınmayan dolu alan {yabanci}"))
        # Anahtar sırası kaynaktan bağımsız: paket farkı yalnız gerçek değişikliği gösterir.
        yeni = dict(sorted({**{k: v for k, v in e["ozellik"].items() if k not in RESMI_ANAHTAR}, **oz}.items()))
        parcalar = [ters.get(p) for p in c["from"]]
        tarif = e["tarif"] if None in parcalar else parcalar
        if None in parcalar:
            bulgular.append(("⚠", f"resmî {e['ad_en']}: tarif parçası eşlenmedi, wiki tarifi kaldı"))
        if (int(c["price"]), yeni, sorted(tarif)) != (e["fiyat"], e["ozellik"], sorted(e["tarif"])):
            degisen.append(e["ad_en"])
        e["fiyat"], e["ozellik"], e["tarif"] = int(c["price"]), yeni, tarif
    yok = sorted(e["ad_en"] for e in esyalar if e["id"] not in eslesme)
    fazla = sorted(f"{c['name']} ({c['equipId']})" for c in liste if c["type"] not in ATLA and c["equipId"] not in ters)
    if yok:
        bulgular.append(("⚠", f"resmî karşılığı bulunamayan {len(yok)} eşya (wiki değeri kaldı): {', '.join(yok)}"))
    if fazla:
        bulgular.append(("⚠", f"resmîde olup pakette olmayan {len(fazla)} eşya: {', '.join(fazla)}"))
    bulgular.append(("·", f"resmî eşya: {len(eslesme)} eşlendi, {len(degisen)} değeri wiki'den farklı"))
    return bulgular


# ── rünler ───────────────────────────────────────────────────────────────
# Pakette rün sayısı yok: resmî dosya rünün yolunu ve yuvasını verir (esas alınır) ve `attrName` etiketiyle etki
# yargısına ikinci tanık olur. Eşleme sırası: simge adı, Data Dragon'un PC Çince adı, yuvada tek kalan; çözülmeyen
# üçlü gruplar için anlamdan çıkan ad tablosu (resmî ad → wiki adı). Yeni rün ⚠ verir; gerekirse buraya eklenir.
RUN_ADI = {
    "强攻": "Empowerment", "冰霜领主": "Ice Overlord", "连破": "Chain Assault", "凌弱": "Tyrant", "狂妄": "Hubris",
    "公理秘术": "Axiom Arcanist", "植物学家": "Botanist", "海克斯闪现": "Hexflash",
}
YOL = {"RUNE_PATH_KEY_STONE": "keystone", "RUNE_PATH_DOMINATION": "domination", "RUNE_PATH_PRECISION": "precision",
       "RUNE_PATH_RESOLVE": "resolve", "RUNE_PATH_SORCERY": "sorcery"}
# attrName etiketi → kabul edilen etki anahtarları (README "Etkiler"); listede olmayan etiket sınanmaz. Can kazanımı
# yıpratmaya karşı sürdürmeyse `durtme_karsi` aynı etkiyi taşır (Second Wind, Fleet Footwork).
NITELIK = {
    "坦克": "dayanik", "生命": "dayanik", "双抗": "dayanik", "提升双抗": "dayanik", "增加最大生命值": "dayanik",
    "治疗": ("calma", "durtme_karsi"), "回复生命": ("calma", "durtme_karsi"), "提高续航能力": ("calma", "durtme_karsi"), "增加全能吸血": "calma", "参与击败获得回复": "calma",
    "持续作战": "surekli", "爆发伤害": "ani", "消耗": "durtme", "保护": "takim", "提供团队治疗": "takim",
    "增加治疗护盾效果": "takim", "机动性": "hareket", "移动速度": "hareket", "增加移动速度": "hareket",
    "技能急速": "hiz", "额外技能急速": "hiz", "增加技能急速": "hiz", "攻击速度": "saldiri", "增加额外攻速": "saldiri",
    "普攻附带伤害": "saldiri", "普攻触发": "saldiri", "控制": "kontrol", "定身敌人获取护盾": "kontrol",
    "潜行或位移触发": "atilma", "抵抗爆发伤害": "ani_karsi", "受到控制增加坦度": "kk_karsi", "减速抗性": "kk_karsi",
    "增加法力值": "mana",
}


def _sade(metin):
    return re.sub(r"[^a-z0-9]", "", metin.lower())


def _yerinde(c):
    """Rün sayfasında duran kayıt: anahtar rün ya da yuvası olan (yuvasız eski kayıtlar oyundan kalkmış)."""
    return c["type"] == "RUNE_PATH_KEY_STONE" or int(c["primarySlotIndex"]) >= 0


def run_esle(runler, liste, pc_adlari):
    """Paket id → resmî kayıt. pc_adlari: Data Dragon Çince ad → İngilizce ad."""
    resmi = [c for c in liste if _yerinde(c)]
    eslesme = {}

    def ata(x, adaylar):
        adaylar = [c for c in adaylar if c not in eslesme.values()]
        if len(adaylar) == 1 and x["id"] not in eslesme:
            eslesme[x["id"]] = adaylar[0]

    for x in runler:
        ad = _sade(x["ad_en"])
        simge = [c for c in resmi if (s := _sade(c["iconPath"].rsplit("/", 1)[-1].split(".")[0].split("_", 1)[-1]))
                 and len(s) >= 4 and (ad == s or (len(s) >= 5 and ad.startswith(s)) or ad.replace("legend", "") == s)]
        ata(x, simge or [c for c in resmi if _sade(pc_adlari.get(c["name"], "")) == ad
                         or RUN_ADI.get(c["name"]) == x["ad_en"]])
    for x in runler:  # yuvada tek kalan
        ata(x, [c for c in resmi if YOL[c["type"]] == x["yol"] and x["yol"] != "keystone"
                and int(c["primarySlotIndex"]) + 1 == x["yuva"]])
    return eslesme


def run_uygula(runler, liste, pc_adlari):
    """Eşlenen rüne resmî yol ve yuva yazar; (bulgular, eşleme) döner."""
    eslesme = run_esle(runler, liste, pc_adlari)
    bulgular, degisen = [], []
    for x in runler:
        if c := eslesme.get(x["id"]):
            yol, yuva = YOL[c["type"]], 0 if c["type"] == "RUNE_PATH_KEY_STONE" else int(c["primarySlotIndex"]) + 1
            if (yol, yuva) != (x["yol"], x["yuva"]):
                degisen.append(f"{x['ad_en']} {x['yol']} {x['yuva']} → {yol} {yuva}")
            x["yol"], x["yuva"] = yol, yuva
    yok = sorted(x["ad_en"] for x in runler if x["id"] not in eslesme)
    fazla = sorted(f"{c['name']} ({c['runeId']})" for c in liste if _yerinde(c) and c not in eslesme.values())
    if degisen:
        bulgular.append(("⚠", f"resmî rün yeri wiki'den farklı (resmî esas): {'; '.join(degisen)}"))
    if yok:
        bulgular.append(("⚠", f"resmî karşılığı bulunamayan {len(yok)} rün: {', '.join(yok)}"))
    if fazla:
        bulgular.append(("⚠", f"resmîde olup pakette olmayan {len(fazla)} rün (resmi.py RUN_ADI): {', '.join(fazla)}"))
    return bulgular, eslesme


def run_sina(runler, eslesme):
    """attrName etiketinin beklediği etki anahtarı rünün etkisinde yoksa ⚠ (yargı gözden geçirilir)."""
    eksik = []
    for x in runler:
        if c := eslesme.get(x["id"]):
            for etiket in re.split(r"[、,，]", c["attrName"]):
                kabul = NITELIK.get(etiket.strip(), ())
                kabul = (kabul,) if isinstance(kabul, str) else kabul
                if kabul and not set(kabul) & set(x.get("etki") or {}):
                    eksik.append(f"{x['id']} {etiket}→{'|'.join(kabul)}")
    return [("⚠", f"resmî rün etiketi etkide yok {len(eksik)}: {', '.join(eksik)}")] if eksik else []


def fark(klasor):
    """Resmî değeri wiki'den farklı eşyalar: (ad, alan, wiki, resmî) listesi."""
    import copy  # noqa: PLC0415 — yalnız komut satırında
    import json  # noqa: PLC0415
    import lua  # noqa: PLC0415
    import uret  # noqa: PLC0415 — uret bu modülü içe aktarır: döngü yalnız çağrıda çözülür
    tablo = lua.oku((klasor / "esya.lua").read_text(encoding="utf-8"))
    esyalar = uret.esyalar(tablo, {})
    wiki = copy.deepcopy({x["id"]: x for x in esyalar})
    uygula(esyalar, tablo, json.loads((klasor / "resmi-esya.json").read_text(encoding="utf-8"))["equipList"])
    sonuc = []
    for x in esyalar:
        w = wiki[x["id"]]
        for alan in ("fiyat", "ozellik", "tarif"):
            a, b = w[alan], x[alan]
            if (sorted(a) if alan == "tarif" else a) != (sorted(b) if alan == "tarif" else b):
                if alan == "ozellik":
                    a = {k: v for k, v in a.items() if b.get(k) != v}
                    b = {k: v for k, v in b.items() if w["ozellik"].get(k) != v}
                sonuc.append((x["ad_en"], alan, a, b))
    return sonuc


if __name__ == "__main__":
    import sys
    from pathlib import Path
    if sys.argv[1:2] != ["fark"]:
        sys.exit("kullanım: python3 resmi.py fark [kaynak-dizini]")
    satirlar = fark(Path(sys.argv[2] if len(sys.argv) > 2 else "kaynak"))
    for ad, alan, a, b in satirlar:
        print(f"{ad} · {alan}: {a} → {b}")
    print(f"SONUÇ: resmi fark ✓ {len({s[0] for s in satirlar})} eşyada resmî değer wiki'den farklı")
