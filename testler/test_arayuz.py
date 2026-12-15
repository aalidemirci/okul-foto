from pathlib import Path

import pytest
from PIL import Image

from okulfoto import goruntu as G
from okulfoto.arayuz import Pencere, uygulama
from okulfoto.liste import Ogrenci

KARE = G.dosyadan(Path(__file__).parent / "veri" / "portre.png")
OGR = [Ogrenci("1", "ALİ ÖRNEK", "9/A"), Ogrenci("2", "IŞIL ÖRNEK", "9/A"),
       Ogrenci("3", "CAN ÖRNEK", "9/B")]


class SahteKamera:
    def __init__(self, denetim):
        self.s = (KARE, denetim.analiz(KARE))

    def en_iyi(self):
        return self.s

    def durdur(self):
        pass


@pytest.fixture()
def p(tmp_path):
    uygulama()
    ayar = tmp_path / "ayar.json"
    ayar.write_text('{"klasor": %s}' % __import__("json").dumps(str(tmp_path / "f")), "utf-8")
    p = Pencere(ayar, kamera_ac=False)
    p.depo.listeyi_kur(OGR)
    p._subeleri_doldur()
    p.kamera = SahteKamera(p.denetim)
    yield p
    p.close()


def test_cek_onayla_siradaki(p):
    assert p.secili() == OGR[0]
    p.cek()
    assert p.yigin.currentIndex() == 1
    p.onayla()
    assert p.yigin.currentIndex() == 0 and p.secili() == OGR[1]
    y = p.depo.yol(OGR[0])
    assert y.name == "1_ALI_ORNEK.jpg" and y.parent.name == "9-A"
    assert Image.open(y).size == (133, 171)
    assert Image.open(p.depo.yol(OGR[0], "Yüksek Çözünürlük")).size[1] > 171
    assert p.sayac.text().startswith("1 / 3")


def test_secim_degisince_cekim_baskasina_yazilmaz(p):
    p.cek()
    p.liste.setCurrentRow(2)
    assert p.cekim is None and p.yigin.currentIndex() == 0
    p.onayla()
    assert not any(map(p.depo.cekildi, OGR))


def test_eksik_suzgeci_ve_arama(p):
    p.cek()
    p.onayla()
    p.eksik.setChecked(True)
    assert p.liste.count() == 2
    p.ara.setText("ışıl")
    assert p.liste.count() == 1 and p.secili() == OGR[1]


def test_sube_suzgecinde_kalir(p):
    p.sube.setCurrentIndex(p.sube.findData("9/B"))
    p.cek()
    p.onayla()
    assert p.liste.count() == 1 and p.secili() == OGR[2]     # şube bitti, başka şubeye atlamaz
