"""Serve the archive and discover local day/night photos without a database."""
import argparse
import threading
import webbrowser
import json
import math
import mimetypes
import re
import unicodedata
from functools import lru_cache
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from PIL import Image

ROOT = Path(__file__).resolve().parent
WEB = ROOT
PHOTOS = next(p for p in ROOT.iterdir() if unicodedata.normalize('NFC', p.name) == '사진')
EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.avif'}


@lru_cache(maxsize=2048)
def coordinates(filename, modified, size):
    try:
        with Image.open(filename) as image:
            gps = image.getexif().get_ifd(34853)
        def degrees(key, ref):
            d, m, s = (float(v) for v in gps[key])
            return (d + m / 60 + s / 3600) * (-1 if gps[ref] in ('S', 'W', b'S', b'W') else 1)
        lat, lng = degrees(2, 1), degrees(4, 3)
        if math.isfinite(lat) and math.isfinite(lng) and abs(lat) <= 90 and abs(lng) <= 180:
            return lat, lng
    except (OSError, ValueError, KeyError, TypeError, ZeroDivisionError, SyntaxError):
        pass
    return None


def load_locations():
    path = PHOTOS / 'locations.json'
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict):
        raise ValueError('locations.json must be an object')
    locations = {}
    for key, entry in data.items():
        if not isinstance(entry, dict):
            raise ValueError(f'Invalid location: {key}')
        lat, lng = entry.get('lat'), entry.get('lng')
        if lat is None and lng is None:
            continue
        if (type(lat) not in (int, float) or type(lng) not in (int, float)
                or not math.isfinite(lat) or not math.isfinite(lng)
                or abs(lat) > 90 or abs(lng) > 180):
            raise ValueError(f'Invalid coordinates: {key}')
        locations[unicodedata.normalize('NFC', key)] = (lat, lng)
    return locations


def archive_data():
    locations = load_locations()
    pairs = {}
    for theme in ('day', 'night'):
        for path in sorted((PHOTOS / theme).iterdir()):
            if not path.is_file() or path.is_symlink() or path.suffix.lower() not in EXTENSIONS:
                continue
            key = unicodedata.normalize('NFC', path.stem)
            pairs.setdefault(key, {})[theme] = path
    items = []
    for key in sorted(pairs, key=lambda s: [ (0, int(p)) if p.isdigit() else (1, p) for p in re.split(r'(\d+)', s)]):
        pair = pairs[key]
        item = {'id': key, 'title': key, 'lat': None, 'lng': None}
        for theme, path in pair.items():
            stat = path.stat()
            item[theme + 'ImageSrc'] = '/photos/' + theme + '/' + quote(path.name) + '?v=' + str(stat.st_mtime_ns)
            if item['lat'] is None:
                gps = coordinates(str(path), stat.st_mtime_ns, stat.st_size)
                if gps:
                    item['lat'], item['lng'] = gps
        if key in locations:
            item['lat'], item['lng'] = locations[key]
        items.append(item)
    return items


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB), **kwargs)

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def do_GET(self):
        route = unquote(urlsplit(self.path).path)
        if route == '/api/archives':
            try:
                body = json.dumps(archive_data(), ensure_ascii=False).encode()
            except (OSError, ValueError):
                self.send_error(503, 'Check photo folder and locations.json')
                return
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif route.startswith('/photos/'):
            parts = route.split('/')
            if len(parts) != 4 or parts[2] not in ('day', 'night'):
                self.send_error(404)
                return
            path = PHOTOS / parts[2] / parts[3]
            if path.is_symlink() or not path.is_file() or path.suffix.lower() not in EXTENSIONS or path.resolve().parent != (PHOTOS / parts[2]).resolve():
                self.send_error(404)
                return
            try:
                with path.open('rb') as photo:
                    self.send_response(200)
                    self.send_header('Content-Type', mimetypes.guess_type(path.name)[0] or 'application/octet-stream')
                    self.send_header('Content-Length', str(path.stat().st_size))
                    self.end_headers()
                    self.copyfile(photo, self.wfile)
            except (BrokenPipeError, ConnectionResetError):
                return
            except OSError:
                self.send_error(404)
        elif route in ('/admin.html', '/admin.js'):
            self.send_error(404)
        else:
            super().do_GET()

    def list_directory(self, path):
        self.send_error(404)
        return None


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--open', action='store_true', help='Open the website in your browser')
    args = parser.parse_args()
    httpd = ThreadingHTTPServer(('127.0.0.1', 8000), Handler)
    print('조명에 대한 기록: http://localhost:8000 (종료: Ctrl+C)', flush=True)
    if args.open:
        threading.Timer(0.5, lambda: webbrowser.open('http://localhost:8000')).start()
    httpd.serve_forever()
