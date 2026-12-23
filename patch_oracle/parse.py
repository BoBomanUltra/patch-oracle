"""TRANSFORM: turn one page of HTML into a list of single changes."""

import re

from bs4 import BeautifulSoup

SKIP_SECTIONS = {"related articles"}
VERSION = re.compile(r"(\d{1,2})\.(\d{1,2})([a-z]?)\b")


def clean(text):
    text = text.replace("\u00a0", " ").replace("\u200b", "")
    text = re.sub(r"\s*(?:>{2,}|\u2192|\u21d2)\s*", " to ", text)
    return re.sub(r"\s+", " ", text).strip()


def read_version(title):
    """'VALORANT Patch Notes 9.6' gives '9.06'. Joke patches have no version: None."""
    match = VERSION.search(title)
    if not match:
        return None
    return f"{match[1]}.{int(match[2]):02d}{match[3]}"


def own_text(li):
    """The bullet's own words, without the bullets nested inside it."""
    parts = []
    for node in li.descendants:
        if isinstance(node, str) and node.find_parent("li") is li:
            parts.append(node)
    return clean("".join(parts))


def is_label(tag):
    """A short line that is entirely bold acts as a small heading."""
    text = clean(tag.get_text())
    if tag.name == "strong":
        return len(text) <= 40
    bold = clean(" ".join(b.get_text() for b in tag.find_all(["strong", "b"])))
    return text == bold and len(text) <= 40


def join_subject(parts):
    seen = []
    for part in parts:
        part = part.strip(" :-")[:120]
        if part and part.lower() not in [s.lower() for s in seen]:
            seen.append(part)
    return " - ".join(seen)


def parse_page(html):
    """Return (patch version, release date, list of {section, subject, text})."""
    soup = BeautifulSoup(html, "html.parser")
    for junk in soup.find_all(["nav", "footer", "script", "style"]):
        junk.decompose()
    for line_break in soup.find_all("br"):
        line_break.replace_with(" ")

    h1, when = soup.find("h1"), soup.find("time")
    title = clean(h1.get_text()) if h1 else ""
    released = (when.get("datetime") or "")[:10] if when else ""

    section, heading, label = "", "", ""
    changes = []
    for tag in soup.find_all(["h1", "h2", "h3", "h4", "p", "strong", "li"]):
        text = clean(tag.get_text(" "))
        if not text:
            continue
        if tag.name in ("h1", "h2"):
            section, heading, label = clean(tag.get_text()), "", ""
        elif tag.name in ("h3", "h4"):
            heading, label = clean(tag.get_text()), ""
        elif tag.name in ("p", "strong"):
            if not tag.find_parent("li") and is_label(tag):
                label = clean(tag.get_text())
        elif not tag.find("li"):
            parents = [own_text(p) for p in reversed(tag.find_parents("li"))]
            changes.append({
                "section": section,
                "subject": join_subject([heading, label, *parents]),
                "text": own_text(tag),
            })

    changes = [c for c in changes if c["section"].lower() not in SKIP_SECTIONS]

    # The bullets right under the title are a summary of the page. Skip them,
    # unless the page has no other sections (some early patches).
    body = [c for c in changes if c["section"] not in ("", title)]
    return read_version(title), released, body or changes
