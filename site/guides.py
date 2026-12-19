"""Render the repository guides into static pages under docs/."""
# SPDX-License-Identifier: GPL-3.0-only
from dataclasses import dataclass
from html import escape
from pathlib import PurePosixPath
import posixpath
import re
from string import Template
from urllib.parse import unquote, urlsplit, urlunsplit

from markdown_it import MarkdownIt


@dataclass(frozen=True)
class Guide:
    source: str
    slug: str
    name: str
    group: str

    @property
    def path(self):
        return f"docs/{self.slug}/" if self.slug else "docs/"


# Keep the public URLs and reading order independent of the source filenames.
GUIDES = [
    Guide("docs/README.md", "", "Build and operate Vela", "Getting started"),
    Guide("README.md", "overview", "Project overview", "Getting started"),
    Guide("docs/Montage.md", "assembly", "Assembly sequence", "Hardware"),
    Guide("docs/Plateau.md", "turntable", "Turntable", "Hardware"),
    Guide("docs/Bras.md", "camera-arm", "Arm and camera", "Hardware"),
    Guide("docs/Logo.md", "engraving", "Engraving", "Hardware"),
    Guide("docs/Raspberry-Pi.md", "raspberry-pi", "Raspberry Pi setup", "Software"),
    Guide("logiciel/LIRE-MOI.md", "scan-app", "Scan app", "Software"),
    Guide("docs/Noeud.md", "pc-node", "PC node", "Software"),
    Guide("docs/Calibration.md", "calibration", "Calibration", "Software"),
    Guide("reconstruction/README.md", "reconstruction", "Reconstruction CLI", "Software"),
    Guide("LICENSE.md", "licenses", "Licenses", "Project"),
]
ROUTES = {guide.source: guide.path for guide in GUIDES}
SITE_URL = "https://hantse.github.io/vela/"
REPO_URL = "https://github.com/Hantse/vela/blob/master/"


def resolve(ref, source, base):
    """Translate a repository link to a site link without losing its query or anchor."""
    if ref.startswith(SITE_URL):
        return base + ref.removeprefix(SITE_URL)
    url = urlsplit(ref)
    if url.scheme or url.netloc or not url.path:
        return ref
    path = posixpath.normpath(posixpath.join(posixpath.dirname(source), unquote(url.path)))
    file = PurePosixPath(path)
    if path in ROUTES:
        target = ROUTES[path]
    elif path == "STL":
        return base + "#pieces"
    elif file.suffix in (".png", ".svg") or file.name == "three-LICENSE.txt":
        target = "assets/" + file.name
    elif file.parent == PurePosixPath("docs") and file.suffix in (".pdf", ".stl"):
        target = file.name
    elif file.suffix in (".py", ".cjs") or file.name == "Dockerfile":
        return REPO_URL + path + urlunsplit(("", "", "", url.query, url.fragment))
    else:
        target = path
    return urlunsplit(("", "", base + target, url.query, url.fragment))


def render_guide(text, guide, base):
    # The README's light/dark wordmark already appears in the site header.
    text = re.sub(r"^<picture>.*?</picture>\s*", "", text, flags=re.DOTALL)
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    tokens = md.parse(text)
    headings = []
    ids = set()
    for i, token in enumerate(tokens):
        if token.type == "heading_open":
            if not headings:
                offset = int(token.tag[1]) - 1
            level = int(token.tag[1]) - offset
            token.tag = tokens[i + 2].tag = f"h{level}"
            label = tokens[i + 1].content
            slug = re.sub(r"[^\w\s-]", "", label.lower()).replace(" ", "-")
            anchor = slug
            count = 0
            while anchor in ids:
                count += 1
                anchor = f"{slug}-{count}"
            ids.add(anchor)
            token.attrSet("id", anchor)
            headings.append((level, anchor, label))
        for child in token.children or ():
            if child.type in ("link_open", "image"):
                attr = "src" if child.type == "image" else "href"
                child.attrSet(attr, resolve(child.attrGet(attr), guide.source, base))
                if child.type == "image":
                    child.attrSet("loading", "lazy")

    html = md.renderer.render(tokens, md.options, {})
    html = html.replace("<table>", '<div class="table-wrap" tabindex="0"><table>')
    html = html.replace("</table>", "</table></div>")
    toc = "\n".join(
        f'<a class="level-{level}" href="#{escape(anchor)}">{escape(label)}</a>'
        for level, anchor, label in headings[1:]
    )
    return html, toc


def navigation(current, base):
    items = []
    group = None
    for guide in GUIDES:
        if guide.group != group:
            group = guide.group
            items.append(f'<div class="caption">{escape(group)}</div>')
        active = ' aria-current="page"' if guide == current else ""
        items.append(f'<a href="{base}{guide.path}"{active}>{escape(guide.name)}</a>')
    return "\n".join(items)


def pager(index, base):
    items = []
    for step, rel, label in [(-1, "prev", "← Previous"), (1, "next", "Next →")]:
        if 0 <= index + step < len(GUIDES):
            guide = GUIDES[index + step]
            items.append(
                f'<a href="{base}{guide.path}" rel="{rel}">'
                f'<span class="caption">{label}</span>{escape(guide.name)}</a>'
            )
    return "\n".join(items)


def build_guides(root, out):
    template = Template((root / "site/guide.html").read_text(encoding="utf-8"))
    for index, guide in enumerate(GUIDES):
        base = "../" * guide.path.count("/")
        text = (root / guide.source).read_text(encoding="utf-8")
        content, toc = render_guide(text, guide, base)
        sections = ""
        if toc:
            sections = (
                '<details class="sections" open><summary>On this page</summary>'
                f'<div role="navigation" aria-label="On this page">{toc}</div></details>'
            )
        page = template.substitute(
            base=base, source=escape(guide.source), title=escape(guide.name),
            category=escape(guide.group), navigation=navigation(guide, base),
            sections=sections, content=content, pager=pager(index, base),
        )
        folder = out / guide.path
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_text(page, encoding="utf-8")
    print(f"Built {len(GUIDES)} documentation pages")
