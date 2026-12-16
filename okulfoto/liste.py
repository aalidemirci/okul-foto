"""Öğrenci listesi: e-Okul Sınıf Listesi (OOG01001R020, .xls) ya da düz Excel."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import openpyxl
import xlrd

ALFABE = "ABCÇDEFGĞHIİJKLMNOÖPQRSŞTUÜVWXYZ"


@dataclass(frozen=True)
class Ogrenci:
    no: str
    ad: str         # ad soyad, e-Okul'daki yazımıyla
    sube: str       # "9/A"
    elle: bool = False      # listede yok, programda elle eklendi


class ListeHatasi(ValueError):
    """Kullanıcıya olduğu gibi gösterilecek ileti."""


def buyuk(s: str) -> str:
    """Python'un .upper() işlevi i → I yapar; Türkçede İ olmalıdır."""
    return s.replace("i", "İ").replace("ı", "I").upper()


def sube_sirasi(sube: str) -> tuple:
    m = re.match(r"\s*(\d+)\D*?([^\W\d_].*)?$", sube)
    harf = buyuk((m.group(2) or "") if m else sube)
    return (int(m.group(1)) if m else 99, [ALFABE.find(c) for c in harf], sube)


def _metin(v) -> str:
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return re.sub(r"\s+", " ", str(v if v is not None else "")).strip()


def _satirlar(yol: Path) -> list[list[str]]:
    try:
        if yol.suffix.lower() == ".xls":
            s = xlrd.open_workbook(str(yol)).sheet_by_index(0)
            return [[_metin(x) for x in s.row_values(r)] for r in range(s.nrows)]
        k = openpyxl.load_workbook(yol, read_only=True, data_only=True)
        try:
            return [[_metin(x) for x in r] for r in k.worksheets[0].iter_rows(values_only=True)]
        finally:
            k.close()
    except ListeHatasi:
        raise
    except Exception as h:
        raise ListeHatasi(f"Dosya açılamadı: {h}") from h


def _eokul(satirlar: list[list[str]]) -> list[Ogrenci]:
    ogr: list[Ogrenci] = []
    sube, adet = None, 0
    for v in satirlar:
        dolu = [x for x in v if x]
        if not dolu:
            continue
        m = re.search(r"(\d+)\. Sınıf / (\S+) Şubesi", dolu[0])
        if m:
            yeni = f"{m[1]}/{m[2]}"
            if yeni != sube:            # uzun şubede başlık sayfa başında tekrarlanır
                sube, adet = yeni, 0
        elif sube and len(v) > 7 and v[0].isdigit() and v[1].isdigit():
            ogr.append(Ogrenci(v[1], _metin(f"{v[3]} {v[7]}"), sube))
            adet += 1
        elif sube and "Toplam Öğrenci Sayısı" in " ".join(dolu):
            # Raporun kendi dip toplamı eksik okumaya karşı sağlamadır.
            sayilar = [int(x) for x in dolu if x.isdigit()]
            if sayilar and adet not in sayilar:
                raise ListeHatasi(f"{sube} şubesinde {adet} öğrenci okundu, rapordaki toplam "
                                  f"{sayilar[-1]}. Liste aktarılmadı.")
    return ogr


def _duz(satirlar: list[list[str]]) -> list[Ogrenci]:
    def baslik(s: str) -> str:
        return re.sub(r"[^a-zçğıöşü]", "", s.replace("İ", "i").replace("I", "ı").lower())

    for i, v in enumerate(satirlar[:30]):
        b = [baslik(x) for x in v]

        def bul(*adlar):
            return next((b.index(a) for a in adlar if a in b), None)

        no = bul("okulno", "öğrencino", "no", "numara", "numarası", "okulnumarası",
                 "öğrencinumarası")
        tam = bul("adısoyadı", "adsoyad", "öğrencininadısoyadı", "öğrenciadısoyadı")
        ad, soyad = bul("adı", "ad"), bul("soyadı", "soyad")
        sube = bul("şube", "şubesi", "sınıfı", "sınıf", "sınıfşube", "sınıfışubesi", "sınıfşubesi")
        if no is None or sube is None or (tam is None and (ad is None or soyad is None)):
            continue
        ogr = []
        for s in satirlar[i + 1:]:
            s = s + [""] * (len(b) - len(s))
            isim = s[tam] if tam is not None else f"{s[ad]} {s[soyad]}".strip()
            if s[no].isdigit() and isim and s[sube]:
                # "9-A", "9 A" ve "9A" aynı şubedir
                m = re.fullmatch(r"(\d+)\W*(\w+)", s[sube])
                ogr.append(Ogrenci(s[no], isim, f"{m[1]}/{buyuk(m[2])}" if m else s[sube]))
        return ogr
    return []


def oku(yol: str | Path) -> list[Ogrenci]:
    satirlar = _satirlar(Path(yol))
    ogr = _eokul(satirlar) or _duz(satirlar)
    if not ogr:
        raise ListeHatasi(
            "Dosyada öğrenci bulunamadı.\n\ne-Okul'daki “Sınıf Listesi” raporunu (OOG01001R020) "
            "Excel olarak indirin ya da başlıkları “Okul No”, “Adı Soyadı”, “Şube” olan bir "
            "Excel dosyası seçin.")
    gorulen: dict[str, Ogrenci] = {}
    for o in ogr:
        if o.no in gorulen:
            raise ListeHatasi(f"{o.no} numarası iki kez geçiyor: {gorulen[o.no].sube} ve "
                              f"{o.sube}. Liste aktarılmadı.")
        gorulen[o.no] = o
    return sorted(ogr, key=lambda o: (sube_sirasi(o.sube), int(o.no)))
