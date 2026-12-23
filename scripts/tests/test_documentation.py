"""Documentation layer: what the guides count and list is what the tree holds.

A new skill, helper or test module leaves every sentence around it true-looking and out of date.
These tests read the numbers and the lists back from the files they describe.
"""
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
PLUGINS = ROOT / 'plugins'
GUIDES = ('README.md', 'INSTALL.md', 'CODEX.md', 'AGENTS.md', 'CONTRIBUTING.md')
CODEX_COUNT = re.compile(r'(?<![\w.])(\d+) (?:native )?(?:Codex )?(?:entrypoints|skills)\b')


def read(name):
    """One file of the repository, as text."""
    return (ROOT / name).read_text(encoding='utf-8')


def count(pattern):
    """How many files under plugins/ a pattern finds."""
    return len(list(PLUGINS.glob(pattern)))


def plugins():
    """Every plugin that ships an entrypoint: bymax-all is an index and ships none."""
    return sorted(path.name for path in PLUGINS.iterdir() if entrypoints(path.name))


def entrypoints(plugin):
    """The names a person can invoke in one plugin."""
    base = PLUGINS / plugin
    return sorted([path.stem for path in base.glob('commands/*.md')]
                  + [path.parent.name for path in base.glob('skills/*/SKILL.md')])


def codex_skills():
    """The native Codex entrypoints."""
    return sorted(path.parent.name for path in (ROOT / 'codex/plugins/bymax-codex/skills').glob('*/SKILL.md'))


class CountTests(unittest.TestCase):
    """Numbers the guides state about the packages."""

    def test_the_readme_headline_counts_what_ships(self):
        """Rule: the Claude package's line in README.md states the plugins, commands, skills,
        sub-agents, hooks and templates under plugins/."""
        line = re.search(r'\*\*(\d+) plugins\*\* on a public marketplace — (\d+) slash commands, (\d+) skills, '
                         r'(\d+) sub-agents, (\d+) hooks,\s+(\d+) templates', read('README.md'))
        self.assertIsNotNone(line, 'the headline of README.md changed shape')
        templates = sum(1 for path in PLUGINS.glob('*/templates/*') if path.is_file())
        self.assertEqual([int(number) for number in line.groups()],
                         [len(plugins()), count('*/commands/*.md'), count('*/skills/*/SKILL.md'),
                          count('*/agents/*.md'), count('*/hooks/*.sh'), templates])

    def test_the_badges_count_what_ships(self):
        """Rule: the badges of README.md count the plugins and the Codex skills."""
        readme = read('README.md')
        self.assertIn(f'Claude_Code-{len(plugins())}_plugins-', readme)
        self.assertIn(f'Codex-{len(codex_skills())}_skills-', readme)

    def test_every_guide_states_the_number_of_codex_entrypoints(self):
        """Rule: a guide that counts the Codex skills gives their number. The Claude headline
        counts another package, so a line that names slash commands is left out."""
        for name in GUIDES:
            stated = [int(number) for line in read(name).splitlines() if 'slash commands' not in line
                      for number in CODEX_COUNT.findall(line)]
            with self.subTest(guide=name):
                self.assertTrue(stated, 'this guide no longer counts them: take it off the list')
                self.assertEqual(set(stated), {len(codex_skills())})

    def test_the_readme_counts_the_audit_references(self):
        """Rule: the reference count beside the `audit` skill is the number of its files."""
        stated = re.search(r'`audit` skill \+ (\d+) references', read('README.md'))
        self.assertEqual(int(stated[1]), count('bymax-qa/skills/audit/references/*.md'))


class ListTests(unittest.TestCase):
    """Lists the guides keep of plugins, entrypoints, helpers and tests."""

    def test_every_plugin_readme_names_its_entrypoints(self):
        """Rule: a plugin's README names each command and skill the plugin ships."""
        for plugin in plugins():
            text = read(f'plugins/{plugin}/README.md')
            missing = [name for name in entrypoints(plugin)
                       if f'/{plugin}:{name}' not in text and f'**`{name}`**' not in text]
            with self.subTest(plugin=plugin):
                self.assertEqual(missing, [])

    def test_every_plugin_readme_names_its_codex_skills(self):
        """Rule: the Codex guide names every native skill, and each plugin's README names the
        ones the package's catalog maps to that plugin's files."""
        guide = read('CODEX.md')
        self.assertEqual([name for name in codex_skills() if f'`{name}`' not in guide], [])
        catalog = json.loads(read('codex/plugins/bymax-codex/references/catalog.json'))
        for plugin in plugins():
            text = read(f'plugins/{plugin}/README.md')
            native = [name for name, source in catalog.items() if source.startswith(plugin + '/')]
            self.assertTrue(native, plugin)
            with self.subTest(plugin=plugin):
                self.assertEqual([name for name in native if f'`{name}`' not in text], [])

    def test_the_index_names_every_entrypoint(self):
        """Rule: bymax-all exists to list the set, so its README names every entrypoint."""
        text = read('plugins/bymax-all/README.md')
        missing = [f'/{plugin}:{name}' for plugin in plugins() for name in entrypoints(plugin)
                   if not re.search(re.escape(f'/{plugin}:{name}') + r'(?![\w-])', text)]
        self.assertEqual(missing, [])

    def test_the_readme_names_every_video_skill_and_portfolio_mode(self):
        """Rule: README.md's table names each video skill, and its portfolio row each mode the
        skill's own argument table defines."""
        readme = read('README.md')
        self.assertEqual([name for name in entrypoints('bymax-video')
                          if f'| `/bymax-video:{name}' not in readme], [])
        table = read('plugins/bymax-pm/skills/portfolio/SKILL.md').split('## Argument modes', 1)[1].split('\n### ', 1)[0]
        modes = re.findall(r'^\| `([a-z]+)', table, re.M)
        self.assertIn('lanes', modes)
        row = next(line for line in readme.splitlines() if line.startswith('| `/bymax-pm:portfolio`'))
        self.assertEqual([mode for mode in modes if f'`{mode}`' not in row], [])

    def test_the_video_readme_names_every_helper(self):
        """Rule: the helper table of bymax-video names each `video-*` file in scripts/."""
        text = read('plugins/bymax-video/README.md')
        helpers = sorted(path.name for path in (PLUGINS / 'bymax-video/scripts').glob('video-*'))
        self.assertIn('video-check.py', helpers)
        self.assertEqual([name for name in helpers if f'`{name}`' not in text], [])

    def test_the_coverage_map_names_every_test_module(self):
        """Rule: TESTING.md says what each module under scripts/tests and codex/tests protects."""
        text = read('TESTING.md')
        modules = sorted(path.name for folder in ('scripts/tests', 'codex/tests')
                         for path in (ROOT / folder).glob('test_*.py'))
        self.assertIn(Path(__file__).name, modules)
        self.assertEqual([name for name in modules if name not in text], [])

    def test_the_github_forms_name_every_plugin(self):
        """Rule: the pull request and bug report forms offer every plugin, the index included."""
        for name in ('.github/PULL_REQUEST_TEMPLATE.md', '.github/ISSUE_TEMPLATE/bug_report.md'):
            text = read(name)
            with self.subTest(form=name):
                self.assertEqual([plugin for plugin in [*plugins(), 'bymax-all'] if f'`{plugin}`' not in text], [])


class ProcedureTests(unittest.TestCase):
    """Command sequences the guides ask a person to run."""

    def test_the_readme_runs_the_gates_before_the_reviewers(self):
        """Rule: `prompt` and `codex` refuse until each declared check has passed, so the
        sequence in README.md puts `check` before both and `finish` last."""
        steps = re.findall(r'^python3 "\$FLOW" ([a-z]+)', read('README.md'), re.M)
        needed = ['prose', 'start', 'check', 'prompt', 'codex', 'record', 'triage', 'finish']
        self.assertEqual([step for step in steps if step in needed], needed)

    def test_no_guide_offers_the_flag_the_review_ignores(self):
        """Rule: `/bymax-quality:code-review` ignores `--adversarial`, so no install guide tells
        a person to pass it there."""
        for name in ('README.md', 'INSTALL.md', 'llms-install.md'):
            with self.subTest(guide=name):
                self.assertNotIn('/bymax-quality:code-review --adversarial', read(name))


if __name__ == '__main__':
    unittest.main()
