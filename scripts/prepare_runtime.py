"""OpenTele 1.15.1 compatibility with Python 3.13 class metadata.

Only excludes interpreter bookkeeping attributes from class extension. Telegram
requests, sessions and client settings are untouched. Run after pip install.
"""
import importlib.util
from pathlib import Path
import sys


def prepare():
    if sys.version_info < (3, 13):
        return
    spec = importlib.util.find_spec('opentele')
    if spec is None or spec.origin is None:
        raise RuntimeError('Install opentele from requirements.txt first.')
    path = Path(spec.origin).parent / 'utils.py'
    text = path.read_text(encoding='utf-8')
    original = 'crossDelete = ["__abstractmethods__", "__module__", "_abc_impl", "__doc__"]'
    patched = 'crossDelete = ["__abstractmethods__", "__module__", "_abc_impl", "__doc__", "__firstlineno__", "__static_attributes__"]'
    if patched in text:
        return
    if text.count(original) != 1:
        raise RuntimeError('OpenTele layout changed; review Python 3.13 compatibility before deployment.')
    path.write_text(text.replace(original, patched), encoding='utf-8')


if __name__ == '__main__':
    prepare()
