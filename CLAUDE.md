# CLAUDE.md — Okul Foto

Kullanım ve kurulum BENIOKU.md'de. Burada yalnız değişmezler vardır.

1. **Çevrimdışı:** ağ kodu, telemetri, çalışırken model indirme eklenmez.
2. **Gerçek öğrenci verisi depoya girmez** (liste, fotoğraf, ekran görüntüsü). Testte uydurma ad
   ve kamu malı portre kullanılır.
3. **Yüze rötuş yok:** yalnız arka plan, kadraj ve genel ışık değişir; testi vardır.
4. **e-Okul nüshası tam 133 x 171 piksel JPEG.**
5. Çekim, önizleme açıldığında seçili olan öğrenciye aittir; seçim değişirse çekim düşer.
6. Çekilmiş olma durumu dosyadan okunur (numara + ad); ayrı kayıt tutulmaz.

Katmanlar: `goruntu.py`, `liste.py`, `depo.py` arayüz görmez; `kamera.py` iş parçacığı;
`bilesenler.py` + `arayuz.py` Qt. Tanımlayıcı, yorum ve commit mesajı Türkçedir.

Tuzak: YuNet'in göz noktaları eğik başı izlemez (12 derece → 2); eğim ve çene MediaPipe ağından
alınır. Testlerde gerçek kamera açılmaz.
