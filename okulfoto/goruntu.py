"""Görüntü işleme çekirdeği: yüz denetimi, arka planı beyazlatma, kadraj, JPEG.

Arayüz ve dosya düzeni bilmez. Yüze rötuş yapılmaz; yalnız arka plan, kadraj ve
genel ışık değişir.
"""
from __future__ import annotations

import io
import math
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps

# Windows derlemesi varsayılan olarak Windows tanılama kanalına olay yazar; kapatılır.
ort.disable_telemetry_events()

# e-Okul: 35 x 45 mm, 133 x 171 piksel, JPEG
EOKUL = (133, 171)
BUYUK_YUKSEKLIK = 1080      # yüksek çözünürlüklü nüshanın üst sınırı
BAS_ORANI = 0.62            # saç üstü-çene yüksekliği / fotoğraf yüksekliği
UST_BOSLUK = 0.10


def model_yolu(ad: str) -> str:
    kok = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return str(kok / "modeller" / ad)


def _oturum(ad: str) -> ort.InferenceSession:
    # Yol yerine bayt verilir: Türkçe karakterli kullanıcı klasöründe de açılır.
    return ort.InferenceSession(Path(model_yolu(ad)).read_bytes(),
                                providers=["CPUExecutionProvider"])


YAKLAS, UZAKLAS = "Öğrenci kameraya yaklaşsın", "Öğrenci biraz uzaklaşsın"
USTTE, ORTALA = "Baş kadrajın üstüne çok yakın", "Öğrenci ortaya geçsin"
YERLESIM = {YAKLAS, UZAKLAS, USTTE, ORTALA}


@dataclass
class Yuz:
    x: float
    y: float
    g: float
    yuk: float
    noktalar: np.ndarray        # sol göz, sağ göz (görüntüde soldan sağa), burun, ağız x2
    cene_y: float | None = None

    @property
    def cene(self) -> float:
        return self.y + self.yuk if self.cene_y is None else self.cene_y

    @property
    def merkez_x(self) -> float:
        return self.x + self.g / 2

    @property
    def egim(self) -> float:
        a, b = self.noktalar[0], self.noktalar[1]
        return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))

    @property
    def donukluk(self) -> float:
        """Burnun göz ortasından sapması / göz aralığı; 0 tam önden bakıştır."""
        a, b, burun = self.noktalar[:3]
        yon = b - a
        return float(np.dot(burun - (a + b) / 2, yon) / max(np.dot(yon, yon), 1e-6))


@dataclass
class Analiz:
    yuz: Yuz | None = None
    uyarilar: list[str] = field(default_factory=list)
    puan: float = 0.0           # ardışık karelerden en iyisini seçmek için

    @property
    def hazir(self) -> bool:
        return self.yuz is not None and not self.uyarilar

    def cekim_uyarilari(self) -> list[str]:
        """Uzaklık ve ortalama çekimden sonra otomatik kadrajla çözülür; gerisi kalır."""
        return [u for u in self.uyarilar if u not in YERLESIM]


class YuzDenetimi:
    """Kamera iş parçacığı ve arayüz aynı nesneyi kullanabilir; çağrılar kilitlidir."""

    def __init__(self) -> None:
        veri = np.frombuffer(Path(model_yolu("yunet.onnx")).read_bytes(), np.uint8)
        self._bul = cv2.FaceDetectorYN.create(
            "onnx", veri, np.empty(0, np.uint8), (320, 320), 0.75, 0.3, 50)
        self._goz = _oturum("goz.onnx")
        self._goz_girdi = self._goz.get_inputs()[0].name
        self._ag = _oturum("yuz_noktalari.onnx")
        self._ag_girdi = self._ag.get_inputs()[0].name
        self._kilit = threading.Lock()

    def yuzler(self, kare: np.ndarray) -> list[Yuz]:
        yuk, gen = kare.shape[:2]
        olcek = min(1.0, 640 / max(gen, yuk))
        kucuk = cv2.resize(kare, (round(gen * olcek), round(yuk * olcek)),
                           interpolation=cv2.INTER_AREA)
        with self._kilit:
            self._bul.setInputSize((kucuk.shape[1], kucuk.shape[0]))
            _, sonuc = self._bul.detect(kucuk)
        cikti = []
        for s in (sonuc if sonuc is not None else []):
            s = s[:14] / olcek
            n = s[4:14].reshape(5, 2).copy()
            if n[0][0] > n[1][0]:
                n[[0, 1]] = n[[1, 0]]
            cikti.append(Yuz(*map(float, s[:4]), n))
        return sorted(cikti, key=lambda y: -y.g * y.yuk)

    def ince_noktalar(self, kare: np.ndarray, yuz: Yuz) -> Yuz:
        """Bulucunun verdiği noktalar eğik başı izlemiyor (12 derece, 2 ölçülüyor); göz,
        burun ve çene MediaPipe yüz ağından alınır."""
        kenar = 1.5 * max(yuz.g, yuz.yuk)
        x0, y0 = yuz.merkez_x - kenar / 2, yuz.y + yuz.yuk / 2 - kenar / 2
        o = 256 / kenar
        # Önce ilgili bölge kesilir, sonra alan ortalamasıyla küçültülür.
        bx, by = max(0, int(x0)), max(0, int(y0))
        bolge = kare[by:int(y0 + kenar) + 2, bx:int(x0 + kenar) + 2]
        if o < 1:
            bolge = cv2.resize(bolge, None, fx=o, fy=o, interpolation=cv2.INTER_AREA)
            M = np.float32([[1, 0, (bx - x0) * o], [0, 1, (by - y0) * o]])
        else:
            M = np.float32([[o, 0, (bx - x0) * o], [0, o, (by - y0) * o]])
        g = cv2.warpAffine(bolge, M, (256, 256), flags=cv2.INTER_LINEAR,
                           borderMode=cv2.BORDER_REPLICATE)
        g = cv2.cvtColor(g, cv2.COLOR_BGR2RGB).astype(np.float32)[None] / 255
        ag, guven = self._ag.run(["Identity", "Identity_1"], {self._ag_girdi: g})
        if float(guven.ravel()[0]) < 0:         # logit: yüz olasılığı yarının altında
            return yuz
        n = ag.reshape(478, 3)[:, :2] / o + [x0, y0]
        noktalar = np.array([n[[33, 133, 159, 145]].mean(0), n[[263, 362, 386, 374]].mean(0),
                             n[1], n[61], n[291]])
        if noktalar[0][0] > noktalar[1][0]:
            return yuz
        return Yuz(yuz.x, yuz.y, yuz.g, yuz.yuk, noktalar, float(n[152][1]))

    def goz_acikligi(self, kare: np.ndarray, yuz: Yuz) -> float:
        """İki gözün daha kapalı olanının açık olma olasılığı (0-1)."""
        aralik = float(np.linalg.norm(yuz.noktalar[1] - yuz.noktalar[0]))
        sonuc = []
        for goz in yuz.noktalar[:2]:
            kenar = max(8, round(aralik * 0.6))
            parca = cv2.getRectSubPix(kare, (kenar, kenar), tuple(map(float, goz)))
            g = cv2.resize(parca, (32, 32), interpolation=cv2.INTER_AREA).astype(np.float32)
            g = ((g - 127) / 255).transpose(2, 0, 1)[None]
            c = np.asarray(self._goz.run(None, {self._goz_girdi: g})[0]).ravel()
            sonuc.append(float(c[1]))
        return min(sonuc)

    def analiz(self, kare: np.ndarray, canli: bool = True) -> Analiz:
        yuzler = self.yuzler(kare)
        if not yuzler:
            return Analiz(None, ["Yüz bulunamadı"])
        y = self.ince_noktalar(kare, yuzler[0])
        yuk, gen = kare.shape[:2]
        u: list[str] = []
        if len(yuzler) > 1 and yuzler[1].g > 0.35 * y.g:
            u.append("Kadrajda birden fazla kişi var")
        if canli:
            if y.yuk < 0.24 * yuk:
                u.append(YAKLAS)
            elif y.yuk > 0.52 * yuk:
                u.append(UZAKLAS)
            if y.y < 0.40 * y.yuk:
                u.append(USTTE)
            if abs(y.merkez_x / gen - 0.5) > 0.12:
                u.append(ORTALA)
        if abs(y.egim) > 7:
            u.append("Baş yana eğik")
        if abs(y.donukluk) > 0.18:
            u.append("Öğrenci doğrudan kameraya baksın")
        x0, y0 = max(0, round(y.x)), max(0, round(y.y))
        parca = kare[y0:round(y.y + y.yuk), x0:round(y.x + y.g)]
        gri = cv2.cvtColor(parca, cv2.COLOR_BGR2GRAY)
        isik = float(np.median(gri))
        if isik < 65:
            u.append("Yüz karanlık, ışığı artırın")
        elif isik > 225:
            u.append("Yüz fazla aydınlık, ışığı azaltın")
        gri = cv2.resize(gri, (160, max(1, round(160 * gri.shape[0] / gri.shape[1]))),
                         interpolation=cv2.INTER_AREA)
        # Kontrasta bölünür; yoksa loş ama net görüntü bulanık sayılır.
        netlik = float(cv2.Laplacian(gri, cv2.CV_32F).var() / max(float(gri.var()), 1.0))
        if netlik < NETLIK_SINIRI:
            u.append("Görüntü bulanık")
        goz = self.goz_acikligi(kare, y)
        if goz < 0.5:
            u.append("Gözler kapalı görünüyor")
        return Analiz(y, u, puan=min(netlik, 0.5) + goz - 0.3 * len(u))


NETLIK_SINIRI = 0.012


@dataclass
class Ayar:
    """Önizlemede elle değiştirilen kadraj ve ışık."""
    yakinlik: float = 1.0
    dx: float = 0.0             # fotoğraf genişliğine oran
    dy: float = 0.0
    parlaklik: float = 0.0      # -1 … 1


class ArkaPlan:
    """MODNet ile kişi maskesi (0-1) üretir."""

    def __init__(self) -> None:
        self._o = _oturum("modnet.onnx")
        self._girdi = self._o.get_inputs()[0].name

    def maske(self, kare: np.ndarray) -> np.ndarray:
        yuk, gen = kare.shape[:2]
        olcek = 512 / min(yuk, gen)
        boyut = tuple(max(32, round(b * olcek / 32) * 32) for b in (gen, yuk))
        g = cv2.resize(kare, boyut, interpolation=cv2.INTER_AREA if olcek < 1 else cv2.INTER_LINEAR)
        g = cv2.cvtColor(g, cv2.COLOR_BGR2RGB).astype(np.float32) / 127.5 - 1
        m = self._o.run(None, {self._girdi: g.transpose(2, 0, 1)[None]})[0][0, 0]
        m = cv2.resize(m, (gen, yuk), interpolation=cv2.INTER_LINEAR)
        # Uçları temizle: zeminde gri pus, yüzde saydamlık kalmasın.
        return np.clip((m - 0.06) / 0.88, 0, 1).astype(np.float32)


def _kisi_bolgesi(kare: np.ndarray, y: Yuz) -> tuple[np.ndarray, Yuz]:
    """Maske modeline yalnız kişinin çevresini verir; kenar çözünürlüğü artar."""
    yuk, gen = kare.shape[:2]
    x0 = max(0, round(y.merkez_x - 2.6 * y.g))
    x1 = min(gen, round(y.merkez_x + 2.6 * y.g))
    y0 = max(0, round(y.y - 1.1 * y.yuk))
    y1 = min(yuk, round(y.y + 2.6 * y.yuk))
    return kare[y0:y1, x0:x1].copy(), Yuz(y.x - x0, y.y - y0, y.g, y.yuk,
                                          y.noktalar - np.array([x0, y0]), y.cene - y0)


def _yalniz_kisi(maske: np.ndarray, y: Yuz) -> np.ndarray:
    """Yüzle bağlantısız parçaları (arkadaki eşya, kişi) atar."""
    _, etiket = cv2.connectedComponents((maske > 0.25).astype(np.uint8))
    h, g = maske.shape
    k = etiket[min(h - 1, max(0, round(y.y + y.yuk / 2))), min(g - 1, max(0, round(y.merkez_x)))]
    if k == 0:
        return maske
    cevre = cv2.dilate((etiket == k).astype(np.uint8), np.ones((9, 9), np.uint8))
    return maske * cevre


def _on_plan(kare: np.ndarray, maske: np.ndarray) -> np.ndarray:
    """Saç kenarına sinen eski zemin rengini ayıklar (blur-fusion kestirimi)."""
    I = kare.astype(np.float32)
    a = maske[..., None]

    def tur(F, B, r):
        ba = cv2.blur(maske, (r, r))[..., None]
        bF = cv2.blur(F * a, (r, r)) / (ba + 1e-5)
        bB = cv2.blur(B * (1 - a), (r, r)) / (1 - ba + 1e-5)
        return np.clip(bF + a * (I - a * bF - (1 - a) * bB), 0, 255), bB

    F, B = tur(I, I, 91)
    return tur(F, B, 7)[0]


class Cekim:
    """Bir fotoğraf: kaynak kare + maske; kadraj ve fırça düzeltmesi bunun üzerindedir."""

    def __init__(self, kare: np.ndarray, yuz: Yuz, arka: ArkaPlan) -> None:
        self.kare, self.yuz = _kisi_bolgesi(kare, yuz)
        self.maske = _yalniz_kisi(arka.maske(self.kare), self.yuz)
        self._on = _on_plan(self.kare, self.maske)
        self._gecmis: list[tuple[np.ndarray, np.ndarray]] = []
        self.tepe = self._sac_ustu()

    def _sac_ustu(self) -> float:
        y = self.yuz
        x0, x1 = max(0, round(y.x)), min(self.maske.shape[1], round(y.x + y.g))
        satir = (self.maske[:max(1, round(y.y + y.yuk * 0.5)), x0:x1] > 0.5).mean(axis=1)
        dolu = np.flatnonzero(satir > 0.12)
        tepe = float(dolu[0]) if len(dolu) else y.y
        # Maske yukarıda başka bir şeye bağlandıysa kadraj bozulmasın.
        return min(max(tepe, y.y - 0.75 * y.yuk), y.y + 0.05 * y.yuk)

    # ---- kadraj
    def cerceve(self, a: Ayar) -> tuple[float, float, float, float]:
        """(x, y, genişlik, yükseklik) — oran daima 133:171."""
        H = (self.yuz.cene - self.tepe) / BAS_ORANI / a.yakinlik
        ust = self.tepe - UST_BOSLUK * H - a.dy * H
        tasma = ust + H - self.kare.shape[0]
        if tasma > 0:               # altta görüntü yoksa gövde havada kalmasın
            H -= tasma
        W = H * EOKUL[0] / EOKUL[1]
        x = self.yuz.merkez_x - W / 2 - a.dx * W
        return x, ust, W, H

    def uyarilar(self, a: Ayar) -> list[str]:
        x, ust, W, H = self.cerceve(a)
        u = []
        if (self.yuz.cene - self.tepe) / H > 0.78:
            u.append("Baş çok büyük: öğrenci uzaklaşsın ya da kamera aşağı insin")
        s0, s1 = max(0, round(ust)), round(ust + H)
        if (x < -1 and self.maske[s0:s1, 0].max(initial=0) > 0.5) or \
           (x + W > self.maske.shape[1] + 1 and self.maske[s0:s1, -1].max(initial=0) > 0.5):
            u.append("Omuz kadrajın dışında kalmış")
        if self.tepe <= 1:
            u.append("Saçın üstü kadrajın dışında kalmış")
        if W < EOKUL[0]:
            u.append("Çözünürlük düşük: öğrenci kameraya yaklaşsın")
        return u

    def _isikli(self, parlaklik: float) -> np.ndarray:
        y = self.yuz
        p = self._on[max(0, round(y.y)):round(y.y + y.yuk), max(0, round(y.x)):round(y.x + y.g)]
        orta = float(np.median(cv2.cvtColor(p, cv2.COLOR_BGR2GRAY)))
        gama = 1.0
        # Yalnız belirgin az ışıklı çekim, sınırlı ölçüde açılır; ten rengi "düzeltilmez".
        if 1 < orta < 95:
            gama = max(0.75, math.log(95 / 255) / math.log(orta / 255))
        gama *= 2 ** (-parlaklik)
        if abs(gama - 1) < 1e-3:
            return self._on
        return 255 * np.power(self._on / 255, gama)

    def foto(self, a: Ayar, yukseklik: int | None = None) -> np.ndarray:
        """Beyaz zeminli, kadrajlı fotoğraf (BGR)."""
        x, ust, W, H = self.cerceve(a)
        m = self.maske[..., None]
        tam = self._isikli(a.parlaklik) * m + 255.0 * (1 - m)
        if yukseklik is None:
            yukseklik = int(min(BUYUK_YUKSEKLIK, max(EOKUL[1], round(H))))
        if yukseklik == EOKUL[1]:
            boyut = EOKUL
        else:
            boyut = (round(yukseklik * EOKUL[0] / EOKUL[1]), yukseklik)
        sx, sy = boyut[0] / W, boyut[1] / H
        if sy < 1:                  # küçültmede örtüşme (aliasing) olmasın
            s = 0.45 / sy
            tam = cv2.GaussianBlur(tam, (0, 0), s)
        M = np.float32([[sx, 0, (0.5 - x) * sx - 0.5], [0, sy, (0.5 - ust) * sy - 0.5]])
        c = cv2.warpAffine(tam, M, boyut, flags=cv2.INTER_LINEAR if sy < 1 else cv2.INTER_CUBIC,
                           borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 255, 255))
        if sy < 1:                  # ön bulanıklığın götürdüğü keskinliği geri al
            c = cv2.addWeighted(c, 1.35, cv2.GaussianBlur(c, (0, 0), 0.8), -0.35, 0)
        return np.clip(np.rint(c), 0, 255).astype(np.uint8)

    # ---- fırça
    def firca_baslat(self) -> None:
        self._gecmis.append((self.maske.copy(), self._on.copy()))
        del self._gecmis[:-20]

    def firca(self, a: Ayar, fx: float, fy: float, yaricap: float, sil: bool) -> None:
        """fx, fy ve yarıçap, fotoğrafa oranlıdır (yarıçap genişliğe)."""
        x, ust, W, H = self.cerceve(a)
        cx, cy, r = x + fx * W, ust + fy * H, max(1.5, yaricap * W)
        yy, xx = np.ogrid[:self.maske.shape[0], :self.maske.shape[1]]
        d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
        etki = np.clip((r - d) / (0.35 * r), 0, 1).astype(np.float32)
        if sil:
            self.maske = self.maske * (1 - etki)
        else:
            self.maske = np.maximum(self.maske, etki)
            e = etki[..., None]
            self._on = self._on * (1 - e) + self.kare * e

    def geri_al(self) -> bool:
        if not self._gecmis:
            return False
        self.maske, self._on = self._gecmis.pop()
        return True


def jpeg(foto: np.ndarray, kalite: int = 95) -> bytes:
    """Temel (baseline) JPEG; 96 dpi künyesiyle 133 x 171 piksel 35 x 45 mm basılır."""
    dpi = round(foto.shape[0] / 45 * 25.4)
    b = io.BytesIO()
    Image.fromarray(cv2.cvtColor(foto, cv2.COLOR_BGR2RGB)).save(
        b, "JPEG", quality=kalite, subsampling=0, dpi=(dpi, dpi))
    return b.getvalue()


def dosyadan(yol: str | Path | io.BytesIO) -> np.ndarray:
    """Telefonda çekilmiş fotoğrafı, yönünü düzelterek açar."""
    with Image.open(yol) as r:
        r = ImageOps.exif_transpose(r).convert("RGB")
        r.thumbnail((3000, 3000))
        return cv2.cvtColor(np.asarray(r), cv2.COLOR_RGB2BGR)
