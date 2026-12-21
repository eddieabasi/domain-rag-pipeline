from datetime import date

from app.rag.chunking import chunk_document, parse_front_matter, split_sections


SAMPLE = """# Frequency Capping Rules

document_type: rule
section: frequency
date: 2026-02-18
domain: advertising

## Default Caps

The default user frequency cap is 3 impressions per campaign per 24 hours.

## Exemption

Guaranteed sponsorship takeovers may set freq_cap=0.
"""


def test_parse_front_matter_reads_domain_fields() -> None:
    meta, body = parse_front_matter(SAMPLE)
    assert meta["document_type"] == "rule"
    assert meta["section"] == "frequency"
    assert meta["date"] == "2026-02-18"
    assert "Default Caps" in body


def test_split_sections_uses_markdown_headings() -> None:
    _, body = parse_front_matter(SAMPLE)
    sections = split_sections(body)
    headings = [heading for heading, _ in sections]
    assert "Default Caps" in headings
    assert "Exemption" in headings


def test_chunk_document_preserves_metadata_and_ids() -> None:
    chunks = chunk_document(
        document_id="frequency-capping-rules",
        title="Frequency Capping Rules",
        content=SAMPLE,
        chunk_size=700,
        chunk_overlap=80,
    )
    assert chunks
    assert all(chunk.document_id == "frequency-capping-rules" for chunk in chunks)
    assert all(chunk.document_type == "rule" for chunk in chunks)
    assert all(chunk.date == date(2026, 2, 18) for chunk in chunks)
    assert all(chunk.chunk_id.startswith("frequency-capping-rules:") for chunk in chunks)
    joined = " ".join(chunk.content for chunk in chunks)
    assert "3 impressions per campaign" in joined


def test_chunk_document_windows_long_sections_with_overlap() -> None:
    long_body = "# Long Doc\n\n## Body\n\n" + ("inventory floor price rule " * 80)
    chunks = chunk_document(
        document_id="long-doc",
        title="Long Doc",
        content=long_body,
        chunk_size=120,
        chunk_overlap=20,
    )
    assert len(chunks) > 1
    assert all(len(chunk.content) <= 120 for chunk in chunks)
    overlap = set(chunks[0].content.split()) & set(chunks[1].content.split())
    assert overlap
