# Okul Foto

e-Okul ölçülerinde (35 x 45 mm, 133 x 171 piksel, JPEG) öğrenci fotoğrafı çeker. İnternet
kullanmaz; liste ve fotoğraflar yalnız seçtiğiniz klasörde durur.

## Kullanım

1. e-Okul'dan **Sınıf Listesi** raporunu (OOG01001R020) Excel olarak indirin, programda
   **Öğrenci listesi aktar** ile seçin. Başlıkları “Okul No, Adı Soyadı, Şube” olan düz bir
   Excel de olur.
2. Şubeyi seçin. Öğrenci kılavuza yerleşince alttaki şerit yeşile döner: **Boşluk** ile çekin.
3. Önizlemede gerekiyorsa kadrajı, parlaklığı ya da kenarları düzeltin; **Enter** kaydeder ve
   sıradaki çekilmemiş öğrenciye geçer, **Esc** yeniden çeker.

Uyarılar çekimi engellemez; karar sizindir. “Dosyadan al” telefonla çekilmiş fotoğrafı (JPEG)
aynı işlemden geçirir.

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
