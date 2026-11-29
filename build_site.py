"""Build a static archive for GitHub Pages; no running Python server needed."""
import json
import shutil
from pathlib import Path
from urllib.parse import unquote, urlsplit
from server import ROOT, WEB, PHOTOS, archive_data


def build(destination):
    destination.mkdir(parents=True, exist_ok=True)
    # Only website assets and selected photos belong in the published site.
    for filename in ('index.html', 'archive.html'):
        shutil.copy2(WEB / filename, destination / filename)
    shutil.copytree(WEB / 'static', destination / 'static', dirs_exist_ok=True)
    items = archive_data()
    for item in items:
        for theme in ('day', 'night'):
            key = theme + 'ImageSrc'
            if key not in item:
                continue
            url = urlsplit(item[key])
            filename = unquote(url.path.rsplit('/', 1)[1])
            target = destination / 'photos' / theme / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(PHOTOS / theme / filename, target)
            item[key] = item[key].lstrip('/')
    (destination / 'archives.json').write_text(json.dumps(items, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (destination / '.nojekyll').touch()
    return items


if __name__ == '__main__':
    import tempfile
    # Build fresh so deleted source photos do not remain in a later deployment.
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        items = build(Path(temp))
        output = ROOT / 'dist'
        if output.exists():
            shutil.rmtree(output)
        shutil.move(temp, output)
    print(f'Built dist: {len(items)} photo pairs')
