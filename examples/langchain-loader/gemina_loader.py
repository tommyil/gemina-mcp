"""GeminaFileTagLoader — a LangChain document loader that adds FileTag metadata.

Each yielded Document carries the properties of a FileTag tag (documentType,
date, title, description, tags, ...) so retrieval can filter by metadata. A tag
holds no supplier and no amounts: pass ``with_amounts=True`` to also extract
``invoice_headers`` from invoices and receipts (vendorName, totalAmount,
currency, ...).
"""

from __future__ import annotations

import os
import time
import warnings
from collections.abc import Iterator
from pathlib import Path

import requests
from langchain_core.document_loaders import BaseLoader
from langchain_core.documents import Document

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


class GeminaFileTagLoader(BaseLoader):
    """Load files from a directory and enrich each Document with FileTag metadata.

    Args:
        directory: Path to scan recursively.
        api_key: Gemina API key. Falls back to ``GEMINA_API_KEY`` env var.
        timeout: Per-request timeout in seconds. Default: 120.
        with_amounts: Also extract ``invoice_headers`` from each invoice or
            receipt, so its Document carries vendorName, invoiceNumber,
            invoiceDate, totalAmount and currency. Charged per page; needs the
            free trial or a paid plan. Default: False (tag only).
    """

    def __init__(
        self,
        directory: str | Path,
        api_key: str | None = None,
        timeout: float = 120.0,
        with_amounts: bool = False,
    ) -> None:
        self.directory = Path(directory)
        if not self.directory.is_dir():
            raise ValueError(f"{directory} is not a directory")
        self.api_key = api_key or os.environ.get("GEMINA_API_KEY")
        if not self.api_key:
            raise ValueError(
                "GEMINA_API_KEY is required (pass via api_key= or set env var)"
            )
        self.timeout = timeout
        self.with_amounts = with_amounts

    def lazy_load(self) -> Iterator[Document]:
        for path in sorted(self.directory.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTS:
                continue
            yield self._tag(path)

    def _tag(self, path: Path) -> Document:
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
        metadata["source"] = str(path)
        metadata["filename"] = path.name
        metadata["filetag_document_id"] = result.get("documentId")

        doc_type = (metadata.get("documentType") or "").strip().lower()
        if self.with_amounts and doc_type in AMOUNT_TYPES:
            metadata.update(self._amounts(result["documentId"], path.name))

        lines = [f"Document: {path.name}"]
        for key in TAG_FIELDS + AMOUNT_FIELDS:
            if metadata.get(key) is not None:
                lines.append(f"{key}: {metadata[key]}")
        if metadata.get("tags"):
            lines.append(f"tags: {', '.join(metadata['tags'])}")

        return Document(page_content="\n".join(lines), metadata=metadata)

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
