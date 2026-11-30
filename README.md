# İDDA.AI — Piyasa Analiz Terminali

Futbol maçları için **piyasa oranı analizi** ve olasılık hesaplaması yapan, tek dosyalık Flask web uygulaması. Mackolik'ten günün maçlarını ve 1X2 oranlarını çeker; 1X2, alt/üst, karşılıklı gol ve olası skor olasılıklarını hesaplar.

> Harici API anahtarı **gerekmez**. Takım istatistikleri yerel `matches_data.csv` dosyasından üretilir.

## Önizleme

![İDDA.AI Piyasa Analiz Terminali](docs/preview.jpg)

## Özellikler

- Günün maçlarını otomatik yükler (tarih seçimi ve arama/lig filtresi)
- Gerçek piyasa oranlarıyla 1X2 olasılık dağılımı
- Alt/üst (1.5 / 2.5 / 3.5), karşılıklı gol ve olası skor analizi
- Piyasa marjı ve adil oranlar
- Yoğun, taranabilir "terminal" arayüzü; masaüstü ve mobil uyumlu
- Windows için tek tıkla başlatma (`baslat.bat`)
- Güvenlik: `.env`, API anahtarları, sanal ortamlar ve model dosyaları repoya dahil değildir

## Kurulum

Gereksinimler: **Python 3.10+**

```bash
git clone https://github.com/<kullanici>/idda-ai.git
cd idda-ai
python -m venv .venv_work
# Windows:
.venv_work\Scripts\pip install -r requirements.txt
# Linux/Mac:
.venv_work/bin/pip install -r requirements.txt
```

`requirements.txt` yoksa temel bağımlılıklar:

```bash
pip install flask pandas numpy requests beautifulsoup4 scipy scikit-learn joblib openpyxl
```

> Not: Model dosyaları (`*.joblib`) repoya dahil değildir. Tahmin modeli olmadan **piyasa analizi** çalışır; ML destekli tahmin için model dosyalarını `models/` klasörüne ekleyin.

## Çalıştırma

### Windows — tek tıkla (önerilen)

1. **`kur.bat`** dosyasına çift tıklayın.  
   Sanal ortamı hazırlar, gerekli paketleri kurar ve **masaüstünüze `IDDAA AI` ikonunu** oluşturur.
2. Masaüstündeki **IDDAA AI** ikonuna çift tıklayın.  
   Uygulama arka planda başlar ve tarayıcıda açılır: `http://127.0.0.1:5000/`

> Kurulumu yapan kişinin masaüstünde ikon oluşur. Başlat menüsüne ve **Windows açılış klasörüne** de kısayol eklenir; böylece PC açıldığında uygulama kendiliğinden başlar.
> Sadece `baslat.bat` çalıştırılırsa ikon oluşmaz; uygulama yine açılır.

### Komut satırı

```bash
python app.py
```

Ardından tarayıcıda `http://127.0.0.1:5000/` adresine gidin.

## Kullanım

- **Günün maçları**: bugün ve yarının maçlarını yükler
- **Seçili gün**: tarih kutusundaki güne göre maçları getirir
- **Ara / Lig**: listede filtreleme
- Bir maç satırına tıklayın → detay analiz penceresi açılır

## Proje yapısı

| Dosya | Açıklama |
| --- | --- |
| `app.py` | Flask sunucusu, maç çekme ve endpointler |
| `demo_design.html` | Terminal arayüzü (HTML/CSS/JS) |
| `baslat.bat` | Windows başlatıcı |
| `app/services/` | Veri ve analiz servisleri |
| `scripts/` | Veri toplama ve model betikleri |
| `matches_data.csv` | Yerel maç/istatistik verisi |
| `docs/preview.jpg` | Uygulama ekran görüntüsü |

## API uçları

- `GET /gunun-maclari` — maç listesi ve oranlar
- `POST /api/piyasa` — 1X2 / altüst / KG / skor olasılıkları
- `GET /logo/<takım>` — takım logosu

## Yasal

Veriler bilgilendirme amaçlıdır; yatırım veya bahis tavsiyesi değildir.
