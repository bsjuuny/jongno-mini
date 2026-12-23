"""Lossless packaging for the Jongno viewer, using only the standard library."""
import argparse
import base64
import gzip
import json
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'model.json'
ASSET = ROOT / 'model.js'
HTML = ROOT / 'Jongno.html'
APP = ROOT / 'app.js'
SINGLE = ROOT / 'Jongno-standalone.html'
PREFIX = b'window.jongnoGzip="'
SUFFIX = b'";'
LIMIT = 50 * 1024 * 1024


def encode(raw):
    data = json.loads(raw)
    if not isinstance(data.get('mesh'), dict) or not data.get('metro', {}).get('stations'):
        raise ValueError('Expected a Jongno model with mesh and metro.stations')
    compressed = gzip.compress(raw, compresslevel=6, mtime=0)
    return PREFIX + base64.b64encode(compressed) + SUFFIX + b'\n'


def decode(asset):
    data = asset.rstrip()
    if not data.startswith(PREFIX) or not data.endswith(SUFFIX):
        raise ValueError('Invalid model.js wrapper')
    return gzip.decompress(base64.b64decode(data[len(PREFIX):-len(SUFFIX)], validate=True))


def write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    print(f'{path.name}: {len(data):,} bytes')


def standalone():
    # Inline only for the optional portable export, never for the tracked HTML.
    page = HTML.read_bytes()
    asset = ASSET.read_bytes()
    app = APP.read_bytes()
    if b'</script' in app.lower():
        raise ValueError('Escape the closing script tag in app.js before exporting')
    for marker, content in [
        (b'<script src="model.js"></script>', b'<script>' + asset + b'</script>'),
        (b"script.src='app.js'", b'script.textContent=document.getElementById("embeddedApp").textContent'),
        (b'<!-- app-source -->', b'<script type="text/plain" id="embeddedApp">' + app + b'</script>'),
    ]:
        if page.count(marker) != 1:
            raise ValueError(f'Expected one HTML marker {marker!r}')
        page = page.replace(marker, content)
    return page


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['unpack', 'pack', 'check', 'standalone'])
    parser.add_argument('--force', action='store_true', help='Replace a different local model.json when unpacking')
    args = parser.parse_args()
    if args.command == 'pack':
        raw = SOURCE.read_bytes()
        asset = encode(raw)
        if len(asset) >= LIMIT or decode(asset) != raw:
            raise ValueError('Asset exceeds 50 MiB or failed byte comparison')
        write(ASSET, asset)
    elif args.command == 'standalone':
        write(SINGLE, standalone())
    else:
        raw = decode(ASSET.read_bytes())
        if args.command == 'unpack':
            if SOURCE.exists() and not args.force and SOURCE.read_bytes() != raw:
                parser.error('Local model.json differs. Back it up before using unpack --force.')
            write(SOURCE, raw)
        else:
            json.loads(raw)
            if SOURCE.exists() and SOURCE.read_bytes() != raw:
                parser.error('Local model.json differs from model.js')
            for path in (ASSET, HTML, APP):
                if path.stat().st_size >= LIMIT:
                    parser.error(f'{path.name} exceeds 50 MiB')
            print(f'OK: {len(raw):,} bytes decompressed')


if __name__ == '__main__':
    main()
