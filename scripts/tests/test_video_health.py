"""Regression layer for the read-only project and support checker."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[2] / 'plugins/bymax-video/scripts/video-health.py'
SPEC = importlib.util.spec_from_file_location('health', SCRIPT)
HEALTH = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(HEALTH)


class HealthTests(unittest.TestCase):
    """Check observable failures without installing tools, generating media or sending data."""

    def test_subtitle_boundaries(self):
        """An overlapping cue, unreadable input or excessive line fails the local check."""
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / 'test.srt'
            self.assertFalse(HEALTH._subtitle(file))
            file.write_text('1\n00:00:01,000 --> 00:00:03,000\nOne\n')
            self.assertTrue(HEALTH._subtitle(file))
            file.write_text(file.read_text() + '\n2\n00:00:02,000 --> 00:00:04,000\nTwo\n')
            self.assertFalse(HEALTH._subtitle(file))
            file.write_text('1\n00:00:01,000 --> 00:00:03,000\n' + 'X'*43)
            self.assertFalse(HEALTH._subtitle(file))
            file.write_text('1\n00:00:01 --> 00:00:03,000\nOne\n')
            self.assertFalse(HEALTH._subtitle(file))

    def test_missing_and_private_input(self):
        """A simulated silent clip passes animation and fails the recording profile."""
        with tempfile.TemporaryDirectory() as root:
            file = Path(root) / 'personal.mp4'
            self.assertFalse(HEALTH._stream(file, 'recording')[0]['ok'])
            file.touch()
            with patch.object(HEALTH, '_run', return_value='{"streams":[{"codec_type":"video"}]}'):
                rows = HEALTH._stream(file, 'recording')
                self.assertEqual(['audio_stream'], [r['check'] for r in rows if not r['ok']])
                self.assertNotIn(file.name, json.dumps(rows))
                self.assertTrue(all(r['ok'] for r in HEALTH._stream(file, 'animation')))

    def test_engine_is_never_invoked(self):
        """Inspect the local manifest and reject a mismatch or missing executable."""
        with tempfile.TemporaryDirectory() as root:
            engine = Path(root) / 'node_modules/hyperframes/package.json'
            engine.parent.mkdir(parents=True)
            engine.write_text('{"name":"hyperframes","version":"0.10.7"}')
            self.assertFalse(HEALTH._engine(Path(root))['ok'])
            binary = Path(root) / 'node_modules/.bin/hyperframes'
            binary.parent.mkdir()
            binary.touch()
            binary.with_suffix('.cmd').touch()
            self.assertTrue(HEALTH._engine(Path(root))['ok'])
            engine.write_text('{"name":"hyperframes","version":"1.0.0"}')
            self.assertFalse(HEALTH._engine(Path(root))['ok'])
