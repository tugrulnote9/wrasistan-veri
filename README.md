# wrasistan-veri

WRAsistan uygulamasının veri paketi: Wild Rift heroları (yetenek ve yapı etiketleriyle), eşyaları (alt eşya ağacı ve etki etiketleriyle), rünleri (etki etiketleriyle) ve koridor istatistiği. Paketi betik üretir ve denetler; üretimde yapay zekâ kullanılmaz (etiketler ve çeviriler oturumda elle yazılır, betik yalnız denetler). Uygulama açılışta `paket/surum.json`'a bakar, yeniyse `paket/veri.json`'u indirir; şema ya da denetim tutmazsa elindeki son sağlam paketle sürer.

WRAsistan Riot Games tarafından onaylanmamıştır ve Riot Games'in ya da League of Legends: Wild Rift'in yapımında ya da yönetiminde yer almış kişilerin görüşlerini yansıtmaz. League of Legends: Wild Rift ve Riot Games, Riot Games, Inc.'in ticari markalarıdır.

## Çalıştırma

```
python3 uret.py --indir          # kaynakları kaynak/ klasörüne indirir, paketi paket/ klasörüne yazar
python3 uret.py                  # indirilmiş kaynaktan yeniden üretir
python3 -m unittest -q           # testler (ağsız)
python3 etiket.py ozet|metin|denetle|muhurle   # hero etiketleri (aşağıda "Etiketler")
python3 etki.py ozet|metin|denetle|muhurle     # eşya ve rün etkileri (aşağıda "Etkiler")
python3 ad_ara.py [AD…]                        # Türkçe adı bulunmayanı resmî yama notlarında arar (ağ ister)
python3 metin.py ozet|ekle|denetle             # eşya ve rün açıklamalarının Türkçesi (aşağıda "Açıklama metinleri")
python3 pasif.py ozet|ekle|denetle             # eşya ve rün pasiflerinin sayısı (aşağıda "Pasifler")
python3 yama_notu.py  # resmî yama notlarından taban değer, yetenek, eşya ve rün sayıları (aşağıda "Yama notundan güncelleme")
python3 oyun.py al DOSYA --yama 7.3 | denetle  # oyunun ekranından okunan değerler (aşağıda "Oyundan okunan değerler")
python3 yetenek_metin.py al DOSYA --yama 7.4 [HERO…] | ozet HERO… | denetle   # yeteneklerin tam metni (aşağıda "Yetenek açıklamaları")
python3 sayi.py ozet|denetle                   # hero taban değerleri ve yetenek sayıları (aşağıda "Sayılar")
python3 komsu.py [AD…]                         # sinyalce en yakın üç mühürlü kayıt (aşağıda "Günlük iş")
python3 prova.py                               # büyük yamanın provası (aşağıda "Büyük yama provası")
python3 telefon.py DURUM                       # aynı iş WRAsistan uygulamasının içinde (K-78): durum dosyasına yazar
python3 gunluk.py                              # günlük yama işi (aşağıda "Günlük iş")
python3 kullanim.py ozet|denetle|muhurle       # miktarın dövüşte kaç kez işlediği (aşağıda "Kullanım sayısı")
```

Çıkış kodu: 0 paket yazıldı · 1 denetim ✗ (paket yazılmaz) · 2 kaynak okunamadı ya da biçimi değişti. İçerik aynıysa `paket/` dosyalarına dokunulmaz (`· değişmedi`); geçici ağ hatasında indirme yeniden denenir. ⚠ satırları paketi durdurmaz; okunur ve gerekirse `ceviri.json` ya da kaynak düzeltilir.

## Günlük iş

`.github/workflows/gunluk.yml` her gün 07:23'te `gunluk.py`'yi çalıştırır: kaynakları indirir, yama notlarını işler (`yama_notu.py`), paketi üretir, testleri koşar. Hepsi geçerse `paket/`, `oyun.json` ve `not.json` commit'lenir; geçmezse yayımlanmaz, uygulama son sağlam paketle sürer.

- **Haber GitHub konusuyla verilir:** paket yayımlanamadıysa "Yama bekliyor" (iş düzelince kendiliğinden kapanır); yeni yamada ya da yeni geçici kayıt çıkınca "Yama 7.4: …". Yeni yamanın konusu notta yeni olup veride bulunmayanı, oyundan kalkanı, kaydı bulunamayan ve sayıya işlenmeyen satırları listeler.
- **Eskiyen etiket işi durdurmaz (WRAsistan K-66):** yama eşyayı kaldırırsa, metnini ya da heronun koridorunu değiştirirse kayıt geçici olur, ⚠ çıkar, paket yayımlanır. Elle yazım yanlışı oturumda `denetle` ile yakalanır (✗).
- **Yama notu okunamazsa iş durmaz:** eldeki düzeltmeler sürer. Notların hiçbirinden değer çıkmazsa site biçimi değişmiştir, bilinen düzeltmeler silinmez.
- **Yeni kayıt geçicidir:** etiketi sinyalden gelir. Oturumda kesinleştirirken `komsu.py` geçici kaydı sinyalce en yakın üç mühürlü kayıtla yan yana basar; şiddet onlarla kıyaslanarak yazılır. Etiketi yazmaz.

## Kaynaklar

| Veri | Kaynak |
|---|---|
| Hero adı, Türkçe unvanı, koridorları, rolleri | ry2x/WildRift-Merged-Champion-Data (`data_tr_TR.json`, `is_wr`); onda henüz olmayan hero `ceviri.json` `hero` kaydıyla resmî listeden (Norra) |
| Koridor istatistiği (bütün rütbeler) | ry2x/WildRift-Merged-Stats-Data (`heroStats.json`) |
| Hero resmi, yama sürümü, yeni hero yoklaması | Çin resmî sitesi (`hero_list.js`) |
| Yetenek metinleri (etiket sinyali; bu metin pakete girmez), taban değerler, yetenek sayıları | Çin resmî sitesi (`hero/<no>.js`) |
| Yetenek açıklaması: oyunun tam metni | `yetenek_metin.json` (kullanıcının oyun videosu, yama 7.3h, 144 hero) |
| Yetenek adı, simgesi ve kısa özeti (Türkçe; özet yalnız tam metin yokken) | Wild Rift sitesi (`wildrift.leagueoflegends.com/tr-tr/champions/<hero>`); adın yazımı Data Dragon `tr_TR` PC adından |
| Temel saldırı ve yetenek menzili | League of Legends Wiki (`Module:ChampionDataWR/data`, `Template:WR Data <hero>/<yuva>`); eksiği Data Dragon |
| Eşya: fiyat, özellikler, alt eşyalar (K-13) | Çin resmî sitesi (`equip/equip.js`); eşlenemeyen eşyada wiki |
| Eşya ve rün: oyunun ekranından okunan değer ve metin (hepsinin önünde) | `oyun.json` (kullanıcının oyun videosu, yama 7.3, 22.12.2026) |
| Hero yeteneği: oyunun ekranından okunup kaynağı düzelten bekleme, bedel, oran ve ad | `oyun.json` `yetenek` (aynı gün, 144 hero, 731 yetenek) |
| Heronun taban saldırı hızı ve resmî dosyanın geride kaldığı taban değerleri | `oyun.json` `taban` (resmî Türkçe yama notları, `yama_notu.py`) |
| Eşya: ad, kademe, türler, sınır grupları | League of Legends Wiki, `Module:WRItemData/data` |
| Rün listesi | League of Legends Wiki, `Template:WR rune path infobox/<yol>` |
| Rün yolu ve yuvası; etki yargısının ikinci tanığı (`attrName`) | Çin resmî sitesi (`rune/rune.js`); eşlemede Data Dragon `zh_CN` PC adları |
| Eşya ve rün açıklaması (Türkçesi `metin.json`) | Çin resmî sitesi (eşyada `description`, ründe `detailInfo`); sayısı boş bırakılmışsa wiki metni |
| Eşya ve rün etki metni (etki sinyali) | League of Legends Wiki: eşya modülünün `effects` alanı, `Template:WR Rune data <ad>` |
| Eşya ve rün resimleri | League of Legends Wiki (dosya adresi API'den doğrulanır) |
| Türkçe eşya ve rün adları | Data Dragon `tr_TR` (son sürüm ve 14.24.1); bulunmayanlar `ceviri.json` (oyunda ya da resmî Türkçe yama notunda görülen ad; `ad_ara.py`) |
| Çapraz denetim (yalnız karşılaştırma, pakete girmez) | Nahilor/WRCalculator- (`items.json`, `runes.json`) |

## Resmî eşleme

`resmi.py`. Wiki'nin eşya kimliği oyunun kimliğidir; kimlik tek ve bir tanık (fiyat, özellik anahtarları ya da boş olmayan tarif) tutuyorsa eşlenir. Yinelenen ya da yanlış kimlikli eşya puanla eşlenir (özellik anahtarları şart; boş olmayan tarif 2, fiyat 1); aday ile eşya karşılıklı en iyi ve tek olmalı, eşleme tarif yoluyla yukarı yayılır. Özellik açıklamanın ilk bloğundan okunur, sayı alanları ikinci tanıktır (ayrışma ⚠, açıklama esas). Can çalma, her yönlü emicilik ve iyileştirme gücü resmî dosyada sayıyla yok: wiki'den kalır. Oyunda farklı okunan alan oyundakidir. Rün: simge adı, PC Çince adı, yuvada tek kalan; çözülmeyenler `RUN_ADI`'nda (resmî ad → wiki adı). Yuvası olmayan resmî rün kaydı oyundan kalkmıştır, sayılmaz.

## Oyundan okunan değerler

`oyun.py`, `oyun.json`: 177 eşya ve 52 rünün oyundaki fiyatı, özellikleri ve açıklaması, okunduğu yamayla. Öncelik: oyunda okunan > resmî dosya > wiki > PC (WRAsistan K-56, K-57). Kaynak yine resmî dosyadır; oyun onu düzeltir, böylece sonraki yamada eski okuma sessizce sürmez.

- **Fiyat ve özellik:** kaynağın yanlış yazdığı alan kaydın `kaynak`ındadır (okuma günündeki kaynak değeri). Kaynak o değerdeyken oyundaki yazılır; kaynak değişirse yeni değeri geçer, ⚠ çıkar.
- **Açıklama ve pasif sayısı:** `metin.json` kaydında `duzelt` (`{"2":[8,9]}`: kaynağın 2. sayısı 8 yazıyor, oyunda 9) ve `ek` (kaynağın hiç yazmadığı sayılar, sona eklenir). Açıklama da pasif de düzeltilmiş kaynağa göre numaralıdır (`metin.sec`).
- **Metin:** oyunun kendi yazısıdır (`"oyun": true`); simge sözcüğe çevrilir (`sade`), sayısı yer tutucudur.
- **Yetenek (K-58):** `yetenek` → hero → yuva → alan yolu → `[kaynak, oyun]`: `{"Norra":{"1":{"cd":[[7,6,5,4],[7.5,6.5,5.5,4.5]]}}}`. Yol `sayi` alanıdır (`cd`, `dolum`, `mana`, `ilk`, `etki.0.oran.ad_ek`…) ya da `ad`; `null` o yanda alan yok demektir. Kaynak kayıttaki değerdeyken oyundaki yazılır; değişirse kaynağınki geçer, ⚠ çıkar. Yalnız ayrılan değer yazılır; Yasuo 3 ve Zoe 2 bilerek dışarıdadır: oyunun yazdığı süre yeteneğin asıl beklemesi değil, girse hasar şişer.
- **`al`** okuma dosyasını (`{"esyalar":[{id,fiyat,ozellik,metin}],"runler":[{id,metin}]}`) alır, sayıları kaynağa bağlar (`bagla`: değer, sonra birim, sonra eldeki sıra). Bağlanamayan sayı ✗: `duzelt` ya da `ek` yazılır, `al` yinelenir.
- **`denetle`** paketi okumayla karşılaştırır: aynı yamada her fark ✗. Paket yeni yamaya geçmişse farklar ⚠: yeniden okunacakların listesi.

Kaynak oyundaki değerin ondalığını atmışsa (9,5 → 9) değer değişmiş sayılmaz, oyundan okunan yazılır (25.12.2026).

## Yama notundan güncelleme

`yama_notu.py` (WRAsistan K-59, K-64). Resmî dosyalar küçük yamaların gerisinde kalır; resmî Türkçe yama notu hepsini yazar. Komut kaynağın yamasından bugüne yayımlanmış bütün notları (7.3, 7.3a… 7.3i) sırayla işler, düzeltmeleri her seferinde baştan kurar. Kaynak 7.3 derken paket son işlenen notun adını taşır (`7.3i`); kaynak 7.4'e geçince pencere 7.4'ten başlar. Elle iş yoktur.

- **Okuma (`not_sayfa.py`):** satırın kaydı sayfanın başlıklarından bulunur: bölüm (şampiyon, eşya, rün) → kayıt → yetenek ya da pasif. Oyun modları (AAA ARAM), kuleler, canavarlar ve büyüler dışarıdadır. Tanınmayan başlığın altı önceki kayda yazılmaz, `not.json`'un `kacan` listesine girer: okunmayan satır sessiz kalmaz. Mod bölümünü yalnız kendi düzeyinde yeni bir kayıt bölümü ya da bilinen bir ad (Sistem, Ek Bilgiler…) bitirir.
- **Büyük yama:** "Taban Can: 600 → 630; Seviye Başına Can: 125 → 140" iki satırdır. Tarif parçalarıyla okunur. "Kaldırılan Eşyalar"daki eşya ve rün `kalkan`a girer, kaynak silmeden paketten düşer (başka eşyanın tarifindeyse kalır); sonraki notta dönerse geri gelir. Notun başka adla andığı eşya ("Kurtuluş": Kefaret) değerlerinden tanınır (`tani`); rününki `NOT_ADI`'dadır. Yeni hero ve eşya veriye kaynakla gelir, nottan kurulmaz.
- **Oyunda okunan üstündür:** `oyun.json`'un yamasına kadarki not, orada kayıtlı eşya ve rüne yazamaz (7.3 notu Kefaret'e %5 kalkan gücü yazıyor, oyunda %8).
- **Yer bulma (`not_esle.py`):** satırın adı yalnız adayları seçer (bekleme süresi, mana, hasar, iyileştirme, kalkan, oran; eşyada fiyat, özellik, pasifin sayısı). Yer, değeri tutan adaydır: nottaki eski ya da yeni değer orada durmalıdır. İki aday tutarsa ya da yarısı eski yarısı yeniyse yazılmaz.
- **Zincir:** notlar sondan başa okunur, her not kendinden sonrakinin eski değerini görür; kaynak kaç yama geride olursa olsun son değere yetişir. Zincirde boşluk varsa (yazılmamış bir değişiklik) eski not o yere yazamaz.
- **Katman (`not.json`):** `deger`: tür → id → yer → `[nottan önceki, son]`; sıra: kaynak → oyunda okunan → yama notu. Veri "önceki" değerden ayrılırsa düzeltme düşer, ⚠ çıkar, sonraki günlük iş yeniler. Eşya ve rün pasifinin sayısı `metin.json`'un sayı sırasıyla yazılır: açıklama da hesap da aynı sayıyı okur.
- **Sayıya işlenmeyen satır kaybolmaz:** hesabın saymadığı değişiklik (menzil, yavaşlatma süresi, canavarlara hasar…) `not.json`'un `satir` listesine, son yamanınkiler paketin `yama_notu` alanına ve günlük işin konusuna girer.
- **Sınama:** `test_not.py` dokuz gerçek notla (7.3a–7.3i). Bütün değerler 7.3a'nın öncesine alınınca 161 değerin 157'si kendiliğinden bugünküne yetişir; kalanı yazılmaz, yanlış yazılan yoktur.
- **Büyük yama provası (`prova.py`, dosya değiştirmez):** paketi bütün notların, 7.3 büyük yaması dahil, öncesine alıp yeniden işler (24.12.2026: 413 değerin 407'si yetişti, 6'sı yazılmadı, yanlış yok); ardından hero, eşya ve rünü kalkan, eklenen, metni ve koridoru değişen bir kaynakla paket üretir, denetim durdurmamalıdır. Okuyucu, eşleyici ya da denetim değişince koşulur. Eski biçimler için `--notlar DİZİN`.

**Taban değerler** ayrı tabloyla okunur ve `oyun.json`'un `taban` bölümüne yazılır: hero → alan → `[kaynak, nottaki]` (`{"Irelia":{"ad":[[58,4.55],[62,4.55]],"hiz_taban":[null,0.656]}}`); `menzil` wiki'nin saldırı menzilini düzeltir.

- **Okuma:** aynı okuyucu; hero adının altındaki "Taban Nitelikler" bölümü ya da başlıksız yazılmış taban satırı (6.0); satır adı `ALAN` tablosundadır. Notun kendi yazım yanlışı `YAZIM`'dadır.
- **Güvenli yazım:** kaynak notun son değerindeyse iş yoktur; eski ya da ara değerindeyse son değer yazılır; hiçbiri değilse dokunulmaz, "bakılacak" çıkar. Paket üretilirken kaynak kayıttaki değerden ayrılırsa nottaki düşer, ⚠ çıkar: sonraki günlük iş yeniler.
- **Notun yazmadığı değer** `OYUNDAN` tablosundadır: oyunun hero ekranında seviye 1 ve 15'te okunur, okunduğu sıradaki son nota bağlanır, sonraki not üstüne yazar (7.3h: Hwei, Rek'Sai, Sylas taban saldırı hızı; Rek'Sai seviye başına can). Ekranda rün payı vardır (Efsane: Çeviklik %3).
- **Taban saldırı hızı yama değişince silinmez:** yeni notlar yazmıyorsa eldeki değer kalır. Hiç bilinmeyen hero 0,625 sayılır, ⚠ çıkar.

## Şema (sürüm 15)

`veri.json` (kayıt başına bir satır):

| Alan | Anlam |
|---|---|
| `sema` | şema sürümü; uygulama tanımadığı sürümü yüklemez |
| `yama` | oyun yaması: Çin resmî listesi, işlenen yama notu ondan yeniyse notun adı (`7.3i`) |
| `buyume` | 15 sayı: seviye n değeri = taban + artış × `buyume[n−1]` (bütün herolarda aynı; 0 … 14) |
| `herolar[]` | `id` (İngilizce, kalıcı), `ad`, `unvan` (Türkçe), `koridorlar` (`top` `jungle` `mid` `ad` `support`), `roller` (`assassin` `fighter` `mage` `marksman` `support` `tank`), `resim` (adres ya da null), `no` (oyun içi sayı), `etiket` ve `yapi` (aşağıda "Etiketler"), `gecici` (etiket sinyalden önerildi ya da mühründen sonra yetenek değişti), `kaynak` (`mana` ya da `yok`: resmî hero dosyasının `mp` alanından; enerji, can ya da öfke kullanan hero `yok`), `yetenek`, `yetenek_metin`, `yetenek_resim` (yuva `I` `1`–`4` → Türkçe ad, açıklama, simge adresi; aşağıda "Yetenekler"), `taban` (ya da null) ve `sayi` (aşağıda "Sayılar"), `menzil` (aşağıda "Menzil") |
| `esyalar[]` | `id` (İngilizce addan), `ad` (Türkçe, yoksa İngilizce), `ad_en`, `fiyat` (toplam altın), `kademe` (1–4), `turler` (`physical` `magical` `defense` `support`; hasar türü özellikten gelir, hasar özelliği yoksa wiki menüsünden), `bot`, `ozellik` (wiki kısaltması → sayı: `ad` `ah` `ap` `armor` `armpen` `armpenflat` `as` `crit` `hp` `hp5` `hsp` `lifesteal` `mana` `mp5` `mpen` `mpenflat` `mr` `ms` `msflat` `omnivamp` `tenacity`), `tarif` (alt eşya id'leri), `sinir` (aynı gruptan tek eşya), `donusur` (dönüştüğü eşyanın id'si ya da null), `resim`, `etki` (anahtar → 1–3; aşağıda "Etkiler"), `birikir` (null ya da `{tur, ozellik}`; aşağıda "Biriken eşya"), `gecici`, `metin` (Türkçe açıklama, satır başına bir etki; yoksa null) ve `metin_eski` (kaynak anlatım değişti, metin önceki paketten; aşağıda "Açıklama metinleri"), `pasif[]` (aşağıda "Pasifler"; alanlar `tur` `kim` `taban` `oran` `olcu` `kat` `tetik` `n` `pencere` `cd` `sure` `birikim`) |
| `runler[]` | `id`, `ad`, `ad_en`, `yol` (`keystone` `domination` `precision` `resolve` `sorcery`), `yuva` (anahtar rün 0, öteki 1–3), `resim`, `etki`, `gecici`, `metin`, `metin_eski`, `pasif[]` |
| `istatistik` | koridor → hero id → `[kazanma %, seçilme %, yasak %]` |
| `yama_notu[]` | önceki yamadan (`surum.json` `onceki`) sonra değişip sayıya işlenmeyen satırlar: `yama`, `tur` (`hero` `esya` `run`), `id`, `satir` |

`surum.json`: `sema`, `yama`, `uretim` (UTC), `sha256` ve `boyut` (`veri.json`'un baytları); varsa `onceki`: `{yama, sha256}`, bir önceki yamanın son paketi (`onceki.json`). Uygulama yamada değişenleri ikisini karşılaştırarak listeler. Yama ilerleyince `uret.py` yazar; şeması eskiyse duyurulmaz.

Şema değişirse `sema` artar; uygulama yeni şemayı tanıyan sürüme geçene dek eski paketle sürer. Uygulama tanımadığı sınıf, ölçek, sapma ya da etki anahtarını görürse paketi reddeder: anahtar eklemek de `sema`'yı artırır.

Wiki verisinin bilinen kusurları kuralla giderilir (elle liste yok): sınır grubunun iki yazımından sık olanı esas alınır; kademe 4 eşya tek parçalı tarifindeki eşyanın `donusur`'udur; botun kademesi tarifindeki bottan türer (Boots of Speed 1, ondan yapılan 2, onun yükseltmesi 3).

## Yetenekler

`yetenek.py`. Wild Rift'in Türkçe sitesindeki hero sayfası beş yuvanın adını, açıklamasını ve simgesini oyunun yuva sırasıyla verir (PC'den ayrılan heroda da: Shyvana, Wukong); 144 heronun hepsinde tam (21.12.2026). Site adları büyük harfle yazar: aynı adın PC'deki yazımı alınır, yoksa Türkçe başlık yazımına çevrilir. Açıklama (kısa özet) olduğu gibi alınır; yalnız etiket, boş satır ve kaçış artığı temizlenir. Oyunun tam metni okunmuş yetenekte yerini o alır (aşağıda). Site okunamazsa, biçimi değişirse ya da bir alan beş yuvada tam değilse paket durmaz; o alan önceki paketten sürer ve ⚠ çıkar. `+` yuvasının adı yoktur.

### Yetenek açıklamaları

`yetenek_metin.py`, `yetenek_metin.json` (WRAsistan K-68). Pakete giren `yetenek_metin`, oyunun kendi yazısıdır; sayıları canlıdır. Kayıt: hero → `yama` (okunduğu yama) ve yuva → `iz`, `tr`, `sayi`. `tr`deki `{n}`, `sayi`nin n. ögesidir:

- **Yol** (`"etki.0.taban"`, `"etki.0.oran.ad*100"`, `"dolum"`): paketteki yetenek sayısı. Kaynak ya da yama notu değiştirince metin de değişir, elle iş yoktur.
- **Okunan değer** (`35` ya da `[2,2.5,3,3.5]`): hesabın saymadığı süre, yavaşlatma, menzil. Yama notunda yalnız sayısı değişen satır, sözü ve değeri tutan tek yere yazılır (`not.json`: `"3.metin.1": [eski, yeni]`); metin o nottan sonra okunmuşsa yazılmaz. Satır "Bu yamada" listesinde notun yazısıyla görünmeyi sürdürür.

Kurallar:

- **Bütün kademeler yazılır** (kullanıcının seçimi): "Fiziksel Hasar (40/80/120/160 + %40 Saldırı Gücü)". Oyunun o anki seviye ve eşyayla hesapladığı toplam (66) düşer, formülü kalır. Seviyeyle büyüyen sayı aralığıyla yazılır: "30 ila 226 Can (seviyeye göre)".
- **İkinci biçimin** (Rek'Sai, Nidalee, Jayce, Rell) metni ilkinin ardına adıyla eklenir; sayıları pakette olmadığından hepsi okunan değerdir.
- **Mühür (`iz`):** kaynağın sayılar dışındaki özeti. Anlatım değişirse ya da yolun yeri kalmazsa sitenin kısa özeti yazılır, ⚠ çıkar: eski anlatım yeni yeteneğin üstünde durmaz. Yeni heroda da özet durur.
- **Yeni okuma:** WRAsistan `hero-oku` → `yetenek_metin.py al <hero-metin.txt> --yama 7.4 HERO…` (yalnız değişen herolar: ötekilerin sayısı okundukları yamanındır) → "bakılacak" satırları gözle okunur, yanlış bağlanan `KADEME`ye yazılır → `uret.py` → `denetle`.

## Sayılar

`sayi.py`. Resmî hero dosyasından, her üretimde yeniden okunur; elle yazılmış sayı yoktur. Taban değerin düzeltmesi: "Yama notundan güncelleme".

`taban`: alan → `[seviye 1, seviye başına artış]`: `ad` `hp` `zirh` `direnc` `mana` (manasızda yok) `can_yen` `mana_yen` `hiz` (ek saldırı hızı, yüzde); tek değer: `yuru` (hareket hızı), `hiz_taban` (taban saldırı hızı). Saldırı hızı = `hiz_taban` × (1 + ek yüzde): eşyadan gelen ek de aynı tabanla çarpılır. Taban heroya özgüdür ve yama notundan gelir; oyunda Garen, Vel'Koz, Malphite ve Maokai seviye 1 ve 15'te birebir tuttu (22.12.2026). Can, mana, zırh, direnç, saldırı gücü ve yenilenmeler de oyunda tuttu (oyun küsuratı yukarı yuvarlar); hareket hızı da tuttu (Garen koridorda 350; üste oyun geçici hız artışıyla ≈ 200 fazla gösterir).

`sayi`: yuva (`I` `1`–`4`) → aşağıdaki alanlar; kademeyle değişmeyen değer tek sayı, değişen dizidir.

| Alan | Anlam |
|---|---|
| `cd` `dolum` `mana` | bekleme süresi, yük dolma süresi (sn.), mana bedeli; `ilk`: kaynak yalnız ilk kademeyi yazmış |
| `etki[]` | metindeki sırayla her miktar: `tur` (`fiz` `buyu` `gercek` `karma`: yarı fiziksel yarı büyü, `iyi` `kalkan`), `taban`, `oran`, `olcu`, `artar` |
| `oran` | özellik → çarpan: `ad` `ad_ek` `ap` `hp` `hp_ek` `zirh` `zirh_ek` `direnc` `direnc_ek` `mana` `mana_ek` `kritik` `hiz_ek` `yuru_ek` `delme` `hedef_hp` (hedefin azami canı) `yuk` (birikim başına); `_ek`: eşya ve rünle gelen kısım |
| `olcu` | varsa `taban` yüzdedir, `oran` özelliğin birimi başına yüzde puan: hedefin canı `azami` `simdiki` `eksik`, heronun kendi canı `oz_azami` `oz_simdiki` `oz_eksik`, verilen hasar `verilen` |
| `kez` `nasil` `yerine` `surer` `ulti` | miktarın dövüşte kaç kez işlediği (aşağıda "Kullanım sayısı"); yoksa bir kullanımda bir kez |
| `artar` | seviyeyle büyür: seviye 1'den 15'e eklenen; null: kaynak ne kadar olduğunu yazmıyor |
| `eksik` | yeteneğin bir etkisi okunamadı; uydurulmaz, hesap o yetenekte etikete döner |

- **Miktar listesi toplam değildir:** ikinci hâl, yüklenmiş uç, yan hedef ve her vuruş ayrı miktardır; kaçının sayılacağı `kullanim.json`dadır. Minyon ve canavar miktarları, sınırlar alınmaz.
- **Sağlama:** metindeki görünen sayı seviye 1 değeridir; formül onu vermiyorsa yetenek `·` satırında listelenir (kaynağın eskimiş sayısı, formül esas). Kaynağın düşürdüğü simge de bu sağlamayla bulunur ("40+45%": görünen 40 ise yetenek gücü). Ryze'da düşen simge mana sayıldı (PC'deki ölçeği; oyunda okunmadı).
- **`sayi.json`:** kaynağın düzensiz cümlesi için yeniden yazım, `[kalıp, yerine]`; `N` bir sayıdır ve kaynaktan gelir, elle sayı yazılmaz. Metin değişip kalıp tutmazsa yetenek `eksik` olur ve ⚠ çıkar. Vel'Koz'un ultisi, pasifi dolmuş hedefteki gibi gerçek hasar sayılır.
- Sıra: `sayi.py ozet` (okunamayanlar) → `sayi.json` satırı → `sayi.py denetle` → `uret.py`.

### Kullanım sayısı

`kullanim.py`, `kullanim.json`: bir miktarın, 6 saniyelik ölçü dövüşünde tek hedefe kaç kez işlediği. Yargıdır: resmî metin okunarak elle yazılır, betik sorulacak yeri bulur, denetler, mühürler. Yazım, `etki[]` sırasıyla virgüllü: `"3.75,v.33,1a@iz"`.

| Yazım | Pakette | Anlam |
|---|---|---|
| `2` | `kez` 2 | bir kullanımda iki kez; beklemesi yazılmamış yetenekte ve pasifte dövüş boyunca iki kez |
| `v.33` | `kez` 0,33, `nasil` `saldiri` | temel saldırıların bu payında |
| `t.5` | `kez` 0,5, `nasil` `tum` | yalnız `verilen` ölçüsünde: bütün hasarın bu payı üzerinden (yarı süre etkinse ,5); `v` ile yazılırsa temel saldırı hasarı, düz sayıyla yeteneğin kendi hasarı üzerinden |
| `1a` | ayrıca `yerine` | temel saldırının yerine geçer (miktar saldırının kendisini de içerir) |
| `5y` | ayrıca `surer` | dövüşe yayılır: hedefin 4 saniye ve üstü alanda, ışında ya da çağrının yanında kalması gerekir (hedefe yapışan yanma sayılmaz). Uygulama üç saniyelik tam komboda yarısını sayar |
| `1+2u` | `kez` 1, `ulti` 2 | son yetenek kullanılınca iki kez daha: onun vuruşlarıyla dolan pasif (Vel'Koz; oyunda okundu, WRAsistan K-71) |

- **0:** öteki hâl (dönüşmüş biçim, yakın ya da uzak seçenek, dolmuş yük, güçlenmiş kullanım), yalnız yan hedefe işleyen, duvar gibi şart isteyen, ölünce ya da dövüş dışında işleyen, üst sınır. İki biçimli heroda ilk biçim sayılır.
- **En az ve en çok** ayrı yazılmışsa yarımşar; kenar ve merkez de öyle. "En çok n" vuruşta tek hedefe işleyebilecek kadarı.
- **Süren alan ve kanal** bütün süresince, en çok 6 sn; hızı yazmayan çağrı saniyede bir vurur. Eksik can başına artış yarı canla hesaplanır.
- **Yetenekle tetiklenen pasif** dövüşte 3 (üç temel yetenek), bekleme süresi varsa ona göre. Birikimin ortası sayılır (5 yükten 3).
- **Yargısız yetenek** (yeni hero, miktar sayısı değişmiş) temkinli sayılır: pasif 0, her türün ilk miktarı 1; ⚠ çıkar. Metnin sayılar dışındaki anlatımı değişirse yargı sürer, ⚠ çıkar.
- Sıra: `kullanim.py ozet` → `kullanim.json` satırı → `kullanim.py muhurle` → `uret.py`.

## Açıklama metinleri

`metin.py`, `metin.json`: eşya ve rünlerin Türkçe açıklaması. Çeviri oturumda elle yapılır, betik çevirmez; sınar, mühürler ve doldurur. Yalnız özellik veren parçanın açıklaması yoktur.

- **Sayı metne yazılmaz:** `{n}`, kaynak metindeki n. sayıdır ve paket üretilirken dolar; yamada yalnız sayı değişirse metin kendiliğinden güncel kalır. Metinde kullanılmayan sayı `atla`da açıkça yazılır: unutulan sayı ✗.
- **Mühür (`iz`):** kaynağın sayılar dışındaki özeti. Anlatım değişince önceki paketin metni `metin_eski` işaretiyle kalır (yeri kayan sayı yanlış yere düşmesin) ve ⚠ çıkar.
- **Terimler tek:** kaynaktaki terimin karşılığı metinde yoksa ✗ (`TERIM`), oyunun Türkçesinde olmayan yazım ✗ (`YASAK`). Terimin kaynağı Wild Rift'in Türkçe sitesi, yoksa Data Dragon `tr_TR`.
- **Kaynak:** resmî metin; sayısı boş bırakılmışsa (`{0}`) `"wiki": true` ile wiki metni. Resmî metnin bozuk yeri (Stridebreaker'da 100 sn.) uydurulmaz, sayısı `atla`ya yazılır; Seraph'ın Şefkati'nin kalkan tabanı (mana) wiki'den ve kullanıcıdan.

Sıra: `metin.py ozet` (çeviri bekleyenlerin kaynağı) → satır dosyası → `metin.py ekle <dosya>` → `uret.py`. Satır: `[w:]id | metin | atlanan sayılar`; ` / ` satır sonu, `w:` wiki kaynağı, sayı değeriyle yazılır (`{12}`), aynı değer birden çoksa kaçıncı olduğu eklenir (`{5#2}`). Örnek: `frozen_heart | {650} birim içindeki rakip şampiyonların saldırı hızını %{25} azaltır.`

## Pasifler

`pasif.py`, `pasif.json`: bitmiş eşyaların, botların ve rünlerin pasifinin sayısı. Açıklamanın (`metin.json`) **her satırı** ya hesaba girer ya da nedeniyle dışarıda kalır; satırı eksik kayıt ✗, yargısız kayıt ⚠: hiçbir pasif sessizce atlanmaz. Sayı `{n}` ile kaynaktan gelir (yamada kendiliğinden güncellenir), çıplak sayı yargıdır. Mühür (`iz`) anlatım değişince kırılır; kayıt önceki paketin pasifiyle sürer ve ⚠ çıkar. Paketteki sıra yazım sırasıdır; satır yapısı pakete girmez.

Yazım: `[kim:]tür değer [*kat …] [@tetik[:n[:pencere]][/bekleme[-son]]] [~süre] [birikim]`, satırda birden çoksa ` ; ` ile. Örnek: `buyu {80}+{9#1}ap @yetenek/{9#2}`.

| Parça | Değer |
|---|---|
| `kim` | `y` yakın dövüşçüye, `m` menzilliye, `f` fiziksel, `b` büyü ölçekliye |
| tür: özellik | `ad` `ap` `hp` `zirh` `direnc` `mana` `as` `ah` `ah_temel` `ah_ulti` `krit` `hsp` `calma` (mutlak sömürü) `kritik_hasari` (kritik vuruşun yüzdesi, 230) |
| tür: hasar | `fiz` `buyu` `gercek` `uyum` (değişken hasar) |
| tür: can | `iyi` `kalkan` `kalkan_fiz` `kalkan_buyu` (yalnız o türü soğuran) |
| tür: çarpan | `artis` (bütün hasarım) `artis_buyu` `artis_yetenek` `artis_saldiri` `artis_ulti` · `kir_zirh` `kir_direnc` (%) `kir_direnc_duz` · `azalt` `azalt_saldiri` `azalt_kritik` (alınan hasar) `kes_as` (rakibin saldırı hızı) |
| tür: öteki | `ulas` (yaklaştırdığı birim) · `durgun` (hasar almadığı sn.) · `can_gucu` (aldığı iyileştirme ve kalkan, yüzde) · `yinele` (isabet etkilerini fazladan kaç kez uygulattığı) |
| değer | taban ya da seviye 1–15 aralığı (`{60}-{210}`), `+` ile ölçekler (`{9}ap`: yüzde 9'u; `ad` `ad_ek` `ad_taban` `ap` `hp` `hp_ek` `hp_taban` `zirh` `zirh_ek` `direnc` `direnc_ek` `mana` `kritik`); `{7}%azami`: hedefin canının yüzdesi (`azami` `simdiki` `eksik` `oz_azami` `oz_eksik`) |
| `*kat` | çarpan: `*3`, `*{4}%` (yüzde dördüncü sayısı), `*-{4}%` (o kadar azı); birden çoksa çarpılır |
| `~süre` | özellikte etkinin sürdüğü saniye; hasar ve `yinele`de sürdüğü her temel saldırıda işler |
| `birikim` | maç boyunca biriken en çok değer: uygulama ölçü anındaki payını sayar |

| Tetik | Ne zaman |
|---|---|
| (yok) | dövüş boyunca |
| `saldiri` `yetenek` `isabet` `[:n]` | temel saldırıda · hasar veren yetenekte · ikisinde; n'de bir |
| `kilic` `ulti` `kk` `atilma` `destek` | yetenekten sonraki saldırıda · ultide · kendi sert kontrolünde · kendi atılmasında · takım arkadaşına iyileştirme ya da kalkanda |
| `aktif` `bir` `az` `oldur` | kullanınca · dövüşte bir kez · kendi canı azalınca · alt edilmeye katılınca |
| `darbe` `vurulunca` | hasar alınca · her rakip temel saldırısında |
| `sn[:n]` `yak:n` | n saniyede bir · yeteneğin n saniyelik yanmasının her saniyesi |
| `dol:n` `dolu:n` `yigin:n` | n saniyede dolarak artan · n saniye dolunca başlayan · n vuruşta dolarak artan |
| `yigin_tam:n` `vurus:n` `vurus_tam:n` `yet_yigin:n` | n vuruşta dolunca başlayan · n temel saldırıda dolarak artan · dolunca başlayan · n yetenekte dolarak artan |
| `esik:n:pencere` | pencere saniyede hedefin canının %n'i kadar hasar verebilen |
| `hedef_alt:n` `hedef_ust:n` `oz_alt:n` `oz_ust:n` | hedefin ya da kendi canı %n'in altında · üstünde |
| `uzak:n` `hedef_can:n` | n birimden uzaktan vuran yetenekle · hedefin ek canına oranla (n'de tam) |

Hesaba girmeyen satır `-neden` yazılır: etkisi `etki`de sayılanlar (`yara` `kalkan_kir` `buyu_kalkani` `arin` `yavaslat` `takim` `metanet` `hareket` `gorus` `mana`), ölçü dövüşünün dışındakiler (`altin` `menzil` `sihirdar` `yenilenme` `orman` `kule` `yan`: yalnız yan hedefe), `sinir` (birlikte alınmama) ve `bagli` (öteki satırda sayıldı).

Sıra: `pasif.py ozet` (yargı bekleyenlerin kaynağı ve açıklaması) → satır dosyası (`id | satır | satır`, sayı değeriyle: `{12}`, `{5#2}`) → `pasif.py ekle <dosya>` → `uret.py`.

## Menzil

`menzil.py`. `menzil`: `v` temel saldırının, `1`–`4` yeteneğin ulaştığı uzaklık (oyun birimi; 25000 bütün harita). Resmî dosyada menzil yok. Sıra: wiki'nin yetenek şablonu (`range`, `target range`), Data Dragon'un PC menzili, wiki'nin etki yarıçapı, temel saldırı menzili. PC'nin 3000 ve üstü sayısı çoğu kez "menzilsiz" demektir: yalnız menzilli heronun ultisinde alınır. Topundan, taretinden ya da atıldığı yerden vuran yeteneğin kaynaktaki sayısı kullanma uzaklığıdır; vurabildiği uzaklık `UZAKTAN` tablosundadır, büyüğü yazılır (Orianna 2: 225 → 1050). **Görüş:** tablonun sayıları PC'den türetildi; PC menzili Wild Rift'inkine yakındır, birebir değildir (Annie'nin temel saldırısı PC'de 625, burada 550).

## Etiketler

Sinyal olgudur: betik resmî yetenek metninde sözcük arar (kitle kontrolü türleri, iyileşme, kalkan, görünmezlik, atılma, can yüzdesi hasarı, hasar türü). Etiket yargıdır: oturumda elle `etiket.json`'a yazılır, hero başına bir satır. Betik yargıyı sinyalle sınar: kaynak gösterilen yetenekte sinyal yoksa ✗ (metin yanlış okunmuşsa düzeltilir; sözcük tablosunun kaçırdığı gerçek bir etkiyse `ek`e gerekçesiyle yazılır).

Sıra: `etiket.py ozet` (etiketsiz heroların sinyali) → satır yazılır → `etiket.py denetle` (✗ ve etiketsiz kalan sinyaller; gerekirse `etiket.py metin <hero>`) → `etiket.py muhurle` (sinyalin izini `iz`e yazar). İz yalnız sinyal kümesi değişince değişir (sayı değişikliği bozmaz); iz tutmayan ya da etiketsiz hero pakette `gecici` olur ve ⚠ ile listelenir. Etiketsiz heronun etiketi sinyalden ve rolden önerilir (K-4).

Şiddet: 0 yok · 1 az · 2 belirgin · 3 heroyu tanımlar. Elle yazım → pakette:

| Alan | Elle | Pakette | Ölçüt |
|---|---|---|---|
| `hasar` | `[7,3,0]` | aynı | olağan build'le verdiği hasarın fiziksel, büyü, gerçek payı; toplam 10 |
| `ani` | 0–3 | aynı | tek kombo ile öldürme: 3 kırılgan hedefi tek komboda indirir, 2 güçlü ama devamı gerekir |
| `surekli` | 0–3 | aynı | uzayan dövüşte hasar: 3 kimliği sürekli hasar, 2 uzun dövüşte güçlü |
| `saldiri` | 0–3 | aynı | hasarın temel saldırıya bağımlılığı: 3 neredeyse tamamı, 2 önemli kısmı |
| `kritik` | 0–3 | aynı | kritik build'i: 3 çekirdek, 2 sık, 1 seçenek |
| `dayanik` | 0–3 | aynı | rakip olarak dayanıklılığı: 3 tank, 2 dövüşçü, 1 kısmen |
| `menzil` | 0–2 | aynı | 0 yakın dövüş, 1 menzilli, 2 uzun menzil (olağan ulaşma mesafesinin dışından vurur) |
| `durtme` | 0–3 | aynı | uzaktan yıpratma (poke) |
| `can_yuzde` `iyilesme` `kalkan` `gorunmez` `hareket` | `"2:I3"` | `{"s":2,"k":"I3"}` | şiddet ve kaynak yetenekler; yoksa yazılmaz. `iyilesme` kendine ya da takıma can kazandırma, `hareket` atılma ve ışınlanma |
| `kk` | `"2 havaya:12 yavas:2"` | `{"s":2,"tur":{"havaya":"12","yavas":"2"}}` | kitle kontrolü: 3 birden çok güvenilir sert kontrol, 2 bir güvenilir sert kontrol, 1 yalnız yavaşlatma ya da zor tutan; türler `sersem` `havaya` (havaya kaldırma, itme, çekme) `kok` `yavas` `sustur` `baski` `korku` `alay` `buyule` `uyut` `kor` `donustur` `yer` |
| `ek` | `{"hareket:2":"gerekçe"}` | — | sinyali olmayan ama doğru olan kaynak; her kayıt gerekçeli |
| `iz` | yalnız `muhurle` yazar | — | etiketlendiği andaki sinyalin izi |

Yetenekler: `I` pasif, `1`–`4` yetenekler, `+` resmî listedeki fazladan kayıt (ikinci kullanım). Etiket yalnız kitten gelir; eşya ve rün etkisi sayılmaz.

**Yapı** (`yapi`): heronun kendi build'inin temeli (rakip tehdit profili değil). Koridor başına bir kayıt, heronun bütün koridorları yazılır. Kaynağın listesinde olmayan koridor (rehberde oynanan çift) yapısı yazılarak eklenir; istatistikte o koridorda seçilme payı en az %1 değilse ✗ (`EK_KORIDOR_PAYI`). Elle `"yapi":{"top":"duellocu fiz kilic isabet +trinity_force @conqueror"}` → pakette `{"top":{"sinif":"duellocu","olcek":"fiz","sapma":["kilic","isabet"],"imza":["trinity_force"],"anahtar":"conqueror"}}`.

| Parça | Değer | Sınama (ölçü) |
|---|---|---|
| sınıf | `nisanci` `suikastci` `duellocu` `dalici` `dev` `oncu` `gardiyan` `ani_buyucu` `savas_buyucusu` `topcu` `buyuleyici` `yakalayici` (Riot'un alt sınıfları; build'in biçimine göre seçilir: tank build'li yakalayıcı `oncu` ya da `gardiyan` yazılır) | heronun rollerinden biri sınıfa uymalı (etiket.py `SINIFLAR`) |
| ölçek | `fiz` `buyu` `karma` (build'in hasar özelliği; `karma` yalnız iki yönü birlikte alan build) | yetenek metnindeki oran toplamlarının yönü (`%攻击力`, `%法术强度`) |
| sapma (0–3) | `mana` (gözyaşı ve mana eşyası ister) `hiz` (yetenek hızı) `isabet` (isabet etkileri) `kilic` (Büyü Kılıcı) `can` (canla ölçeklenir) `calma` (can çalma) `takim` (müttefik iyileştirme ve kalkan gücü) | `mana`: mana kullanır · `isabet`, `kilic`: metinde temel saldırı · `can`: kendi can oranı · `calma`: iyileşme sinyali · `takim`: iyileşme ya da kalkan sinyali · `hiz`: ölçüsüz |
| imza (0–2) | `+eşya_id`; build'in başına sabitlenir. Yalnız türetilen build bilinen çekirdekten saptığında yazılır | id pakette yoksa ⚠ ve yok sayılır |
| anahtar (0–1) | `@rün_id`; anahtar rün türetilmez, bu olur. Yalnız iki bağımsız kaynak aynı anahtarı veriyor ve motor başkasını seçiyorsa yazılır (WRAsistan `veri.anahtar-dayanak`); yazılmazsa pakette alan yoktur | id paketteki anahtar rünlerden değilse ⚠ ve yok sayılır |

Ölçüye uymayan sınıf, ölçek ya da sapma ✗ verir; doğruysa `ek`e `yapi.sinif`, `yapi.olcek` ya da `yapi.<sapma>` anahtarıyla gerekçesi yazılır. `etiket.py ozet <hero>` ölçüyü gösterir. Kritik, temel saldırı bağımlılığı, ani ve sürekli hasar, dayanıklılık ve menzil yapıda yinelenmez: `etiket`ten okunur. Etiketsiz heronun yapısı ilk rolünden ve oran yönünden önerilir (`gecici`).

## Etkiler

Eşya ve rünlerin sayılara sığmayan etkisi (`etki.json`; kayıt başına bir satır, `esya` ve `run` bölümleri). Kalıp heroyla aynı: sinyal olgudur (betik wiki etki metninde, eşyada ayrıca özellik ve sınır grubunda arar), etiket yargıdır (elle), betik sınar ve mühürler. Kapsam: tamamlanmış eşyalar (kademe ≥ 3), botlar ve bütün rünler; ara parçanın etkisi boştur. Dönüşen eşyanın tabanı (Yaklaşan Kış) dönüştüğü eşyanın metniyle birlikte sınanır: build'e taban alınır.

Sıra: `etki.py ozet` (etiketsizlerin sinyali ve sade metni) → satır yazılır → `etki.py denetle` → `etki.py muhurle`. Sinyali olmayan anahtar ✗ verir; doğruysa `ek`e gerekçesiyle yazılır (`{"hiz":2,"yakma":1,"ek":{"yakma":"…"}}`). Etkisiz kayıt boş yazılır (`{}`): etiketsizden ayrılır. İz yalnız sinyal kümesi değişince değişir; izi tutmayan ya da etiketsiz kayıt pakette `gecici` olur, etiketsizin etkisi sinyalden önerilir (güç 2).

Güç: 1 yan etki · 2 belirgin ama koşullu ya da kısmi · 3 kaydın kimliği. Kayıt başına en çok 3 anahtar (en belirginler). Özelliğin (`ozellik`) zaten söylediği yinelenmez: düz delme, can çalma yüzdesi, metanet sayıdan okunur.

### Biriken eşya

Yükü eşyanın kendisi biriktiriyor ve büyümesi kalıcıysa `birikir` yazılır: `{"tur":"zaman","hp":150,"mana":300,"ap":40}`. `tur`: `zaman` süreyle dolar, `olay` öldürme, vuruş ya da yetenekle dolar. Öteki alanlar tam yükün kazandırdığı özelliklerdir (üst sınırı yoksa yazılmaz). Yükü önemsizse `"yok"` (The Collector). Sinyali olup alanı olmayan ya da sayısı metinde bulunmayan eşya `denetle`de ✗, günlük üretimde ⚠ ve `gecici`dir. Yükü alt parçası biriktiren eşya (Tear of the Goddess ailesi) yazılmaz: uygulama onu `donusur`, `tarif` ve `sinir`den türetir. Dövüş içinde dolup sönen yük (Black Cleaver) biriken sayılmaz.

### Anahtarlar

| Eşya anahtarı | Anlam |
|---|---|
| `yara` | iyileşme kesme (Ağır Yara) |
| `kalkan_kir` | rakibin kalkanını küçültür |
| `buyu_kalkani` | gelen ilk yeteneği engeller |
| `durgunluk` | kullanınca hedef alınamaz olur |
| `arin` | kitle kontrolünü siler (kendinden ya da müttefikten) |
| `dirilis` | ölünce diriltir |
| `can_simidi` | can azalınca kalkan ya da iyileşme; ani hasarı zamana yayma (her hasar türüne) |
| `buyu_emer` | yalnız büyü hasarını emen kalkan ya da ek direnç |
| `kritik_kes` | kritik hasarını azaltır |
| `saldiri_kes` | rakibin temel saldırısını zayıflatır (saldırı hızı ya da saldırı hasarı) |
| `diken` | vurana hasar yansıtır |
| `zirh_del` `direnc_del` | yüzdelik delme ya da direnç kırma (dayanıklı rakibe; takımın hasarını büyüten kırma dahil) |
| `can_yuzde` | hedefin canının yüzdesi kadar hasar |
| `yavaslat` | rakibi yavaşlatır |
| `kilic` | Büyü Kılıcı: yetenekten sonraki temel saldırıyı güçlendirir |
| `isabet` | isabet etkisi (her temel saldırıda ek hasar ya da etki) |
| `kritik_guc` | kritik vuruşu güçlendirir |
| `buyu_guc` | büyü gücünü yüzdeyle büyütür |
| `taban_sald` | taban saldırı gücünün payı kadar ek saldırı gücü verir (Sterak's Gage) |
| `ani_vurus` | tek seferde ek hasar, bitirme |
| `yakma` | sürekli hasar: yanma ya da dövüş uzadıkça artan hasar |
| `durtme` | uzaktan yıpratmayı güçlendirir (menzil, uzak atışa ek hasar) |
| `mana_guc` | mana verir ya da manayla güçlenir |
| `can_guc` | kendi canıyla ölçeklenen hasar ya da güç |
| `calma` | özellik dışı can kazanımı (vuruşta iyileşme, yutma) |
| `hiz` | özellik dışı yetenek hızı (ulti hızı, bekleme kısaltma) |
| `takim` | müttefiki iyileştirir, korur ya da güçlendirir |
| `atilma` | hedefe ulaşma: atılma ya da belirgin hız patlaması |
| `saglam` | savunma pasifi: ek direnç, kalkan ya da yenilenme |
| `kontrol` | kendi kitle kontrolüyle tetiklenir |

| Rün anahtarı | Anlam |
|---|---|
| `ani` `surekli` `saldiri` `durtme` | ani hasar · uzayan dövüş · temel saldırı · uzaktan yıpratma oyununu güçlendirir |
| `hasar` | oyun biçiminden bağımsız hasar |
| `dayanik` | dayanıklılık verir |
| `takim` | müttefiki korur, iyileştirir ya da görüş sağlar |
| `hareket` `mana` `hiz` `calma` | hareket hızı · mana · yetenek hızı · can kazanımı |
| `kontrol` | kendi kitle kontrolüyle tetiklenir |
| `atilma` | atılma, ışınlanma ya da görünmezlikle tetiklenir |
| `ani_karsi` `durtme_karsi` `kk_karsi` `dayanik_karsi` | ani hasara · uzaktan yıpratmaya · kitle kontrolüne · çok dayanıklı rakibe karşı |

Anahtar listelerinin tek yeri burasıdır (betikte `etki.py` `ESYA` ve `RUN`); uygulamadaki karşılığı `Etki.kt`.

## Denetim

✗ (paketi durdurur): yaması eldeki paketten eski kaynak; hero < 130, eşya < 100, rün < 45; yinelenen id ya da eşya adı; tanınmayan koridor ya da rol; unvanı olmayan hero; fiyatı olmayan eşya; tarifte bilinmeyen alt eşya; tarif döngüsü; tanınmayan ya da sayı olmayan özellik; 5'ten az bot; boş rün yuvası; 10'dan az anahtar rün; dönüştüğü eşyası pakette olmayan ya da tabanı olmayan kademe 4 eşya; `etiket.json`'da biçim hatası, sinyalsiz kaynak, ölçüye uymayan gerekçesiz yapı; `etki.json`'da bilinmeyen anahtar ya da sinyalsiz etki (mühürden sonra kaynak değiştiyse ⚠).

✗ ayrıca: yeteneklerin %10'undan çoğunun sayısı okunamıyor, taban değer olağan dışı ya da büyüme eğrisi herolarda farklı (kaynak değişti); mühürlü açıklaması kaynakla tutmayan eşya ya da rün; resmî eşya ve rün dosyası yok; resmî açıklamada tanınmayan özellik etiketi (biçim değişti, çıkış 2).

⚠ (okunur; etiketi olup paketten kalkan hero, eşya ve rün; yapısı yazılmamış ya da payı düşen koridor; pasif yargısı bekleyen ya da anlatımı değişen eşya ve rün; menzili bilinmeyen hero; `sayi.json` kalıbı tutmayan yetenek; kullanım sayısı yargısı bekleyen ya da metni değişen yetenek; resmî dosyası olmayan hero; Türkçe metni olmayan ya da kaynağı değişen eşya ve rün; yeteneği sitede eksik hero; çapraz kaynağın bilinen eskimiş kayıtları `CAPRAZ_ESKI`'de susturulur): Çin listesinde olup pakette olmayan hero (yeni hero); resmi olmayan hero, eşya ya da rün; Türkçe adı bulunamayan eşya ya da rün; çapraz kaynakla ad farkı; istatistikte pakette olmayan hero; geçici etiketli herolar; geçici etkili eşya ve rünler; pakette olmayan imza eşyası; resmî karşılığı bulunamayan eşya ya da rün (wiki değeri kalır); resmîde olup pakette olmayan eşya ya da rün; resmî açıklama ile sayı alanının ayrışması; resmî rün yerinin wiki'den farkı; resmî rün etiketinin beklediği etkinin yokluğu.
