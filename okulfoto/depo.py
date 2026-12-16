"""Kayıt klasörü: fotoğrafların yeri, adı ve çekilmiş olma durumu.

Durumun ayrı bir kaydı yoktur; öğrencinin fotoğrafı klasörde varsa çekilmiştir.
Böylece klasör elle düzenlense bile liste gerçeği gösterir.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import asdict
from pathlib import Path

from .liste import Ogrenci, buyuk

EOKUL_KLASOR = "e-Okul"
BUYUK_KLASOR = "Yüksek Çözünürlük"
_ASCII = str.maketrans("ÇĞİIÖŞÜÂÎÛ", "CGIIOSUAIU")


def dosya_adi(o: Ogrenci) -> str:
    """Yükleme ekranları Türkçe harfte takılabildiği için ad ASCII'ye çevrilir."""
    ad = re.sub(r"[^A-Z0-9]+", "_", buyuk(o.ad).translate(_ASCII)).strip("_")
    return f"{o.no}_{ad}.jpg"


def sube_klasoru(sube: str) -> str:
    # Harf ASCII'ye çevrilmez: 9/I ile 9/İ ayrı şubelerdir.
    return re.sub(r'[\\/:*?"<>|]+', "-", sube).strip(" .") or "Şubesiz"


def bulut_uyarisi(yol: str | Path) -> str | None:
    p = str(yol).lower()
    for iz, ad in (("onedrive", "OneDrive"), ("google drive", "Google Drive"),
                   ("googledrive", "Google Drive"), ("drive'ım", "Google Drive"),
                   ("my drive", "Google Drive"), ("dropbox", "Dropbox"),
                   ("icloud", "iCloud"), ("yandex", "Yandex Disk")):
        if iz in p:
            return ad
    return None


def _yaz(yol: Path, veri: bytes) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_name(yol.name + ".yeni")
    gecici.write_bytes(veri)
    os.replace(gecici, yol)         # yarım dosya kalmasın


class Depo:
    def __init__(self, kok: str | Path) -> None:
        self.kok = Path(kok)
        self.ogrenciler: list[Ogrenci] = []
        try:
            kayit = json.loads((self.kok / "liste.json").read_text("utf-8"))
            self.ogrenciler = [Ogrenci(**k) for k in kayit]
        except FileNotFoundError:
            pass
        except (ValueError, TypeError, OSError):
            pass                    # bozuk liste: kullanıcı yeniden aktarır, fotoğraflar durur
        try:
            self.isaretli: set[str] = set(json.loads((self.kok / "isaretli.json")
                                                    .read_text("utf-8")))
        except (OSError, ValueError, TypeError):
            self.isaretli = set()
        self.tara()

    def isaretle(self, numaralar, evet: bool) -> None:
        """Çekilecek öğrenci seçimi; program kapanıp açılınca da durur."""
        (self.isaretli.update if evet else self.isaretli.difference_update)(numaralar)
        self._isaret_yaz()

    def _isaret_yaz(self) -> None:
        try:
            _yaz(self.kok / "isaretli.json",
                 json.dumps(sorted(self.isaretli, key=int)).encode("utf-8"))
        except OSError:
            pass                    # işaret kaydı çekimi durdurmasın

    def tara(self) -> None:
        """{dosya adı: [bulunduğu şube klasörleri]}"""
        self._var: dict[str, list[str]] = {}
        k = self.kok / EOKUL_KLASOR
        if k.is_dir():
            for f in k.glob("*/*.jpg"):
                self._var.setdefault(f.name, []).append(f.parent.name)

    def cekildi(self, o: Ogrenci) -> bool:
        # Ad da eşleşmeli: e-Okul'da numara sonradan başka öğrenciye verilebiliyor.
        return sube_klasoru(o.sube) in self._var.get(dosya_adi(o), [])

    def yol(self, o: Ogrenci, tur: str = EOKUL_KLASOR) -> Path:
        return self.kok / tur / sube_klasoru(o.sube) / dosya_adi(o)

    def kaydet(self, o: Ogrenci, eokul: bytes, buyuk_nusha: bytes | None) -> Path:
        _yaz(self.yol(o), eokul)
        if buyuk_nusha is not None:
            _yaz(self.yol(o, BUYUK_KLASOR), buyuk_nusha)
        else:
            # Yeniden çekimde eski büyük nüsha yeni fotoğrafla çelişmesin.
            self.yol(o, BUYUK_KLASOR).unlink(missing_ok=True)
        self.tara()
        return self.yol(o)

    def listeyi_kur(self, ogr: list[Ogrenci]) -> int:
        """Yeni listeyi yazar; şubesi değişenin fotoğrafını taşır, taşınan sayısını verir."""
        _yaz(self.kok / "liste.json",
             json.dumps([asdict(o) for o in ogr], ensure_ascii=False, indent=1).encode("utf-8"))
        self.ogrenciler = list(ogr)
        kalan = self.isaretli & {o.no for o in ogr}
        if kalan != self.isaretli:
            self.isaretli = kalan
            self._isaret_yaz()
        tasinan = 0
        for o in ogr:
            eski = [k for k in self._var.get(dosya_adi(o), []) if k != sube_klasoru(o.sube)]
            if not eski or self.cekildi(o):
                continue
            for tur in (EOKUL_KLASOR, BUYUK_KLASOR):
                kaynak = self.kok / tur / eski[0] / dosya_adi(o)
                if kaynak.is_file():
                    hedef = self.yol(o, tur)
                    hedef.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(kaynak, hedef)
            tasinan += 1
        self.tara()
        return tasinan
