"""Okul Foto başlatıcısı.  --sina: pencere açmadan modelleri yükler (paket denetimi)."""
import sys


def main() -> int:
    if "--sina" in sys.argv:
        import numpy as np

        from okulfoto import arayuz  # noqa: F401  (Qt ve kamera modülleri pakette mi)
        from okulfoto.goruntu import ArkaPlan, YuzDenetimi
        from okulfoto.kamera import kameralar
        kare = np.full((480, 640, 3), 128, np.uint8)
        YuzDenetimi().analiz(kare)
        ArkaPlan().maske(kare)
        kameralar()
        return 0
    from okulfoto.arayuz import Pencere, uygulama
    u = uygulama()
    p = Pencere()
    p.show()
    return u.exec()


if __name__ == "__main__":
    raise SystemExit(main())
