# PyInstaller: .venv\Scripts\pyinstaller OkulFoto.spec --noconfirm
import importlib.metadata as M
import importlib.util
from pathlib import Path

veri = [("modeller/*.onnx", "modeller"), ("okulfoto/simge/*", "okulfoto/simge"),
        ("README.md", "."), ("NOTICE.md", "."), ("LICENSE", "."),
        ("LICENSES/*.txt", "LICENSES")]
# Dağıtılan kitaplıkların lisans metinleri pakete girer.
for p in ("opencv-python-headless", "onnxruntime", "numpy", "pillow", "openpyxl", "et_xmlfile",
          "xlrd", "cv2-enumerate-cameras", "protobuf", "flatbuffers", "packaging", "pyinstaller"):
    for f in M.files(p) or []:
        ad = f.name.lower()
        if "dist-info" in str(f) and ad.startswith(("licen", "copying", "notice")):
            alt = str(f.parent).replace("\\", "/").split("dist-info", 1)[1].strip("/")
            veri.append((str(f.locate()), f"LICENSES/paketler/{p}/{alt}".rstrip("/")))
ort = Path(importlib.util.find_spec("onnxruntime").origin).parent
veri += [(str(ort / a), "LICENSES/paketler/onnxruntime") for a in ("LICENSE", "ThirdPartyNotices.txt")]

a = Analysis(["okul_foto.py"], datas=veri, excludes=["tkinter", "pytest"])
# Video dosyası okunmuyor; kamera DirectShow/Media Foundation ile açılır.
a.binaries = [b for b in a.binaries if "videoio_ffmpeg" not in b[0]]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="OkulFoto", console=False,
          icon="okulfoto/simge/simge.ico")
COLLECT(exe, a.binaries, a.datas, name="OkulFoto")
