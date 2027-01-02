"""Makes the website and the wiki: python3 scripts/web/make.py FOLDER  ->  FOLDER/site and FOLDER/wiki

The website is the folder site/ next to this file, with the plugin's own icons. The wiki is made from docs/, so nobody edits it by hand.
.github/workflows/website.yml makes both again after every change on main.
Needs the Python package markdown-it-py. A link to a page, heading or picture that is not there stops the script.
"""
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
# file in the repository: (its old name on the website, name in the wiki, name in the menu)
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
    """The website, and the addresses of the pages it had before: they lead to the same page and heading in the wiki."""
    shutil.copytree(os.path.join(HERE, "site"), folder, dirs_exist_ok=True)
    shutil.copytree(os.path.join(ROOT, ICONS), os.path.join(folder, "icons"))
    shutil.copy(os.path.join(ROOT, "interference_toolkit", "icon.svg"), folder)
    shutil.copy(os.path.join(ROOT, "docs", "images", "social.png"), folder)
    check_site(folder)
    for old, name, label in PAGES.values():
        if old == "index":
            continue
        to = "%s/wiki/%s" % (REPO, name)
        with open(os.path.join(folder, old + ".html"), "w", encoding="utf-8") as f:
            f.write('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><title>%s · Interference Toolkit</title>'
                    '<link rel="canonical" href="%s"><script>location.replace("%s" + location.hash)</script>'
                    '<meta http-equiv="refresh" content="1; url=%s"></head><body><p>This page is in the wiki now: '
                    '<a href="%s">%s</a></p></body></html>\n' % (label, to, to, to, to, label))


def check_site(folder):
    """Stops when the website names a file, a wiki page or a tool's heading that is not there."""
    text = {}
    for name in sorted(os.listdir(folder)):
        if name.endswith((".html", ".css", ".js")):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                text[name] = f.read()
    for name, page in text.items():
        for to in re.findall(r'(?:src|href)="([\w./-]+\.\w+)"|url\(([\w./-]+)\)', page):
            to = to[0] or to[1]
            if not os.path.exists(os.path.join(folder, to)):
                raise SystemExit("%s: there is no %s" % (name, to))
        for to in re.findall(re.escape(REPO) + r"/wiki/([\w-]+)", page):
            if to not in [wiki_name for _, wiki_name, _ in PAGES.values()]:
                raise SystemExit("%s: the wiki has no page %s" % (name, to))
    headings = render(read("docs/tools.md"))[1]
    tools = re.findall(r'^  \["[^"]+", "[^"]+", "[^"]+", "([^"]+)", "([^"]+)"', text["town.js"], re.M)
    for heading, icon in tools:
        if heading not in headings or not os.path.exists(os.path.join(folder, "icons", icon + ".svg")):
            raise SystemExit("town.js: no heading or icon for %s" % heading)
    if len(tools) != 6:
        raise SystemExit("town.js: the list of tools looks different now")


def wiki(folder):
    """The same pages as Markdown. A wiki knows nothing of GitHub's light and dark endings, so it gets <picture>."""
    names = {page: render(read(page))[1] for page in PAGES}
    for page, (_, name, _) in PAGES.items():
        def address(to):
            there = find(page, to)
            if not there:
                return to
            path, anchor = there
            if anchor and path in PAGES and anchor not in names[path]:
                raise SystemExit("%s: %s has no heading %s" % (page, path, anchor))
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
