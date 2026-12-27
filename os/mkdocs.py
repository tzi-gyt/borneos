"""Offline content of the search engine: the browser help and the READMEs of Borne and BorneOS, one document per section, as plain HTML."""

import html
import os
import re
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
BORNE = os.environ.get("BORNE", HERE + "/../../borne")
LIST_ITEM = r"[-*] |\d+\. "
BLOCK_START = rf"```|\||{LIST_ITEM}|#|> "


def inline(text):
    text = html.escape(text, False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", text)
    link = lambda m: f'<a href="{m[2]}">{m[1]}</a>' if m[2].startswith("http") else m[1]
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, text)


def table(rows):
    cells = [[c.strip() for c in re.split(r"(?<!\\)\|", row)[1:-1]] for row in rows]
    line = lambda tag, row: "<tr>" + "".join(f"<{tag}>{inline(c)}</{tag}>" for c in row) + "</tr>"
    return "<table>" + line("th", cells[0]) + "".join(line("td", row) for row in cells[2:]) + "</table>"


def bullets(lines):
    tag, items = "ul" if lines[0][0] in "-*" else "ol", []
    for line in lines:
        if re.match(LIST_ITEM, line):
            items.append(re.sub(r"^([-*]|\d+\.) ", "", line))
        else:
            items[-1] += " " + line.strip()
    return f"<{tag}>" + "".join(f"<li>{inline(item)}</li>" for item in items) + f"</{tag}>"


def to_html(markdown):
    """The subset of Markdown the READMEs use."""
    out, lines, i = [], markdown.split("\n"), 0

    def take_while(pattern, start):
        end = start
        while end < len(lines) and re.match(pattern, lines[end]):
            end += 1
        return end

    while i < len(lines):
        line, end = lines[i], i + 1
        if line.startswith("```"):
            while not lines[end].startswith("```"):
                end += 1
            out.append("<pre>" + html.escape("\n".join(lines[i + 1 : end]), False) + "</pre>")
            end += 1
        elif line.startswith("|"):
            end = take_while(r"\|", i)
            out.append(table(lines[i:end]))
        elif re.match(LIST_ITEM, line):
            end = take_while(LIST_ITEM + "|  ", i)
            out.append(bullets(lines[i:end]))
        elif line.startswith("### "):
            out.append(f"<h3>{inline(line[4:])}</h3>")
        elif line.startswith("> "):
            out.append(f"<blockquote>{inline(line[2:])}</blockquote>")
        elif line.strip() and line != "---":
            while end < len(lines) and lines[end].strip() and not re.match(BLOCK_START, lines[end]):
                end += 1
            out.append(f"<p>{inline(' '.join(lines[i:end]))}</p>")
        i = end
    return "\n".join(out)


def sections(path, prefix=""):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    text = re.sub(r"^#### ", "### ", text, flags=re.M)
    text = re.sub(r"^(<.*>|!\[.*)\n", "", text, flags=re.M)  # pictures and raw HTML
    for part in re.split(r"^## ", text, flags=re.M)[1:]:
        title, _, body = part.partition("\n")
        if title != "Contents":
            yield prefix + re.sub(r"^\d+\. |`", "", title), to_html(body)


documents = [
    *sections(HERE + "/browser_help.md"),
    *sections(BORNE + "/README.md", "Borne: "),
    *sections(HERE + "/../README.md", "BorneOS: "),
]
with open(HERE + "/docs.bin", "wb") as f:
    for title, body in documents:
        title, body = title.encode(), body.encode()
        f.write(struct.pack("<H", len(title)) + title + struct.pack("<I", len(body)) + body)
print(len(documents), "documents")
