"""Puts the documentation in the plugin, for its full guide and its help: python3 scripts/guide.py

Reads the pages of docs/ and writes interference_toolkit/guide/guide.json and small copies of the pictures. The pictures of
the help are parts of them, see HELP. Run it
after every change of these pages or their pictures. New pictures need the Python packages pillow, numpy and imagequant.
python3 scripts/guide.py --check only says if that was forgotten.

What is between <!-- github only --> and <!-- end --> on a page stays out of the plugin. The Markdown may have what the
pages use: headings, paragraphs, lists, tables, folds (<details>), pictures in a light and a dark version, links, plain text between ``` and
rows of picture buttons that lead to a heading of the page.
Anything else stops the script.
"""
import hashlib
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS, OUT = os.path.join(ROOT, "docs"), os.path.join(ROOT, "interference_toolkit", "guide")
PAGES = ["getting-started", "weekly-routine", "tools", "files", "troubleshooting", "words"]
WIDE, COLORS = 900, 64          # sharp enough to read, and small: all of them are in every ZIP
HELP_WIDE = 640                 # the help shows them at half of this
# page of the help -> (moving picture of docs/images, the part of it to show). Sites shows route.gif of the guide, all of it
HELP = {
    "cells_interfered_wedge": ("run", (770, 0, 1720, 170)),
    "source_finder": ("locate", (0, 0, 744, 590)),
    "week_plan": ("board", (0, 404, 1290, 990)),
    "week_memory": ("proof", (0, 0, 800, 364)),
    "search_group": ("search", (0, 0, 800, 800)),
}


def slug(title):
    """The name that GitHub gives a heading, for links."""
    return re.sub(r"[^\w\- ]", "", re.sub(r"[*`]", "", title).lower()).strip().replace(" ", "-")


def inline(text, page):
    """The HTML of a line of Markdown."""
    codes = []

    def code(m):
        codes.append("<code>%s</code>" % html.escape(m[1], quote=False))
        return "\0%d\0" % (len(codes) - 1)

    def link(m):
        name, to = m[1], m[2]
        if not to.startswith("http"):
            target, _, anchor = to.partition("#")
            target = target[:-3] if target else page
            if target not in PAGES:
                raise SystemExit("%s.md: the link to %s leads out of the guide. Put it between <!-- github only --> and <!-- end -->" % (page, to))
            links.append((page, target, anchor))
            to = "page:%s#%s" % (target, anchor)
        return '<a href="%s">%s</a>' % (html.escape(to), name)

    def icon(m):
        codes.append('<img src="icon:%s" width="24" height="24">' % m[1])
        return "\0%d\0" % (len(codes) - 1)

    text = re.sub(r"`([^`]+)`", code, text)
    text = re.sub(r'<img alt="" src="\.\./interference_toolkit/icons/(\w+)\.svg" width="24">', icon, text)
    text = re.sub(r"<(?!/?[bi]>|br>)", "&lt;", text)
    text = re.sub(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)", link, text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"\*(.+?)\*", r"<i>\1</i>", text)
    return re.sub(r"\0(\d+)\0", lambda m: codes[int(m[1])], text)


ITEM = re.compile(r"(-|\d+\.) +")
links, pictures = [], {}


def items(lines, page):
    """A list, with what is written under an item kept in it."""
    out, kind = [], "ul" if lines[0].startswith("-") else "ol"
    for line in lines:
        m = ITEM.match(line)
        if m:
            out.append([line[m.end():]])
        elif line.strip():
            out[-1].append(line.strip())
    rows = []
    for parts in out:
        if any(ITEM.match(p) for p in parts[1:]):
            raise SystemExit("%s.md: a list in a list" % page)
        rows.append("<br>".join(inline(p, page) for p in parts))
    return ["list", kind == "ol", rows]


def table(lines, page):
    rows = [[inline(c.strip(), page) for c in line.strip().strip("|").split("|")] for line in lines]
    out = "<tr>%s</tr>" % "".join('<th align="left">%s</th>' % c for c in rows[0])
    return "<tr>".join([out] + ["%s</tr>" % "".join("<td>%s</td>" % c for c in row) for row in rows[2:]])


def parse(lines, page):
    """Blocks: ["h", level, text, name] ["p", html] ["list", numbered, lines] ["table", rows] ["pre", text as it is] ["img", name, what it shows] ["fold", title, blocks]
    ["buttons", [[heading, text, picture without a dark version]]]"""
    out, i = [], 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if not line:
            continue
        if line == "<details>":
            begin, depth = i, 1
            while depth:
                depth += {"<details>": 1, "</details>": -1}.get(lines[i].strip(), 0)
                i += 1
            title = re.fullmatch(r"<summary>(.+)</summary>", lines[begin].strip())
            out.append(["fold", re.sub(r"</?b>", "", title[1]), parse(lines[begin + 1:i - 1], page)])
        elif line == "```":
            end = lines.index("```", i)
            out.append(["pre", html.escape("\n".join(lines[i:end]), quote=False)])
            i = end + 1
        elif line == '<p align="center">':
            end = lines.index("</p>", i)
            row = [re.fullmatch(r'<a href="#([\w-]+)"><img alt="([^"]*)" src="images/([\w-]+)\.(png)" width="\d+%"></a>', x.strip())
                   for x in lines[i:end]]
            if None in row:
                raise SystemExit("%s.md: the guide only knows rows of picture buttons that lead to a heading of the page" % page)
            for m in row:
                links.append((page, page, m[1]))
                pictures[m[3]] = "%s.%s" % (m[3], m[4])
            out.append(["buttons", [[m[1], html.unescape(m[2]), m[3]] for m in row]])
            i = end + 1
        elif line.startswith("#"):
            marks, title = line.split(" ", 1)
            out.append(["h", len(marks), inline(title, page), slug(title)])
        elif line.startswith("<a href=\"images/"):
            picture = r'<a href="images/([\w-]+)\.(\w+)#gh-(light|dark)-mode-only"><img alt="([^"]*)" src="images/\1\.\2"[^>]*></a>'
            both = re.findall(picture, line)
            if [b[2] for b in both] != ["light", "dark"] or re.sub(picture, "", line).strip():
                raise SystemExit("%s.md: a picture is one light and one dark version on a line: %s" % (page, line[:90]))
            for name, end, _, _ in both:
                pictures[name] = "%s.%s" % (name, end)
            out.append(["img", both[0][0], html.unescape(both[0][3])])
        else:
            kind = ITEM.match(line) and "list" or line[0] == "|" and "table" or "p"
            block = [line]
            while i < len(lines) and (lines[i].strip() or kind == "list" and i + 1 < len(lines) and (
                    ITEM.match(lines[i + 1]) or lines[i + 1].startswith("  "))):
                if re.match(r"<(details|img|a href=\"images/)|#", lines[i].strip()):
                    break
                block.append(lines[i])
                i += 1
            if kind == "list":
                out.append(items(block, page))
            elif kind == "table":
                out.append(["table", table(block, page)])
            elif re.match(r"<(?![bi]>)", line):
                raise SystemExit("%s.md: the guide can not show this: %s" % (page, line[:90]))
            else:
                out.append(["p", "<p>%s</p>" % inline(" ".join(b.strip() for b in block), page)])
    return out


def names(blocks):
    for block in blocks:
        if block[0] == "h":
            yield block[3]
        elif block[0] == "fold":
            yield from names(block[2])


def read():
    pages = []
    for page in PAGES:
        with open(os.path.join(DOCS, page + ".md"), encoding="utf-8") as f:
            text = f.read()
        text = re.sub(r"<!-- github only -->.*?<!-- end -->", "", text, flags=re.S)
        if "<!--" in text:
            raise SystemExit("%s.md: a <!-- github only --> without its <!-- end -->, or another remark" % page)
        blocks = parse(text.splitlines(), page)
        pages.append([page, blocks[0][2], blocks[1:]])
    known = {(page, name) for page, _, blocks in pages for name in list(names(blocks)) + [""]}
    for page, target, anchor in links:
        if (target, anchor) not in known:
            raise SystemExit("%s.md: there is no %s.md#%s" % (page, target, anchor))
    return pages


def small(source, target, wide=WIDE, part=None):
    """A smaller copy, of a part if that is given. Moments that look the same become one."""
    import imagequant
    import numpy as np
    from PIL import Image, ImageSequence
    frames, waits = [], []
    for frame in ImageSequence.Iterator(Image.open(source)):
        wait, frame = frame.info.get("duration", 0), frame.convert("RGBA")
        if part:
            frame = frame.crop((*part[:3], min(part[3], frame.height)))
        if frame.width > wide:
            frame = frame.resize((wide, round(frame.height * wide / frame.width)), Image.Resampling.LANCZOS)
        if frames and frame.tobytes() == frames[-1].tobytes():
            waits[-1] = min(1800, waits[-1] + wait)
        else:
            frames.append(frame)
            waits.append(wait)
    if len(frames) == 1:
        imagequant.quantize_pil_image(frames[0], 0, COLORS).save(target, optimize=True)
        return
    some = frames[::max(1, len(frames) // 8)]
    sheet = Image.new("RGB", (some[0].width, some[0].height * len(some)))
    for i, frame in enumerate(some):
        sheet.paste(frame.convert("RGB"), (0, i * frame.height))
    colors = imagequant.quantize_pil_image(sheet.convert("RGBA"), 0, COLORS - 1).getpalette("RGB")[:3 * (COLORS - 1)]
    palette = Image.new("P", (1, 1))
    palette.putpalette(colors)
    clear = np.asarray(frames[0].getchannel("A")) < 128                            # the same in every moment
    out, before = [], None
    for frame in frames:
        index = np.array(frame.convert("RGB").quantize(palette=palette, dither=Image.Dither.NONE))
        index[clear] = COLORS - 1
        new = index if before is None else np.where(index == before, COLORS - 1, index).astype("uint8")      # only what changed: much smaller
        before = index
        out.append(Image.fromarray(new, "P"))
        out[-1].putpalette(colors + [0, 0, 0])
    out[0].save(target, save_all=True, append_images=out[1:], loop=0, duration=waits, transparency=COLORS - 1, disposal=1, optimize=False)


def main():
    pages = read()
    jobs = {name + os.path.splitext(file)[1]: (file, WIDE, None) for name, file in pictures.items()}       # file in the plugin -> how to make it
    for page, (name, part) in HELP.items():
        for end in "", "-dark":
            jobs["%s%s.gif" % (page, end)] = ("%s%s.gif" % (name, end), HELP_WIDE, part)
    marks = {}
    for file, (source, wide, part) in sorted(jobs.items()):
        with open(os.path.join(DOCS, "images", source), "rb") as f:
            marks[file] = hashlib.sha256(f.read() + repr((wide, COLORS, part)).encode()).hexdigest()[:12]
    new = {"pages": pages, "pictures": marks}
    path = os.path.join(OUT, "guide.json")
    old = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            old = json.load(f)
    there = {f for f in os.listdir(OUT) if f.endswith((".png", ".gif"))} if os.path.isdir(OUT) else set()
    if "--check" in sys.argv:
        if json.loads(json.dumps(new)) != old or there != set(marks):
            raise SystemExit("The guide in the plugin is older than docs/. Run: python3 scripts/guide.py")
        print("The guide in the plugin is the same as docs/")
        return
    os.makedirs(OUT, exist_ok=True)
    for file in there - set(marks):
        os.remove(os.path.join(OUT, file))
    for file, mark in marks.items():
        if file not in there or old.get("pictures", {}).get(file) != mark:
            source, wide, part = jobs[file]
            small(os.path.join(DOCS, "images", source), os.path.join(OUT, file), wide, part)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(new, f, ensure_ascii=False, indent=0, separators=(",", ":"))
        f.write("\n")
    print("%d pages, %d pictures, %d KB" % (len(pages), len(marks), sum(
        os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT)) // 1024))


if __name__ == "__main__":
    main()
