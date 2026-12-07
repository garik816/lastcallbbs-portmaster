import importlib.util
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile


MODULE = Path(__file__).resolve().parents[1] / 'lastcallbbs' / 'install-gog.py'
SPEC = importlib.util.spec_from_file_location('installer', MODULE)
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)
CONFIG = b'<configuration><dllmap dll="SDL2.dll" os="linux" target="libSDL2-2.0.so.0"/></configuration>'


class InstallerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.port = Path(self.temp.name)
        self.archive = self.port / 'last_call_bbs_1_0_57778.sh'

    def make_archive(self, version=b'v1', extra=(), omit=(), nested=''):
        payload = 'data/noarch/game/' + nested
        raw_zip = self.port / 'raw.zip'
        with ZipFile(raw_zip, 'w') as archive:
            for name in installer.REQUIRED:
                if name not in omit:
                    archive.writestr(payload + name, CONFIG if name.endswith('.config') else version)
            archive.writestr('scripts/config.lua', b'setup')
            for name, data in extra:
                archive.writestr(name, data)
        self.archive.write_bytes(b'#!/bin/bash\ntouch MUST_NOT_EXECUTE\nexit 4\n' + raw_zip.read_bytes())
        raw_zip.unlink()

    def test_self_extracting_archive_and_cached_game(self):
        self.make_archive(nested='Last Call BBS/')
        game = installer.select_game(self.port)
        self.assertTrue(self.archive.is_file())
        self.assertEqual((game / installer.GAME).read_bytes(), b'v1')
        self.assertIsNone(next(game.rglob('config.lua'), None))
        self.assertFalse((self.port / 'MUST_NOT_EXECUTE').exists())
        self.assertEqual(installer.select_game(self.port), game)
        self.archive.unlink()
        self.assertEqual(installer.select_game(self.port), game)

    def test_update_and_saves(self):
        self.make_archive()
        old = installer.select_game(self.port)
        saves = self.port / 'savedata'
        saves.mkdir()
        (saves / 'config.cfg').write_text('user settings')
        self.archive.unlink()
        self.archive = self.port / 'last_call_bbs_9_1_99999.sh'
        self.make_archive(version=b'v2')
        new = installer.select_game(self.port)
        self.assertNotEqual(new, old)
        self.assertEqual((new / installer.GAME).read_bytes(), b'v2')
        self.assertEqual((old / installer.GAME).read_bytes(), b'v1')
        self.assertEqual((saves / 'config.cfg').read_text(), 'user settings')

    def test_corrupt_update_keeps_previous_game(self):
        self.make_archive()
        old = installer.select_game(self.port)
        self.make_archive(version=b'CRC-SENTINEL', extra=(('data/noarch/game/early.dat', b'CRC-other'),))
        contents = self.archive.read_bytes().replace(b'CRC-other', b'BAD-bytes')
        self.archive.write_bytes(contents)
        self.assertEqual(installer.select_game(self.port), old)
        self.assertEqual(len(list((self.port / '.gog').glob('game-*'))), 1)

    def test_interrupted_installation(self):
        self.make_archive()
        stage = self.port / '.gog/stage-abandoned/game'
        stage.mkdir(parents=True)
        (stage / 'partial').write_bytes(b'part')
        self.assertTrue(installer.select_game(self.port).is_dir())
        self.assertFalse(stage.exists())

    def test_repairs_incomplete_cached_game(self):
        self.make_archive()
        game = installer.select_game(self.port)
        (game / 'System.Speech.dll').unlink()
        self.assertEqual(installer.select_game(self.port), game)
        self.assertTrue((game / 'System.Speech.dll').is_file())

    def test_missing_dependency(self):
        self.make_archive(omit=('System.Speech.dll',))
        with self.assertRaises(ValueError):
            installer.select_game(self.port)
        self.assertFalse((self.port / '.gog/active.json').exists())

    def test_traversal_and_duplicate_names(self):
        for name in ('data/noarch/game/../../../outside', 'data/noarch/game/CONTENT/DEUNICODE.BIN'):
            with self.subTest(name=name):
                self.make_archive(extra=((name, b'unsafe'),))
                with self.assertRaises(ValueError):
                    installer.select_game(self.port)
        self.assertFalse((self.port / 'outside').exists())

    def test_manual_installation(self):
        game = self.port / 'gamedata'
        for name in installer.REQUIRED:
            file = game / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(CONFIG if name.endswith('.config') else b'manual')
        self.archive.write_bytes(b'broken archive')
        self.assertEqual(installer.select_game(self.port), game)
        self.assertFalse((self.port / '.gog').exists())

    def test_ambiguous_installers(self):
        self.make_archive()
        self.archive.rename(self.port / 'gog_last_call_bbs_1_0.sh')
        self.make_archive()
        with self.assertRaisesRegex(ValueError, 'кілька інсталяторів'):
            installer.select_game(self.port)


if __name__ == '__main__':
    unittest.main()
