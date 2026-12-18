"""Integration tests for the local motion scene compiler and its catalogue."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

VIDEO = Path(__file__).resolve().parents[2] / 'plugins/bymax-video'
COMPILER = VIDEO / 'scripts/video-motion.cjs'


@unittest.skipUnless(shutil.which('node'), 'Node is required for HyperFrames')
class MotionTests(unittest.TestCase):
    """The scene handed to the editor is self-contained and can be addressed by the host."""

    def run_node(self, *args, data=None):
        """Run with no project or engine installed, just the plugin and Node."""
        return subprocess.run(['node', str(COMPILER), *args], input=json.dumps(data), text=True,
                              capture_output=True, check=False, cwd=tempfile.gettempdir())

    def test_all_scenes_build_and_are_discoverable(self):
        """Each effect compiles to a named, paused scene with no wall-clock animation."""
        names = json.loads(self.run_node('list').stdout)
        self.assertTrue({'comment-rain', 'floor-rise', 'video-tunnel', 'sound-trails'} <= set(names))
        catalogue = (VIDEO / 'skills/effects/SKILL.md').read_text()
        for name in names:
            with self.subTest(name=name):
                self.assertIn(f'| `{name}` |', catalogue)
                result = self.run_node('build', data={'effect': name, 'id': 'shot-2', 'seconds': 3.25})
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn('data-composition-id="shot-2"', result.stdout)
                self.assertIn('window.__timelines["shot-2"]', result.stdout)
                self.assertIn('paused: true', result.stdout)
                self.assertIn('3.25', result.stdout)
                self.assertNotRegex(result.stdout, r'Math\.random|Date\.now|setTimeout|requestAnimationFrame')
                self.assertEqual(result.stdout.count('<script>'), 1)
                script = result.stdout.partition('<script>')[2].partition('</script>')[0]
                harness = Path(__file__).with_name('motion_canvas.cjs').read_text()
                run = subprocess.run(['node'], input=harness + '\n' + script, text=True, capture_output=True)
                self.assertEqual(run.returncode, 0, run.stderr)

    def test_comment_text_remains_text(self):
        """A pasted question must not close the script element or add HTML."""
        text = '</script><img src=x onerror=alert(1)>'
        result = self.run_node('build', data={'effect': 'comment-rain', 'labels': [text]})
        self.assertEqual(result.returncode, 0)
        self.assertNotIn(text, result.stdout)
        self.assertEqual(result.stdout.count('</script>'), 1)

    def test_invalid_inputs_produce_no_scene(self):
        """Fail before writing a partial template or fetching a remote asset."""
        for change in [{'effect': 'missing'}, {'effect': 'constructor'}, {'seconds': 0}, {'seconds': '3'},
                       {'id': 'a"b'}, {'subject': '../a.jpg'}, {'subject': 'https://example.org/a.png'},
                       {'accent': 'bad'}, {'labels': []}, {'labels': [None]}, {'points': [[1]]},
                       {'values': [1, None]}, {'cards': ['assets/../a.png']}]:
            result = self.run_node('build', data={'effect': 'comment-rain', **change})
            self.assertNotEqual(result.returncode, 0, change)
            self.assertFalse(result.stdout)

    def test_standalone_comparison_uses_the_requested_options_only(self):
        """An interactive demo needs no renderer, customer assets or network access."""
        source = (VIDEO / 'skills/compose/references/motion.md').read_text()
        plan = json.loads(re.findall(r'```json\n(.*?)\n```', source, re.S)[0])
        plan['choices'][0]['why'] = 'Show </script> safely'
        result = self.run_node('preview', data=plan)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('function exploded(', result.stdout)
        self.assertIn('function edit(', result.stdout)
        self.assertNotIn('function tunnel(', result.stdout)
        self.assertNotIn('https://', result.stdout)
        self.assertEqual(result.stdout.count('</script>'), 1)
        plan['choices'][0]['take'] = 'assets/private.mp4'
        self.assertNotEqual(self.run_node('preview', data=plan).returncode, 0)

    def test_overlay_uses_a_muted_take_once_and_matches_the_scene(self):
        """The playhead and the shot end together and the camera zoom is on the wrapper."""
        shot = {'effect': 'camera-hud', 'overlay': True, 'take': 'assets/cut.mp4', 'seconds': 3.5}
        scene = self.run_node('build', data=shot)
        self.assertEqual(scene.returncode, 0, scene.stderr)
        self.assertEqual(scene.stdout.count('<video '), 1)
        self.assertIn('muted playsinline data-start="0" data-duration="3.5"', scene.stdout)
        self.assertIn('tl.to("#camera-hud-camera"', scene.stdout)
        for change in [{'effect': 'magazine-cover'}, {'overlay': False}, {'take': 'assets/../shot.mp4'}]:
            self.assertNotEqual(self.run_node('build', data={**shot, **change}).returncode, 0)

    def test_lenses_require_a_visible_face_and_a_track_covering_the_take(self):
        """A missing track cannot silently put a demonstration character over the person's take."""
        shot = {'effect': 'tracked-lenses', 'overlay': True, 'seconds': 1}
        self.assertNotEqual(self.run_node('build', data=shot).returncode, 0)
        for sample, status in [([[300, 400, 200, 200]], 1), ([[0, 0, 0, 0]] * 2, 1),
                               ([[300, 400, 200, 200], [310, 410, 202, 202]], 0)]:
            shot['track'] = {'fps': 2, 'face': sample}
            self.assertEqual(self.run_node('build', data=shot).returncode, status)

    def test_effect_recommendations_point_to_real_catalogue_entries(self):
        """Each decision row provides usable choices, all discoverable through the director."""
        guide = (VIDEO / 'skills/effects/references/selection.md').read_text()
        director = (VIDEO / 'skills/video/SKILL.md').read_text()
        self.assertIn('references/selection.md', director)
        table = [line for line in guide.splitlines() if line.startswith('| ')][2:]
        self.assertGreater(len(table), 10)
        catalogue = (VIDEO / 'skills/effects/SKILL.md').read_text()
        for row in table:
            names = re.findall(r'`([a-z0-9-]+)`', row)
            self.assertGreaterEqual(len(names), 2, row)
            for name in names:
                self.assertIn(f'| `{name}` |', catalogue)
