"""Hook layer: secret-scanner blocks a write that holds a credential, and says so when it cannot look.

The hook reads the tool call with jq. A machine without jq gets the write through, so the hook
has to name the check that did not happen: silence there reads as a clean scan.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / 'plugins/bymax-quality/hooks/secret-scanner.sh'
# Joined here so that no line of this file holds the pattern itself.
KEY = 'AKIA' + 'ABCDEFGHIJKLMNOP'


class SecretScannerTests(unittest.TestCase):
    """What the PreToolUse hook answers for one Write."""

    def run_hook(self, content, path=None):
        """Hand the hook one Write tool call, on `path` when the case narrows it."""
        call = {'tool_name': 'Write', 'tool_input': {'file_path': '/work/app.ts', 'content': content}}
        environment = dict(os.environ) if path is None else dict(os.environ, PATH=path)
        return subprocess.run([shutil.which('bash'), str(HOOK)], input=json.dumps(call), env=environment,
                              capture_output=True, text=True, timeout=30)

    def path_without_jq(self):
        """A PATH holding only what the hook runs before it needs jq."""
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        (folder / 'cat').symlink_to(shutil.which('cat'))
        return str(folder)

    def test_without_jq_the_write_passes_with_a_warning(self):
        """Scenario: jq is missing. Rule: the write is allowed and the message says it was not checked."""
        run = self.run_hook(f'const key = "{KEY}"', self.path_without_jq())
        self.assertEqual(run.returncode, 0, run.stderr)
        message = json.loads(run.stdout)['systemMessage']
        self.assertIn('did not check', message)
        self.assertIn('jq', message)

    @unittest.skipUnless(shutil.which('jq'), 'the scan itself needs jq')
    def test_a_credential_is_blocked(self):
        """Scenario: the new content holds an AWS key. Rule: exit 2, the status that stops the write."""
        run = self.run_hook(f'const key = "{KEY}"')
        self.assertEqual(run.returncode, 2, run.stdout + run.stderr)
        self.assertEqual(json.loads(run.stdout)['decision'], 'block')

    @unittest.skipUnless(shutil.which('jq'), 'the scan itself needs jq')
    def test_a_clean_write_is_silent(self):
        """Scenario: nothing in the content matches. Rule: exit 0 and no message."""
        run = self.run_hook('const key = process.env.KEY')
        self.assertEqual((run.returncode, run.stdout), (0, ''), run.stderr)


if __name__ == '__main__':
    unittest.main()
