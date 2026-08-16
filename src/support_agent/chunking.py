"""Split the Caddy docs into retrievable chunks along their heading structure.

The unit is a heading section, because that is the unit maintainers actually link to when
they answer a question — the evaluation ground truth is a URL with a heading anchor, so
chunking on anything else would make a correct retrieval unscoreable.
"""

import re
from dataclasses import dataclass
from pathlib import Path

FRONT_MATTER = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)
TITLE = re.compile(r"^title:\s*(.+)$", re.MULTILINE)
# The docs embed the website's own rendering JavaScript. It is not documentation.
SCRIPT = re.compile(r"<script>.*?</script>", re.DOTALL)
HEADING = re.compile(r"^(#{1,4})\s+(.+?)\s*$", re.MULTILINE)
# A run of bullet links at the top of a page is that page's table of contents; it carries
# no prose and matches almost any query about the page.
TOC_LINE = re.compile(r"^\s*[-*]\s*\[[^\]]+\]\(#[^)]+\)\s*$", re.MULTILINE)

DOCS_BASE = "https://caddyserver.com/docs"
MAX_CHARS = 1800
OVERLAP_CHARS = 200


@dataclass
class Chunk:
    doc_path: str
    url: str
    anchor: str | None
    heading_path: str
    content: str

    @property
    def n_tokens(self) -> int:
        return max(1, len(self.content) // 4)


def slugify(heading: str) -> str:
    """Match the anchor scheme the Caddy website generates, e.g. 'A/AAAA' -> 'aaaaa'."""
    text = re.sub(r"`|\*|_", "", heading).lower()
    text = re.sub(r"[^a-z0-9\s-]", "", text)
    return re.sub(r"\s+", "-", text.strip())


def doc_url(rel_path: str) -> str:
    slug = rel_path[: -len(".md")].replace("\\", "/")
    if slug == "index":
        return DOCS_BASE
    return f"{DOCS_BASE}/{slug}"


def clean(text: str) -> tuple[str, str | None]:
    front = FRONT_MATTER.search(text)
    title = None
    if front:
        found = TITLE.search(front.group(0))
        title = found.group(1).strip() if found else None
        text = text[front.end() :]
    text = SCRIPT.sub("", text)
    text = TOC_LINE.sub("", text)
    return text.strip(), title


def _split_long(body: str) -> list[str]:
    """Split an oversized section on blank lines, keeping a little overlap for continuity."""
    if len(body) <= MAX_CHARS:
        return [body]
    parts, current = [], ""
    for para in body.split("\n\n"):
        if current and len(current) + len(para) + 2 > MAX_CHARS:
            parts.append(current.strip())
            current = current[-OVERLAP_CHARS:] + "\n\n" + para
        else:
            current = f"{current}\n\n{para}" if current else para
    if current.strip():
        parts.append(current.strip())
    return parts


def chunk_file(path: Path, docs_root: Path) -> list[Chunk]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    text, title = clean(raw)
    rel = str(path.relative_to(docs_root)).replace("\\", "/")
    url = doc_url(rel)

    matches = list(HEADING.finditer(text))
    chunks: list[Chunk] = []

    # Content before the first heading belongs to the page itself.
    if matches and matches[0].start() > 0:
        preamble = text[: matches[0].start()].strip()
        if len(preamble) > 80:
            chunks.append(Chunk(rel, url, None, title or rel, preamble))
    elif not matches:
        body = text.strip()
        if body:
            chunks.append(Chunk(rel, url, None, title or rel, body))
        return chunks

    stack: list[tuple[int, str]] = []
    for i, m in enumerate(matches):
        level, heading = len(m.group(1)), m.group(2).strip()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[m.end() : end].strip()

        while stack and stack[-1][0] >= level:
            stack.pop()
        stack.append((level, heading))
        heading_path = " > ".join(h for _, h in stack)
        if title and not heading_path.startswith(title):
            heading_path = f"{title} > {heading_path}"

        if not body:
            continue
        for part in _split_long(body):
            if len(part) < 40:
                continue
            # The heading path is prepended so the embedding carries the section's context;
            # a chunk reading "Set this to true" is unretrievable on its own.
            chunks.append(
                Chunk(rel, url, slugify(heading), heading_path, f"{heading_path}\n\n{part}")
            )
    return chunks


def chunk_docs(docs_root: Path) -> list[Chunk]:
    out: list[Chunk] = []
    for path in sorted(docs_root.rglob("*.md")):
        out.extend(chunk_file(path, docs_root))
    return out
