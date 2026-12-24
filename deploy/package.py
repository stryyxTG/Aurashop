"""Build the test-bot deployment archive without credentials or local tools."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / '.preview' / 'aurashop-ui.zip'


def build():
    OUTPUT.parent.mkdir(exist_ok=True)
    files = [ROOT / name for name in ('bot.py', 'requirements.txt', '.env.example', 'config.example.json', 'README.md', 'баннер.png')]
    for folder in ('shopbot', 'deploy', 'docs', 'scripts'):
        files.extend(path for path in (ROOT / folder).rglob('*')
                     if path.is_file() and '__pycache__' not in path.parts and path.suffix != '.pyc')
    with ZipFile(OUTPUT, 'w', compression=ZIP_DEFLATED) as archive:
        for path in sorted(files):
            relative = path.relative_to(ROOT).as_posix()
            content = path.read_bytes().replace(b'\r\n', b'\n')
            archive.writestr(relative, content)
    with ZipFile(OUTPUT) as archive:
        assert '.env' not in archive.namelist()
        assert not any(name.startswith(('.preview/', '.venv/')) for name in archive.namelist())
        assert archive.testzip() is None
    print(OUTPUT)


if __name__ == '__main__':
    build()
