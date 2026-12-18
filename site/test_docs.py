"""Verify the Pages build offline with python site/test_docs.py _site."""
# SPDX-License-Identifier: GPL-3.0-only
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import posixpath
import subprocess
import sys
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = set()
        self.links = []
        self.sources = []
        self.headings = 0
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "h1":
            self.headings += 1
        if tag == "meta" and attributes.get("name") == "source":
            self.sources.append(attributes.get("content"))
        for key, value in attrs:
            if key == "id" and value:
                self.ids.add(value)
            if key in ("href", "src") and value:
                self.links.append((self.getpos()[0], value.strip()))


def check_link(page, ref, out, files, pages):
    url = urlsplit(ref)
    path = unquote(url.path)
    if path.rstrip("/").lower().endswith(".md"):
        return "raw Markdown link"
    if url.scheme or url.netloc:
        return None

    target = page
    if path:
        target = posixpath.normpath(posixpath.join(posixpath.dirname(page), path)).lstrip("/")
        if target == ".":
            target = ""
        if path.endswith("/") or target not in files:
            target = posixpath.join(target, "index.html")
    if target not in files:
        return "missing file or case mismatch"
    if url.fragment and target != "Visite.html" and target.endswith((".html", ".svg")):
        linked = pages.get(target) or Page(out / target)
        if unquote(url.fragment) not in linked.ids:
            return f"unknown fragment in {target}"
    return None


def main(out):
    # Compare POSIX names as strings so Windows also catches case errors on Pages.
    files = {f.relative_to(out).as_posix() for f in out.rglob("*") if f.is_file()}
    docs = sorted(f for f in files if f.startswith("docs/") and f.endswith(".html"))
    if "index.html" not in files or not docs:
        raise SystemExit("Expected index.html and generated HTML documentation")
    pages = {name: Page(out / name) for name in ["index.html", *docs]}
    sources = Counter()
    errors = []
    for name in docs:
        page = pages[name]
        if page.headings != 1:
            errors.append(f"{name} has {page.headings} h1 elements, expected one")
        if len(page.sources) != 1 or not page.sources[0]:
            errors.append(f"{name} needs exactly one source marker")
        else:
            sources.update(page.sources)

    if (ROOT / ".git").exists():
        tracked = subprocess.check_output(
            ["git", "ls-files", "-z", "--", "*.md"], cwd=ROOT
        ).decode("utf-8")
        expected = Counter(filter(None, tracked.split("\0")))
        for source in sorted(expected.keys() | sources.keys()):
            if sources[source] != expected[source]:
                errors.append(f"{source} has {sources[source]} pages, expected {expected[source]}")

    for name, page in pages.items():
        for line, ref in page.links:
            issue = check_link(name, ref, out, files, pages)
            if issue:
                errors.append(f"{name}:{line} {ref!r} - {issue}")
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"Checked index.html and {len(docs)} documentation pages")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "_site"))
