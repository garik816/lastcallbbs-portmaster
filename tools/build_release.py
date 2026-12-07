#!/usr/bin/env python3
import hashlib
from pathlib import Path
import shutil
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
PORT = ROOT / 'lastcallbbs'
FILES = (
    'Last Call BBS.sh', 'lastcallbbs/version.txt', 'lastcallbbs/install-gog.py',
    'lastcallbbs/diagnose.bash', 'lastcallbbs/probe.py', 'lastcallbbs/controls.gptk',
    'lastcallbbs/controls.ini', 'lastcallbbs/RendererPatch.cs', 'lastcallbbs/GraphicsBridge.cs', 'lastcallbbs/AudioBridge.cs',
    'lastcallbbs/gamedata/README.txt', 'lastcallbbs/installers/README.txt',
    'lastcallbbs/savedata/README.txt', 'lastcallbbs/cover.png',
)
METADATA = {
    'port.json': 'lastcallbbs/port.json', 'gameinfo.xml': 'lastcallbbs/gameinfo.xml',
    'README.md': 'lastcallbbs/README.md', 'CHANGELOG.md': 'lastcallbbs/CHANGELOG.md',
}


def pack():
    version = (PORT / 'version.txt').read_text(encoding='utf-8').strip()
    output = ROOT / 'dist'
    output.mkdir(exist_ok=True)
    canonical = output / 'lastcallbbs.zip'
    with ZipFile(canonical, 'w', compression=ZIP_DEFLATED) as archive:
        sources = {name: name for name in FILES}
        sources.update(METADATA)
        for source, name in sources.items():
            info = ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (0o100755 if name.endswith(('.sh', '.bash', '.py')) else 0o100644) << 16
            archive.writestr(info, (ROOT / source).read_bytes(), compress_type=ZIP_DEFLATED)
    with ZipFile(canonical) as archive:
        if archive.testzip() or set(archive.namelist()) != set(sources.values()):
            raise ValueError('Перевірка ZIP завершилася помилкою')
    named = output / f'LastCallBBS-PortMaster-v{version}.zip'
    shutil.copyfile(canonical, named)
    sha = hashlib.sha256(named.read_bytes()).hexdigest()
    (output / 'SHA256SUMS').write_text(f'{sha}  {canonical.name}\n{sha}  {named.name}\n', encoding='utf-8')
    print(named)


if __name__ == '__main__':
    pack()
