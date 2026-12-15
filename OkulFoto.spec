# PyInstaller: .venv\Scripts\pyinstaller OkulFoto.spec --noconfirm
a = Analysis(["okul_foto.py"], datas=[("modeller/*.onnx", "modeller"), ("BENIOKU.md", "."),
                                      ("NOTICE.md", ".")],
             excludes=["tkinter", "pytest"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, exclude_binaries=True, name="OkulFoto", console=False)
COLLECT(exe, a.binaries, a.datas, name="OkulFoto")
