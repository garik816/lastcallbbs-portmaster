#!/usr/bin/env python3
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile


GAME = 'LastCallBBS.exe'
REQUIRED = (
    GAME, GAME + '.config', 'Ionic.Zip.Reduced.dll', 'System.Speech.dll',
    'Content/deunicode.bin', 'Content/tokyo.dat',
    'Content/shaders/PSHeader.glsl', 'Content/shaders/VSHeader.glsl',
)
PAYLOAD = ('data', 'noarch', 'game')
INSTALLER = re.compile(r'^(?:gog[ ._-]*)?last[ ._-]*call[ ._-]*bbs.*\.sh$', re.I)


def report(message):
    print(message, file=sys.stderr, flush=True)


def validate_game(path):
    for name in REQUIRED:
        entry = path / name
        if not entry.is_file() or (entry.stat().st_size == 0):
            raise ValueError(f'Відсутній або порожній файл {name} у {path}')
    config = ET.parse(path / (GAME + '.config')).getroot()
    if not any(node.get('dll') == 'SDL2.dll' and node.get('os') == 'linux'
               for node in config.findall('dllmap')):
        raise ValueError(f'У {path} немає конфігурації SDL2 для Linux')


def archive_members(archive):
    entries = {}
    case_names = set()
    for info in archive.infolist():
        name = info.orig_filename.rstrip('/')
        parts = tuple(name.split('/'))
        if parts[:len(PAYLOAD)] != PAYLOAD or len(parts) <= len(PAYLOAD):
            continue
        if (any(part in ('', '.', '..') for part in parts)
                or any(char in name for char in ('\\', ':', '\x00'))):
            raise ValueError(f'Некоректний шлях в архіві: {name!r}')
        kind = stat.S_IFMT(info.external_attr >> 16)
        if kind not in (0, stat.S_IFREG, stat.S_IFDIR):
            raise ValueError(f'Непідтримуваний тип запису в архіві: {name!r}')
        key = name.casefold()
        if key in case_names:
            raise ValueError(f'Дублікат шляху в архіві: {name!r}')
        case_names.add(key)
        if not info.is_dir():
            entries[parts] = info

    roots = [parts[:-1] for parts in entries if parts[-1] == GAME
             and all(parts[:-1] + PurePosixPath(name).parts in entries for name in REQUIRED)]
    if len(roots) != 1:
        raise ValueError('ZIP має містити один повний комплект файлів Last Call BBS для Linux')
    root = roots[0]
    return [(Path(*parts[len(root):]), info) for parts, info in entries.items()
            if parts[:len(root)] == root]


def extract(source, stage):
    with zipfile.ZipFile(source) as archive:
        members = archive_members(archive)
        # exFAT може виділяти багато місця навіть для малих файлів.
        fs = os.statvfs(stage)
        block = fs.f_frsize or fs.f_bsize
        needed = sum(((info.file_size + block - 1) // block) * block for _, info in members)
        if needed + 8 * 1024 * 1024 > fs.f_bavail * block:
            raise ValueError(f'Бракує місця для встановлення {source.name}')
        for index, (relative, info) in enumerate(members, 1):
            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            # Читання до кінця перевіряє CRC ZIP до активації покоління.
            with archive.open(info) as original, target.open('xb') as copy:
                shutil.copyfileobj(original, copy, 1024 * 1024)
            if index % 250 == 0 or index == len(members):
                report(f'Розпаковано {index} із {len(members)} файлів')
    validate_game(stage)


def fingerprint(installer):
    details = installer.stat()
    return [installer.name, details.st_size, details.st_mtime_ns, details.st_ctime_ns]


def active_game(cache):
    try:
        record = json.loads((cache / 'active.json').read_text(encoding='utf-8'))
        generation = record['generation']
        if not re.fullmatch(r'game-[0-9a-f]{64}', generation):
            return None, None
        game = cache / generation
        validate_game(game)
        return game, record['installer']
    except (OSError, ValueError, KeyError, TypeError, ET.ParseError):
        return None, None


def install(cache, installer):
    current, installed = active_game(cache)
    before = fingerprint(installer)
    if current and before == installed:
        return current

    report(f'Перевірка та встановлення GOG {installer.name}')
    digest = hashlib.sha256()
    with installer.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    generation = 'game-' + digest.hexdigest()
    target = cache / generation
    with tempfile.TemporaryDirectory(prefix='stage-', dir=cache) as temporary:
        transaction = Path(temporary)
        if target.exists():
            try:
                validate_game(target)
            except (OSError, ValueError, ET.ParseError):
                target.rename(transaction / 'incomplete')
        if not target.exists():
            stage = transaction / 'game'
            stage.mkdir()
            extract(installer, stage)
        if fingerprint(installer) != before:
            raise ValueError('Інсталятор змінився під час читання. Дочекайтеся завершення копіювання')
        if not target.exists():
            stage.rename(target)
        record = transaction / 'active.json'
        with record.open('w', encoding='utf-8') as stream:
            json.dump({'generation': generation, 'installer': before}, stream)
            stream.flush()
            os.fsync(stream.fileno())
        record.replace(cache / 'active.json')
    report(f'Гру встановлено. Інсталятор збережено. SHA-256 {digest.hexdigest()}')
    return target


def select_game(port):
    manual = port / 'gamedata'
    if (manual / GAME).exists():
        validate_game(manual)
        return manual

    cache = port / '.gog'
    cache.mkdir(exist_ok=True)
    with (cache / 'install.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for abandoned in cache.glob('stage-*'):
            if abandoned.is_dir() and not abandoned.is_symlink():
                shutil.rmtree(abandoned)
        installers = [path for folder in (port, port / 'installers', manual) if folder.is_dir()
                      for path in folder.iterdir() if path.is_file() and INSTALLER.fullmatch(path.name)]
        if len(installers) > 1:
            names = ', '.join(str(path.relative_to(port)) for path in sorted(installers))
            raise ValueError(f'Знайдено кілька інсталяторів GOG. Залиште один: {names}')
        if installers:
            try:
                return install(cache, installers[0])
            except (OSError, ValueError, ET.ParseError, RuntimeError, zipfile.BadZipFile) as error:
                current, _ = active_game(cache)
                if current:
                    report(f'Помилка оновлення GOG: {error}. Запускається попередня версія')
                    return current
                raise
        current, _ = active_game(cache)
        if current:
            return current
        legacy = port / 'gogdata'
        if (legacy / GAME).exists():
            validate_game(legacy)
            return legacy
        raise ValueError('Скопіюйте Linux-інсталятор GOG (.sh) до lastcallbbs/ або файли гри до gamedata/')


def main():
    parser = argparse.ArgumentParser(description='Встановлення Last Call BBS із Linux-інсталятора GOG')
    parser.add_argument('port', type=Path, help='каталог lastcallbbs')
    args = parser.parse_args()
    try:
        print(select_game(args.port.resolve()))
    except (OSError, ValueError, ET.ParseError, RuntimeError, zipfile.BadZipFile) as error:
        report(f'Помилка встановлення: {error}')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
