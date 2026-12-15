"""Gerçek kamera açılmaz; kare kaynağı taklit edilir."""
import time
from pathlib import Path

from okulfoto import goruntu as G
from okulfoto.arayuz import Pencere, uygulama
from okulfoto.kamera import Kamera

KARE = G.dosyadan(Path(__file__).parent / "veri" / "portre.png")


class Kaynak:
    def __init__(self, adet=10**9):
        self.adet, self.birakildi = adet, False

    def read(self):
        time.sleep(0.01)
        self.adet -= 1
        return (True, KARE.copy()) if self.adet >= 0 else (False, None)

    def release(self):
        self.birakildi = True


def bekle(u, kosul, sure=8):
    son = time.monotonic() + sure
    while not kosul() and time.monotonic() < son:
        u.processEvents()
        time.sleep(0.01)
    return kosul()


def kur(tmp_path, monkeypatch, kaynak):
    u = uygulama()
    monkeypatch.setattr(Kamera, "_ac", lambda self: kaynak)
    monkeypatch.setattr("okulfoto.arayuz.kameralar", lambda: [("Deneme", 0)])
    ayar = tmp_path / "ayar.json"
    ayar.write_text('{"klasor": "%s"}' % (tmp_path / "f").as_posix(), "utf-8")
    return u, Pencere(ayar)


def test_akis_ve_kapanis(tmp_path, monkeypatch):
    k = Kaynak()
    u, p = kur(tmp_path, monkeypatch, k)
    assert bekle(u, lambda: p.canli.resim is not None)
    assert bekle(u, lambda: p.kamera.en_iyi() is not None)
    p.close()
    assert k.birakildi and p.kamera is None


def test_kamera_cikarilirsa_bildirilir(tmp_path, monkeypatch):
    u, p = kur(tmp_path, monkeypatch, Kaynak(3))
    assert bekle(u, lambda: "kesildi" in p.canli.ileti)
    p.close()


def test_kamera_acilamazsa_bildirilir(tmp_path, monkeypatch):
    u, p = kur(tmp_path, monkeypatch, None)
    assert bekle(u, lambda: "açılamadı" in p.canli.ileti)
    p.close()
