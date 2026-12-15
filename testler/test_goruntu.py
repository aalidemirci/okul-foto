"""veri/portre.png: NASA'nın kamu malı Eileen Collins portresi."""
import io
from pathlib import Path

import cv2
import numpy as np
import pytest
from PIL import Image

from okulfoto import goruntu as G

KARE = G.dosyadan(Path(__file__).parent / "veri" / "portre.png")


@pytest.fixture(scope="module")
def denetim():
    return G.YuzDenetimi()


@pytest.fixture()
def cekim(denetim, _arka):
    return G.Cekim(KARE, denetim.analiz(KARE, canli=False).yuz, _arka)


@pytest.fixture(scope="module")
def _arka():
    return G.ArkaPlan()


def test_eokul_nushasi_olcusu(cekim):
    b = G.jpeg(cekim.foto(G.Ayar(), G.EOKUL[1]))
    r = Image.open(io.BytesIO(b))
    assert (r.format, r.size, r.mode) == ("JPEG", (133, 171), "RGB")
    # 35 x 45 mm basılır
    assert abs(r.size[0] / r.info["dpi"][0] * 25.4 - 35) < 0.6


def test_zemin_beyaz_yuz_yerinde(cekim):
    f = cekim.foto(G.Ayar())
    h, g = f.shape[:2]
    assert f[:h // 4, :g // 8].min() >= 250 and f[:h // 4, -g // 8:].min() >= 250
    assert f[h // 3:h // 2, g * 2 // 5:g * 3 // 5].mean() < 215


def test_bas_orani(cekim):
    _, ust, _, H = cekim.cerceve(G.Ayar())
    assert (cekim.yuz.cene - cekim.tepe) / H == pytest.approx(G.BAS_ORANI, abs=0.01)
    assert (cekim.tepe - ust) / H == pytest.approx(G.UST_BOSLUK, abs=0.01)


def test_goz_rengi_ve_yuz_degismez(cekim):
    """Rötuş yok: yüzün içi kaynakla aynı kalır."""
    y = cekim.yuz
    d = (slice(int(y.y + 20), int(y.y + y.yuk - 20)), slice(int(y.x + 20), int(y.x + y.g - 20)))
    assert np.abs(cekim._isikli(0)[d] - cekim.kare[d]).mean() < 1.5


@pytest.mark.parametrize("derece", [-14, 14])
def test_egik_bas(denetim, derece):
    M = cv2.getRotationMatrix2D((225, 120), derece, 1)
    k = cv2.warpAffine(KARE, M, (512, 512), borderMode=cv2.BORDER_REFLECT)
    assert "Baş yana eğik" in denetim.analiz(k, canli=False).uyarilar


def test_iyi_goruntu_uyarisiz_kotusu_uyarili(denetim):
    assert denetim.analiz(KARE, canli=False).hazir
    assert "Görüntü bulanık" in denetim.analiz(cv2.GaussianBlur(KARE, (0, 0), 3), False).uyarilar
    assert any("karanlık" in u for u in denetim.analiz((KARE * 0.25).astype(np.uint8), False).uyarilar)
    assert denetim.analiz(np.full((480, 640, 3), 128, np.uint8)).yuz is None


def test_alt_kenar_tasmaz(denetim, _arka):
    """Gövdenin altı kameraya girmemişse beden havada kalmaz."""
    k = KARE[:178]
    c = G.Cekim(k, denetim.analiz(k, canli=False).yuz, _arka)
    _, ust, _, H = c.cerceve(G.Ayar())
    assert ust + H <= c.kare.shape[0] + 1e-6
    assert any("Baş çok büyük" in u for u in c.uyarilar(G.Ayar()))


def test_firca_ve_geri_al(cekim):
    a = G.Ayar()
    once = cekim.foto(a)
    h, g = once.shape[:2]
    cekim.firca_baslat()
    cekim.firca(a, 0.5, 0.5, 0.06, sil=True)
    assert cekim.foto(a)[h // 2, g // 2].min() > 250
    cekim.firca_baslat()
    cekim.firca(a, 0.5, 0.5, 0.06, sil=False)
    assert cekim.foto(a)[h // 2, g // 2].min() < 240
    assert cekim.geri_al() and cekim.geri_al() and not cekim.geri_al()
    assert np.array_equal(cekim.foto(a), once)
