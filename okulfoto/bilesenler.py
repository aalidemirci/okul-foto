"""Arayüz parçaları: görünüm, canlı görüntü, önizleme, küçük pencereler."""
from __future__ import annotations

import os
import re

import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, QRegularExpression, QSize, Qt, Signal
from PySide6.QtGui import (QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap,
                           QRegularExpressionValidator)
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from .depo import bulut_uyarisi
from .goruntu import EOKUL, Analiz
from .liste import Ogrenci, buyuk

MUREKKEP, SOLUK, CIZGI, ZEMIN = "#1F2933", "#5F6C7B", "#D5DBE1", "#F3F5F7"
VURGU, TAMAM, DIKKAT = "#1D5C8A", "#1E7A46", "#A85400"

STIL = f"""
* {{ font-family: 'Segoe UI'; font-size: 10pt; color: {MUREKKEP}; }}
QMainWindow, QDialog, QMessageBox {{ background: {ZEMIN}; }}
#sol {{ background: white; border-right: 1px solid {CIZGI}; }}
QLineEdit, QComboBox {{ background: white; border: 1px solid {CIZGI}; border-radius: 4px;
  padding: 6px 8px; }}
QLineEdit:focus, QComboBox:focus {{ border-color: {VURGU}; }}
QListWidget {{ border: none; outline: 0; background: white; }}
QListWidget::item {{ padding: 7px 6px; border-radius: 4px; }}
QListWidget::item:selected {{ background: #DCE9F3; color: {MUREKKEP}; }}
QPushButton {{ background: white; border: 1px solid {CIZGI}; border-radius: 4px;
  padding: 7px 14px; }}
QPushButton:hover {{ border-color: {VURGU}; }}
QPushButton:checked {{ background: #DCE9F3; border-color: {VURGU}; }}
QPushButton:disabled {{ color: #9AA5B1; }}
QPushButton#ana {{ background: {VURGU}; border-color: {VURGU}; color: white; font-weight: 600;
  padding: 11px 24px; }}
QPushButton#ana:hover {{ background: #164A70; }}
QPushButton#ana:disabled {{ background: #A9BCCB; border-color: #A9BCCB; }}
QProgressBar {{ border: none; background: {CIZGI}; border-radius: 3px; max-height: 6px; }}
QProgressBar::chunk {{ background: {TAMAM}; border-radius: 3px; }}
#isim {{ font-size: 17pt; font-weight: 600; }}
#soluk {{ color: {SOLUK}; }}
"""


def qresim(bgr: np.ndarray) -> QImage:
    bgr = np.ascontiguousarray(bgr)
    h, w = bgr.shape[:2]
    return QImage(bgr.data, w, h, 3 * w, QImage.Format.Format_BGR888).copy()


def sor(ust, baslik: str, metin: str, evet: str) -> bool:
    """Qt'nin hazır Yes/No düğmeleri İngilizcedir."""
    k = QMessageBox(QMessageBox.Icon.Question, baslik, metin, parent=ust)
    e = k.addButton(evet, QMessageBox.ButtonRole.AcceptRole)
    k.setDefaultButton(k.addButton("Vazgeç", QMessageBox.ButtonRole.RejectRole))
    k.exec()
    return k.clickedButton() is e


def bildir(ust, baslik: str, metin: str, simge=QMessageBox.Icon.Warning) -> None:
    k = QMessageBox(simge, baslik, metin, parent=ust)
    k.addButton("Tamam", QMessageBox.ButtonRole.AcceptRole)
    k.exec()


class CanliGoruntu(QWidget):
    """Kamera görüntüsü, kadraj kılavuzu ve altta tek satırlık durum."""

    def __init__(self) -> None:
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(480, 320)
        self.resim: QImage | None = None
        self.ileti, self.renk = "Kamera açılıyor…", QColor(SOLUK)

    def goster(self, kare: np.ndarray, a: Analiz) -> None:
        self.resim = qresim(kare)
        self.durum(*(("Hazır", TAMAM) if a.hazir else ("  ·  ".join(a.uyarilar[:2]), DIKKAT)))

    def durum(self, ileti: str, renk: str) -> None:
        self.ileti, self.renk = ileti, QColor(renk)
        self.update()

    def bildir(self, ileti: str) -> None:
        self.resim = None
        self.durum(ileti, SOLUK)

    def paintEvent(self, _) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing
                         | QPainter.RenderHint.SmoothPixmapTransform)
        serit = 46
        alan = QRectF(0, 0, self.width(), self.height() - serit)
        p.fillRect(alan, QColor("#11161B"))
        if self.resim:
            b = QSize(self.resim.size()).scaled(alan.size().toSize(),
                                                Qt.AspectRatioMode.KeepAspectRatio)
            r = QRectF((alan.width() - b.width()) / 2, (alan.height() - b.height()) / 2,
                       b.width(), b.height())
            p.drawImage(r, self.resim)
            self._kilavuz(p, r)
        alt = QRectF(0, alan.height(), self.width(), serit)
        p.fillRect(alt, self.renk)
        p.setPen(QColor("white"))
        f = QFont("Segoe UI", 13)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.drawText(alt.adjusted(12, 0, -12, 0), Qt.AlignmentFlag.AlignCenter, self.ileti)

    @staticmethod
    def _kilavuz(p: QPainter, r: QRectF) -> None:
        g, ox, h = r.height() * EOKUL[0] / EOKUL[1], r.center().x(), r.height()
        kadraj = QRectF(ox - g / 2, r.y(), g, h)
        dis, ic = QPainterPath(), QPainterPath()
        dis.addRect(r)
        ic.addRect(kadraj)
        p.fillPath(dis - ic, QColor(0, 0, 0, 130))
        p.setPen(QPen(QColor(255, 255, 255, 210), 2, Qt.PenStyle.DashLine))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(ox, r.y() + h * 0.40), h * 0.185, h * 0.25)
        omuz = QPainterPath(QPointF(kadraj.left() + g * 0.04, r.bottom()))
        omuz.cubicTo(kadraj.left() + g * 0.06, r.bottom() - h * 0.20,
                     ox - g * 0.16, r.bottom() - h * 0.18, ox - g * 0.13, r.y() + h * 0.67)
        p.drawPath(omuz)
        p.save()
        p.translate(2 * ox, 0)
        p.scale(-1, 1)
        p.drawPath(omuz)
        p.restore()


class Onizleme(QWidget):
    """Son fotoğraf; fırça seçiliyken üzerinde boyanır."""
    boyandi = Signal(float, float, bool)        # oranlı x, y, vuruşun başı mı

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(280, 360)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.resim: QPixmap | None = None
        self.firca: float | None = None         # yarıçap / genişlik
        self._fare: QPointF | None = None

    def alan(self) -> QRectF:
        h = min(self.height() - 2, (self.width() - 2) * EOKUL[1] / EOKUL[0])
        w = h * EOKUL[0] / EOKUL[1]
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def paintEvent(self, _) -> None:
        if not self.resim:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing
                         | QPainter.RenderHint.SmoothPixmapTransform)
        r = self.alan()
        p.drawPixmap(r, self.resim, QRectF(self.resim.rect()))
        p.setPen(QPen(QColor("#9AA5B1"), 1))
        p.drawRect(r)
        if self.firca and self._fare:
            p.setPen(QPen(QColor(VURGU), 2))
            y = self.firca * r.width()
            p.drawEllipse(self._fare, y, y)

    def _bas(self, e, ilk: bool) -> None:
        self._fare = e.position()
        if self.firca and e.buttons() & Qt.MouseButton.LeftButton:
            r = self.alan()
            self.boyandi.emit((self._fare.x() - r.x()) / r.width(),
                              (self._fare.y() - r.y()) / r.height(), ilk)
        self.update()

    def mousePressEvent(self, e) -> None:
        self._bas(e, True)

    def mouseMoveEvent(self, e) -> None:
        self._bas(e, False)

    def leaveEvent(self, _) -> None:
        self._fare = None
        self.update()


def _dugmeler(d: QDialog, onay: str, kabul) -> QDialogButtonBox:
    k = QDialogButtonBox()
    k.addButton(onay, QDialogButtonBox.ButtonRole.AcceptRole)
    k.addButton("Vazgeç", QDialogButtonBox.ButtonRole.RejectRole)
    k.accepted.connect(kabul)
    k.rejected.connect(d.reject)
    return k


class AyarPenceresi(QDialog):
    def __init__(self, ust, klasor: str, buyuk_nusha: bool) -> None:
        super().__init__(ust)
        self.setWindowTitle("Ayarlar")
        self.setMinimumWidth(540)
        f = QFormLayout(self)
        self.klasor = QLineEdit(klasor)
        self.klasor.setReadOnly(True)
        sec = QPushButton("Değiştir…")
        sec.clicked.connect(self._sec)
        s = QHBoxLayout()
        s.addWidget(self.klasor, 1)
        s.addWidget(sec)
        f.addRow("Kayıt klasörü", s)
        self.buyuk = QCheckBox("Yüksek çözünürlüklü nüshayı da kaydet")
        self.buyuk.setChecked(buyuk_nusha)
        f.addRow("", self.buyuk)
        f.addRow(_dugmeler(self, "Kaydet", self.accept))

    def _sec(self) -> None:
        y = QFileDialog.getExistingDirectory(self, "Kayıt klasörü", self.klasor.text())
        if not y:
            return
        bulut = bulut_uyarisi(y)
        if bulut and not sor(self, "Bulut klasörü",
                             f"Bu klasör {bulut} ile eşitleniyor görünüyor. Öğrenci fotoğrafları "
                             "kurum dışına çıkar.", "Yine de kullan"):
            return
        self.klasor.setText(os.path.normpath(y))


def karekod(metin: str, kenar: int = 300) -> QPixmap:
    """OpenCV'nin kendi üretecidir; ek paket gerekmez."""
    m = cv2.QRCodeEncoder.create().encode(metin)
    m = cv2.copyMakeBorder(m[1:-1, 1:-1] if m[0].min() == m[1].min() == 255 else m,
                           4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255)
    kat = max(1, kenar // m.shape[0])
    m = cv2.resize(m, None, fx=kat, fy=kat, interpolation=cv2.INTER_NEAREST)
    return QPixmap.fromImage(qresim(cv2.cvtColor(m, cv2.COLOR_GRAY2BGR)))


class TelefonPenceresi(QDialog):
    """Karekod; pencere kapansa da bağlantı sürer, yalnız “Bağlantıyı kes” bitirir."""
    adres_degisti = Signal(str)
    kesildi = Signal()

    def __init__(self, ust, adresler: list[str]) -> None:
        super().__init__(ust)
        self.setWindowTitle("Telefonla çekim")
        d = QVBoxLayout(self)
        d.setContentsMargins(24, 20, 24, 20)
        d.setSpacing(10)
        d.addWidget(QLabel("Telefonun kamerasıyla karekodu okutun"))
        self.kod = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        d.addWidget(self.kod)
        self.url = QLabel(objectName="soluk", alignment=Qt.AlignmentFlag.AlignCenter)
        self.url.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        d.addWidget(self.url)
        self.durum = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        d.addWidget(self.durum)
        self.adres = QComboBox()
        self.adres.addItems(adresler)
        self.adres.activated.connect(lambda _: self.adres_degisti.emit(self.adres.currentText()))
        if len(adresler) > 1:
            s = QHBoxLayout()
            s.addWidget(QLabel("Sayfa açılmıyorsa başka adres deneyin"))
            s.addWidget(self.adres, 1)
            d.addLayout(s)
        not_ = QLabel("Telefon ve bilgisayar aynı ağda olmalıdır. Windows güvenlik duvarı "
                      "sorarsa Okul Foto'ya izin verin. Fotoğraf yalnız yerel ağdan geçer ama "
                      "şifrelenmez; herkese açık ağ kullanmayın.", objectName="soluk", wordWrap=True)
        not_.setFixedWidth(380)
        d.addWidget(not_)
        kes, kapat = QPushButton("Bağlantıyı kes"), QPushButton("Kapat", objectName="ana")
        kes.clicked.connect(lambda: (self.kesildi.emit(), self.reject()))
        kapat.clicked.connect(self.accept)
        s = QHBoxLayout()
        s.addWidget(kes)
        s.addStretch(1)
        s.addWidget(kapat)
        d.addLayout(s)

    def goster(self, url: str) -> None:
        self.kod.setPixmap(karekod(url))
        self.url.setText(url)

    def bagli(self, evet: bool) -> None:
        self.durum.setText("Telefon bağlandı" if evet else "Telefon bekleniyor…")
        self.durum.setStyleSheet(f"font-weight: 600; color: {TAMAM if evet else SOLUK};")


class ElleEkle(QDialog):
    """Listede olmayan öğrenci: nakil, yeni kayıt ya da liste beklenmeden çekim."""

    def __init__(self, ust, kayitli: set[str], subeler: list[str], sube: str | None) -> None:
        super().__init__(ust)
        self._kayitli = kayitli
        self.setWindowTitle("Öğrenci ekle")
        self.setMinimumWidth(380)
        f = QFormLayout(self)
        self.no, self.ad = QLineEdit(), QLineEdit()
        self.no.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{1,8}")))
        self.sube = QComboBox(editable=True)
        self.sube.addItems(subeler)
        self.sube.setCurrentText(sube or "")
        self.sube.lineEdit().setPlaceholderText("9/A")
        f.addRow("Okul no", self.no)
        f.addRow("Adı soyadı", self.ad)
        f.addRow("Şube", self.sube)
        f.addRow(QLabel("Liste yeniden aktarılınca elle eklenenler korunur; aynı numara yeni "
                        "listede varsa listedeki kayıt geçerli olur.", objectName="soluk",
                        wordWrap=True))
        f.addRow(_dugmeler(self, "Ekle", self._tamam))

    def _sube(self) -> str | None:
        m = re.fullmatch(r"(\d{1,2})\W*([^\W\d_]{1,3})", self.sube.currentText().strip())
        return f"{m[1]}/{buyuk(m[2])}" if m else None

    def _tamam(self) -> None:
        no = self.no.text().strip()
        if not no or len(self.ad.text().split()) < 2:
            bildir(self, "Eksik bilgi", "Okul numarasını ve öğrencinin adını soyadını girin.")
        elif self._sube() is None:
            bildir(self, "Şube anlaşılmadı", "Şubeyi “9/A” biçiminde yazın.")
        elif no in self._kayitli:
            bildir(self, "Numara kayıtlı", f"{no} numaralı öğrenci listede var.")
        else:
            self.accept()

    def ogrenci(self) -> Ogrenci:
        return Ogrenci(self.no.text().strip(), buyuk(" ".join(self.ad.text().split())),
                       self._sube(), elle=True)
