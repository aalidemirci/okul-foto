from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import Qt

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


def _isaretle(p, *nolar):
    p.depo.isaretle(nolar, True)
    p._listele()


def test_yalniz_isaretlilerle_cekim(p):
    _isaretle(p, "1", "3")
    p.yalniz_isaretli.setChecked(True)
    assert p.liste.count() == 2 and p.sayac.text().startswith("0 / 2")
    p.cek()
    p.onayla()
    assert p.secili() == OGR[2]             # işaretsiz 2 numara atlanır
    assert p.depo.isaretli == {"1", "3"}
    from okulfoto.depo import Depo
    assert Depo(p.depo.kok).isaretli == {"1", "3"}      # program yeniden açılınca durur


def test_kutu_tiklamasi_isaretler(p):
    m = p.liste.item(1)
    m.setCheckState(Qt.CheckState.Checked)
    assert p.depo.isaretli == {"2"}


def test_bosluk_listedeyken_de_ceker(p):
    from PySide6.QtTest import QTest
    p.show()
    p.liste.setFocus()
    QTest.keyClick(p.liste, Qt.Key.Key_Space)
    assert p.yigin.currentIndex() == 1 and not p.depo.isaretli


def test_elle_eklenen_liste_yenilenince_kalir(p, tmp_path):
    from okulfoto import arayuz
    yeni = Ogrenci("9", "DENİZ ÖRNEK", "9/C", elle=True)
    p.depo.listeyi_kur(p._sirala([*p.depo.ogrenciler, yeni]))
    p.depo.kaydet(yeni, b"k", None)
    y = tmp_path / "l.xlsx"
    import openpyxl
    k = openpyxl.Workbook()
    for s in (["Okul No", "Adı Soyadı", "Şube"], [1, "ALİ ÖRNEK", "9/A"], [2, "IŞIL ÖRNEK", "9/A"]):
        k.active.append(s)
    k.save(y)
    eski = (arayuz.QFileDialog.getOpenFileName, arayuz.sor, arayuz.bildir)
    arayuz.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (str(y), ""))
    arayuz.sor = lambda *a: True
    arayuz.bildir = lambda *a, **k: None
    try:
        p.liste_aktar()
    finally:
        arayuz.QFileDialog.getOpenFileName, arayuz.sor, arayuz.bildir = eski
    assert [o.no for o in p.depo.ogrenciler] == ["1", "2", "9"] and p.depo.cekildi(yeni)
    from okulfoto.depo import Depo
    assert Depo(p.depo.kok).ogrenciler[-1].elle


def test_elle_eklenen_cikarilir_fotografi_kalir(p, monkeypatch):
    from okulfoto import arayuz
    yeni = Ogrenci("9", "DENİZ ÖRNEK", "9/C", elle=True)
    p.depo.listeyi_kur(p._sirala([*p.depo.ogrenciler, yeni]))
    p.depo.kaydet(yeni, b"k", None)
    p.depo.isaretle(["9"], True)
    monkeypatch.setattr(arayuz, "sor", lambda *a: True)
    p._elleyi_cikar([yeni])
    assert yeni not in p.depo.ogrenciler and not p.depo.isaretli
    assert p.depo.yol(yeni).exists()


def test_elle_ekle_penceresi_subeyi_duzeltir(p):
    from okulfoto.bilesenler import ElleEkle
    d = ElleEkle(p, {"1"}, ["9/A"], "9/A")
    d.no.setText("12")
    d.ad.setText("  zeynep   ışık ")
    d.sube.setCurrentText("10-i")
    assert d.ogrenci() == Ogrenci("12", "ZEYNEP IŞIK", "10/İ", elle=True)
    d.sube.setCurrentText("onuncu")
    assert d._sube() is None


def test_simgeler_var():
    from okulfoto import arayuz, telefon_sayfasi
    assert arayuz.SIMGE.is_file()
    assert 'rel="icon" href="data:image/png;base64,' in telefon_sayfasi.SAYFA
