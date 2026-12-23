"""not_sayfa.py ve not_esle.py testleri. Ağsız.

test_not_ornek.json donmuş örnektir: 7.3a–7.3i notlarının başlık ve değişiklik satırları (açıklamasız) ve o notlarda geçen
kayıtların 23.12.2026'daki hâli. Günlük pakete bağlı değildir."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import not_esle
import not_sayfa
from not_esle import BELIRSIZ, DISARIDA, GUNCEL, UYUSMAZ
from not_sayfa import Satir

ORNEK = json.loads((Path(__file__).parent / "test_not_ornek.json").read_text(encoding="utf-8"))

HERO = {"id": "Zed", "ad": "Zed", "yetenek": {"I": "Zayıfı Yok Et", "1": "Keskin Shuriken", "2": "Yaşayan Gölge / Gölge Değişimi", "3": "Kral'ın Kılıcı"},
        "sayi": {"1": {"cd": [7, 6.5, 6, 5.5], "mana": 40, "etki": [
            {"tur": "fiz", "taban": [70, 105, 140, 175], "oran": {"ad_ek": 1}}, {"tur": "iyi", "taban": 5, "olcu": "oz_eksik"}]},
            "I": {"etki": [{"tur": "kalkan", "taban": 77, "artar": None}]}}}
ESYA = {"id": "kilic", "ad": "Kral'ın Kılıcı", "fiyat": 3000, "ozellik": {"ad": 40, "hp": 100}, "metin": "Darbe: 60"}
PAKET = {"herolar": [HERO], "esyalar": [ESYA], "runler": [{"id": "aery", "ad": "Aery", "metin": "x"}]}
METIN = {"esya": {"kilic": ("Darbe: Saldırılar {1} saniyede bir {2} hasar verir (%{3} Can).\nÖfke: {4} saniye {2} Hareket Hızı.", ["60", "60", "5", "8"])}, "run": {}}


def sayfa(*bloklar):
    """("h4", "ZED") ya da düz satır (<p>); "- " ile başlayan madde."""
    parca = [b if isinstance(b, tuple) else ("li", b[2:]) if b.startswith("- ") else ("p", b) for b in bloklar]
    return "<html><script>→ 1</script><body>" + "".join(f"<{t}>{m}</{t}>" for t, m in parca) + \
        '<section id="related-articles"><p>ZED</p><li>Hasar: 1 → 2</li></section></body>'


def oku(*bloklar):
    return [(s.tur, s.id, s.alt, s.taban, s.metin) for s in not_sayfa.oku(sayfa(*bloklar), PAKET).satirlar]


class SayfaTesti(unittest.TestCase):
    def test_baslik_satiri_kayda_baglar(self):
        self.assertEqual(oku(("h2", "ŞAMPİYONLAR"), "ZED", "Uzun açıklama " * 9, "Taban Nitelikler", "- Taban Can: 1 → 2", "KESKİN SHURİKEN", "- Hasar: 3 → 4",
                             ("h2", "EŞYALAR"), ("h4", "KRAL'IN KILICI"), "Taban Nitelikler", "- Bedel: 5 → 6", "DARBE:", "- Hasar: 7 -> 8"),
                         [("hero", "Zed", "", True, "Taban Can: 1 → 2"), ("hero", "Zed", "KESKİN SHURİKEN", False, "Hasar: 3 → 4"),
                          ("esya", "kilic", "", True, "Bedel: 5 → 6"), ("esya", "kilic", "DARBE", False, "Hasar: 7 -> 8")])

    def test_yetenekle_esyanin_adi_ayni(self):
        """Viego'nun yeteneği ile eşya aynı addır: bölüm ve kayıt ayırır."""
        self.assertEqual(oku("ŞAMPİYON DEĞİŞİKLİKLERİ", "ZED", "KRAL'IN KILICI", "- Hasar: 1 → 2")[0][:3], ("hero", "Zed", "KRAL'IN KILICI"))
        self.assertEqual(oku("ZED", "KRAL'IN KILICI", "- Hasar: 1 → 2")[0][:2], ("hero", "Zed"))

    def test_oyun_modu_disarida(self):
        self.assertEqual(oku(("h2", "ŞAMPİYONLAR"), "ZED", ("h3", "AAA ARAM"), ("h1", "Sürpriz"), ("h4", "Şampiyon Dengeleme Değişiklikleri"), ("h5", "ZED"),
                             "- Verilen Hasar: 1 → 2"), [])
        self.assertEqual(len(oku(("h2", "Oyun Modu Değişiklikleri"), "ZED", "- Hasar: 1 → 2", ("h2", "EŞYALAR"), "KRAL'IN KILICI", "- Bedel: 1 → 2")), 1)

    def test_taninmayan_baslik_onceki_kayda_yazdirmaz(self):
        self.assertEqual(oku(("h2", "EŞYALAR"), ("h4", "KRAL'IN KILICI"), ("h4", "YENİ EŞYA"), "- Bedel: 1 → 2"), [])
        self.assertEqual(oku("EŞYALAR", "KRAL'IN KILICI", "YENİ EŞYA", "Taban Nitelikler", "- Bedel: 1 → 2"), [])
        self.assertEqual(oku(("h2", "ŞAMPİYONLAR"), "ZED", ("h2", "SİSTEMLER"), "Kuleler", "- Hasar: 1 → 2"), [])

    def test_buyuk_yamanin_bolumleri(self):
        """Büyük notların (6.0, 6.2, 7.2, 7.3) bölüm biçimleri: kayıt okunur, komşu bölüm karışmaz."""
        zed, kilic = ["ZED", "Taban Nitelikler", "- Taban Can: 1 → 2"], [("h4", "KRAL'IN KILICI"), "Taban Nitelikler", "- Bedel: 1 → 2"]
        for ad, bas in (("ara başlık", [("h2", "ŞAMPİYON DÜZENLEMELERİ"), ("h3", "İLAVE ZIRH DELME DÜZENLEMELERİ")]),
                        ("moddan sonra", [("h2", "Macera Modu"), ("h3", "AAA ARAM"), ("h2", "SİSTEM"), ("h2", "Ek Bilgiler"), ("h3", "Şampiyon Dayanıklılık Düzenlemeler")]),
                        ("sayfa adı", [("h1", "7.4 YAMA NOTLARI - ANA MOD VE MACERA MODLARI"), ("h2", "ŞAMPİYON DEĞİŞİKLİKLERİ")]),
                        ("mod duyurusu", [("h2", "YENİ"), ("h3", "OYUN MODLARI"), ("h4", "RURF"), "ŞAMPİYON DEĞİŞİKLİKLERİ"]),
                        ("çevrilmemiş", [("h1", "7.4 YAMA NOTLARI"), "CHAMPION CHANGES"]),
                        ("yenilenen kahraman", [("h2", "YENİ")])):
            self.assertEqual([x[:2] for x in oku(*bas, *zed)], [("hero", "Zed")], ad)
        for bas in ("ÇİZME DÜZENLEMELERİ", "BÜYÜCÜ EŞYASI GÜNCELLEMELERİ", "Diğer Eşya Düzenlemeleri"):
            self.assertEqual([x[:2] for x in oku(("h1", "EŞYALAR"), ("h3", bas), *kilic)], [("esya", "kilic")], bas)
        self.assertEqual(oku(("h2", "RÜNLER"), ("h3", "BÜYÜCÜLÜK"), ("h4", "Anahtar Rün: AERY"), "- Hasar: 1 → 2")[0][:2], ("run", "aery"))
        for ad, bas in (("mod", [("h1", "KAPIŞMA KARNAVALI 4. SEZON"), ("h1", "Oynanış Düzenlemeleri"), ("h3", "Eşya Düzenlemeleri")]),
                        ("mod, açıklamasından", [("h2", "Sürpriz"), "Aşağıdaki değişikliklerin hepsi yalnızca AAA ARAM için geçerli olacak şekilde hazırlandı.", ("h4", "Eşya Değişiklikleri")]),
                        ("harita", [("h2", "SAVAŞ ALANI DÜZENLEMELERİ"), ("h4", "Kuleler")])):
            self.assertEqual(oku(*bas, *kilic), [], ad)

    def test_bir_satirda_iki_degisiklik(self):
        self.assertEqual([x[4] for x in oku("EŞYALAR", "KRAL'IN KILICI", "Taban Nitelikler", "- Bedel: 1 → 2; Can: 3 → 4", "- Can: 5 → 6 (50 → 60)", "- Vurunca; hasar: 1 → 2")],
                         ["Bedel: 1 → 2", "Can: 3 → 4", "Can: 5 → 6", "Vurunca; hasar: 1 → 2"])

    def test_kacan_satir_haber_verilir(self):
        def kacan(*b):
            return [(s.tur, s.id, s.alt, s.metin) for s in not_sayfa.oku(sayfa(*b), PAKET).kacan]
        self.assertEqual(kacan(("h2", "EŞYALAR"), ("h4", "RUH AKTARIMI"), "Taban Nitelikler", "- Bedel: 1 → 2", "Gölge", "- Hasar: 3 → 4"),
                         [("esya", "RUH AKTARIMI", "", "Bedel: 1 → 2"), ("esya", "RUH AKTARIMI", "Gölge", "Hasar: 3 → 4")])
        self.assertEqual(kacan(("h2", "AAA ARAM"), "ZED", "- Hasar: 1 → 2"), [])  # oyun modu ve harita kaçmış sayılmaz
        self.assertEqual(kacan(("h2", "SAVAŞ ALANI"), ("h4", "Kuleler"), "- Can: 1 → 2"), [])
        self.assertEqual(kacan(("h3", "AAA ARAM"), ("h1", "Bilinmeyen Bölüm"), "- Hasar: 1 → 2")[0][1], "Bilinmeyen Bölüm")

    def test_kalkan_donen_ve_yeni_kayit(self):
        def oku2(*b):
            return not_sayfa.oku(sayfa(*b), PAKET)
        for b in ([("h2", "KALDIRILAN EŞYALAR"), "Kral'ın Kılıcı kimseye yaramıyordu, bu yüzden kaldırdık.", "- KRAL'IN KILICI"],
                  [("h3", "Kaldırılan Eşyalar"), ("h4", "KRAL'IN KILICI")], [("h2", "EŞYALAR"), "KRAL'IN KILICI [Kaldırıldı]"]):
            self.assertEqual(oku2(*b).kalkan, {("esya", "kilic"): True})
        self.assertEqual(oku2(("h3", "AAA ARAM"), ("h4", "Kaldırılan Eşyalar"), "- KRAL'IN KILICI").kalkan, {})
        o = oku2(("h3", "YENİ ŞAMPİYON"), ("h4", "KAYIP HALKA, GNAR"), ("h4", "ÜNVANI, ZED"), ("h3", "YENİ EŞYALAR"), "KRAL'IN KILICI", "RUH AKTARIMI", "Taban Nitelikler")
        self.assertEqual((o.kalkan, o.yeni), ({("esya", "kilic"): False}, ["GNAR", "RUH AKTARIMI"]))
        kalkti, dondu = (oku2(("h3", b), "KRAL'IN KILICI") for b in ("Kaldırılan Eşyalar", "Yeni Eşyalar"))
        self.assertEqual(not_esle.topla([("7.4", kalkti)], PAKET)["kalkan"], {"esya": ["kilic"]})
        self.assertEqual(not_esle.topla([("7.4", kalkti), ("7.4a", dondu)], PAKET)["kalkan"], {})

    def test_yetenek_adi(self):
        for ad, yuva in (("KESKİN SHURİKEN", "1"), ("GÖLGE DEĞİŞİMİ (GÖMÜLÜ)", "2"), ("Yetenek (3)", "3"), ("PASİF", "I"), ("Keskin", None), ("(1) Keskin Shuriken", "1")):
            self.assertEqual(not_sayfa.yetenek_yuvasi(HERO, ad), yuva, ad)


def isle(*satirlar, paket=PAKET, metin=METIN):
    """Tek not; satır: (tür, id, alt, metin)."""
    d, durum = not_esle.isle([("7.3a", [Satir(t, i, a, False, m) for t, i, a, m in satirlar])], paket, metin)
    return {f"{i}.{yer}": x for (_, i), y in d.items() for yer, x in y.items()}, [x for *_, x in durum]


def zed(metin, alt="Keskin Shuriken"):
    return isle(("hero", "Zed", alt, metin))


class EslemeTesti(unittest.TestCase):
    def test_eski_deger_yenilenir(self):
        self.assertEqual(zed("Bekleme Süresi: 7/6,5/6/5,5 sn. → 6 sn."), ({"Zed.1.cd": [[7, 6.5, 6, 5.5], 6]}, [GUNCEL]))
        self.assertEqual(zed("Hasar: 70/105/140/175 + %100 İlave Saldırı Gücü → 80/115/150/185 + %110 İlave Saldırı Gücü")[0],
                         {"Zed.1.etki.0.taban": [[70, 105, 140, 175], [80, 115, 150, 185]], "Zed.1.etki.0.oran.ad_ek": [1, 1.1]})
        self.assertEqual(zed("Eksik Cana Bağlı İyileştirme: %5 → %6")[0], {"Zed.1.etki.1.taban": [5, 6]})
        self.assertEqual(zed("Mana Bedeli: 40 → 45")[0], {"Zed.1.mana": [40, 45]})

    def test_yenisi_varsa_dokunulmaz(self):
        self.assertEqual(zed("İlave Saldırı Gücü Oranı: %90 → %100"), ({}, [GUNCEL]))

    def test_ikisi_de_tutmuyorsa_yazilmaz(self):
        self.assertEqual(zed("Bekleme Süresi: 9 sn. → 8 sn."), ({}, [UYUSMAZ]))
        # Yarısı eski yarısı yeni: kaynak mı not mu yanlış bilinmez (Hwei 3: oyun, notun tersine tabanı değiştirmemişti).
        self.assertEqual(zed("Hasar: 60/95/130/165 + %100 İlave Saldırı Gücü → 70/105/140/175 + %90 İlave Saldırı Gücü"), ({}, [UYUSMAZ]))

    def test_hesapta_olmayan_satir(self):
        for m in ("Yavaşlatma: %70 → %60", "Canavarlara Karşı Hasar: 70 → 60", "Kullanım Menzili: 7 → 6", "Yük: 5 → 6", "Hasar: çok → az", "Saldırı Gücü: 5 → 6",
                  "Yük Başına Bekleme Süresi Azalması: 7 sn. → 6 sn."):
            self.assertEqual(zed(m), ({}, [DISARIDA]), m)
        self.assertEqual(zed("Hasar: 70 → 60", "Bilinmeyen")[1], [DISARIDA])

    def test_iki_yere_uyan_yazilmaz(self):
        h = copy.deepcopy(HERO)
        h["sayi"]["1"]["etki"].append(copy.deepcopy(h["sayi"]["1"]["etki"][0]))
        self.assertEqual(isle(("hero", "Zed", "Keskin Shuriken", "İlave Saldırı Gücü Oranı: %100 → %90"), paket={**PAKET, "herolar": [h]}), ({}, [BELIRSIZ]))

    def test_ayni_yeri_iki_satir_yazabilir(self):
        s = ("hero", "Zed", "Keskin Shuriken")
        self.assertEqual(isle((*s, "Pasif Hasarı: 70/105/140/175 → 60/95/130/165"), (*s, "Aktif Hasarı: 70/105/140/175 → 60/95/130/165")),
                         ({"Zed.1.etki.0.taban": [[70, 105, 140, 175], [60, 95, 130, 165]]}, [GUNCEL, GUNCEL]))

    def test_seviye_artisi_nottan_ogrenilir(self):
        self.assertEqual(zed("Kalkan Değeri: Seviyeye bağlı olarak 77 - 529 → Seviyeye bağlı olarak 80 - 630", "Pasif")[0],
                         {"Zed.I.etki.0.taban": [77, 80], "Zed.I.etki.0.artar": [None, 550]})

    def test_esya(self):
        e = ("esya", "kilic")
        self.assertEqual(isle((*e, "", "Bedel: 3000 → 2.900"), (*e, "", "Saldırı Gücü: 40 → 45"), (*e, "", "Can: 100 → 0"), (*e, "", "Zırh: 0 → 20"))[0],
                         {"kilic.fiyat": [3000, 2900], "kilic.ozellik.ad": [40, 45], "kilic.ozellik.hp": [100, 0], "kilic.ozellik.armor": [0, 20]})
        # Aynı sayı iki yerde: satırın sözü ayırır (60 saniye, 60 hasar); yüzde ve düz sayı karışmaz.
        self.assertEqual(isle((*e, "Darbe", "Hasar: 60 → 75"))[0], {"kilic.metin.2": [60, 75]})
        self.assertEqual(isle((*e, "Darbe", "Can Oranı: %5 → %4,5"))[0], {"kilic.metin.3": [5, 4.5]})
        self.assertEqual(isle((*e, "Darbe", "Can Oranı: 5 → 4"))[1], [DISARIDA])


class ZincirTesti(unittest.TestCase):
    def test_tarif(self):
        parca = [{"id": i, "ad": ad, "fiyat": 1, "ozellik": {}, "tarif": []} for i, ad in (("yay", "Nişancı Yayı"), ("hancer", "Hançer"))]
        paket = {**PAKET, "esyalar": [{**ESYA, "tarif": ["yay", "yay"]}, *parca]}
        def tarif(metin):
            return isle(("esya", "kilic", "", metin), paket=paket)
        self.assertEqual(tarif("Tarif: Nişancı Yayı (1400) + Nişancı Yayı + 500 → Nişancı Yayı (900 Altın) + Hançer (400) + 600 Altın"),
                         ({"kilic.tarif": [["yay", "yay"], ["hancer", "yay"]]}, [GUNCEL]))
        self.assertEqual(tarif("Tarif: Kalkmış Parça (1) + 5 → Nişancı Yayı + Nişancı Yayı"), ({}, [GUNCEL]))
        self.assertEqual(tarif("Tarif: Kalkmış Parça (1) + 5 → Hançer + Hançer"), ({}, [UYUSMAZ]))
        self.assertEqual(tarif("Tarif: Hançer → Bilinmeyen Parça"), ({}, [DISARIDA]))

    def test_baska_adli_esya_degerinden_taninir(self):
        def kacan(ad, *metinler):
            return [Satir("esya", ad, "", True, m) for m in metinler]
        baska = {**ESYA, "id": "baska", "ad": "Başka", "fiyat": 2900}
        uc = ("Bedel: 3100 → 3000", "Saldırı Gücü: 40 → 45", "Can: 100 → 0")
        self.assertEqual(not_esle.tani(kacan("Kurtuluş", *uc), [ESYA, baska]), {"Kurtuluş": "kilic"})
        self.assertEqual(not_esle.tani(kacan("Kurtuluş", *uc[1:]), [ESYA, baska]), {})  # iki satır yetmez
        self.assertEqual(not_esle.tani(kacan("Kurtuluş", *uc), [ESYA, {**ESYA, "id": "esi"}]), {})  # iki eşyaya uyuyor
        self.assertEqual(not_esle.tani(kacan("Kralın Kılıç", uc[0]), [ESYA, baska]), {"Kralın Kılıç": "kilic"})  # adı benziyor

    def test_oyunda_okunan_notun_yazisindan_ustun(self):
        s = [Satir("esya", "kilic", "", True, "Bedel: 3000 → 2900")]
        for yama, yazilir in (("7.4", False), ("7.4a", True)):
            d, durum = not_esle.isle([(yama, s)], PAKET, METIN, ("7.4", {("esya", "kilic")}))
            self.assertEqual((bool(d), durum[0][2]), (yazilir, GUNCEL if yazilir else UYUSMAZ))

    def test_kalkan_paketten_duser(self):
        e = [{"id": "a", "tarif": [], "donusur": "b"}, {"id": "b", "tarif": ["c"]}, {"id": "c", "tarif": []}, {"id": "d", "tarif": ["c"]}]
        b = not_esle.kaldir(e, [], {"kalkan": {"esya": ["b", "c", "yok"]}})
        self.assertEqual([x["id"] for x in e], ["a", "c", "d"])  # c, d'nin tarifinde duruyor
        self.assertIsNone(e[0]["donusur"])
        self.assertEqual([s for s, _ in b], ["⚠", "·"])

    def zincir(self, fiyat, *degisim, ad="Bedel"):
        p = {**PAKET, "esyalar": [{**ESYA, "fiyat": fiyat}]}
        d, durum = not_esle.isle([(f"7.3{'abcdef'[n]}", [Satir("esya", "kilic", "", True, f"{ad}: {x}")]) for n, x in enumerate(degisim)], p, METIN)
        return d.get(("esya", "kilic"), {}).get("fiyat"), [x for *_, x in durum]

    def test_kac_yama_geride_olursa_olsun_yetisir(self):
        for ilk in (3000, 2900, 2800):
            self.assertEqual(self.zincir(ilk, "3000 → 2900", "2900 → 2800", "2800 → 2700"), ([ilk, 2700], [GUNCEL] * 3))
        self.assertEqual(self.zincir(2700, "3000 → 2900", "2900 → 2800", "2800 → 2700"), (None, [GUNCEL] * 3))

    def test_geri_alinan_degisiklik(self):
        self.assertEqual(self.zincir(3000, "3000 → 2900", "2900 → 3000"), (None, [GUNCEL] * 2))
        self.assertEqual(self.zincir(2900, "3000 → 2900", "2900 → 3000")[0], [2900, 3000])

    def test_zincirde_bosluk_varsa_eski_not_yazamaz(self):
        self.assertEqual(self.zincir(3000, "3000 → 2900", "2500 → 2600"), (None, [UYUSMAZ] * 2))


class GercekNotTesti(unittest.TestCase):
    """7.3a–7.3i: dokuz gerçek not, 210 satır."""

    @classmethod
    def setUpClass(cls):
        cls.paket = {k: ORNEK[k] for k in ("herolar", "esyalar", "runler")}
        with mock.patch.object(not_sayfa, "bloklar", lambda ad: ORNEK["bloklar"][ad]):
            cls.notlar = [(ad, [s for s in not_sayfa.oku(ad, cls.paket).satirlar if not (s.tur == "hero" and s.taban)]) for ad in ORNEK["bloklar"]]

    def yukle(self, duzeltme, yon):
        """Örneğin kopyası, düzeltmelerin [ilk, son] ucuyla."""
        d = not_esle.Defter(self.paket, ORNEK["metin"])
        for anahtar, yerler in duzeltme.items():
            for yer, uc in yerler.items():
                d.yaz(anahtar, yer, uc[yon])
        return {a: [d.kayit[t, x["id"]] for x in self.paket[a]] for t, a in (("hero", "herolar"), ("esya", "esyalar"), ("run", "runler"))}, d.metin

    def test_7_3i_islenir_ve_ikinci_kez_degismez(self):
        d, durum = not_esle.isle(self.notlar, self.paket, ORNEK["metin"])
        self.assertEqual({i for _, i in d}, {"knights_vow", "radiant_virtue", "stormsurge", "Diana", "Alistar", "Seraphine", "Milio", "Ezreal", "Yasuo"})
        self.assertEqual(d["hero", "Ezreal"]["2.etki.0.oran.ad_ek"], [.6, .85])
        self.assertEqual(d["esya", "radiant_virtue"], {"metin.4": [2.5, 2]})
        self.assertGreaterEqual(sum(x == GUNCEL for *_, x in durum), 140)
        self.assertEqual(not_esle.isle(self.notlar, *self.yukle(d, 1))[0], {})

    def test_yedi_yama_geriden_yetisir_yanlis_yazmaz(self):
        """Bütün değerler 7.3a'nın öncesine alınır; dokuz not yeniden işlenince bugünkü değer çıkar ya da hiç yazılmaz."""
        ileri = not_esle.isle(self.notlar, self.paket, ORNEK["metin"])[0]
        bugun = self.yukle(ileri, 1)
        d = not_esle.Defter(*bugun)
        for _, satirlar in reversed(self.notlar):
            d.bu_not = {}
            for s in reversed(satirlar):
                d.isle(s)
            d.eskitilen |= d.bu_not
        eski = {}
        for (anahtar, yer), deger in d.eskitilen.items():
            eski.setdefault(anahtar, {})[yer] = [deger]
        yeniden = not_esle.isle(self.notlar, *self.yukle(eski, 0))[0]
        simdi, toplam, yetisen = not_esle.Defter(*bugun), 0, 0
        for anahtar, yerler in eski.items():
            for yer, (deger,) in yerler.items():
                toplam += 1
                if yer in yeniden.get(anahtar, {}):
                    self.assertTrue(not_esle.ayni(yeniden[anahtar][yer][1], simdi.deger(anahtar, yer)), (anahtar, yer))
                    yetisen += 1
        self.assertGreater(toplam, 150)
        self.assertGreaterEqual(yetisen / toplam, .95)


class KatmanTesti(unittest.TestCase):
    def test_kayit_dosyadan_geri_okunur(self):
        d = not_esle.isle([("7.3a", [Satir("esya", "kilic", "", True, "Bedel: 3000 → 2900"), Satir("hero", "Zed", "PASİF", False, "Yük: 5 → 6")])], PAKET, METIN)
        veri = not_esle.kayda(d, "7.3a")
        with tempfile.TemporaryDirectory() as k:
            for v in (veri, not_esle.BOS):
                not_esle.yaz(v, Path(k) / "not.json")
                self.assertEqual(not_esle.oku(Path(k) / "not.json"), v)
            self.assertEqual(not_esle.oku(Path(k) / "yok.json"), not_esle.BOS)
        paket = {**PAKET, "yama": "7.3b"}
        self.assertEqual(not_esle.yamada(veri, "7.3", paket), [{"yama": "7.3a", "tur": "hero", "id": "Zed", "satir": "Zayıfı Yok Et: Yük: 5 → 6"}])
        self.assertEqual(not_esle.yamada(veri, "7.3a", paket), [])
        self.assertEqual(not_esle.yamada(veri, None, paket), [])

    def test_uygulama_yalniz_nottan_onceki_degere(self):
        notlar = {"deger": {"esya": {"kilic": {"fiyat": [3000, 2900], "ozellik.hp": [100, 0], "ozellik.ad": [30, 35]}},
                            "hero": {"Zed": {"1.cd": [[7, 6.5, 6, 5.5], 6], "I.etki.0.artar": [None, 553], "4.cd": [1, 2]}}}}
        e, h = copy.deepcopy(ESYA), copy.deepcopy(HERO)
        bulgu = not_esle.esyaya([e], notlar) + not_esle.heroya([h], notlar)
        self.assertEqual((e["fiyat"], e["ozellik"]), (2900, {"ad": 40}))
        self.assertEqual((h["sayi"]["1"]["cd"], h["sayi"]["I"]["etki"][0]["artar"]), (6, 553))
        self.assertEqual([s for s, _ in bulgu], ["⚠", "·", "⚠", "·"])
        self.assertIn("ozellik.ad", bulgu[0][1])
        self.assertIn("yeri yok", bulgu[2][1])

    def test_aciklama_sayisi(self):
        """Kaynağın sayısı, oyundan düzeltilmiş sayı ve kaynağın yazmadığı ek sayı."""
        elle = {"esya": {"a": {"tr": "{1} {2} {3}", "duzelt": {"2": [8, 9]}, "ek": [4]}}, "run": {}}
        kaynak = {"esya": {"a": ("5 x 8", "")}, "run": {}}
        yeni, bulgu = not_esle.metne(elle, kaynak, {"deger": {"esya": {"a": {"metin.1": [5, 6], "metin.2": [9, 10], "metin.3": [4, 3.5]}, "yok": {"metin.1": [1, 2]}}}})
        import metin
        self.assertEqual(metin.SAYI.findall(metin.sec(yeni["esya"]["a"], kaynak["esya"]["a"])), ["6", "10", "3.5"])
        self.assertEqual((elle["esya"]["a"]["duzelt"], bulgu[0][0]), ({"2": [8, 9]}, "·"))


if __name__ == "__main__":
    unittest.main()
