"""Ana pencere: solda öğrenci listesi, sağda çekim ve önizleme."""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMainWindow, QMessageBox, QProgressBar, QPushButton, QSlider,
                               QStackedWidget, QVBoxLayout, QWidget)

from . import SURUM
from .bilesenler import (DIKKAT, STIL, TAMAM, AyarPenceresi, CanliGoruntu, ElleEkle, Onizleme,
                         bildir, qresim, sor)
from .depo import Depo
from .goruntu import EOKUL, Analiz, ArkaPlan, Ayar, Cekim, YuzDenetimi, dosyadan, jpeg
from .kamera import Kamera, kameralar
from .liste import ListeHatasi, Ogrenci, buyuk, oku, sube_sirasi

VERI = Qt.ItemDataRole.UserRole


def ayar_dosyasi() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "OkulFoto" / "ayar.json"


class Pencere(QMainWindow):
    def __init__(self, ayar_yolu: Path | None = None, kamera_ac: bool = True) -> None:
        super().__init__()
        self.setWindowTitle(f"Okul Foto {SURUM}")
        self.resize(1240, 800)
        self._ayar_yolu = ayar_yolu or ayar_dosyasi()
        self.ayar = {"klasor": str(Path.home() / "OkulFoto"), "buyuk": True, "kamera": ""}
        try:
            self.ayar |= json.loads(self._ayar_yolu.read_text("utf-8"))
        except (OSError, ValueError, TypeError):
            pass
        self.depo = Depo(self.ayar["klasor"])
        self.denetim, self.arka = YuzDenetimi(), ArkaPlan()
        self.kamera: Kamera | None = None
        self.cekim: Cekim | None = None
        self._cekilen: Ogrenci | None = None
        self._cekim_uyari: list[str] = []
        self.kadraj = Ayar()
        self._kur()
        self._subeleri_doldur()
        if kamera_ac:
            self._kameralari_bul()

    # ------------------------------------------------------------ yerleşim
    @staticmethod
    def _dugme(metin: str, is_, ana: bool = False, ipucu: str = "") -> QPushButton:
        d = QPushButton(metin, objectName="ana" if ana else "")
        d.clicked.connect(lambda: is_())
        d.setToolTip(ipucu)
        # Odak alırsa Boşluk ve Enter kısayolları düğmeye gider.
        d.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        return d

    @staticmethod
    def _satir(*parcalar) -> QHBoxLayout:
        b = QHBoxLayout()
        for p in parcalar:
            b.addStretch(1) if p is None else b.addWidget(p)
        return b

    def _kur(self) -> None:
        govde = QWidget()
        self.setCentralWidget(govde)
        yatay = QHBoxLayout(govde)
        yatay.setContentsMargins(0, 0, 0, 0)
        yatay.setSpacing(0)

        sol = QWidget(objectName="sol")
        sol.setFixedWidth(330)
        s = QVBoxLayout(sol)
        s.setContentsMargins(14, 14, 14, 14)
        s.setSpacing(8)
        s.addLayout(self._satir(
            self._dugme("Öğrenci listesi aktar…", self.liste_aktar), None,
            self._dugme("Ekle", self.elle_ekle, ipucu="Listede olmayan öğrenciyi elle ekle")))
        self.sube = QComboBox()
        self.sube.currentIndexChanged.connect(lambda _: self._listele())
        self.ara = QLineEdit(placeholderText="Numara ya da ad ara")
        self.ara.setClearButtonEnabled(True)
        self.ara.textChanged.connect(lambda _: self._listele())
        self.eksik = QCheckBox("Yalnız çekilmeyenler")
        self.eksik.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.eksik.toggled.connect(lambda _: self._listele())
        self.liste = QListWidget()
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.liste.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.liste.currentItemChanged.connect(lambda *_: self._secildi())
        self.sayac = QLabel(objectName="soluk")
        self.ilerleme = QProgressBar(textVisible=False)
        for p in (self.sube, self.ara, self.eksik):
            s.addWidget(p)
        s.addWidget(self.liste, 1)
        s.addWidget(self.sayac)
        s.addWidget(self.ilerleme)
        s.addLayout(self._satir(self._dugme("Klasörü aç", self._klasor_ac), None,
                                self._dugme("Ayarlar", self._ayarlar)))
        yatay.addWidget(sol)

        sag = QVBoxLayout()
        sag.setContentsMargins(20, 14, 20, 16)
        sag.setSpacing(8)
        yatay.addLayout(sag, 1)
        self.isim = QLabel(objectName="isim")
        self.alt = QLabel(objectName="soluk", wordWrap=True)
        sag.addWidget(self.isim)
        sag.addWidget(self.alt)
        self.yigin = QStackedWidget()
        self.yigin.addWidget(self._cekim_sayfasi())
        self.yigin.addWidget(self._onizleme_sayfasi())
        sag.addWidget(self.yigin, 1)

        for tus, is_ in (("Space", self.cek), ("Return", self.onayla), ("Enter", self.onayla),
                         ("Escape", self.yeniden), ("Ctrl+Z", self.geri_al)):
            QShortcut(QKeySequence(tus), self, activated=is_)

    def _cekim_sayfasi(self) -> QWidget:
        w = QWidget()
        d = QVBoxLayout(w)
        d.setContentsMargins(0, 0, 0, 0)
        self.canli = CanliGoruntu()
        d.addWidget(self.canli, 1)
        self.kamera_sec = QComboBox()
        self.kamera_sec.setMinimumWidth(220)
        self.kamera_sec.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.kamera_sec.activated.connect(lambda _: self._kamera_baslat())
        self.dosya_dugme = self._dugme("Dosyadan al…", self.dosyadan_al,
                                       ipucu="Telefonla çekilmiş fotoğrafı bu öğrenci için kullan")
        self.cek_dugme = self._dugme("Fotoğraf çek (Boşluk)", self.cek, ana=True)
        d.addLayout(self._satir(self.kamera_sec,
                                self._dugme("Kameraları yenile", self._kameralari_bul),
                                self.dosya_dugme, None, self.cek_dugme))
        return w

    def _onizleme_sayfasi(self) -> QWidget:
        w = QWidget()
        d = QHBoxLayout(w)
        d.setContentsMargins(0, 0, 0, 0)
        d.setSpacing(24)
        self.onizleme = Onizleme()
        self.onizleme.boyandi.connect(self._boya)
        d.addWidget(self.onizleme, 1)
        panel = QWidget()
        panel.setFixedWidth(310)
        d.addWidget(panel)
        yan = QVBoxLayout(panel)
        yan.setContentsMargins(0, 0, 0, 0)
        yan.setSpacing(8)
        yan.addWidget(QLabel("e-Okul nüshası, 133 x 171 piksel", objectName="soluk"))
        self.kucuk = QLabel()
        self.kucuk.setFixedSize(EOKUL[0] + 2, EOKUL[1] + 2)
        self.kucuk.setStyleSheet("border: 1px solid #9AA5B1;")
        yan.addWidget(self.kucuk)
        self.uyari = QLabel(wordWrap=True)
        yan.addWidget(self.uyari)
        yan.addSpacing(6)
        izgara = QGridLayout()
        self.surgu: dict[str, QSlider] = {}
        for i, (ad, alan, alt, ust) in enumerate((
                ("Yakınlık", "yakinlik", 70, 140), ("Aşağı / yukarı", "dy", -25, 25),
                ("Sola / sağa", "dx", -25, 25), ("Parlaklık", "parlaklik", -80, 80))):
            k = QSlider(Qt.Orientation.Horizontal)
            k.setRange(alt, ust)
            k.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            k.valueChanged.connect(lambda _: self._surgu_oynadi())
            self.surgu[alan] = k
            izgara.addWidget(QLabel(ad), i, 0)
            izgara.addWidget(k, i, 1)
        yan.addLayout(izgara)
        yan.addWidget(self._dugme("Otomatik ayara dön", self._sifirla))
        yan.addSpacing(10)
        yan.addWidget(QLabel("Kenar düzeltme fırçası"))
        self.sil = self._dugme("Zemini sil", lambda: self._firca_secildi(self.geri))
        self.geri = self._dugme("Geri getir", lambda: self._firca_secildi(self.sil))
        self.sil.setCheckable(True)
        self.geri.setCheckable(True)
        yan.addLayout(self._satir(self.sil, self.geri, self._dugme("Geri al", self.geri_al)))
        self.firca_boy = QSlider(Qt.Orientation.Horizontal)
        self.firca_boy.setRange(8, 120)
        self.firca_boy.setValue(35)
        self.firca_boy.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.firca_boy.valueChanged.connect(lambda _: self._firca_boyutu())
        yan.addLayout(self._satir(QLabel("Boyut"), self.firca_boy))
        yan.addStretch(1)
        yan.addWidget(self._dugme("Onayla ve kaydet (Enter)", self.onayla, ana=True))
        yan.addWidget(self._dugme("Yeniden çek (Esc)", self.yeniden))
        return w

    # ------------------------------------------------------------ liste
    def _subeleri_doldur(self) -> None:
        secili = self.sube.currentData()
        self.sube.blockSignals(True)
        self.sube.clear()
        self.sube.addItem("Bütün şubeler", None)
        for a in sorted({o.sube for o in self.depo.ogrenciler}, key=sube_sirasi):
            self.sube.addItem(a, a)
        self.sube.setCurrentIndex(max(0, self.sube.findData(secili)) if secili else 0)
        self.sube.blockSignals(False)
        self._listele()

    def _listele(self, sec: Ogrenci | None = None) -> None:
        sec = sec or self.secili()
        sube, ara = self.sube.currentData(), buyuk(self.ara.text().strip())
        kapsam = [o for o in self.depo.ogrenciler if sube is None or o.sube == sube]
        self.liste.blockSignals(True)
        self.liste.clear()
        for o in kapsam:
            cekildi = self.depo.cekildi(o)
            if (cekildi and self.eksik.isChecked()) or (ara and ara not in f"{o.no} {buyuk(o.ad)}"):
                continue
            m = QListWidgetItem(f"{'✓' if cekildi else '○'}  {o.no}  {o.ad}"
                                + ("" if sube else f"  ({o.sube})"))
            m.setData(VERI, o)
            m.setToolTip(f"{o.ad} · {o.sube} · {'çekildi' if cekildi else 'çekilmedi'}")
            if cekildi:
                m.setForeground(QColor(TAMAM))
            self.liste.addItem(m)
            if o == sec:
                self.liste.setCurrentItem(m)
        if self.liste.currentRow() < 0 and self.liste.count():
            self.liste.setCurrentRow(0)
        self.liste.blockSignals(False)
        n = sum(map(self.depo.cekildi, kapsam))
        self.sayac.setText(f"{n} / {len(kapsam)} öğrenci çekildi" if kapsam else "")
        self.ilerleme.setRange(0, max(1, len(kapsam)))
        self.ilerleme.setValue(n)
        self._secildi()

    def secili(self) -> Ogrenci | None:
        m = self.liste.currentItem()
        return m.data(VERI) if m else None

    def _secildi(self) -> None:
        o = self.secili()
        if self.cekim and o != self._cekilen:
            self.yeniden()          # önizlemedeki çekim başka öğrenciye kaydedilmesin
        if o:
            self.isim.setText(o.ad)
            self.alt.setText(f"{o.sube}  ·  {o.no}" + (
                "  ·  Fotoğrafı var; yeniden çekerseniz eskisinin yerine geçer."
                if self.depo.cekildi(o) else ""))
        elif self.depo.ogrenciler:
            self.isim.setText("Öğrenci seçin")
            self.alt.setText("")
        else:
            self.isim.setText("Önce öğrenci listesini aktarın")
            self.alt.setText("e-Okul'daki Sınıf Listesi raporunu (OOG01001R020) Excel olarak "
                             "indirip “Öğrenci listesi aktar” ile seçin.")
        self.cek_dugme.setEnabled(o is not None)
        self.dosya_dugme.setEnabled(o is not None)

    def liste_aktar(self) -> None:
        y, _ = QFileDialog.getOpenFileName(self, "Öğrenci listesi", "", "Excel (*.xls *.xlsx)")
        if not y:
            return
        try:
            ogr = oku(y)
            subeler = len({o.sube for o in ogr})
            if self.depo.ogrenciler and not sor(
                    self, "Listeyi yenile",
                    f"Yeni listede {len(ogr)} öğrenci, {subeler} şube var ve eldeki listenin "
                    "yerine geçecek. Çekilmiş fotoğraflar silinmez.", "Listeyi yenile"):
                return
            tasinan = self.depo.listeyi_kur(ogr)
        except (ListeHatasi, OSError) as h:
            bildir(self, "Liste aktarılamadı", str(h))
            return
        self._subeleri_doldur()
        bildir(self, "Liste aktarıldı", f"{len(ogr)} öğrenci, {subeler} şube aktarıldı." + (
            f"\nŞubesi değişen {tasinan} öğrencinin fotoğrafı yeni klasörüne taşındı."
            if tasinan else ""), QMessageBox.Icon.Information)

    def elle_ekle(self) -> None:
        d = ElleEkle(self, {o.no for o in self.depo.ogrenciler})
        if not d.exec():
            return
        o = d.ogrenci()
        self.depo.listeyi_kur(sorted([*self.depo.ogrenciler, o],
                                     key=lambda o: (sube_sirasi(o.sube), int(o.no))))
        self.ara.clear()
        self._subeleri_doldur()
        self.sube.setCurrentIndex(self.sube.findData(o.sube))
        self._listele(o)

    # ------------------------------------------------------------ kamera
    def _kameralari_bul(self) -> None:
        self._kamera_durdur()
        bulunan = kameralar()
        self.kamera_sec.clear()
        for ad, dizin in bulunan:
            self.kamera_sec.addItem(ad, dizin)
        if bulunan:
            self.kamera_sec.setCurrentIndex(max(0, self.kamera_sec.findText(self.ayar["kamera"])))
            self._kamera_baslat()
        else:
            self.canli.bildir("Kamera bulunamadı. Kamerayı takıp “Kameraları yenile”ye basın.")

    def _kamera_durdur(self) -> None:
        if self.kamera:
            self.kamera.durdur()
            self.kamera = None

    def _kamera_baslat(self) -> None:
        self._kamera_durdur()
        self.ayar["kamera"] = self.kamera_sec.currentText()
        self._ayar_yaz()
        self.canli.bildir("Kamera açılıyor…")
        self.kamera = Kamera(self.kamera_sec.currentData(), self.denetim, self)
        self.kamera.kare_geldi.connect(self._kare)
        self.kamera.hata.connect(self.canli.bildir)
        self.kamera.start()

    def _kare(self, kare: np.ndarray, a: Analiz) -> None:
        if self.kamera is None or self.sender() is not self.kamera:
            return
        if self.yigin.currentIndex() == 0:
            self.canli.goster(kare, a)
        self.kamera.islendi.set()

    # ------------------------------------------------------------ çekim
    def cek(self) -> None:
        if self.yigin.currentIndex() != 0 or not self.secili() or not self.kamera:
            return
        s = self.kamera.en_iyi()
        if s is None:
            self.canli.durum("Yüz bulunamadı, çekilmedi", DIKKAT)
        else:
            self.isle(*s)

    def dosyadan_al(self) -> None:
        y, _ = QFileDialog.getOpenFileName(self, "Fotoğraf seç", "",
                                           "Fotoğraf (*.jpg *.jpeg *.png *.bmp *.webp)")
        if not y:
            return
        try:
            kare = dosyadan(y)
        except Exception:
            bildir(self, "Açılamadı", "Fotoğraf dosyası açılamadı ya da bozuk.")
            return
        a = self.denetim.analiz(kare, canli=False)
        if a.yuz is None:
            bildir(self, "Yüz bulunamadı", "Bu fotoğrafta yüz bulunamadı.")
            return
        self.isle(kare, a)

    def isle(self, kare: np.ndarray, a: Analiz) -> None:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.cekim = Cekim(kare, a.yuz, self.arka)
        finally:
            QApplication.restoreOverrideCursor()
        self._cekilen = self.secili()
        self._cekim_uyari = a.cekim_uyarilari()
        self.sil.setChecked(False)
        self.geri.setChecked(False)
        self._firca_boyutu()
        self._sifirla()
        self.yigin.setCurrentIndex(1)

    def _sifirla(self) -> None:
        for ad, k in self.surgu.items():
            k.blockSignals(True)
            k.setValue(100 if ad == "yakinlik" else 0)
            k.blockSignals(False)
        self._surgu_oynadi()

    def _surgu_oynadi(self) -> None:
        d = {ad: k.value() / 100 for ad, k in self.surgu.items()}
        d["dy"] = -d["dy"]          # sürgü sağa = yüz yukarı
        self.kadraj = Ayar(**d)
        self._onizle()

    def _onizle(self) -> None:
        if not self.cekim:
            return
        self.onizleme.resim = QPixmap.fromImage(qresim(self.cekim.foto(self.kadraj, 720)))
        self.onizleme.update()
        self.kucuk.setPixmap(QPixmap.fromImage(qresim(self.cekim.foto(self.kadraj, EOKUL[1]))))
        u = self._cekim_uyari + self.cekim.uyarilar(self.kadraj)
        self.uyari.setText("\n".join(f"• {x}" for x in u) or "Kadraj ve görüntü uygun.")
        self.uyari.setStyleSheet(f"color: {DIKKAT if u else TAMAM}; font-weight: 600;")

    def _firca_secildi(self, diger: QPushButton) -> None:
        diger.setChecked(False)
        self._firca_boyutu()

    def _firca_boyutu(self) -> None:
        acik = self.sil.isChecked() or self.geri.isChecked()
        self.onizleme.firca = self.firca_boy.value() / 1000 if acik else None
        self.onizleme.update()

    def _boya(self, x: float, y: float, ilk: bool) -> None:
        if not self.cekim or not self.onizleme.firca:
            return
        if ilk:
            self.cekim.firca_baslat()
        self.cekim.firca(self.kadraj, x, y, self.onizleme.firca, self.sil.isChecked())
        self._onizle()

    def geri_al(self) -> None:
        if self.cekim and self.cekim.geri_al():
            self._onizle()

    def yeniden(self) -> None:
        self.cekim = None
        self.onizleme.resim = None
        self.yigin.setCurrentIndex(0)

    def onayla(self) -> None:
        if not self.cekim or self.yigin.currentIndex() != 1:
            return
        o = self._cekilen
        try:
            self.depo.kaydet(
                o, jpeg(self.cekim.foto(self.kadraj, EOKUL[1])),
                jpeg(self.cekim.foto(self.kadraj)) if self.ayar["buyuk"] else None)
        except OSError as h:
            bildir(self, "Kaydedilemedi", f"Fotoğraf kaydedilemedi:\n{h}",
                   QMessageBox.Icon.Critical)
            return
        self.yeniden()
        self._listele(self._siradaki(o))

    def _siradaki(self, o: Ogrenci) -> Ogrenci:
        """Ekrandaki sırayla, o'dan sonraki ilk çekilmemiş öğrenci; yoksa kendisi."""
        sira = [self.liste.item(i).data(VERI) for i in range(self.liste.count())]
        i = sira.index(o) if o in sira else -1
        return next((x for x in sira[i + 1:] + sira[:max(i, 0)] if not self.depo.cekildi(x)), o)

    # ------------------------------------------------------------ ayarlar
    def _klasor_ac(self) -> None:
        self.depo.kok.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.depo.kok)))

    def _ayarlar(self) -> None:
        d = AyarPenceresi(self, str(self.depo.kok), self.ayar["buyuk"])
        if not d.exec():
            return
        self.ayar["buyuk"] = d.buyuk.isChecked()
        if d.klasor.text() != str(self.depo.kok):
            eski = self.depo.ogrenciler
            yeni = Depo(d.klasor.text())
            try:
                if not yeni.ogrenciler and eski:
                    yeni.listeyi_kur(eski)
            except OSError as h:
                bildir(self, "Klasör kullanılamıyor", str(h))
                return
            self.depo, self.ayar["klasor"] = yeni, d.klasor.text()
            self._subeleri_doldur()
        self._ayar_yaz()

    def _ayar_yaz(self) -> None:
        try:
            self._ayar_yolu.parent.mkdir(parents=True, exist_ok=True)
            self._ayar_yolu.write_text(json.dumps(self.ayar, ensure_ascii=False, indent=1),
                                       "utf-8")
        except OSError:
            pass                    # ayar kaydı çekimi durdurmasın

    def closeEvent(self, e) -> None:
        self._kamera_durdur()
        super().closeEvent(e)


def uygulama() -> QApplication:
    u = QApplication.instance() or QApplication([])
    u.setStyle("Fusion")
    u.styleHints().setColorScheme(Qt.ColorScheme.Light)     # koyu Windows teması sızmasın
    u.setStyleSheet(STIL)
    return u
