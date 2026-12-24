# langchain-loader

A LangChain `BaseLoader` that enriches each loaded document with Gemina's FileTag metadata. The LangChain equivalent of [llamaindex-reader](../llamaindex-reader).

## Why tag at ingestion time?

Same argument as the LlamaIndex example: filtering retrieval by structured metadata (document type, date, tags) is far more accurate than asking the LLM to figure it out from raw chunks. A FileTag tag is the cheapest way to get that metadata at ingestion: each file uses one tag from the account's monthly tag allowance, which the free tier includes.

## Setup

```bash
cd examples/langchain-loader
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

Or integrate `GeminaFileTagLoader` into your own pipeline:

```python
from gemina_loader import GeminaFileTagLoader
from langchain_community.vectorstores import Chroma
from langchain_openai import OpenAIEmbeddings

loader = GeminaFileTagLoader(directory="/path/to/documents")
documents = loader.load()
db = Chroma.from_documents(documents, OpenAIEmbeddings())
```

Each `Document.metadata` carries the properties of the tag, with the keys Gemina returns (camelCase) — `documentType`, `date`, `title`, `description`, `authors`, `tags`, `documentNumber` — plus `source`, `filename` and `filetag_document_id`. So you can run filtered retrieval:

```python
results = db.similarity_search(
    "the lease renewal terms",
    k=4,
    filter={"documentType": "contract"},
)
```

## Supplier and amounts: `with_amounts=True`

A tag does not say who the supplier is or how much an invoice is for. Those come from an `invoice_headers` extraction. With `with_amounts=True`, the loader runs it on each file the tag calls an invoice or a receipt — on the document the tag created, with no second upload:

```
POST https://api.gemina.co/api/v1/documents/{documentId}/extractions
{"extractionTypes": ["invoice_headers"]}
```

and adds `vendorName`, `invoiceNumber`, `invoiceDate`, `totalAmount` and `currency` to the metadata. The extraction is charged per page and needs the free trial or a paid plan; a free account can only tag files. When Gemina refuses or the extraction fails, the loader warns and keeps the tag properties.

```python
loader = GeminaFileTagLoader(directory="/path/to/documents", with_amounts=True)
db = Chroma.from_documents(loader.load(), OpenAIEmbeddings())

results = db.similarity_search(
    "what did we pay Acme last quarter?",
    k=4,
    filter={"vendorName": "Acme Corp"},
)
```

## What's next

- See the LlamaIndex equivalent: [llamaindex-reader](../llamaindex-reader)
- For full text extraction (not just metadata), combine this loader with `PyPDFLoader` or `UnstructuredFileLoader` and merge the metadata.
