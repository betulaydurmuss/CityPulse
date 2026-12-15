# CityPulse

Türkiye şehirleri için keşif, analiz ve karar destek platformu.

CityPulse bir Veri Madenciliği dersi projesidir. 81 ilin her birinin kendi
sayfası vardır: mekânlar, hava kalitesi, olağan dışı günler, yedi günlük tahmin
ve rapor. Altı pilot şehirde (İstanbul, Ankara, İzmir, Bursa, Antalya,
Eskişehir) bunlara istasyon ölçümleri ve trafik analizi eklenir.

## Fikir

Şehir rehberleri mekânları gösterir. Akıllı şehir panoları ölçümleri gösterir.
İkisi de nerede yaşayacağına, okuyacağına ya da gezeceğine karar veren birine
bir şehirde yaşamanın gerçekte nasıl olduğunu, şehrin çevresindeki illerden
nasıl ayrıldığını ya da çevresinin nereye gittiğini söylemez. CityPulse bu iki
yarıyı birleştirir:

- bir şehirde neler olduğu,
- havasının ve trafiğinin nasıl davrandığı,
- hangi illere benzediği,
- önümüzdeki günlerin ne getireceği.

Her cümle bir sayıya, her sayı da adı verilen bir kaynağa dayanır.

## Neyi yanıtlar

| Soru | Modül | Veri madenciliği yöntemi |
| --- | --- | --- |
| Bu şehirde ne var? | Keşfet | Veri toplama ve bütünleştirme, mekânsal veri |
| Şehir nasıl yaşıyor, nasıl nefes alıyor? | Analiz | Keşifsel analiz, betimsel istatistik |
| Hangi illere benziyor? | Karşılaştır | K-Means, hiyerarşik kümeleme, PCA |
| Olağan dışı bir şey ne zaman oldu? | Olağan dışı günler | DBSCAN; IQR, z-skoru, Isolation Forest ve LOF ile karşılaştırma |
| Bu hafta hava nasıl olacak? | Tahmin | Doğrusal regresyon, Random Forest |
| Yarın hava iyi mi, kötü mü? | Sınıflandırma | Karar ağacı, Random Forest; karışıklık matrisi, F1 |
| Hangi koşullar kirli günle birlikte gelir? | Birliktelik kuralları | Apriori; destek, güven, lift |
| Sonuçta şehir nasıl? | Rapor | Yaşam profili skoru, kurala dayalı yorum |

## Veri kaynakları ve lisanslar

Ham veri hiçbir zaman repoya girmez. Her kaynağın `pipeline/` altında bir indirme
betiği vardır; `make data` (ya da `uv run python -m pipeline`) bunları sırayla
çalıştırır. Yanıtlar `data/cache/` altında önbelleğe alınır, bu yüzden ikinci
çalıştırma kaynaklara gitmez.

| # | Veri | Kaynak | Betik | Kapsam | Lisans |
| --- | --- | --- | --- | --- | --- |
| D1 | Hava kalitesi, model | [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api) (CAMS) | `fetch_air_quality` | PM10, PM2.5, NO₂, O₃, SO₂, CO, toz, Avrupa ve ABD AQI. 81 il merkezi için 2023-01 – 2026-11 saatlik | CC BY 4.0, CAMS ve Open-Meteo anılarak |
| D2 | Hava kalitesi, ölçüm | [Ulusal Hava Kalitesi İzleme Ağı](https://sim.csb.gov.tr/STN/STN_Report/StationDataDownloadNew) | `fetch_stations` | Altı il merkezine 30 km içindeki 85 sabit istasyonun saatlik ölçümleri, 2023-01'den itibaren | Kamu verisi, kaynak belirtilerek |
| D3 | Meteoroloji | [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api) (ERA5) | `fetch_weather` | Sıcaklık, nem, yağış, rüzgâr, basınç, sınır tabaka yüksekliği; saatlik | CC BY 4.0 |
| D4 | Trafik, İstanbul | [İBB saatlik trafik yoğunluğu](https://data.ibb.gov.tr/en/dataset/hourly-traffic-density-data-set) | `fetch_ibb_traffic` | Geohash hücresi ve saat başına hız ve araç sayısı, 2023-01 – 2025-01 | İBB Açık Veri Lisansı |
| D5 | Trafik, şehir özeti | [TomTom Traffic Index 2025](https://www.tomtom.com/traffic-index/) | `data/manual/tomtom_2025.csv` | Sıkışıklık, 10 km yolculuk süresi, zirve saat hızı; 11 Türk şehri | Kaynak belirtilerek, akademik kullanım |
| D6 | Mekânlar ve yeşil alan | OpenStreetMap, [Geofabrik özütü](https://download.geofabrik.de/europe/turkey.html) üzerinden | `fetch_osm` | Türkiye'nin tamamı için 21 POI kategorisi ve park poligonları | ODbL, © OpenStreetMap katkıcıları |
| D7 | Nüfus | [TÜİK Nüfus İstatistikleri Portalı](https://nip.tuik.gov.tr/) (ADNKS) | `fetch_population` | 81 il, 2025'e kadar yayımlanan bütün yıllar | Kamu verisi, kaynak belirtilerek |
| D8 | İllerde Yaşam Endeksi | [TÜİK](https://veriportali.tuik.gov.tr/), bülten 24561; değerler Özbek (2019) Ek 1'den | `data/manual/tuik/life_index_2015.csv` | 81 il, 11 boyutun endeks değerleri (0–1), 2015 | Kamu verisi, kaynak belirtilerek |
| D9 | Şehir tanıtımları | Wikipedia REST API | `fetch_wikipedia` | Türkçe ve İngilizce giriş paragrafı | CC BY-SA 4.0 |
| — | Sınırlar | [geoBoundaries](https://www.geoboundaries.org/) gbOpen ADM1 ve ADM2, il merkezleri Wikidata'dan | `fetch_boundaries` | 81 il, 973 ilçe | ODbL; Wikidata CC0 |

Dört tercihi belirtmek gerekir:

- **OpenStreetMap, Overpass yerine yerel bir özütten okunur.** Herkese açık
  Overpass sunucuları ülke büyüklüğündeki sorguları reddeder. Geofabrik özütü
  aynı veriyi içerir. Hız sınırı yoktur ve sonucu özütün tarihine sabitler.
- **İstasyon verisi portalın kendi uç noktalarından gelir.** Bakanlığın indirme
  sayfası istasyon listesini ve ölçümleri JSON olarak yükler. `fetch_stations`
  aynı uç noktaları çağırır. Her istekte bir istasyonun bir yılını alır ve
  istekler arasında bekler.
- **Model ve ölçüm ayrı tutulur.** CAMS eksiksiz ve uzun bir seri verir, bu da
  tahmin modeli eğitmeye uygundur, ama bir modeldir. Olağan dışı ölçümlerle ilgili
  iddialar istasyon ağına dayanır. İkisi arasındaki fark ayrı bir analiz olarak
  raporlanır.
- **Eski veri etiketlenir.** Yaşam Endeksi 2015 yılına aittir. Her ekran ve
  rapor, her göstergenin yılını değerinin yanında gösterir.

## Modeller nasıl çalışır

Her modelin `reports/` altında verisini, ayarlarını, metriklerini ve
sınırlarını anlatan bir model kartı vardır. Rastgelelik içeren her adımda
`random_state = 42` kullanılır.

- **Kümeleme** (`ml/clustering.py`, [kart](reports/model_card_clustering.md)).
  - **Veri:** 81 ilin tamamı için 18 gösterge: nüfus yoğunluğu, kirleticiler,
    temiz hava günleri, kişi başı olanaklar, durak yoğunluğu ve yeşil alan.
  - **Hazırlık:** Çarpık sütunlara logaritma uygulanır, birbirine çok yakın
    olanlar (r > 0,9) çıkarılır ve hepsi standartlaştırılır.
  - **Model:** K-Means k = 2…8 için çalıştırılır ve Ward kümelemesiyle
    karşılaştırılır. Seçilen k = 4: dirsek noktasıdır ve 3–6 aralığında siluet
    ile Davies–Bouldin sıralamasının birleşiminde en iyisidir.
  - **Çıktılar:** PCA iki boyutlu görünümü verir. Standartlaştırılmış uzaydaki
    Öklid uzaklığı en benzer beş ili verir.
- **Olağan dışı günler** (`ml/anomaly.py`, [kart](reports/model_card_anomaly.md)).
  - **Model:** DBSCAN her şehrin standartlaştırılmış günlük istasyon
    ortalamaları üzerinde çalışır. min_samples = 2 × boyut, eps ise k-uzaklık
    eğrisinin dirsek noktasından alınır.
  - **Karşılaştırma:** IQR, z-skoru, Isolation Forest ve LOF da günleri
    işaretler. Hepsi Jaccard örtüşmesiyle karşılaştırılır.
  - **Açıklama:** İşaretlenen her gün, aynı günün toz, rüzgâr, sınır tabaka ve
    mevsim bilgisiyle açıklanır.
- **Tahmin** (`ml/forecasting.py`, [kart](reports/model_card_forecasting.md)).
  - **Hedef:** Bir ile yedi gün sonrası için günlük PM2.5 ve Avrupa AQI. Her
    ufuk için ayrı bir model kurulur. 81 il tek bir modelde birleştirilir; her il
    bir gösterge sütunuyla ayrılır.
  - **Özellikler:** Altı kirleticinin gecikmeleri ve kayan ortalamaları, hedef
    günün hava durumu ve takvimi, şehir.
  - **Modeller:** Taban çizgileri persistence ve mevsimsel naif tahmindir.
    Modeller doğrusal regresyon, Ridge ve TimeSeriesSplit ile ayarlanmış Random
    Forest'tır.
  - **Değerlendirme:** Test dönemi Haziran 2026 ve sonrasıdır ve eğitimde hiç
    kullanılmaz. Belirsizlik aralığı, ormanın son eğitim katmanındaki
    hatalarından gelir.
- **Sınıflandırma** (`ml/classification/`, [kart](reports/model_card_classification.md)).
  - **Soru:** Yarının günlük PM2.5'i iyi (< 15 µg/m³, DSÖ günlük sınırı), orta
    (15–25) ya da kötü (≥ 25) mü olacak?
  - **Modeller:** Taban çizgileri her gün en sık sınıf ve persistence'tır
    (yarın bugünkü sınıfta kalır). Karar ağacı TimeSeriesSplit üzerinde ızgara
    aramasıyla, macro F1'e göre ayarlanır. Random Forest ve tahmin modelinin
    sayısal çıktısının sınıflara bölünmüşü de karşılaştırılır.
  - **Değerlendirme:** Kötü günler azdır (%5), bu yüzden doğruluk yerine macro
    F1 kullanılır. Karışıklık matrisi ve sınıf başına precision, recall ve F1
    raporlanır.
- **Birliktelik kuralları** (`ml/rules/`, [kart](reports/model_card_rules.md)).
  - **Sepet:** 81 ilin her günü bir sepettir. Öğeler hava koşulları (zayıf
    rüzgâr, alçak sınır tabaka, çöl tozu, yağış, soğuk), takvim (ısınma sezonu,
    hafta sonu) ve hava kalitesi sonucudur (PM2.5 DSÖ sınırının üstünde, temiz
    gün). Rüzgâr ve toz gibi öğeler her ilin kendi dağılımına göredir.
  - **Algoritma:** Apriori projede yazıldı (`ml/rules/apriori.py`) ve kaba
    kuvvet aramayla test edilir. Kuralların sağında yalnız sonuç, solunda yalnız
    koşullar bulunur. Bir koşul eklemek güveni artırmıyorsa uzun kural atılır.
  - **Doğrulama:** Kurallar Haziran 2026 öncesinden çıkarılır ve sonraki
    günlerde yeniden ölçülür.
- **Yaşam profili** (`api/liveability.py`, [kart](reports/model_card_liveability.md)).
  0–100 arası beş boyut vardır: yaşam olanakları, ulaşım, çevre, sosyal yaşam
  ve gelecek eğilimi. Her gösterge 5. ve 95. yüzdeliklerine kırpılır ve min-max
  ile ölçeklenir. Düşük değerin iyi olduğu göstergelerde yön ters çevrilir.
  Genel skor ağırlıklı ortalamadır. Karşılaştır sayfası, ağırlıkları
  okuyucunun seçmesine izin verir.
- **Rapor** (`api/reports/`). Türkçe ve İngilizce Jinja şablonlarından kurala
  dayalı metin üretilir. Her cümle sayılarını veritabanından alır ve hiçbir dil
  modeli kullanılmaz. Aynı rapor, sayfa için JSON olarak, indirmek için de
  ReportLab ile hazırlanmış A4 PDF olarak sunulur.

## Sonuçlar

**Kümeleme.** k = 4'te siluet 0,158, Davies–Bouldin 1,551. Kümeler:

| Küme | İller | Profil |
| --- | --- | --- |
| 1 | 5: Ankara, İstanbul, İzmir, Kocaeli, Yalova | yüksek durak ve nüfus yoğunluğu, en yüksek NO₂ ve SO₂ |
| 2 | 30, çoğu Doğu, İç Anadolu ve Karadeniz | temiz hava (günlerin %90'ı iyi), kişi başı az olanak |
| 3 | 23, Antalya ve Eskişehir dahil | kişi başı çok müze ve restoran |
| 4 | 23, Bursa dahil | en az temiz hava günü (%58), yüksek SO₂ |

İki PCA bileşeni varyansın %54'ünü açıklar. PC1 kirlilik ve yoğunluk, PC2 ise
kişi başı eğitim ve kültür olanaklarıdır.

**Olağan dışı günler.** DBSCAN günlerin %0,4'ünü (Bursa) ile %2,2'sini
(Eskişehir) işaretler. DBSCAN ile en çok Isolation Forest örtüşür (Jaccard
0,54), en az tek değişkenli IQR kuralı örtüşür (0,14). 111 DBSCAN gününün 96'sı
durgun hava, ısınma sezonu ya da toz taşınımıyla açıklanır.

**Tahmin, 1 gün sonrası, test dönemi:**

| Hedef | Persistence MAE | Ridge MAE | Random Forest MAE | RF R² |
| --- | --- | --- | --- | --- |
| PM2.5 (µg/m³) | 2,16 | 2,11 | **1,84** | 0,72 |
| Avrupa AQI | 3,09 | 2,80 | **2,65** | 0,75 |

Sayılar 81 ilin test günlerinin ortalamasıdır. Ormanın PM2.5 hatası, 1 gün
sonrasında persistence'tan %15 düşüktür. Yedi günde fark açılır: 2,78'e karşı
3,84. Orman 1 gün sonrasında PM2.5'te 81 ilin 78'inde, AQI'de 80'inde
persistence'ı geçer. Pilotlardan Antalya ve Eskişehir'de Ridge biraz daha
iyidir.

**Sınıflandırma, yarın, test dönemi** (`notebooks/09_classification.ipynb`):

| Yöntem | Doğruluk | Dengeli doğruluk | Macro F1 | Kötü günlerin yakalanan oranı |
| --- | --- | --- | --- | --- |
| Her gün "iyi" | 0,885 | 0,333 | 0,313 | %0 |
| Persistence | 0,901 | 0,637 | 0,637 | %44 |
| Karar ağacı | 0,868 | 0,721 | 0,621 | %63 |
| Random Forest | 0,900 | 0,640 | 0,645 | %36 |
| Tahmin modeli, sınıflara bölünmüş | **0,917** | 0,648 | **0,675** | %38 |

- **Doğruluk yanıltır.** Her gün "iyi" demek günlerin %88'inde doğrudur ama tek
  bir kötü günü bulmaz.
- **Karar ağacı kötü günlerin %63'ünü yakalar**, persistence %44'ünü. Bunun
  bedeli yanlış alarmdır: ağacın "kötü" dediği günlerin yalnızca %32'si gerçekten
  kötüdür.
- **En iyi sınıflandırıcı, tahmin modelinin sayısal çıktısıdır.** Sayı, günün
  sınıf sınırına ne kadar yakın olduğunu taşır; yalnız etiketle eğitilen model
  bunu kaybeder.

**Birliktelik kuralları** (`notebooks/08_association_rules.ipynb`). 492 sık öğe
kümesinden 52 kural çıkar. En güçlüleri:

| Koşullar | Sonuç | Güven | Lift | Sonraki günlerde lift |
| --- | --- | --- | --- | --- |
| alçak sınır tabaka + çöl tozu + ısınma sezonu | PM2.5 DSÖ sınırının üstünde | 0,73 | 2,97 | 3,57 |
| alçak sınır tabaka + çöl tozu | PM2.5 DSÖ sınırının üstünde | 0,69 | 2,81 | 6,31 |
| çöl tozu + zayıf rüzgâr | AQI orta ya da kötü | 0,62 | 2,74 | 3,85 |
| soğuk + yağış + güçlü rüzgâr | temiz gün | 0,79 | 1,67 | 1,49 |

En güçlü 15 kuralın 13'ü, çıkarıldığı dönemden sonraki günlerde de lift > 1
verir. Tutmayan ikisi ısınma sezonuna bağlıdır; kontrol döneminde ısınma
sezonundan yalnızca Kasım vardır.

**Yaşam profili (eşit ağırlık, 81 il).**

- **Pilotların yeri:** Antalya 66 (2.), Bursa 52 (9.), Ankara 51 (11.),
  İzmir 50 (13.), İstanbul 48 (18.), Eskişehir 37 (36.).
- **Yaşam Endeksi'nin etkisi:** TÜİK'in sağlık ve eğitim alt endeksleri,
  OpenStreetMap'in eksik saydığı hastane ve okulları dengeler. Bursa'nın
  olanaklar skoru 11'den 37'ye, Antalya'nınki 22'den 45'e çıkar. Genel sıralama
  ise az değişir (ρ = 0,98).
- **Kişi başı ölçülerin etkisi:** Bu ölçüler küçük ve turistik illeri öne
  çıkarır; örneğin Nevşehir birinci olur. Model kartı bunu tartışır.
- **Ağırlıklara duyarlılık:** 2.000 rastgele ağırlıklandırmanın %80'inde
  Antalya ilk 9'da kalır, Bursa ise 3. ile 49. arasında değişir. Ortanca ilin
  sırası 22 basamak oynar. Sıralamada ağırlıkları okuyucunun seçmesinin nedeni budur
  (`notebooks/06_liveability.ipynb`).

**İstanbul trafiği** (`notebooks/05_traffic.ipynb`).

- **Gün içi hız:** İş günlerinde ağın ortalama hızı 04:00'te 60 km/s'ten
  18:00'de 52 km/s'e düşer.
- **Tatil ve hafta sonu:** Resmî tatillerde trafik normal bir güne göre %24,
  hafta sonlarında %16 azdır.
- **Trafik ve NO₂:** Günden güne trafik, ölçülen NO₂'yi neredeyse hiç
  açıklamaz (r = 0,08; meteoroloji etkisi çıkarıldıktan sonra da aynı). Buna
  karşılık meteoroloji tek başına R² = 0,46 açıklar. Hafta sonlarında NO₂ yine
  de %12 düşüktür.
- **Veri kırılması:** İBB sayımları Ocak 2024'te kırılır: günde yaklaşık 4
  milyon araç 6,7 milyona çıkar. Bu yüzden defter trafiği yalnızca kayan
  medyana göre karşılaştırır.

**CAMS ve istasyonlar.** CAMS günden güne deseni iyi izler (PM2.5'te r = 0,5–0,8).
İstasyonların yanındaki PM10 ve NO₂'yi ise düşük tahmin eder, çünkü
istasyonlar yol kenarındadır. Bu yüzden olağan dışı günlerle ilgili iddialar
ölçümlere dayanır.

## Ekranlar

| | |
| --- | --- |
| ![Ana sayfa: kümelere göre renklenmiş 81 il](docs/screenshots/home.png) | ![Keşfet: İstanbul haritasında mekânlar](docs/screenshots/explore.png) |
| Ana sayfa: kümelere göre iller, altı pilot işaretli | Keşfet: kategoriye ve ilçeye göre mekânlar |
| ![Analiz: günlük hava kalitesi, model ve istasyonlar](docs/screenshots/analysis.png) | ![Olağan dışı günler takvimi](docs/screenshots/anomalies.png) |
| Analiz: CAMS ve istasyon ağı | Olağan dışı günler: DBSCAN ve diğer yöntemler |
| ![Aralığıyla yedi günlük tahmin](docs/screenshots/forecast.png) | ![Ağırlıklı yaşam profili sıralaması](docs/screenshots/compare.png) |
| Tahmin: %10–90 aralığıyla yedi gün | Karşılaştır: boyutları ağırlıklandır, 81 ili yeniden sırala |
| ![Türkçe akıllı şehir raporu](docs/screenshots/report.png) | |
| Rapor: yaşam profili, PDF olarak da ([İzmir, EN](docs/sample_report_izmir_en.pdf), [Antalya, TR](docs/sample_report_antalya_tr.pdf)) | |

Analiz defterlerinin grafikleri `reports/figures/` altındadır.

## Repo düzeni

```
pipeline/   indirme, temizleme ve özellik betikleri; KDD adımı başına bir tane
ml/         kümeleme, olağan dışı gün tespiti, tahmin, sınıflandırma, birliktelik kuralları
api/        FastAPI uygulaması, yaşam profili ve rapor
worker/     zamanlanmış işler
web/        React + Vite + TypeScript istemci
notebooks/  açıklamalı defterler, 01_eda – 09_classification
data/       raw, interim, processed (repoya girmez) ve manual (elle hazırlanmış küçük tablolar)
models/     eğitilmiş modeller (repoya girmez)
reports/    veri kalitesi raporu, model kartları, grafikler
brand/      logo kiti, tasarım token'ları ve stil rehberi
docs/       ekran görüntüleri ve örnek PDF raporlar
```

## Gereksinimler

- Python 3.12 ve [uv](https://docs.astral.sh/uv/)
- Node 22 ya da daha yenisi
- Docker ve Compose v2

## Yerelde çalıştırma

Temiz bir klonda bütün sistem iki komutla açılır:

```sh
make data                   # indir, temizle, özellikleri üret, sonra modelleri eğit
cp .env.example .env
docker compose up --build   # veritabanı, API, worker, web; ilk açılışta veriyi yükler
```

Uygulama <http://localhost:8080>, API dokümantasyonu
<http://localhost:8080/api/docs> adresindedir. Süreler:

- **Tam indirme:** Ev bağlantısında bir saati aşar. Zamanın çoğunu
  OpenStreetMap özütü ve İBB trafik dosyaları alır.
- **İşleme:** Saniyeler sürer.
- **Tahmin modeli araması:** 81 il için yaklaşık yarım saat sürer.

`make data` iki adımdan oluşur; bunlar tek tek de çalıştırılabilir:

```sh
make fetch                  # bütün kaynaklar, ardından temizleme ve özellikler
make process                # yalnızca data/processed ve veri kalitesi raporu
make models                 # kümeleme, olağan dışı günler, tahmin
```

İşleme adımı şu dosyaları yazar:

- `data/processed/daily.parquet`: il ve gün başına bir satır (81 il).
- `features_daily.parquet`: gecikmeler, kayan ortalamalar ve takvim işaretleri.
- `provinces.parquet`: 81 il.
- `reports/data_quality.md`: veri kalitesi raporu.

Her model `reports/` altına bir kart yazar: `model_card_clustering.md`,
`model_card_anomaly.md`, `model_card_forecasting.md` ve
`model_card_liveability.md`.

`loader` servisi ilk açılışta şemayı kurar ve her şeyi PostGIS'e yükler (yaklaşık
20 saniye). Ardından worker'ın üç işini bir kez çalıştırır; böylece canlı tahmin
ve raporlar hemen oluşur. Sonraki açılışlarda yükleme atlanır. Pipeline yeniden
çalıştırıldıktan sonra elle yeniden yüklemek için `make load` kullanılır. Bu
komut önce `alembic upgrade head`, sonra `python -m api.load` çalıştırır.

Worker konteyneri 81 ili her sabah yeniler:

- **06:30:** önceki günün CAMS hava kalitesini ve meteorolojisini kaydeder,
  yedi günlük tahmin üretir.
- **07:00:** yeni günleri olağan dışı gün modeline göre puanlar: pilotlarda
  son haftanın istasyon ölçümleriyle, diğer illerde CAMS değerleriyle.
- **07:30:** her il için günün raporunu iki dilde yazar.

Worker eğitilmiş modelleri `models/` klasöründen okur. Her iş elle de
çalıştırılabilir:

```sh
uv run python -m worker.main --once refresh   # ya da scan, report
```

Defterler:

- `01_eda` `data/processed` klasörünü okur.
- `02_clustering`, `03_anomaly`, `04_forecasting`, `08_association_rules` ve
  `09_classification` `reports/figures/` altındaki grafikleri çizer.
- `05_traffic`, `06_liveability` ve `07_report` veritabanını okur.
- `07_report` ayrıca `docs/` altındaki iki örnek PDF'i yazar.

Docker olmadan geliştirme için:

```sh
uv sync                     # Python ortamı
DATABASE_URL=postgresql+psycopg://citypulse:change-me@127.0.0.1:5433/citypulse \
  uv run uvicorn api.main:app --reload
cd web && npm install && npm run dev
```

Geliştirme sunucusu `/api` isteklerini `http://localhost:8000` adresine
yönlendirir. Başka bir yere yönlendirmek için `API_URL` kullanılır; örneğin
Compose yığını için `API_URL=http://localhost:8080`.

Web istemcisinin kendi testleri vardır:

```sh
cd web
npm run test                # Vitest birim testleri
npx playwright install chromium
npm run e2e                 # Playwright: her pilot şehrin her sayfası, TR ve EN
```

Uçtan uca testler, sahte bir API ile (`web/e2e/mockApi.ts`) üretim derlemesine
karşı çalışır. Bu yüzden ne veritabanına ne ham veriye ihtiyaç duyar:

- Küçük yanıtlar, `web/e2e/fixtures/api.json` içindeki gerçek API çıktısıdır.
- Uzun günlük seriler belirlenimli olarak üretilir.
- Saat 14 Aralık 2026'ya sabitlenmiştir.

`make lint` ve `make test`, pre-commit kancalarıyla aynı kontrolleri çalıştırır.
API testleri Compose sunucusunda kendi veritabanlarını (`citypulse_test`) kurup
siler. Bu ayar `TEST_DATABASE_URL` ile değiştirilebilir. Sunucu çalışmıyorsa
API testleri atlanır.

### Sürekli entegrasyon

GitHub Actions (`.github/workflows/ci.yml`) her push ve pull request'te
çalışır:

- **Python:** PostGIS servisine karşı ruff, mypy ve pytest.
- **Web:** ESLint, Prettier, tsc, Vitest ve Playwright.
- **Güvenlik:** bütün geçmiş üzerinde gitleaks; çalışma zamanı bağımlılıklarında
  pip-audit ve npm audit.
- **Docker:** her imaj derlenir.

CodeQL; Python, TypeScript ve workflow dosyalarını her hafta ve her push'ta
tarar. Dependabot yalnızca güvenlik güncellemeleri için pull request açar.
Sürüm yükseltmeleri sabitlenmiş yığına karşı elle yapılır.

## Sınırlılıklar

- **CAMS bir modeldir.** Eksiksiz ve tutarlıdır, bu yüzden tahmine uygundur.
  Ama kabadır ve yol kenarı kirliliğini düşük tahmin eder. Bu nedenle olağan dışı
  günler istasyon ölçümlerinde aranır ve ikisi arasındaki fark raporlanır.
- **Tahmin, yeniden analiz meteorolojisiyle eğitilir.** Canlı kullanımda hedef
  günün hava durumu bir tahminden gelir; bu yüzden canlı hatalar test
  hatalarından biraz büyük olur.
- **İstasyon kapsamı şehirden şehre değişir.** İzmir'in kullanılabilir gün
  sayısı daha azdır (1.001). Antalya'da NO₂ günlerin %60'ından azında
  ölçüldüğü için Antalya taramasında NO₂ kullanılmaz.
- **Trafik verisi sınırlıdır.** Saatlik veri yalnızca İstanbul için vardır
  (İBB, Ocak 2025'e kadar). Diğer pilotlarda yalnızca TomTom 2025 özeti vardır.
- **OpenStreetMap'in eksiksizliği değişir.** Az sayıda mekân, olanakların
  olmadığını değil, haritalamanın eksik olduğunu gösteriyor olabilir.
- **İllerde Yaşam Endeksi 2015 yılına aittir.** TÜİK endeksi bir daha
  yayımlamadı. Veri portalı otomatik indirmeye izin vermediği için 11 boyutun
  il değerleri, TÜİK tablosunu ekinde yeniden yayımlayan Özbek (2019, Ek 1)
  makalesinden alındı (kaynak: `data/manual/README.md`) ve TÜİK'in açıkladığı
  genel endeksle (ör. Isparta 0,6745; Muş 0,2765) karşılaştırılarak doğrulandı.
  Skor yalnızca sağlık ve eğitim alt endekslerini kullanır; rapor yılı yazar.
- **Yaşam profili bir betimlemedir, hüküm değildir.** Ağırlıkları bir tercihtir
  ve kişi başı ölçüleri küçük illeri öne çıkarır.
- **Hiçbiri sağlık tavsiyesi değildir.** Resmî ölçümler havaizleme.gov.tr
  adresindedir.

## Yol haritası

- Yaşam Endeksi'nin güvenlik ve yaşam memnuniyeti boyutlarını da skora
  eklemeyi değerlendirmek (veri yüklü, skor şu an kullanmıyor).
- Belediyelerin açık verisi çıktıkça diğer pilotlar için de saatlik trafik
  verisi eklemek.
- Test hatalarının canlı kullanımla örtüşmesi için eğitim verisine hava tahmini
  hatasını eklemek.
- İstasyon ölçümlerini pilotların ötesine, önce Kocaeli ve Konya'ya taşımak.

## Lisans

Kod MIT Lisansı ile yayımlanır. Veri, kaynağının lisansını korur; veri
kaynakları bölümüne bakın.
