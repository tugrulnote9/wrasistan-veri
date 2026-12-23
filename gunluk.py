#!/usr/bin/env python3
"""Günlük yama işi: kaynakları indirir, yama notlarından taban değerleri yeniler, paketi üretir ve testlerden geçirir.

Kullanım: python3 gunluk.py [--bildirim DOSYA]      (.github/workflows/gunluk.yml her gün çalıştırır)
Yalnız çalışma klasörünü değiştirir; commit ve konu iş akışınındır. Haber varsa DOSYA'ya yazılır: ilk satır konunun
başlığı, gerisi metni. Yapay zekâ yok (K-4).
Çıkış: 0 paket sağlam (değişmiş ya da aynı) · 1 paket yayımlanmamalı.
Son satır: SONUÇ: gunluk ✓|✗ …
"""

import argparse
import contextlib
import io
import subprocess
import sys
from pathlib import Path

import not_esle
import uret
import yama_notu

KAYNAK, PAKET = Path("kaynak"), Path("paket")
BEKLIYOR = "Yama bekliyor"
EN_COK = 40  # konuya giren en çok satır


def _kos(islev, *arg):
    """(çıkış kodu, yazdığı satırlar); satırlar iş günlüğüne de düşer."""
    yazi = io.StringIO()
    with contextlib.redirect_stdout(yazi):
        kod = islev(*arg)
    print(yazi.getvalue(), end="")
    return kod, yazi.getvalue().splitlines()


def testler():
    s = subprocess.run([sys.executable, "-m", "unittest", "-q"], capture_output=True, text=True)
    satirlar = (s.stdout + s.stderr).splitlines()
    return s.returncode, satirlar


def geciciler(paket):
    return {f"{x['ad']} ({tur})" for tur, alan in (("hero", "herolar"), ("eşya", "esyalar"), ("rün", "runler"))
            for x in (paket or {}).get(alan, ()) if x["gecici"]}


def haber(once, simdi):
    """Yayımlanan pakette oturumu bekleyen iş: yeni yama ya da yeni geçici kayıt; yoksa None."""
    def bolum(baslik, satirlar):
        fazla = [f"- … ve {len(satirlar) - EN_COK} satır daha"] if len(satirlar) > EN_COK else []
        return ["", baslik, *satirlar[:EN_COK], *fazla] if satirlar else []
    yeni_yama = once is not None and once["yama"] != simdi["yama"]
    yeni = sorted(geciciler(simdi) - geciciler(once))
    if not yeni_yama and not yeni:
        return None
    notlar = not_esle.oku() if yeni_yama else not_esle.BOS
    islenmeyen, kacan = ([f"- {x[ad]} · {x['alt']} · {x['metin']}" for x in notlar[alan] if x["yama"] == simdi["yama"]]
                         for alan, ad in (("satir", "id"), ("kacan", "ad")))
    baslik = f"Yama {simdi['yama']}: " + ("yayımlandı" if yeni_yama else "yeni geçici kayıt")
    satirlar = [f"Etiketi geçici, oturumda kesinleşecek: {', '.join(yeni)}." if yeni else "Geçici kayıt yok.",
                *bolum("Notta yeni, veride henüz yok (kaynak ekleyince gelir):", [f"- {ad}" for ad in notlar["yeni"]]),
                *bolum("Oyundan kalktı, öneriden düştü:", [f"- {i}" for k in notlar["kalkan"].values() for i in k]),
                *bolum("Kaydı bulunamayan satırlar (not okuyucusuna bakılacak):", kacan),
                *bolum("Notun sayıya işlenmeyen satırları:", islenmeyen),
                "", "Paket yayımlandı, uygulama kendisi indirir. Sonraki oturum: WRAsistan docs/42 R-8."]
    return "\n".join([baslik, *satirlar]) + "\n"


def durdu(neden, satirlar):
    onemli = [s for s in satirlar if s.startswith(("✗", "SONUÇ", "FAIL", "ERROR"))] or satirlar
    return "\n".join([BEKLIYOR, f"Günlük iş paketi yayımlamadı: {neden}. Uygulama son sağlam paketle sürüyor.", "", "```",
                      *onemli[-EN_COK:], "```"]) + "\n"


def calis():
    """(çıkış kodu, bildirim ya da None, özet)"""
    once = uret._onceki(PAKET / "veri.json")
    try:
        uret.indir(KAYNAK)
    except Exception as hata:  # noqa: BLE001 — kaynak yok ya da biçimi değişti: paket durur, neden konuya yazılır
        ileti = f"✗ {type(hata).__name__}: {hata}"
        print(ileti)
        return 1, durdu("kaynak indirilemedi", [ileti]), "kaynak indirilemedi"
    # Not okunamazsa eldeki taban değerlerle sürülür: yeni yamanın notu veriden sonra da çıkabilir.
    not_kod, _ = _kos(yama_notu.main, ["--kaynak", str(KAYNAK), "--paket", str(PAKET / "veri.json")])
    kod, satirlar = _kos(uret.main, ["--kaynak", str(KAYNAK), "--cikis", str(PAKET)])
    if kod:
        return 1, durdu("denetim geçmedi" if kod == 1 else "kaynağın biçimi değişti", satirlar), "paket üretilemedi"
    kod, satirlar = testler()
    if kod:
        print("\n".join(satirlar))
        return 1, durdu("testler geçmedi", satirlar), "testler geçmedi"
    simdi = uret._onceki(PAKET / "veri.json")
    return 0, haber(once, simdi), f"yama {simdi['yama']} · geçici {len(geciciler(simdi))}" + (" · yama notu okunamadı" if not_kod else "")


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--bildirim", type=Path)
    g = a.parse_args(argv)
    kod, bildirim, ozet = calis()
    if g.bildirim and bildirim:
        g.bildirim.write_text(bildirim, encoding="utf-8")
    print(f"SONUÇ: gunluk {'✗' if kod else '✓'} {ozet}" + (" · bildirim var" if bildirim else ""))
    return kod


if __name__ == "__main__":
    sys.exit(main())
