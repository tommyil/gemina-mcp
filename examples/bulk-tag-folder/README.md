# bulk-tag-folder

Walk a local directory, tag every supported file with Gemina's FileTag tools, and write the results to disk. Handy for filing a backlog of receipts, invoices, contracts, or scans.

## What it does

For every PDF/PNG/JPEG/GIF/WebP/HEIC/AVIF in the input directory (recursive):

1. Uploads to Gemina's FileTag REST endpoint.
2. Writes the JSON response to `output/<original-filename>.json`. Its keys are camelCase: `documentId`, `suggestedFilename`, `metadata` (`title`, `description`, `documentType`, `date`, `authors`, `tags`, `documentNumber`), `filenamePatterns`, `enrichedFileUrl`.
3. Downloads the enriched copy (`enrichedFileUrl`: PDF metadata or EXIF embedded; HEIC/AVIF copies are returned renamed but without embedded metadata) under the API's suggested filename (`suggestedFilename`) into `output/enriched/`. The link is valid for 15 minutes, so the script downloads it right after each tag.
4. Prints a one-line summary per file.

Skips files that have already been tagged (idempotent on re-run — based on the existence of the JSON output).

## Setup

```bash
cd examples/bulk-tag-folder
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export GEMINA_API_KEY="paste-your-key-here"
```

## Run

```bash
python bulk_tag.py /path/to/your/documents

# Or, with a custom output directory:
python bulk_tag.py /path/to/your/documents --output /path/to/results

# Dry-run (lists files that would be tagged, makes no API calls):
python bulk_tag.py /path/to/your/documents --dry-run
```

## Output layout

```
output/
├── invoice_2024_acme.pdf.json        ← Gemina FileTag response
├── invoice_2024_acme.pdf.error.txt   ← (only if the call failed)
└── enriched/
    └── 2024-03-15_Acme-Corp_Invoice.pdf   ← downloaded enriched copy
```

## Rate limits

FileTag allows 10 calls per second per API key, and each file uses one tag from the account's monthly tag allowance (1,500 tags per month on the free tier). `bulk_tag.py` paces requests at ~5/sec by default to leave headroom — adjust with `--rate-limit`.

## What's next

- Pipe the JSON outputs into a database for filtering and search.
- Move files into per-type or per-year folders based on the metadata (`metadata.documentType`, `metadata.date`).
- A tag holds the file's descriptive properties, with no supplier and no amounts. To get those for an invoice, run an `invoice_headers` extraction on its `documentId` — see [curl-quickstart](../curl-quickstart#supplier-and-amounts-invoice_headers).
- Switch to async with `httpx + asyncio` for higher throughput on paid plans.
