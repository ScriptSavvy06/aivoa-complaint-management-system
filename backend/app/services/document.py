"""Turn an uploaded complaint document into plain text.

Deliberately lightweight -- the brief says production-grade OCR/parsing is not
required, so this handles the text-bearing formats a QA inbox actually receives
(PDF, DOCX, TXT, EML) and fails with a clear message on anything else rather
than pulling in a heavy OCR stack.
"""

from __future__ import annotations

import email
import io
import logging
from email import policy

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".eml", ".md"}


class UnsupportedDocument(ValueError):
    pass


def _from_pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(pages)


def _from_docx(data: bytes) -> str:
    import docx

    document = docx.Document(io.BytesIO(data))
    parts = [p.text for p in document.paragraphs]
    # Complaint forms are frequently tabular, so table cells matter as much as
    # the paragraphs -- skipping them loses the batch number more often than not.
    for table in document.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def _from_eml(data: bytes) -> str:
    message = email.message_from_bytes(data, policy=policy.default)
    header_lines = [
        f"From: {message.get('From', '')}",
        f"To: {message.get('To', '')}",
        f"Subject: {message.get('Subject', '')}",
        f"Date: {message.get('Date', '')}",
        "",
    ]
    body = ""
    if message.is_multipart():
        for part in message.walk():
            if part.get_content_type() == "text/plain":
                body = part.get_content()
                break
    else:
        body = message.get_content()
    return "\n".join(header_lines) + str(body)


def extract_text(filename: str, data: bytes) -> str:
    """Dispatch on file extension and return normalised text."""
    name = (filename or "").lower()
    suffix = name[name.rfind(".") :] if "." in name else ""

    if suffix not in SUPPORTED_EXTENSIONS:
        raise UnsupportedDocument(
            f"Unsupported file type '{suffix or filename}'. "
            f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
        )

    try:
        if suffix == ".pdf":
            text = _from_pdf(data)
        elif suffix == ".docx":
            text = _from_docx(data)
        elif suffix == ".eml":
            text = _from_eml(data)
        else:
            text = data.decode("utf-8", errors="replace")
    except UnsupportedDocument:
        raise
    except Exception as exc:  # noqa: BLE001
        raise UnsupportedDocument(f"Could not read {filename}: {exc}") from exc

    text = "\n".join(line.rstrip() for line in text.splitlines())
    while "\n\n\n" in text:
        text = text.replace("\n\n\n", "\n\n")
    text = text.strip()

    if len(text) < 20:
        raise UnsupportedDocument(
            f"{filename} contained no extractable text. If it is a scanned "
            "image, paste the complaint text instead."
        )
    return text
