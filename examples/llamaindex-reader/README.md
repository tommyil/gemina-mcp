# llamaindex-reader

A custom LlamaIndex reader that wraps each document with Gemina's FileTag metadata before it lands in your index. Lets you filter retrieval by document type, date, tags, and other structured fields — much faster and more accurate than re-extracting that metadata at query time. With one option it also adds each invoice's supplier and amounts.

## Why this matters for RAG

Vanilla document ingestion treats every PDF as a bag of text. When a user asks "which contracts did we sign in November?", the retriever ranks chunks by semantic similarity to the question — which is brittle, because the answer chunk may not say "contract" or carry the date verbatim.

Gemina fixes this by attaching `metadata.documentType = "contract"` and `metadata.date = "2025-11-12"` to every document at ingestion time. Now retrieval can pre-filter to documentType=contract before running the semantic search. Cheaper, faster, more accurate.

A tag holds the file's descriptive properties, with no supplier and no amounts. For "what did we pay Acme Corp last quarter?", turn on [`with_amounts`](#supplier-and-amounts-with_amountstrue).

## Setup

```bash
cd examples/llamaindex-reader
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export GEMINA_API_KEY="paste-your-key-here"
```

## Run

```bash
python ingest.py /path/to/documents

# Also extract supplier and amounts from invoices and receipts (charged per page):
python ingest.py /path/to/documents --with-amounts
```

This loads every supported file under the path, tags it with FileTag, and prints the resulting LlamaIndex `Document` objects with their metadata. Plug `GeminaFileTagReader` into your own ingestion pipeline:

```python
from gemina_reader import GeminaFileTagReader
from llama_index.core import VectorStoreIndex

reader = GeminaFileTagReader(api_key=os.environ["GEMINA_API_KEY"])
documents = reader.load_data(input_dir="/path/to/documents")
index = VectorStoreIndex.from_documents(documents)
```

Each `Document.metadata` now contains the properties of the tag, with the keys Gemina returns (camelCase), for the ones the document has:

```python
{
    "title": "Invoice 12345",
    "description": "Invoice from Acme Corp for office supplies.",
    "documentType": "invoice",
    "date": "2026-02-15",
    "authors": "Acme Corp",
    "tags": ["office supplies", "invoice"],
    "documentNumber": "12345",
    "filename": "invoice.pdf",
    "filetag_document_id": "0f3c2a1e-5b7d-4c7e-9a21-6d2f8e4b1c90"
}
```

## Filtered retrieval

```python
from llama_index.core.vector_stores import MetadataFilter, MetadataFilters

filters = MetadataFilters(
    filters=[
        MetadataFilter(key="documentType", value="invoice"),
        MetadataFilter(key="date", value="2026-01-01", operator=">="),
    ]
)
retriever = index.as_retriever(filters=filters)
nodes = retriever.retrieve("office supplies")
```

## Supplier and amounts: `with_amounts=True`

A tag does not say who the supplier is or how much an invoice is for. Those come from an `invoice_headers` extraction. With `with_amounts=True`, the reader runs it on each file the tag calls an invoice or a receipt — on the document the tag created, with no second upload:

```
POST https://api.gemina.co/api/v1/documents/{documentId}/extractions
{"extractionTypes": ["invoice_headers"]}
```

and adds `vendorName`, `invoiceNumber`, `invoiceDate`, `totalAmount` and `currency` to the metadata. The extraction is charged per page and needs the free trial or a paid plan; a free account can only tag files. When Gemina refuses or the extraction fails, the reader warns and keeps the tag properties.

```python
reader = GeminaFileTagReader(with_amounts=True)
documents = reader.load_data(input_dir="/path/to/documents")
index = VectorStoreIndex.from_documents(documents)

filters = MetadataFilters(
    filters=[
        MetadataFilter(key="vendorName", value="Acme Corp"),
        MetadataFilter(key="documentType", value="invoice"),
    ]
)
retriever = index.as_retriever(filters=filters)
nodes = retriever.retrieve("what did we pay last quarter?")
```

## What's next

- Persist the Gemina response JSON alongside the index for re-indexing without re-tagging.
- Use the `enrichedFileUrl` of the tag reply (valid for 15 minutes) to store a copy with metadata baked into the PDF — useful for downstream tools that read PDF properties directly.
- See the equivalent for LangChain: [langchain-loader](../langchain-loader).
