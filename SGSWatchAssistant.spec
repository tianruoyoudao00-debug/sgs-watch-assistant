# Build with: python -m PyInstaller --noconfirm SGSWatchAssistant.spec
from pathlib import Path
from PyInstaller.utils.hooks import collect_all

root=Path(SPECPATH)
datas=[(str(root/name),name if (root/name).is_dir() else '.') for name in
       ('sgs_web.html','sgs_web.js','models','data','LICENSES','THIRD_PARTY_NOTICES.md')]
binaries=[];hiddenimports=['pystray._win32']
for package in ('rapidocr_onnxruntime','onnxruntime'):
    package_data,package_bins,package_hidden=collect_all(package)
    datas+=package_data;binaries+=package_bins;hiddenimports+=package_hidden
a=Analysis([str(root/'launcher.py')],pathex=[str(root)],binaries=binaries,datas=datas,
    hiddenimports=hiddenimports,hookspath=[],hooksconfig={},runtime_hooks=[],
    excludes=['torch','tensorflow','pandas','matplotlib','scipy','sympy','IPython','pytest','notebook','tkinter'],
    noarchive=False,optimize=1)
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,a.binaries,a.datas,[],name='SGSWatchAssistant-1.0.1-windows-x64',
    debug=False,bootloader_ignore_signals=False,strip=False,upx=False,console=False,
    disable_windowed_traceback=True,icon=str(root/'assets'/'app.ico'))
