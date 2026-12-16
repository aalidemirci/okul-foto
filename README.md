# Okul Foto

e-Okul ölçülerinde (35 x 45 mm, 133 x 171 piksel, JPEG) öğrenci fotoğrafı çeker. İnternet
kullanmaz; liste ve fotoğraflar yalnız seçtiğiniz klasörde durur.

> **Beta.** Gerçek okul ortamında denenmesi sürüyor. Fotoğrafları e-Okul'a yüklemeden önce
> gözle denetleyin.

Program yüze rötuş yapmaz; yalnız arka planı, kadrajı ve genel ışığı değiştirir. e-Okul'a
kendisi yükleme yapmaz, yüklenecek dosyaları hazırlar.

## İndirme

Windows 10/11 (64 bit) için [Releases](https://github.com/aalidemirci/okul-foto/releases)
sayfasından `OkulFoto-…-windows-x64.zip` dosyasını indirin, bir klasöre çıkarın ve
`OkulFoto.exe`yi çalıştırın. Kurulum gerekmez. Program imzalı değildir; Windows ilk açılışta
uyarı gösterebilir. Dosyanın bozulmadığını `SHA256SUMS` ile denetleyebilirsiniz.

## Kullanım

1. e-Okul'dan **Sınıf Listesi** raporunu (OOG01001R020) Excel olarak indirin, programda
   **Öğrenci listesi aktar** ile seçin. Başlıkları “Okul No, Adı Soyadı, Şube” olan düz bir
   Excel de olur.
2. Şubeyi seçin. Öğrenci kılavuza yerleşince alttaki şerit yeşile döner: **Boşluk** ile çekin.
3. Önizlemede gerekiyorsa kadrajı, parlaklığı ya da kenarları düzeltin; **Enter** kaydeder ve
   sıradaki çekilmemiş öğrenciye geçer, **Esc** yeniden çeker.

**Yalnız bazı öğrenciler çekilecekse** (gelmeyenler, yeniden çekilecekler) adlarının yanındaki
kutuyu işaretleyip **Yalnız işaretliler**'i seçin; liste, sayaç ve sıradakine geçiş yalnız
onlarla çalışır. Sağ tıklama menüsü görünenlerin hepsini işaretler ya da işaretleri kaldırır;
işaretler program kapanınca da durur.

Listede olmayan öğrenciyi (nakil, yeni kayıt) **Öğrenci ekle** ile ekleyin. Elle eklenenler
listede ✎ ile görünür, liste yeniden aktarılınca korunur ve sağ tıklamayla çıkarılabilir
(fotoğrafı silinmez).

Uyarılar çekimi engellemez; karar sizindir. “Dosyadan al” telefonla çekilmiş fotoğrafı (JPEG)
aynı işlemden geçirir.

## Telefonla çekim

1. Telefonu ve bilgisayarı **aynı ağa** bağlayın, **Telefon bağla** düğmesine basıp karekodu
   telefonun kamerasıyla okutun. Uygulama kurulmaz.
2. Telefonda sıradaki öğrenci görünür. **Fotoğraf çek** telefonun kendi kamerasını açar;
   beyaz arka planlı sonuç telefona gelir, **Onayla, sıradaki** kaydeder ve ilerler.
   Gelmeyen öğrenci **Atla** ile geçilir. Aynı işlemler bilgisayardan da yapılabilir.

Sayfa açılmazsa: Windows güvenlik duvarında Okul Foto'ya izin verin (kurum bilgisayarında
yönetici gerekebilir); pencerede başka adres varsa onu deneyin; okul ağı cihazları birbirinden
ayırıyorsa telefonun kişisel erişim noktasına bilgisayarı bağlayın.

Fotoğraf yalnız yerel ağdan geçer, internete çıkmaz; ancak şifrelenmez. Herkese açık ağ
kullanmayın. Telefona öğrencinin numarası, adı ve soyadının baş harfi gider; tarayıcıyla çekilen
fotoğraf bazı telefonlarda galeriye de kaydedilebilir, iş bitince galeriyi denetleyip silin.

## İyi sonuç için

Düz, açık renkli bir duvar; öğrenci duvardan bir adım önde; ışık karşıdan; kamera göz hizasında.
Beyaz giysi beyaz duvarda zor ayrılır, duvarın hafif renkli olması iyidir.

## Dosyalar

    OkulFoto\
      liste.json                              öğrenci listesi
      e-Okul\9-A\1234_AD_SOYAD.jpg            133 x 171 piksel, yüklenecek nüsha
      Yüksek Çözünürlük\9-A\1234_AD_SOYAD.jpg kimlik kartı gibi baskılar için

Klasör Ayarlar'dan değişir. Fotoğraflar kişisel veridir: bulutla eşitlenen klasör seçmeyin.
Dosya adlarında Türkçe harfler, yükleme ekranlarında sorun çıkmasın diye sadeleştirilir.

## Geliştirme

    py -3.12 -m venv .venv
    .venv\Scripts\pip install -r requirements.txt
    .venv\Scripts\python okul_foto.py
    .venv\Scripts\python -m pytest testler
    .venv\Scripts\pyinstaller OkulFoto.spec --noconfirm
    dist\OkulFoto\OkulFoto.exe --sina         (çıkış kodu 0 olmalı)

## Lisans

[PolyForm Noncommercial 1.0.0](LICENSE): ticari olmayan kullanım serbesttir. Üçüncü taraf
bileşenler ve lisansları [NOTICE.md](NOTICE.md) dosyasındadır.

Hata bildirirken öğrenci adı, listesi ya da fotoğrafı **paylaşmayın**.

Okul Foto bağımsız bir projedir; Millî Eğitim Bakanlığı ya da e-Okul ile bağlantısı yoktur.
