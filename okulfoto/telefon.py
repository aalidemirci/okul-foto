"""Telefonla çekim: yerel ağda, yalnız bağlantı penceresi açılınca çalışan küçük sunucu.

Programdaki tek ağ kodu budur. Adresteki rastgele anahtarı bilmeyen istek 404 alır; anahtar
her başlatmada değişir. Trafik şifresizdir (tarayıcılar yerel adrese sertifika kabul etmez),
bu yüzden telefona yalnız o anki öğrencinin numarası, adı ve soyadının baş harfi gider.
"""
from __future__ import annotations

import hmac
import json
import secrets
import socket
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from PySide6.QtCore import QObject, Qt, Signal

from .telefon_sayfasi import SAYFA

EN_BUYUK = 30 * 1024 * 1024


class TelefonHatasi(Exception):
    """Telefonda olduğu gibi gösterilecek ileti."""


def adresler() -> list[str]:
    """Bu bilgisayarın yerel ağ adresleri; telefonun ulaşması en olası olan başta."""
    bulunan: list[str] = []
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 9))    # UDP connect paket yollamaz, yalnız yolu seçtirir
        bulunan.append(s.getsockname()[0])
    except OSError:
        pass
    finally:
        s.close()
    try:
        bulunan += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    return [a for a in dict.fromkeys(bulunan) if not a.startswith(("127.", "169.254.", "0."))]


@dataclass
class _Istek:
    is_: str
    veri: dict
    bitti: threading.Event = field(default_factory=threading.Event)
    sonuc: object = None
    hata: str | None = None


class TelefonSunucusu(QObject):
    """İstekleri arayüz iş parçacığına taşır; öğrenci ve çekim durumu yalnız orada değişir."""
    _geldi = Signal(object)

    def __init__(self, adres: str, isleyici, ust: QObject | None = None) -> None:
        """isleyici(is, veri) arayüz iş parçacığında çağrılır; TelefonHatasi atabilir."""
        super().__init__(ust)
        self._isleyici = isleyici
        self.anahtar = secrets.token_urlsafe(12)
        self.durum: dict = {}           # telefonun yokladığı son durum; arayüz yazar
        self.son_yoklama = 0.0
        self._geldi.connect(self._calistir, Qt.ConnectionType.QueuedConnection)
        self._http = ThreadingHTTPServer((adres, 0), self._islemci())
        self._http.daemon_threads = True
        self._http.block_on_close = False
        self.url = f"http://{adres}:{self._http.server_address[1]}/{self.anahtar}/"
        threading.Thread(target=self._http.serve_forever, kwargs={"poll_interval": 0.2},
                         daemon=True).start()

    @property
    def bagli(self) -> bool:
        return time.monotonic() - self.son_yoklama < 8

    def kapat(self) -> None:
        self._http.shutdown()
        self._http.server_close()

    def _calistir(self, i: _Istek) -> None:
        try:
            i.sonuc = self._isleyici(i.is_, i.veri)
        except TelefonHatasi as h:
            i.hata = str(h)
        except Exception as h:
            i.hata = f"Bilgisayarda hata oluştu: {h}"
        i.bitti.set()

    def _sor(self, is_: str, veri: dict):
        i = _Istek(is_, veri)
        self._geldi.emit(i)
        if not i.bitti.wait(30):
            raise TelefonHatasi("Bilgisayar yanıt vermedi.")
        if i.hata is not None:
            raise TelefonHatasi(i.hata)
        return i.sonuc

    def _islemci(sunucu):  # noqa: N805
        class Islemci(BaseHTTPRequestHandler):
            timeout = 30
            server_version, sys_version = "OkulFoto", ""

            def log_message(self, *_):      # öğrenci numarası konsola/günlüğe düşmesin
                pass

            def _yaz(self, kod: int, tur: str, govde: bytes) -> None:
                self.send_response(kod)
                for ad, deger in (
                        ("Content-Type", tur), ("Content-Length", str(len(govde))),
                        ("Cache-Control", "no-store"), ("Referrer-Policy", "no-referrer"),
                        ("X-Content-Type-Options", "nosniff"),
                        ("Content-Security-Policy", "default-src 'none'; img-src 'self' blob:; "
                         "style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
                         "connect-src 'self'; frame-ancestors 'none'")):
                    self.send_header(ad, deger)
                self.end_headers()
                self.wfile.write(govde)

            def _json(self, veri, kod: int = 200) -> None:
                self._yaz(kod, "application/json; charset=utf-8",
                          json.dumps(veri, ensure_ascii=False).encode("utf-8"))

            def _yol(self) -> str | None:
                p = self.path.split("?")[0].split("/")
                if len(p) == 3 and hmac.compare_digest(p[1].encode("latin-1", "replace"),
                                                       sunucu.anahtar.encode()):
                    return p[2]
                # Gövde okunmadan kapatılırsa Windows bağlantıyı sıfırlar, yanıt ulaşmaz.
                boy = self.headers.get("Content-Length", "0")
                if boy.isdecimal() and 0 < int(boy) <= 65536:
                    self.rfile.read(int(boy))
                self._yaz(404, "text/plain; charset=utf-8", "Bulunamadı".encode())
                return None

            def do_GET(self) -> None:
                yol = self._yol()
                if yol is None:
                    return
                if yol == "":
                    self._yaz(200, "text/html; charset=utf-8", SAYFA.encode("utf-8"))
                elif yol == "durum":
                    sunucu.son_yoklama = time.monotonic()
                    self._json(sunucu.durum)
                elif yol == "onizleme":
                    try:
                        self._yaz(200, "image/jpeg", sunucu._sor("onizleme", {}))
                    except TelefonHatasi as h:
                        self._json({"hata": str(h)}, 409)
                else:
                    self._yaz(404, "text/plain", b"")

            def do_POST(self) -> None:
                yol = self._yol()
                if yol is None:
                    return
                try:
                    boy = int(self.headers.get("Content-Length", ""))
                except ValueError:
                    boy = -1
                if yol not in ("foto", "onayla", "yeniden", "atla") or not 0 <= boy <= EN_BUYUK:
                    self.close_connection = True
                    self._json({"hata": "Fotoğraf çok büyük ya da istek geçersiz."}, 400)
                    return
                govde = self.rfile.read(boy)
                if len(govde) != boy:
                    return                  # telefon bağlantıyı yarıda kesti
                try:
                    sunucu._sor(yol, {"no": self.headers.get("X-Ogrenci", ""),
                                      "cekim": self.headers.get("X-Cekim", ""),
                                      "govde": govde})
                    self._json(sunucu.durum)
                except TelefonHatasi as h:
                    self._json({"hata": str(h)}, 409)

        return Islemci
