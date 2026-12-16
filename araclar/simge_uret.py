"""Uygulama simgesini üretir: okulfoto/simge/ altına .ico, .png ve telefon sayfası simgesi.

Çalıştırma: .venv\\Scripts\\python araclar\\simge_uret.py
Mavi zemin üzerinde 35 x 45 oranında beyaz vesikalık kart, içinde baş ve omuz;
büyük boyutlarda köşede yeşil onay işareti. Her boyut ayrı çizilir (küçültme bulanıklaştırır).
"""
from pathlib import Path

from PIL import Image, ImageDraw

MAVI, YESIL, BEYAZ = (29, 92, 138), (30, 122, 70), (255, 255, 255)
HEDEF = Path(__file__).resolve().parent.parent / "okulfoto" / "simge"
KAT = 8                                     # kenar yumuşatma için büyük çizip küçültülür


def ciz(boy: int) -> Image.Image:
    S = boy * KAT
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, S - 1, S - 1), radius=S * 0.22, fill=MAVI)

    kucuk = boy <= 24
    cw = S * (0.56 if kucuk else 0.50)
    ch = cw * 45 / 35
    x0, y0 = (S - cw) / 2, (S - ch) / 2
    kart = (x0, y0, x0 + cw, y0 + ch)
    d.rounded_rectangle(kart, radius=cw * 0.07, fill=BEYAZ)

    # Baş ve omuz kartın içine kırpılır.
    kisi = Image.new("L", (S, S), 0)
    k = ImageDraw.Draw(kisi)
    cx = S / 2
    r = cw * 0.21
    by = y0 + ch * 0.39
    k.ellipse((cx - r, by - r * 1.12, cx + r, by + r * 1.12), fill=255)
    k.ellipse((cx - cw * 0.42, y0 + ch * 0.66, cx + cw * 0.42, y0 + ch * 1.30), fill=255)
    maske = Image.new("L", (S, S), 0)
    ImageDraw.Draw(maske).rounded_rectangle(kart, radius=cw * 0.07, fill=255)
    kisi = Image.composite(kisi, Image.new("L", (S, S), 0), maske)
    im.paste(Image.new("RGBA", (S, S), MAVI), (0, 0), kisi)

    if boy >= 32:
        rr = S * 0.17
        ox, oy = S * 0.77, S * 0.77
        d.ellipse((ox - rr - S * 0.03, oy - rr - S * 0.03, ox + rr + S * 0.03, oy + rr + S * 0.03),
                  fill=MAVI)
        d.ellipse((ox - rr, oy - rr, ox + rr, oy + rr), fill=YESIL)
        w = max(2, int(S * 0.045))
        d.line([(ox - rr * 0.48, oy + rr * 0.02), (ox - rr * 0.10, oy + rr * 0.40),
                (ox + rr * 0.50, oy - rr * 0.36)], fill=BEYAZ, width=w, joint="curve")
    return im.resize((boy, boy), Image.Resampling.LANCZOS)


def main() -> None:
    HEDEF.mkdir(parents=True, exist_ok=True)
    boylar = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    resimler = [ciz(b) for b in boylar]
    resimler[-1].save(HEDEF / "simge.ico", sizes=[(b, b) for b in boylar],
                      append_images=resimler[:-1])
    ciz(256).save(HEDEF / "simge.png", optimize=True)
    # Telefon: sekme simgesi ve ana ekrana ekleme (iOS köşeleri kendisi yuvarlar ama
    # saydam köşe siyah görünür; zemin dolu çizilir).
    tel = ciz(180)
    dolu = Image.new("RGB", tel.size, MAVI)
    dolu.paste(tel, (0, 0), tel)
    dolu.save(HEDEF / "telefon.png", optimize=True)
    print("yazıldı:", *sorted(p.name for p in HEDEF.iterdir()))


if __name__ == "__main__":
    main()
