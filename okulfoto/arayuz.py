"""Ana pencere: solda öğrenci listesi, sağda çekim ve önizleme."""
from __future__ import annotations

import io
import json
import os
from pathlib import Path

import numpy as np
from PySide6.QtCore import QEvent, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMainWindow, QMenu, QMessageBox, QProgressBar, QPushButton, QSlider,
                               QStackedWidget, QVBoxLayout, QWidget)

from . import SURUM
from .bilesenler import (DIKKAT, STIL, TAMAM, AyarPenceresi, CanliGoruntu, ElleEkle, Onizleme,
                         TelefonPenceresi, bildir, qresim, sor)
from .depo import Depo
from .goruntu import EOKUL, Analiz, ArkaPlan, Ayar, Cekim, YuzDenetimi, dosyadan, jpeg
from .kamera import Kamera, kameralar
from .liste import ListeHatasi, Ogrenci, buyuk, oku, sube_sirasi
from .telefon import TelefonHatasi, TelefonSunucusu, adresler

VERI = Qt.ItemDataRole.UserRole
KAMERASIZ = "Webcam kullanma"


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
        self._cekim_no = 0          # telefon eski bir önizlemeyi onaylayamasın
        self.telefon: TelefonSunucusu | None = None
        self.telefon_penceresi: TelefonPenceresi | None = None
        self._cekim_uyari: list[str] = []
        self.kadraj = Ayar()
        self._kur()
        self._subeleri_doldur()
        self._saat = QTimer(self, interval=1000)
        self._saat.timeout.connect(self._telefon_gostergesi)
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
            self._dugme("Öğrenci ekle…", self.elle_ekle,
                        ipucu="Listede olmayan öğrenciyi elle ekle")))
        self.sube = QComboBox()
        self.sube.currentIndexChanged.connect(lambda _: self._listele())
        self.ara = QLineEdit(placeholderText="Numara ya da ad ara")
        self.ara.setClearButtonEnabled(True)
        self.ara.textChanged.connect(lambda _: self._listele())
        self.eksik = QCheckBox("Yalnız çekilmeyenler")
        self.eksik.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.eksik.toggled.connect(lambda _: self._listele())
        self.yalniz_isaretli = QCheckBox("Yalnız işaretliler")
        self.yalniz_isaretli.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.yalniz_isaretli.setToolTip("Kutusu işaretli öğrencilerle çek; sıradaki öğrenciye "
                                        "geçiş de yalnız onlarda dolaşır")
        self.yalniz_isaretli.toggled.connect(lambda _: self._listele())
        self.liste = QListWidget()
        self.liste.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.liste.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.liste.customContextMenuRequested.connect(self._liste_menusu)
        self.liste.itemChanged.connect(self._isaret_degisti)
        self.liste.installEventFilter(self)     # Boşluk listede kutuyu değil çekimi tetiklesin
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.liste.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.liste.currentItemChanged.connect(lambda *_: self._secildi())
        self.sayac = QLabel(objectName="soluk")
        self.ilerleme = QProgressBar(textVisible=False)
        s.addWidget(self.sube)
        s.addWidget(self.ara)
        s.addLayout(self._satir(self.eksik, None, self.yalniz_isaretli))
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

    def eventFilter(self, nesne, olay) -> bool:
        if (nesne is self.liste and olay.type() == QEvent.Type.KeyPress
                and olay.key() == Qt.Key.Key_Space):
            self.cek()
            return True
        return super().eventFilter(nesne, olay)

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
        self.telefon_dugme = self._dugme("Telefon bağla…", self.telefon_bagla)
        self.cek_dugme = self._dugme("Fotoğraf çek (Boşluk)", self.cek, ana=True)
        d.addLayout(self._satir(self.kamera_sec,
                                self._dugme("Yenile", self._kameralari_bul,
                                            ipucu="Takılı kameraları yeniden ara"),
                                self.telefon_dugme, self.dosya_dugme, None, self.cek_dugme))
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
        isaretli = self.depo.isaretli
        kapsam = [o for o in self.depo.ogrenciler if (sube is None or o.sube == sube)
                  and (o.no in isaretli or not self.yalniz_isaretli.isChecked())]
        self.liste.blockSignals(True)
        self.liste.clear()
        for o in kapsam:
            cekildi = self.depo.cekildi(o)
            if (cekildi and self.eksik.isChecked()) or (ara and ara not in f"{o.no} {buyuk(o.ad)}"):
                continue
            m = QListWidgetItem(f"{'✓' if cekildi else '○'}  {o.no}  {o.ad}"
                                + ("" if sube else f"  ({o.sube})") + ("  ✎" if o.elle else ""))
            m.setData(VERI, o)
            m.setFlags(m.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            m.setCheckState(Qt.CheckState.Checked if o.no in isaretli
                            else Qt.CheckState.Unchecked)
            m.setToolTip(f"{o.ad} · {o.sube} · {'çekildi' if cekildi else 'çekilmedi'}"
                         + (" · elle eklendi" if o.elle else ""))
            if cekildi:
                m.setForeground(QColor(TAMAM))
            self.liste.addItem(m)
            if o == sec:
                self.liste.setCurrentItem(m)
        if self.liste.currentRow() < 0 and self.liste.count():
            self.liste.setCurrentRow(0)
        self.liste.blockSignals(False)
        n = sum(map(self.depo.cekildi, kapsam))
        self.sayac.setText((f"{n} / {len(kapsam)} öğrenci çekildi" if kapsam else
                            "İşaretli öğrenci yok" if self.yalniz_isaretli.isChecked() else "")
                           + (f"  ·  {len(isaretli)} işaretli" if isaretli else ""))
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
            self.alt.setText(
                "Çekilecek öğrencilerin kutusunu işaretleyin ya da “Yalnız işaretliler”i "
                "kaldırın." if self.yalniz_isaretli.isChecked() and not self.liste.count()
                else "")
        else:
            self.isim.setText("Önce öğrenci listesini aktarın")
            self.alt.setText("e-Okul'daki Sınıf Listesi raporunu (OOG01001R020) Excel olarak "
                             "indirip “Öğrenci listesi aktar” ile seçin.")
        self.cek_dugme.setEnabled(o is not None)
        self.dosya_dugme.setEnabled(o is not None)
        self._telefona_yaz()

    def liste_aktar(self) -> None:
        y, _ = QFileDialog.getOpenFileName(self, "Öğrenci listesi", "", "Excel (*.xls *.xlsx)")
        if not y:
            return
        try:
            ogr = oku(y)
            subeler = len({o.sube for o in ogr})
            nolar = {o.no for o in ogr}
            elle = [o for o in self.depo.ogrenciler if o.elle and o.no not in nolar]
            if self.depo.ogrenciler and not sor(
                    self, "Listeyi yenile",
                    f"Yeni listede {len(ogr)} öğrenci, {subeler} şube var ve eldeki listenin "
                    "yerine geçecek. Çekilmiş fotoğraflar silinmez.", "Listeyi yenile"):
                return
            tasinan = self.depo.listeyi_kur(self._sirala([*ogr, *elle]))
        except (ListeHatasi, OSError) as h:
            bildir(self, "Liste aktarılamadı", str(h))
            return
        self._subeleri_doldur()
        bildir(self, "Liste aktarıldı", f"{len(ogr)} öğrenci, {subeler} şube aktarıldı." + (
            f"\nŞubesi değişen {tasinan} öğrencinin fotoğrafı yeni klasörüne taşındı."
            if tasinan else "") + (
            f"\nElle eklenen {len(elle)} öğrenci listede kaldı." if elle else ""),
            QMessageBox.Icon.Information)

    @staticmethod
    def _sirala(ogr: list[Ogrenci]) -> list[Ogrenci]:
        return sorted(ogr, key=lambda o: (sube_sirasi(o.sube), int(o.no)))

    def elle_ekle(self) -> None:
        subeler = sorted({o.sube for o in self.depo.ogrenciler}, key=sube_sirasi)
        d = ElleEkle(self, {o.no for o in self.depo.ogrenciler}, subeler, self.sube.currentData())
        if not d.exec():
            return
        o = d.ogrenci()
        try:
            self.depo.listeyi_kur(self._sirala([*self.depo.ogrenciler, o]))
        except OSError as h:
            bildir(self, "Eklenemedi", str(h))
            return
        if self.yalniz_isaretli.isChecked():
            self.depo.isaretle([o.no], True)
        self.ara.clear()
        self.eksik.setChecked(False)
        self._subeleri_doldur()
        self.sube.setCurrentIndex(self.sube.findData(o.sube))
        self._listele(o)

    def _isaret_degisti(self, m: QListWidgetItem) -> None:
        o = m.data(VERI)
        evet = m.checkState() == Qt.CheckState.Checked
        if o is None or (o.no in self.depo.isaretli) == evet:
            return
        # Birkaç satır seçiliyse kutuya tıklamak hepsine uygulanır.
        secilen = [x.data(VERI).no for x in self.liste.selectedItems()]
        self.depo.isaretle(secilen if o.no in secilen else [o.no], evet)
        QTimer.singleShot(0, self._listele)     # sinyal içinde liste yeniden kurulmaz

    def _liste_menusu(self, yer) -> None:
        m = self.liste.itemAt(yer)
        if m and not m.isSelected():
            self.liste.setCurrentItem(m)
        secilen = [x.data(VERI) for x in self.liste.selectedItems()]
        gorunen = [self.liste.item(i).data(VERI) for i in range(self.liste.count())]
        menu = QMenu(self)
        if secilen:
            n = f" ({len(secilen)})" if len(secilen) > 1 else ""
            menu.addAction(f"İşaretle{n}",
                           lambda: self._isaretle([o.no for o in secilen], True))
            menu.addAction(f"İşareti kaldır{n}",
                           lambda: self._isaretle([o.no for o in secilen], False))
        if gorunen:
            menu.addAction("Listede görünenlerin hepsini işaretle",
                           lambda: self._isaretle([o.no for o in gorunen], True))
        if self.depo.isaretli:
            menu.addAction("Bütün işaretleri kaldır",
                           lambda: self._isaretle(list(self.depo.isaretli), False))
        elle = [o for o in secilen if o.elle]
        if elle:
            menu.addSeparator()
            menu.addAction("Elle ekleneni listeden çıkar" + (f" ({len(elle)})" if len(elle) > 1
                                                             else ""),
                           lambda: self._elleyi_cikar(elle))
        if not menu.isEmpty():
            menu.exec(self.liste.viewport().mapToGlobal(yer))

    def _isaretle(self, numaralar: list[str], evet: bool) -> None:
        self.depo.isaretle(numaralar, evet)
        self._listele()

    def _elleyi_cikar(self, elle: list[Ogrenci]) -> None:
        cekilen = sum(map(self.depo.cekildi, elle))
        if not sor(self, "Listeden çıkar",
                   ("Elle eklenen öğrenci listeden çıkarılacak." if len(elle) == 1 else
                    f"Elle eklenen {len(elle)} öğrenci listeden çıkarılacak.")
                   + (" Çekilmiş fotoğraf klasörde kalır, silinmez." if cekilen else ""),
                   "Çıkar"):
            return
        nolar = {o.no for o in elle}
        try:
            self.depo.listeyi_kur([o for o in self.depo.ogrenciler if o not in elle])
        except OSError as h:
            bildir(self, "Çıkarılamadı", str(h))
            return
        self.depo.isaretle(nolar, False)
        self._subeleri_doldur()

    # ------------------------------------------------------------ kamera
    def _kameralari_bul(self) -> None:
        self._kamera_durdur()
        bulunan = kameralar()
        self.kamera_sec.clear()
        for ad, dizin in bulunan:
            self.kamera_sec.addItem(ad, dizin)
        self.kamera_sec.addItem(KAMERASIZ, None)
        self.kamera_sec.setCurrentIndex(max(0, self.kamera_sec.findText(self.ayar["kamera"])))
        if bulunan:
            self._kamera_baslat()
        else:
            self.canli.bildir("Webcam bulunamadı. Takıp “Yenile”ye basın ya da telefon bağlayın.")

    def _kamera_durdur(self) -> None:
        if self.kamera:
            self.kamera.durdur()
            self.kamera = None

    def _kamera_baslat(self) -> None:
        self._kamera_durdur()
        self.ayar["kamera"] = self.kamera_sec.currentText()
        self._ayar_yaz()
        if self.kamera_sec.currentData() is None:
            self.canli.bildir("Webcam kapalı. Telefonla ya da dosyadan çekim yapın.")
            return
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
        hata = self._dosyayi_isle(y)
        if hata:
            bildir(self, "Fotoğraf kullanılamadı", hata)

    def _dosyayi_isle(self, kaynak: str | io.BytesIO) -> str | None:
        """Başarılıysa None, değilse kullanıcıya gösterilecek ileti."""
        try:
            kare = dosyadan(kaynak)
        except Exception:
            return "Fotoğraf açılamadı ya da bozuk."
        a = self.denetim.analiz(kare, canli=False)
        if a.yuz is None:
            return "Bu fotoğrafta yüz bulunamadı."
        self.isle(kare, a)
        return None

    def isle(self, kare: np.ndarray, a: Analiz) -> None:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self.cekim = Cekim(kare, a.yuz, self.arka)
        finally:
            QApplication.restoreOverrideCursor()
        self._cekilen = self.secili()
        self._cekim_no += 1
        self._cekim_uyari = a.cekim_uyarilari()
        self.sil.setChecked(False)
        self.geri.setChecked(False)
        self._firca_boyutu()
        self._sifirla()
        self.yigin.setCurrentIndex(1)
        self._telefona_yaz()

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
        self._telefona_yaz()

    def onayla(self) -> None:
        if not self.cekim or self.yigin.currentIndex() != 1:
            return
        hata = self._kaydet()
        if hata:
            bildir(self, "Kaydedilemedi", hata, QMessageBox.Icon.Critical)

    def _kaydet(self) -> str | None:
        o = self._cekilen
        try:
            self.depo.kaydet(
                o, jpeg(self.cekim.foto(self.kadraj, EOKUL[1])),
                jpeg(self.cekim.foto(self.kadraj)) if self.ayar["buyuk"] else None)
        except OSError as h:
            return f"Fotoğraf kaydedilemedi:\n{h}"
        self.yeniden()
        self._listele(self._siradaki(o))
        return None

    def _siradaki(self, o: Ogrenci) -> Ogrenci:
        """Ekrandaki sırayla, o'dan sonraki ilk çekilmemiş öğrenci; yoksa kendisi."""
        sira = [self.liste.item(i).data(VERI) for i in range(self.liste.count())]
        i = sira.index(o) if o in sira else -1
        return next((x for x in sira[i + 1:] + sira[:max(i, 0)] if not self.depo.cekildi(x)), o)

    # ------------------------------------------------------------ telefon
    def telefon_bagla(self) -> None:
        if self.telefon_penceresi is None:
            liste = adresler()
            if not liste:
                bildir(self, "Ağ bulunamadı", "Bu bilgisayar bir ağa bağlı değil. Bilgisayarı ve "
                       "telefonu aynı ağa bağlayıp yeniden deneyin.")
                return
            if not self._telefon_baslat(liste[0]):
                return
            p = self.telefon_penceresi = TelefonPenceresi(self, liste)
            p.adres_degisti.connect(self._telefon_baslat)
            p.kesildi.connect(self.telefon_kes)
            p.goster(self.telefon.url)
        self._telefon_gostergesi()
        self.telefon_penceresi.show()
        self.telefon_penceresi.raise_()

    def _telefon_baslat(self, adres: str) -> bool:
        if self.telefon:
            self.telefon.kapat()
            self.telefon = None
        try:
            self.telefon = TelefonSunucusu(adres, self._telefon_istegi, self)
        except OSError as h:
            bildir(self, "Bağlantı kurulamadı", f"{adres} adresi kullanılamadı:\n{h}")
            return False
        self._telefona_yaz()
        self._saat.start()
        if self.telefon_penceresi:
            self.telefon_penceresi.goster(self.telefon.url)
        return True

    def telefon_kes(self) -> None:
        self._saat.stop()
        if self.telefon:
            self.telefon.kapat()
        self.telefon = self.telefon_penceresi = None
        self._telefon_gostergesi()

    def _telefon_gostergesi(self) -> None:
        bagli = bool(self.telefon and self.telefon.bagli)
        self.telefon_dugme.setText("Telefon bağlı" if bagli else
                                   "Telefon bekleniyor" if self.telefon else "Telefon bağla…")
        self.telefon_dugme.setStyleSheet(f"color: {TAMAM}; font-weight: 600;" if bagli else "")
        if self.telefon_penceresi:
            self.telefon_penceresi.bagli(bagli)

    def _telefona_yaz(self) -> None:
        if not self.telefon:
            return
        o = self._cekilen if self.cekim else self.secili()
        ogrenci = None
        if o:
            # Ağdan şifresiz geçtiği için soyadın yalnız baş harfi gider.
            *ad, soyad = o.ad.split()
            ogrenci = {"no": o.no, "ad": " ".join([*ad, soyad[0] + "."]) if ad else o.ad,
                       "sube": o.sube, "cekildi": self.depo.cekildi(o)}
        self.telefon.durum = {
            "ogrenci": ogrenci, "cekim": self._cekim_no if self.cekim else 0,
            "uyarilar": self._cekim_uyari + self.cekim.uyarilar(self.kadraj) if self.cekim else [],
            "sayac": f"{self.ilerleme.value()} / {self.ilerleme.maximum()}"}

    def _telefon_istegi(self, is_: str, veri: dict):
        """Arayüz iş parçacığında çalışır; telefondaki bilgi eskimişse işlem yapılmaz."""
        if is_ == "onizleme":
            if not self.cekim:
                raise TelefonHatasi("Önizleme kapanmış.")
            return jpeg(self.cekim.foto(self.kadraj, 720), 90)
        if QApplication.activeModalWidget():
            raise TelefonHatasi("Bilgisayarda açık bir pencere var; önce onu kapatın.")
        if is_ in ("onayla", "yeniden"):
            if not self.cekim or veri["cekim"] != str(self._cekim_no):
                raise TelefonHatasi("Bu çekim bilgisayarda kapatılmış ya da değişmiş.")
            if is_ == "yeniden":
                self.yeniden()
                return None
            hata = self._kaydet()
        else:
            if self.cekim:
                raise TelefonHatasi("Bilgisayarda onay bekleyen bir çekim var.")
            o = self.secili()
            if o is None or veri["no"] != o.no:
                raise TelefonHatasi("Bilgisayarda seçili öğrenci değişti. Ekrandaki ada bakıp "
                                    "yeniden çekin.")
            if is_ == "atla":
                self._listele(self._siradaki(o))
                return None
            hata = self._dosyayi_isle(io.BytesIO(veri["govde"]))
        if hata:
            raise TelefonHatasi(hata)
        return None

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
        self.telefon_kes()
        self._kamera_durdur()
        super().closeEvent(e)


SIMGE = Path(__file__).parent / "simge" / "simge.ico"


def uygulama() -> QApplication:
    if os.name == "nt":
        # Görev çubuğu python.exe'nin simgesini değil programınkini göstersin.
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("OkulFoto")
        except (AttributeError, OSError):
            pass
    u = QApplication.instance() or QApplication([])
    u.setWindowIcon(QIcon(str(SIMGE)))
    u.setStyle("Fusion")
    u.styleHints().setColorScheme(Qt.ColorScheme.Light)     # koyu Windows teması sızmasın
    u.setStyleSheet(STIL)
    return u
