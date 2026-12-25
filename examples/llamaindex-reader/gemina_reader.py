"""GeminaFileTagReader — a LlamaIndex reader that tags every document with FileTag.

Each loaded Document carries the properties of a FileTag tag — documentType,
date, title, description, tags, ... — so retrieval can pre-filter by metadata
before running the semantic search. A tag holds no supplier and no amounts:
pass ``with_amounts=True`` to also extract ``invoice_headers`` from invoices
and receipts (vendorName, totalAmount, currency, ...).
"""

from __future__ import annotations

import os
import time
import warnings
from pathlib import Path

import requests
from llama_index.core import Document
from llama_index.core.readers.base import BaseReader

TAG_ENDPOINT = "https://api.gemina.co/api/v1/filetag"
DOCUMENTS_ENDPOINT = "https://api.gemina.co/api/v1/documents"
SUPPORTED_EXTS = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".heic", ".heif", ".hif", ".avif"}

# What a tag holds (the reply's ``metadata``, camelCase): the file's descriptive
# properties. No supplier and no amounts.
TAG_FIELDS = ("documentType", "date", "title", "description", "authors", "documentNumber")
# What ``with_amounts=True`` adds, from an invoice_headers extraction.
AMOUNT_FIELDS = ("vendorName", "invoiceNumber", "invoiceDate", "totalAmount", "currency")
# Document types (from the tag) whose amounts are worth extracting.
AMOUNT_TYPES = {"invoice", "receipt"}
# An extraction that is still running is polled this often, this many times.
POLL_SECONDS = 3
POLL_ATTEMPTS = 40


class GeminaFileTagReader(BaseReader):
    """Read documents from a directory and enrich each with FileTag metadata.

    Args:
        api_key: Gemina API key. Falls back to ``GEMINA_API_KEY`` env var.
        timeout: Per-request timeout in seconds. Default: 120.
        with_amounts: Also extract ``invoice_headers`` from each invoice or
            receipt. Charged per page; needs the free trial or a paid plan.
            Default: False (tag only).

    Returns LlamaIndex Document objects whose ``metadata`` includes, where the
    document has them:
        documentType, date, title, description, authors, tags, documentNumber,
        filename, filetag_document_id;
        and with ``with_amounts=True``, for invoices and receipts:
        vendorName, invoiceNumber, invoiceDate, totalAmount, currency.
    """

    def __init__(
        self,
        api_key: str | None = None,
        timeout: float = 120.0,
        with_amounts: bool = False,
    ) -> None:
        super().__init__()
        self.api_key = api_key or os.environ.get("GEMINA_API_KEY")
        if not self.api_key:
            raise ValueError(
                "GEMINA_API_KEY is required (pass via api_key= or set env var)"
            )
        self.timeout = timeout
        self.with_amounts = with_amounts

    def load_data(self, input_dir: str | Path, **_) -> list[Document]:
        root = Path(input_dir)
        if not root.is_dir():
            raise ValueError(f"{input_dir} is not a directory")

        docs: list[Document] = []
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTS:
                continue
            doc = self._load_one(path)
            if doc is not None:
                docs.append(doc)
        return docs

    def _load_one(self, path: Path) -> Document | None:
        with path.open("rb") as f:
            response = requests.post(
                TAG_ENDPOINT,
                headers={"X-API-Key": self.api_key},
                files={"file": (path.name, f)},
                timeout=self.timeout,
            )
        response.raise_for_status()
        result = response.json()

        # Drop the properties the document does not have: vector stores reject None.
        metadata = {k: v for k, v in (result.get("metadata") or {}).items() if v is not None}
        metadata["filename"] = path.name
        metadata["filetag_document_id"] = result.get("documentId")

        doc_type = (metadata.get("documentType") or "").strip().lower()
        if self.with_amounts and doc_type in AMOUNT_TYPES:
            metadata.update(self._amounts(result["documentId"], path.name))

        text = self._derive_text(metadata, path)
        return Document(text=text, metadata=metadata)

    @staticmethod
    def _derive_text(metadata: dict, path: Path) -> str:
        """Generate a human-readable text body from the metadata.

        For most use cases you'll want to layer this on top of a real OCR/parser
        pipeline (e.g., PyMuPDF, pdfplumber, the Gemina extraction API for full
        line-item extraction). This stub keeps the example self-contained.
        """
        lines = [f"Document: {path.name}"]
        for key in TAG_FIELDS + AMOUNT_FIELDS:
            if metadata.get(key) is not None:
                lines.append(f"{key}: {metadata[key]}")
        if metadata.get("tags"):
            lines.append(f"tags: {', '.join(metadata['tags'])}")
        return "\n".join(lines)

    def _amounts(self, document_id: str, name: str) -> dict:
        """Extract invoice_headers from a tagged document and return the fields to filter on.

        No second upload: the extraction runs on the document the tag created.
        Charged per page; needs the free trial or a paid plan. When Gemina
        refuses or the extraction fails, the document keeps its tag properties.
        """
        headers = {"X-API-Key": self.api_key}
        response = requests.post(
            f"{DOCUMENTS_ENDPOINT}/{document_id}/extractions",
            headers=headers,
            json={"extractionTypes": ["invoice_headers"]},
            timeout=self.timeout,
        )
        poll_url = None
        for _ in range(POLL_ATTEMPTS):
            if response.status_code != 202:  # 202: the extraction is still running
                break
            poll_url = poll_url or f"{DOCUMENTS_ENDPOINT}/results/{response.json()['pollCorrelationId']}"
            time.sleep(POLL_SECONDS)
            response = requests.get(poll_url, headers=headers, timeout=self.timeout)
        # HTTP 200 is the finished document, with all of its extractions: the tag's
        # row is there too, and the invoice_headers row may have failed.
        rows = (response.json().get("data") or {}).get("extractions") or [] if response.status_code == 200 else []
        for extraction in rows:
            if extraction["meta"]["extractionType"] == "invoice_headers" and extraction["status"] == "success":
                values = extraction.get("values") or {}
                fields = {key: (values.get(key) or {}).get("value") for key in AMOUNT_FIELDS}
                return {key: value for key, value in fields.items() if value is not None}
        warnings.warn(
            f"{name}: invoice_headers was not extracted (HTTP {response.status_code}); "
            "keeping the tag properties only",
            stacklevel=2,
        )
        return {}
