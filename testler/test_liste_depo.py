"""Adlar uydurmadır."""
import openpyxl
import pytest

from okulfoto import depo, liste
from okulfoto.liste import ListeHatasi, Ogrenci


def rapor(toplam=2):
    bos = [""] * 14
    def s(**k):
        v = list(bos)
        for i, x in k.items():
            v[int(i[1:])] = x
        return v
    return [s(_0="AL - 9. Sınıf / I Şubesi (ALAN YOK)"),
            s(_0="1", _1="101", _3="İPEK", _7="ÖRNEK"),
            s(_0="AL - 9. Sınıf / I Şubesi (ALAN YOK)"),
            s(_0="2", _1="102", _3="ALİ  CAN", _7="DENEME"),
            s(_0="Toplam Öğrenci Sayısı", _13=str(toplam))]


def test_eokul_raporu():
    o = liste._eokul(rapor())
    assert o == [Ogrenci("101", "İPEK ÖRNEK", "9/I"), Ogrenci("102", "ALİ CAN DENEME", "9/I")]


def test_dip_toplam_tutmazsa_durur():
    with pytest.raises(ListeHatasi):
        liste._eokul(rapor(3))


def excel(yol, satirlar):
    k = openpyxl.Workbook()
    for s in satirlar:
        k.active.append(s)
    k.save(yol)
    return yol


def test_duz_excel_ve_turk_alfabesi_sirasi(tmp_path):
    y = excel(tmp_path / "l.xlsx", [["Öğrenci Listesi"], ["Okul No", "Adı", "Soyadı", "Şube"],
                                    [3, "Işık", "Örnek", "10-A"], [2, "Can", "Örnek", "9-İ"],
                                    [1, "Naz", "Örnek", "9 ı"]])
    assert [(o.no, o.sube) for o in liste.oku(y)] == [("1", "9/I"), ("2", "9/İ"), ("3", "10/A")]


def test_ayni_numara_reddedilir(tmp_path):
    y = excel(tmp_path / "l.xlsx", [["No", "Adı Soyadı", "Sınıf"], [1, "A B", "9A"], [1, "C D", "9B"]])
    with pytest.raises(ListeHatasi):
        liste.oku(y)


def test_dosya_adi_ve_ayri_i_subeleri():
    assert depo.dosya_adi(Ogrenci("7", "Işıl Çiğdem Öğüt", "9/A")) == "7_ISIL_CIGDEM_OGUT.jpg"
    assert depo.sube_klasoru("9/I") != depo.sube_klasoru("9/İ")


def test_kayit_durum_ve_sube_degisikligi(tmp_path):
    d = depo.Depo(tmp_path)
    a = Ogrenci("1", "ALİ ÖRNEK", "9/A")
    d.listeyi_kur([a])
    assert not d.cekildi(a)
    d.kaydet(a, b"k", b"b")
    assert d.cekildi(a)
    # aynı numara başka öğrenciye verilmişse çekilmiş sayılmaz
    assert not d.cekildi(Ogrenci("1", "VELİ ÖRNEK", "9/A"))
    yeni = Ogrenci("1", "ALİ ÖRNEK", "9/B")
    assert d.listeyi_kur([yeni]) == 1
    d = depo.Depo(tmp_path)
    assert d.ogrenciler == [yeni] and d.cekildi(yeni)
    assert d.yol(yeni, depo.BUYUK_KLASOR).read_bytes() == b"b"
    d.kaydet(yeni, b"k2", None)
    assert not d.yol(yeni, depo.BUYUK_KLASOR).exists()


def test_bulut_uyarisi():
    assert depo.bulut_uyarisi(r"C:\Users\x\OneDrive\Foto") == "OneDrive"
    assert depo.bulut_uyarisi(r"C:\OkulFoto") is None
