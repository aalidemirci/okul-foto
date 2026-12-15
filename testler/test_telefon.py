"""Sunucu yalnız 127.0.0.1'de açılır; istekler gerçek HTTP ile gider."""
import json
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import cv2
import numpy as np
import pytest

from okulfoto.arayuz import Pencere, uygulama
from okulfoto.bilesenler import karekod
from okulfoto.liste import Ogrenci

PORTRE = (Path(__file__).parent / "veri" / "portre.png").read_bytes()
OGR = [Ogrenci("1", "ALİ CAN ÖRNEK", "9/A"), Ogrenci("2", "IŞIL ÖRNEK", "9/A")]


@pytest.fixture()
def p(tmp_path):
    uygulama()
    ayar = tmp_path / "ayar.json"
    ayar.write_text(json.dumps({"klasor": str(tmp_path / "f")}), "utf-8")
    p = Pencere(ayar, kamera_ac=False)
    p.depo.listeyi_kur(OGR)
    p._subeleri_doldur()
    assert p._telefon_baslat("127.0.0.1")
    yield p
    p.close()


def iste(p, yol, govde=None, taban=None, **baslik):
    """İstek ayrı iş parçacığında; arayüz döngüsü bu sırada çalışır."""
    sonuc = []

    def git():
        r = urllib.request.Request((taban or p.telefon.url) + yol, data=govde, headers={
            "X-" + k.capitalize(): v for k, v in baslik.items()})
        try:
            with urllib.request.urlopen(r, timeout=20) as y:
                sonuc.append((y.status, y.read()))
        except urllib.error.HTTPError as h:
            sonuc.append((h.code, h.read()))

    t = threading.Thread(target=git)
    t.start()
    son = time.monotonic() + 25
    while t.is_alive() and time.monotonic() < son:
        uygulama().processEvents()
        time.sleep(0.005)
    kod, veri = sonuc[0]
    return kod, (json.loads(veri) if veri[:1] == b"{" else veri)


def test_cek_onayla_siradaki(p):
    _, d = iste(p, "durum")
    assert d["ogrenci"] == {"no": "1", "ad": "ALİ CAN Ö.", "sube": "9/A", "cekildi": False}
    assert p.telefon.bagli
    kod, d = iste(p, "foto", PORTRE, ogrenci="1")
    assert kod == 200 and d["cekim"] > 0 and p.yigin.currentIndex() == 1
    kod, resim = iste(p, "onizleme")
    f = cv2.imdecode(np.frombuffer(resim, np.uint8), 1)
    assert kod == 200 and f[:20, :20].min() > 245
    kod, d = iste(p, "onayla", b"", ogrenci="1", cekim=str(d["cekim"]))
    assert kod == 200 and d["ogrenci"]["no"] == "2" and d["cekim"] == 0
    assert p.depo.cekildi(OGR[0]) and not p.depo.cekildi(OGR[1])


def test_ogrenci_degismisse_foto_reddedilir(p):
    p.liste.setCurrentRow(1)
    kod, d = iste(p, "foto", PORTRE, ogrenci="1")
    assert kod == 409 and "değişti" in d["hata"] and p.cekim is None


def test_eski_cekim_onaylanamaz(p):
    _, d = iste(p, "foto", PORTRE, ogrenci="1")
    eski = str(d["cekim"])
    p.yeniden()
    iste(p, "foto", PORTRE, ogrenci="1")
    assert iste(p, "onayla", b"", cekim=eski)[0] == 409
    assert not p.depo.cekildi(OGR[0])
    # onay beklerken ikinci fotoğraf öncekini ezmez
    assert iste(p, "foto", PORTRE, ogrenci="1")[0] == 409


def test_yuzsuz_ve_bozuk_foto(p):
    bos = cv2.imencode(".jpg", np.full((600, 450, 3), 200, np.uint8))[1].tobytes()
    assert "yüz" in iste(p, "foto", bos, ogrenci="1")[1]["hata"]
    assert "açılamadı" in iste(p, "foto", b"resim degil", ogrenci="1")[1]["hata"]
    assert p.cekim is None


def test_atla_ve_yeniden(p):
    assert iste(p, "atla", b"", ogrenci="1")[1]["ogrenci"]["no"] == "2"
    _, d = iste(p, "foto", PORTRE, ogrenci="2")
    assert iste(p, "yeniden", b"", cekim=str(d["cekim"]))[1]["cekim"] == 0


def test_anahtarsiz_erisim_yok(p):
    kok = re.match(r"http://[^/]+/", p.telefon.url)[0]
    for yol in ("", "durum", "yanlis/", "yanlis/durum", "yanlis/foto"):
        assert iste(p, yol, taban=kok)[0] == 404
        assert iste(p, yol, b"x", taban=kok)[0] == 404


def test_kesince_sunucu_kapanir_anahtar_yenilenir(p):
    eski = p.telefon.url
    p.telefon_kes()
    with pytest.raises(urllib.error.URLError):
        urllib.request.urlopen(eski, timeout=3)
    assert p._telefon_baslat("127.0.0.1") and p.telefon.url.split("/")[3] != eski.split("/")[3]


def test_karekod_okunur():
    uygulama()
    url = "http://192.168.100.200:65535/AbCdEfGh_-123456/"
    q = karekod(url).toImage().convertToFormat(__import__("PySide6.QtGui").QtGui.QImage.Format.Format_Grayscale8)
    m = np.frombuffer(q.constBits(), np.uint8).reshape(q.height(), q.bytesPerLine())[:, :q.width()]
    assert cv2.QRCodeDetector().detectAndDecode(m.copy())[0] == url


def test_ag_kodu_yalniz_telefon_modulunde():
    kok = Path(__file__).resolve().parent.parent / "okulfoto"
    for f in kok.glob("*.py"):
        if f.name != "telefon.py":
            assert not re.search(r"^\s*(import|from)\s+(socket|http|urllib|requests|PySide6\.QtNetwork)",
                                 f.read_text("utf-8"), re.M), f.name
