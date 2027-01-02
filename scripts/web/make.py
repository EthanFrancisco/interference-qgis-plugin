"""Makes the website and the wiki from docs/: python3 scripts/web/make.py FOLDER  ->  FOLDER/site and FOLDER/wiki

Nobody edits the website or the wiki by hand: .github/workflows/website.yml makes both again after every change of docs/.
Needs the Python package markdown-it-py. A link to a page, heading or picture that is not there stops the script.
"""
import html
import os
import re
import shutil
import sys

from markdown_it import MarkdownIt

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "https://github.com/EthanFrancisco/interference-qgis-plugin"
RAW = "https://raw.githubusercontent.com/EthanFrancisco/interference-qgis-plugin/main/"
ICONS = "interference_toolkit/icons/"         # the pictures of the tools
SITE = "https://ethanfrancisco.github.io/interference-qgis-plugin/"
# file in the repository: (name on the website, name in the wiki, name in the menu)
PAGES = {
    "docs/README.md": ("index", "Home", "Home"),
    "docs/getting-started.md": ("getting-started", "Getting-started", "Getting started"),
    "docs/weekly-routine.md": ("weekly-routine", "The-week", "The week"),
    "docs/tools.md": ("tools", "Tools", "Tools"),
    "docs/files.md": ("files", "Files-and-data", "Files"),
    "docs/troubleshooting.md": ("troubleshooting", "Problems-and-fixes", "Problems"),
    "docs/words.md": ("words", "Words-and-the-map", "Words"),
    "CHANGELOG.md": ("changelog", "Changelog", "Changes"),
}
PAIR = re.compile(r'<a href="([^"#]+)#gh-light-mode-only"><img ([^>]*)></a><a href="\1#gh-dark-mode-only"><img ([^>]*)></a>'
                  r'|<a href="([^"#]+)#gh-light-mode-only"><img ([^>]*)></a><a href="([^"#]+)#gh-dark-mode-only"><img ([^>]*)></a>')


def slug(title):
    """The name that GitHub gives a heading, for links."""
    return re.sub(r"[^\w\- ]", "", title.lower()).strip().replace(" ", "-")


def find(page, to):
    """A link of a page as (file in the repository, heading), or None when it leads to another website."""
    if re.match(r"[a-z]+:", to):
        return None
    path, _, anchor = to.partition("#")
    path = os.path.normpath(os.path.join(os.path.dirname(page), path)) if path else page
    if not os.path.exists(os.path.join(ROOT, path)):
        raise SystemExit("%s: there is no %s" % (page, to))
    return path, anchor


def read(page):
    with open(os.path.join(ROOT, page), encoding="utf-8") as f:
        return re.sub(r"<!-- (github only|end) -->", "", f.read())


def render(text):
    """HTML of a page, with GitHub's names on its headings, and those names."""
    md = MarkdownIt("commonmark", {"html": True}).enable("table")
    tokens, names = md.parse(text), set()
    for token, inside in zip(tokens, tokens[1:]):
        if token.type == "heading_open":
            name = slug("".join(t.content for t in inside.children if t.type in ("text", "code_inline")))
            token.attrSet("id", name)
            names.add(name)
    return md.renderer.render(tokens, md.options, {}), names


def website(folder):
    done = {page: render(read(page)) for page in PAGES}
    with open(os.path.join(HERE, "page.html"), encoding="utf-8") as f:
        frame = f.read()
    for page, (name, _, label) in PAGES.items():
        body = done[page][0]

        def link(m):
            to = html.unescape(m[2])
            mode = re.search(r"#gh-(light|dark)-mode-only$", to)
            there = find(page, to[:mode.start()] if mode else to)
            if there:
                path, anchor = there
                if path in PAGES:
                    if anchor and anchor not in done[path][1]:
                        raise SystemExit("%s: %s has no heading %s" % (page, path, anchor))
                    to = PAGES[path][0] + ".html" if path != page else "" if anchor else name + ".html"
                    to = ("./" if to == "index.html" else to) + ("#" + anchor if anchor else "")
                elif path.startswith("docs/images/"):
                    to = path[5:]
                else:
                    to = "%s/%s/main/%s" % (REPO, "tree" if os.path.isdir(os.path.join(ROOT, path)) else "blob", path)
            return '<a %s%shref="%s"' % ('class="only-%s" ' % mode[1] if mode else "", m[1], html.escape(to))

        def picture(m):
            path, to = find(page, m[1])[0], m[1]
            if path.startswith(ICONS):
                to = "icons/" + path[len(ICONS):]
            return '<img loading="lazy"%s src="%s"' % (m[0][4:m.start(1) - m.start() - 6], to)

        body = re.sub(r'<a ([^>]*?)href="([^"]*)"', link, body)
        body = re.sub(r'<img [^>]*?src="([^"]*)"', picture, body)
        body = body.replace("<table>", '<div class="wide"><table>').replace("</table>", "</table></div>")
        title = re.search(r"<h1[^>]*>(.*?)</h1>", body, re.S)
        title = re.sub(r"<[^>]+>", "", title[1])
        if name == "index":
            body, title = re.sub(r"<h1.*?</h1>", "", body, count=1, flags=re.S), "Interference Toolkit for QGIS"
        else:
            title += " · Interference Toolkit"
        menu = "".join('<a href="%s"%s>%s</a>' % ("./" if n == "index" else n + ".html", ' aria-current="page"' if n == name else "", text)
                       for n, _, text in PAGES.values())
        out = frame.replace("{{title}}", title).replace("{{menu}}", menu).replace("{{page}}", name)
        out = out.replace("{{address}}", SITE + ("" if name == "index" else name + ".html"))
        out = out.replace("{{repo}}", REPO).replace("{{site}}", SITE).replace("{{body}}", body)
        if name != "index":
            out = re.sub(r"<!-- home -->.*?<!-- /home -->", "", out, flags=re.S)
        with open(os.path.join(folder, name + ".html"), "w", encoding="utf-8") as f:
            f.write(out)
    shutil.copytree(os.path.join(ROOT, "docs", "images"), os.path.join(folder, "images"))
    shutil.copytree(os.path.join(ROOT, ICONS), os.path.join(folder, "icons"))
    for name in ("style.css", "theme.js"):
        shutil.copy(os.path.join(HERE, name), folder)
    shutil.copy(os.path.join(ROOT, "interference_toolkit", "icon.svg"), folder)


def wiki(folder):
    """The same pages as Markdown. A wiki knows nothing of GitHub's light and dark endings, so it gets <picture>."""
    for page, (_, name, _) in PAGES.items():
        def address(to):
            there = find(page, to)
            if not there:
                return to
            path, anchor = there
            if path.startswith(("docs/images/", ICONS)):
                return RAW + path
            if path in PAGES:
                return "%s/wiki/%s%s" % (REPO, PAGES[path][1], "#" + anchor if anchor else "")
            return "%s/blob/main/%s%s" % (REPO, path, "#" + anchor if anchor else "")

        def source(attributes):
            return re.search(r'src="([^"]*)"', attributes)[1]

        def both(m):
            to, light, dark = (m[1], m[2], m[3]) if m[1] else (m[4], m[5], m[7])
            light = light.replace(source(light), address(source(light)))
            return '<a href="%s"><picture><source media="(prefers-color-scheme: dark)" srcset="%s"><img %s></picture></a>' % (
                address(to), address(source(dark)), light)

        text = PAIR.sub(both, read(page))
        if "-mode-only" in text:
            raise SystemExit("%s: a picture without its light or dark version" % page)
        text = re.sub(r'(<a href="|<img [^>]*?src=")([^"]+)"', lambda m: m[1] + address(m[2]) + '"', text)
        text = re.sub(r"(?<!!)(\[[^\]]+\]\()([^)]+)\)", lambda m: m[1] + address(m[2]) + ")", text)
        if name == "Home":
            text = re.sub(r"^# .*", "# Interference Toolkit", text, count=1, flags=re.M)
        with open(os.path.join(folder, name + ".md"), "w", encoding="utf-8") as f:
            f.write(text)
    with open(os.path.join(folder, "_Sidebar.md"), "w", encoding="utf-8") as f:
        f.write("".join("- [%s](%s/wiki/%s)\n" % (label, REPO, name) for _, name, label in PAGES.values()))
        f.write("\n[Website](%s) · [Download](%s/releases/latest)\n" % (SITE, REPO))
    with open(os.path.join(folder, "_Footer.md"), "w", encoding="utf-8") as f:
        f.write("Made from the [docs folder](%s/tree/main/docs). Change it there: edits here are replaced. "
                "Roads in the pictures © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors.\n" % REPO)


if __name__ == "__main__":
    for part, make in (("site", website), ("wiki", wiki)):
        target = os.path.join(sys.argv[1], part)
        shutil.rmtree(target, ignore_errors=True)
        os.makedirs(target)
        make(target)
        print(target, len(os.listdir(target)), "files")
