# Downloads the web page's fonts into api/static/fonts. Run with: python api/get_fonts.py
# The font license lets me use them on my site, but not share the files in a public repo, so git ignores them.
import io
import urllib.request
import zipfile
from pathlib import Path

WANTED = {"sentient": ["Sentient-Regular.woff2"], "switzer": ["Switzer-Regular.woff2", "Switzer-Medium.woff2"]}
folder = Path(__file__).parent / "static" / "fonts"
folder.mkdir(parents=True, exist_ok=True)

for family, names in WANTED.items():
    with urllib.request.urlopen(f"https://api.fontshare.com/v2/fonts/download/{family}", timeout=60) as response:
        archive = zipfile.ZipFile(io.BytesIO(response.read()))
    for name in names:
        path = next(p for p in archive.namelist() if p.endswith(f"/WEB/fonts/{name}"))
        (folder / name).write_bytes(archive.read(path))
        print("saved", name)
