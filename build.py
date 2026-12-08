"""Build the Windows x64 executable and a matching SHA256 manifest."""
from pathlib import Path
import hashlib,subprocess,sys

root=Path(__file__).resolve().parent
if sys.platform!='win32':raise SystemExit('Build on Windows x64 with Python 3.10.')
from launcher import icon_image
assets=root/'assets';assets.mkdir(exist_ok=True)
icon_image().save(assets/'app.ico',sizes=[(16,16),(32,32),(48,48),(64,64)])
subprocess.run([sys.executable,'-m','PyInstaller','--noconfirm',str(root/'SGSWatchAssistant.spec')],cwd=root,check=True)
exe=root/'dist'/'SGSWatchAssistant-1.0.1-windows-x64.exe'
digest=hashlib.sha256(exe.read_bytes()).hexdigest()
(exe.parent/'SHA256SUMS.txt').write_text(f'{digest}  {exe.name}\n',encoding='utf-8')
print(f'Built {exe.name} ({exe.stat().st_size:,} bytes)')
