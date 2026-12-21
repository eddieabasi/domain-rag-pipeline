"""Document chunking with heading awareness, size limits, and overlap."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
FRONT_MATTER_RE = re.compile(r"^(document_type|section|date|domain|source)\s*:\s*(.+)$", re.IGNORECASE)


@dataclass
class Chunk:
    chunk_id: str
    document_id: str
    title: str
    content: str
    document_type: str | None = None
    section: str | None = None
    date: date | None = None
    domain: str | None = None
    source: str | None = None
    heading: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_record(self) -> dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "title": self.title,
            "content": self.content,
            "document_type": self.document_type,
            "section": self.section,
            "date": self.date.isoformat() if self.date else None,
            "domain": self.domain,
            "source": self.source,
            "heading": self.heading,
            "metadata": self.metadata,
        }


def parse_front_matter(content: str) -> tuple[dict[str, str], str]:
    """Read simple `key: value` lines that follow the title block."""
    lines = content.splitlines()
    meta: dict[str, str] = {}
    body_start = 0
    seen_title = False
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not seen_title and stripped.startswith("# "):
            seen_title = True
            body_start = index + 1
            continue
        if not stripped:
            if meta:
                body_start = index + 1
                break
            body_start = index + 1
            continue
        match = FRONT_MATTER_RE.match(stripped)
        if match:
            meta[match.group(1).lower()] = match.group(2).strip()
            body_start = index + 1
            continue
        body_start = index
        break
    body = "\n".join(lines[body_start:]).strip()
    return meta, body or content.strip()


def split_sections(content: str) -> list[tuple[str | None, str]]:
    sections: list[tuple[str | None, str]] = []
    current_heading: str | None = None
    current_lines: list[str] = []

    def flush() -> None:
        text = "\n".join(current_lines).strip()
        if text:
            sections.append((current_heading, text))

    for line in content.splitlines():
        match = HEADING_RE.match(line.strip())
        if match and match.group(1) in {"##", "###"}:
            flush()
            current_heading = match.group(2).strip()
            current_lines = [line]
        else:
            current_lines.append(line)
    flush()
    if not sections and content.strip():
        return [(None, content.strip())]
    return sections


def _window_chunks(text: str, chunk_size: int, overlap: int) -> list[str]:
    if len(text) <= chunk_size:
        return [text]
    if overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    windows: list[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + chunk_size)
        if end < len(text):
            split_at = text.rfind(" ", start, end)
            if split_at > start + chunk_size // 2:
                end = split_at
        piece = text[start:end].strip()
        if piece:
            windows.append(piece)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return windows


def _chunk_id(document_id: str, index: int, content: str) -> str:
    digest = hashlib.sha256(f"{document_id}:{index}:{content}".encode()).hexdigest()[:12]
    return f"{document_id}:{index}:{digest}"


def _parse_date(value: str | None) -> date | None:
    if not value:
        return None
    return date.fromisoformat(value)


def chunk_document(
    *,
    document_id: str,
    title: str,
    content: str,
    document_type: str | None = None,
    section: str | None = None,
    doc_date: date | None = None,
    domain: str | None = None,
    source: str | None = None,
    metadata: dict[str, Any] | None = None,
    chunk_size: int = 700,
    chunk_overlap: int = 80,
) -> list[Chunk]:
    front, body = parse_front_matter(content)
    document_type = document_type or front.get("document_type")
    section = section or front.get("section")
    domain = domain or front.get("domain")
    source = source or front.get("source") or document_id
    if doc_date is None and front.get("date"):
        doc_date = _parse_date(front["date"])

    chunks: list[Chunk] = []
    index = 0
    for heading, section_text in split_sections(body):
        for window in _window_chunks(section_text, chunk_size, chunk_overlap):
            chunks.append(
                Chunk(
                    chunk_id=_chunk_id(document_id, index, window),
                    document_id=document_id,
                    title=title,
                    content=window,
                    document_type=document_type,
                    section=section,
                    date=doc_date,
                    domain=domain,
                    source=source,
                    heading=heading,
                    metadata=dict(metadata or {}),
                )
            )
            index += 1
    return chunks
