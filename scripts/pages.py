"""Render the download page from the latest published releases for each track."""

import html
import json
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

from latest import LOCK, REPOSITORY_URL, ROOT, SERIES, filenames


def release_card(series, version):
    heading_id = f"mc-{series.replace('.', '-')}"
    heading = f'<p class="card-label">Minecraft</p><h2 id="{heading_id}">{series}</h2>'
    if "tag" not in version:
        return f'<article class="card" aria-labelledby="{heading_id}">{heading}<p class="pending">等待首次发布</p></article>'
    jar, checksum = filenames(version)
    tag = quote(version["tag"], safe="")
    release_url = f"{REPOSITORY_URL}/releases/download/{tag}"
    games = html.escape("、".join(version["games"]))
    version_label = html.escape(version["version"])
    return f'''<article class="card" aria-labelledby="{heading_id}">
  {heading}
  <p class="compatibility">支持 {games}</p>
  <p class="version">SVC {version_label}</p>
  <a class="download" href="{release_url}/{quote(jar, safe='')}" aria-label="下载 Minecraft {series} 的 Fabric JAR">下载 JAR</a>
  <a class="checksum" href="{release_url}/{quote(checksum, safe='')}" aria-label="下载 Minecraft {series} 的 SHA-256 校验文件">SHA-256</a>
</article>'''


def main():
    target = Path(sys.argv[1])
    target.mkdir(parents=True, exist_ok=True)
    locked = json.loads(LOCK.read_text())
    cards = "\n".join(release_card(series, locked.get(series, {})) for series in reversed(SERIES))
    source = ROOT / "site"
    (target / "index.html").write_text((source / "index.html").read_text().replace("<!-- RELEASE_CARDS -->", cards))
    shutil.copyfile(source / "styles.css", target / "styles.css")


if __name__ == "__main__":
    main()
