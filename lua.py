"""Wiki veri modüllerinin (`return { ... }`) okuyucusu: Lua tablo yazımının veri alt kümesi.

Desteklenen: tablo, ["anahtar"] = değer, ad = değer, sıralı öğe, çift ve tek tırnaklı dize (kaçışlı),
uzun dize [[...]], sayı, true/false/nil, -- ve --[[ ]] yorumları. Kod (fonksiyon, işlem) desteklenmez:
görülürse LuaHatasi, sessiz yanlış okuma yok.
"""

import re

_SAYI = re.compile(r"-?(0[xX][0-9a-fA-F]+|\d+\.?\d*(?:[eE][-+]?\d+)?|\.\d+(?:[eE][-+]?\d+)?)")
_AD = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_KACIS = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "'": "'", "\n": "\n"}


class LuaHatasi(ValueError):
    pass


def oku(metin):
    """`return { ... }` metnini Python değerine çevirir: sıralı tablo → list, öteki tablo → dict."""
    o = _Okuyucu(metin)
    o.bosluk()
    if not o.metin.startswith("return", o.i):
        raise o.hata("'return' bekleniyordu")
    o.i += len("return")
    deger = o.deger()
    o.bosluk()
    if o.i != len(o.metin):
        raise o.hata("tablodan sonra fazla metin")
    return deger


class _Okuyucu:
    def __init__(self, metin):
        self.metin, self.i = metin, 0

    def hata(self, neden):
        satir = self.metin.count("\n", 0, self.i) + 1
        return LuaHatasi(f"satır {satir}: {neden}")

    def bosluk(self):
        m = self.metin
        while self.i < len(m):
            if m[self.i].isspace():
                self.i += 1
            elif m.startswith("--", self.i):
                uzun = re.match(r"--\[(=*)\[", m[self.i:])
                if uzun:
                    son = m.find("]" + uzun.group(1) + "]", self.i)
                    if son < 0:
                        raise self.hata("kapanmayan yorum")
                    self.i = son + len(uzun.group(1)) + 2
                else:
                    satir_sonu = m.find("\n", self.i)
                    self.i = len(m) if satir_sonu < 0 else satir_sonu + 1
            else:
                return

    def deger(self):
        self.bosluk()
        m, c = self.metin, self.metin[self.i:self.i + 1]
        if c == "{":
            return self.tablo()
        if c in "\"'":
            return self.dize()
        if m.startswith("[[", self.i) or re.match(r"\[=+\[", m[self.i:]):
            return self.uzun_dize()
        sayi = _SAYI.match(m, self.i)
        if sayi:
            self.i = sayi.end()
            yazi = sayi.group(0)
            if re.fullmatch(r"-?0[xX][0-9a-fA-F]+", yazi):
                return int(yazi, 16)
            return float(yazi) if re.search(r"[.eE]", yazi) else int(yazi)
        ad = _AD.match(m, self.i)
        if ad and ad.group(0) in ("true", "false", "nil"):
            self.i = ad.end()
            return {"true": True, "false": False, "nil": None}[ad.group(0)]
        raise self.hata(f"değer bekleniyordu: {m[self.i:self.i + 20]!r}")

    def dize(self):
        m, tirnak = self.metin, self.metin[self.i]
        self.i += 1
        parca = []
        while True:
            if self.i >= len(m) or m[self.i] == "\n":
                raise self.hata("kapanmayan dize")
            c = m[self.i]
            if c == tirnak:
                self.i += 1
                return "".join(parca)
            if c == "\\":
                kacan = m[self.i + 1:self.i + 2]
                if kacan not in _KACIS:
                    raise self.hata(f"desteklenmeyen kaçış: \\{kacan}")
                parca.append(_KACIS[kacan])
                self.i += 2
            else:
                parca.append(c)
                self.i += 1

    def uzun_dize(self):
        m = self.metin
        esit = re.match(r"\[(=*)\[", m[self.i:]).group(1)
        bas = self.i + len(esit) + 2
        son = m.find("]" + esit + "]", bas)
        if son < 0:
            raise self.hata("kapanmayan uzun dize")
        self.i = son + len(esit) + 2
        icerik = m[bas:son]
        return icerik[1:] if icerik.startswith("\n") else icerik

    def tablo(self):
        self.i += 1
        sirali, adli = [], {}
        while True:
            self.bosluk()
            m = self.metin
            if m[self.i:self.i + 1] == "}":
                self.i += 1
                break
            if m[self.i:self.i + 1] == "[" and not m.startswith("[[", self.i):
                self.i += 1
                anahtar = self.deger()
                self.bosluk()
                self.bekle("]")
                self.bosluk()
                self.bekle("=")
                self.ekle(adli, anahtar, self.deger())
            else:
                ad = _AD.match(m, self.i)
                sonrasi = ad and re.match(r"\s*=(?!=)", m[ad.end():])
                if sonrasi and ad.group(0) not in ("true", "false", "nil"):
                    self.i = ad.end() + sonrasi.end()
                    self.ekle(adli, ad.group(0), self.deger())
                else:
                    sirali.append(self.deger())
            self.bosluk()
            if self.metin[self.i:self.i + 1] in (",", ";"):
                self.i += 1
            elif self.metin[self.i:self.i + 1] != "}":
                raise self.hata("',' ya da '}' bekleniyordu")
        if sirali and adli:
            raise self.hata("aynı tabloda hem sıralı hem adlı öğe")
        return sirali if sirali or not adli else adli

    def bekle(self, c):
        if self.metin[self.i:self.i + 1] != c:
            raise self.hata(f"'{c}' bekleniyordu")
        self.i += 1

    def ekle(self, adli, anahtar, deger):
        if anahtar in adli:
            raise self.hata(f"yinelenen anahtar: {anahtar!r}")
        adli[anahtar] = deger
