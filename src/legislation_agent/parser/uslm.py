"""USLM XML parser for US federal legislation.

Walks the USLM hierarchy (title → subtitle → section) and produces
flat chunks with rich metadata sidecars suitable for ChromaDB ingestion.
Falls back to PDF text extraction when XML is unavailable.
"""

import re
from collections.abc import Generator
from io import BytesIO

from lxml import etree


def strip_ns(tag: str) -> str:
    return tag.split("}")[-1] if "}" in tag else tag


def elem_text(elem) -> str:
    raw = etree.tostring(elem, encoding="unicode", method="text")
    return re.sub(r"\s+", " ", raw).strip()


def get_enum_header(elem) -> tuple[str, str]:
    """Return (enum_value, header_text) for a structural element."""
    enum_val = ""
    header_val = ""
    for child in elem:
        local = strip_ns(child.tag)
        if local == "enum":
            enum_val = (child.text or "").strip().strip(".")
        elif local == "header":
            header_val = elem_text(child).strip()
    return enum_val, header_val


def get_cross_refs(elem) -> list[str]:
    """Extract cross-references from parseable-cite attributes in element subtree."""
    refs = []
    for node in elem.iter():
        cite = node.get("parseable-cite")
        if cite:
            refs.append(cite)
    return refs


def find_body(root):
    """Find the main body element of a bill (legis-body or resolution-body)."""
    for tag in ("legis-body", "resolution-body", "engrossed-amendment-body"):
        result = root.find(f".//{{{root.nsmap.get(None, '')}}}{ tag}")
        if result is None:
            # Try without namespace
            for elem in root.iter():
                if strip_ns(elem.tag) == tag:
                    return elem
        else:
            return result
    return root


def _make_chunk_id(bill_meta: dict, section_enum: str, chunk_index: int) -> str:
    congress = bill_meta.get("congress", "0")
    bill_type = bill_meta.get("bill_type", "xx")
    bill_number = bill_meta.get("bill_number", "0")
    safe_enum = re.sub(r"[^a-z0-9]", "", section_enum.lower())
    return f"{congress}-{bill_type}-{bill_number}-{safe_enum}-{chunk_index}"


def walk_structure(
    elem,
    path: list[str],
    bill_meta: dict,
    chunk_index_ref: list[int],
) -> Generator[dict, None, None]:
    """Recursively walk USLM structure, yielding section-level chunks."""
    local = strip_ns(elem.tag)

    structural_tags = {"title", "subtitle", "part", "subpart", "chapter", "subchapter"}
    leaf_tags = {"section", "subsection"}

    if local in structural_tags:
        enum_val, header_val = get_enum_header(elem)
        label = f"{local.capitalize()} {enum_val}" if enum_val else local.capitalize()
        if header_val:
            label = f"{label} — {header_val}"
        new_path = path + [label]
        for child in elem:
            yield from walk_structure(child, new_path, bill_meta, chunk_index_ref)

    elif local in leaf_tags or local == "section":
        enum_val, header_val = get_enum_header(elem)
        label = f"Section {enum_val}" if enum_val else "Section"
        if header_val:
            label = f"{label} — {header_val}"
        full_path = path + [label]

        text = elem_text(elem)
        if len(text) < 20:
            return

        cross_refs = get_cross_refs(elem)
        idx = chunk_index_ref[0]
        chunk_index_ref[0] += 1

        section_path = " > ".join(full_path)
        chunk_id = _make_chunk_id(bill_meta, enum_val or str(idx), idx)

        metadata = {
            "source_type": bill_meta.get("source_type", "bill"),
            "bill_number": bill_meta.get("bill_number_display", ""),
            "congress": str(bill_meta.get("congress", "")),
            "title": label,
            "section_path": section_path,
            "introduced_date": bill_meta.get("introduced_date", ""),
            "sponsor": bill_meta.get("sponsor", ""),
            "status": bill_meta.get("status", ""),
            "amends": bill_meta.get("amends", ""),
            "retrieved_date": bill_meta.get("retrieved_date", ""),
            "chunk_index": idx,
            "cross_refs": ", ".join(cross_refs[:20]),
        }

        yield {"id": chunk_id, "text": text, "metadata": metadata}

    else:
        # Pass through unknown structural elements
        for child in elem:
            yield from walk_structure(child, path, bill_meta, chunk_index_ref)


def parse_bill_xml(xml_content: bytes, bill_meta: dict) -> list[dict]:
    """Parse USLM XML bill content into a list of chunks with metadata."""
    try:
        root = etree.fromstring(xml_content)
    except etree.XMLSyntaxError:
        # Try stripping XML declaration issues
        cleaned = re.sub(rb"<\?xml[^>]+\?>", b"", xml_content, count=1)
        root = etree.fromstring(cleaned)

    body = find_body(root)
    chunk_index_ref = [0]
    chunks = list(walk_structure(body, [], bill_meta, chunk_index_ref))
    return chunks


def parse_bill_pdf(pdf_content: bytes, bill_meta: dict) -> list[dict]:
    """PDF fallback: extract text and split into page-level chunks."""
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(pdf_content))
    chunks = []
    for i, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) < 50:
            continue

        chunk_id = _make_chunk_id(bill_meta, f"p{i+1}", i)
        metadata = {
            "source_type": bill_meta.get("source_type", "bill"),
            "bill_number": bill_meta.get("bill_number_display", ""),
            "congress": str(bill_meta.get("congress", "")),
            "title": f"Page {i + 1}",
            "section_path": f"Page {i + 1}",
            "introduced_date": bill_meta.get("introduced_date", ""),
            "sponsor": bill_meta.get("sponsor", ""),
            "status": bill_meta.get("status", ""),
            "amends": bill_meta.get("amends", ""),
            "retrieved_date": bill_meta.get("retrieved_date", ""),
            "chunk_index": i,
            "cross_refs": "",
        }
        chunks.append({"id": chunk_id, "text": text, "metadata": metadata})

    return chunks
