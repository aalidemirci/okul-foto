"""Kamera iş parçacığı: kare okur, yüzü denetler, arayüze yollar."""
from __future__ import annotations

import os
import threading
import time
from collections import deque

os.environ.setdefault("OPENCV_VIDEOIO_MSMF_ENABLE_HW_TRANSFORMS", "0")  # yoksa açılış çok yavaş

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal

from .goruntu import Analiz, YuzDenetimi


def kameralar() -> list[tuple[str, int]]:
    """[(ad, dizin)] — DirectShow sırasıyla."""
    try:
        from cv2_enumerate_cameras import enumerate_cameras
        return [(k.name, k.index - cv2.CAP_DSHOW if k.index >= cv2.CAP_DSHOW else k.index)
                for k in enumerate_cameras(cv2.CAP_DSHOW)]
    except Exception:
        return [("Kamera", 0)]


class Kamera(QThread):
    kare_geldi = Signal(object, object)     # np.ndarray, Analiz
    hata = Signal(str)

    def __init__(self, dizin: int, denetim: YuzDenetimi, ust=None) -> None:
        super().__init__(ust)
        self._dizin = dizin
        self._denetim = denetim
        self._dur = threading.Event()
        self._son: deque = deque(maxlen=8)  # (zaman, kare, analiz)
        self._kilit = threading.Lock()
        self.islendi = threading.Event()    # arayüz yetişemezse kare biriktirme
        self.islendi.set()

    def _ac(self) -> cv2.VideoCapture | None:
        for arka in (cv2.CAP_DSHOW, cv2.CAP_MSMF):
            k = cv2.VideoCapture(self._dizin, arka)
            if k.isOpened():
                # MJPG istenmezse çoğu webcam 1080p'yi saniyede 5 kareyle verir.
                k.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
                k.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
                k.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
                if k.read()[0]:
                    return k
            k.release()
        return None

    def run(self) -> None:
        k = self._ac()
        if k is None:
            self.hata.emit("Kamera açılamadı. Başka bir program kullanıyor olabilir; Windows "
                           "Ayarlar › Gizlilik › Kamera iznini de denetleyin.")
            return
        bos = 0
        try:
            while not self._dur.is_set():
                tamam, kare = k.read()
                if not tamam:
                    bos += 1
                    if bos > 30:
                        self.hata.emit("Kamera bağlantısı kesildi.")
                        return
                    time.sleep(0.03)
                    continue
                bos = 0
                if not self.islendi.is_set():
                    continue
                a = self._denetim.analiz(kare)
                with self._kilit:
                    self._son.append((time.monotonic(), kare, a))
                self.islendi.clear()
                self.kare_geldi.emit(kare, a)
        finally:
            k.release()

    def en_iyi(self) -> tuple[np.ndarray, Analiz] | None:
        """Son yarım saniyenin en net, gözleri açık karesi (göz kırpmaya karşı)."""
        with self._kilit:
            aday = [x for x in self._son if time.monotonic() - x[0] < 0.5 and x[2].yuz]
        if not aday:
            return None
        _, kare, a = max(aday, key=lambda x: x[2].puan)
        return kare, a

    def durdur(self) -> None:
        self._dur.set()
        self.islendi.set()
        self.wait(5000)
