"""What the video helpers' tests share: loading a hyphenated script as a module, timed words, a quiet run.

Layer: test support, imported by the tests beside it.
"""
import contextlib
import importlib.util
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / 'plugins/bymax-video/scripts'


def module(name):
    """Import a hyphenated script file as a module."""
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), SCRIPTS / f'{name}.py')
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def word(text, start, stop=False):
    """One timed word a fifth of a second long."""
    return {'text': text, 'start': start, 'end': round(start + 0.2, 3), 'sentence_end': stop, 'stop': stop}


def said(start, text):
    """The timed words of one sentence starting at a time, the last one closing it."""
    parts = text.split()
    return [word(part, round(start + index * 0.25, 3), index == len(parts) - 1) for index, part in enumerate(parts)]


def quiet(function, *args, **kwargs):
    """Run a main function with its output swallowed and return its status."""
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return function(*args, **kwargs)
