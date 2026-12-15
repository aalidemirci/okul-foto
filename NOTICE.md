Required Notice: Copyright 2026 Ahmet Ali DEMİRCİ

Okul Foto, PolyForm Noncommercial License 1.0.0 ile yayımlanır. Bağlayıcı koşullar LICENSE
dosyasındadır.

# Üçüncü taraf bileşenler

Lisans metinleri `LICENSES` klasöründedir; Windows paketinde kitaplıkların kendi lisans
dosyaları da `_internal/LICENSES/paketler` altındadır.

| Bileşen | Dosya | Lisans | Kaynak |
|---|---|---|---|
| MODNet (arka plan ayırma) | modeller/modnet.onnx | Apache-2.0 | github.com/ZHKKKe/MODNet; ONNX: huggingface.co/Xenova/modnet |
| YuNet (yüz bulma) | modeller/yunet.onnx | MIT | github.com/opencv/opencv_zoo |
| MediaPipe Face Landmarker, Google (göz, burun, çene) | modeller/yuz_noktalari.onnx | Apache-2.0 | github.com/google-ai-edge/mediapipe; ONNX: huggingface.co/FreeHugsForRobots/ps-face-landmarks |
| open-closed-eye-0001, Intel (göz açıklığı) | modeller/goz.onnx | Apache-2.0 | github.com/openvinotoolkit/open_model_zoo |
| OpenCV | — | Apache-2.0 | opencv.org |
| ONNX Runtime | — | MIT | onnxruntime.ai |
| NumPy, Pillow, openpyxl, xlrd, cv2-enumerate-cameras | — | BSD, MIT, HPND | pypi.org |

## Qt ve Qt for Python

Arayüz Qt 6.12.1 ve Qt for Python 6.12.1 (PySide6-Essentials, Shiboken6) ile çalışır. Telif
hakkı The Qt Company Ltd. ve Qt katkıcılarına aittir; GNU LGPL sürüm 3 koşullarıyla kullanılır
(LICENSES/LGPL-3.0-only.txt ve tamamladığı GPL-3.0-only.txt). Kitaplıklar değiştirilmeden, ayrı
paylaşımlı dosyalar olarak dağıtılır: `_internal/PySide6` ve `_internal/shiboken6` altındaki
dosyalar uyumlu bir sürümle değiştirilebilir. Kaynak kodu:

- https://download.qt.io/official_releases/qt/6.12/6.12.1/single/
- https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.1-src/

`testler/veri/portre.png`: NASA portresi (Eileen Collins), kamu malı.
