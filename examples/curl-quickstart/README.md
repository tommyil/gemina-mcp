# curl-quickstart

**Goal:** make your first successful Gemina call (a FileTag tag, from the free tier's monthly tag allowance) in under three minutes, no MCP client needed.

## Prerequisites

- An API key. Get one free at https://console.gemina.co/registration/create-account.
- `curl` (already on macOS / Linux / WSL / any modern shell).
- A PDF or image file you want to tag.

## Setup

```bash
export GEMINA_API_KEY="paste-your-key-here"
```

## Tag a local file

```bash
# 1. Tag the file. The reply has the file's descriptive properties, filename suggestions, and a download URL.
curl -X POST https://api.gemina.co/api/v1/filetag \
  -H "X-API-Key: ${GEMINA_API_KEY}" \
  -F "file=@your-document.pdf"
```

Save the response to a file and pretty-print it:

```bash
curl -sX POST https://api.gemina.co/api/v1/filetag \
  -H "X-API-Key: ${GEMINA_API_KEY}" \
  -F "file=@your-document.pdf" \
  | jq .
```

The reply is camelCase:

```json
{
  "documentId": "0f3c2a1e-5b7d-4c7e-9a21-6d2f8e4b1c90",
  "suggestedFilename": "2026-02-15_Acme-Corp_invoice_12345.pdf",
  "metadata": {
    "title": "Invoice 12345",
    "description": "Invoice from Acme Corp for office supplies.",
    "documentType": "invoice",
    "date": "2026-02-15",
    "authors": "Acme Corp",
    "tags": ["office supplies", "invoice"],
    "documentNumber": "12345"
  },
  "filenamePatterns": { "dateFirst": "…", "typeFirst": "…", "vendorFirst": "…", "dateFirstFull": "…", "typeFirstFull": "…", "vendorFirstFull": "…" },
  "enrichedFileUrl": "https://storage.googleapis.com/…",
  "enrichedFileExpiresAt": "2026-02-15T12:15:00Z"
}
```

(Abridged.) A tag holds the file's descriptive properties. It has no supplier field and no amounts — see [Supplier and amounts](#supplier-and-amounts-invoice_headers).

## Tag a remote URL

If the file already lives at a public HTTPS URL, you can tag it without uploading. This is a different route, with a JSON body:

```bash
curl -sX POST https://api.gemina.co/api/v1/files/tag-url \
  -H "X-API-Key: ${GEMINA_API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com/invoice.pdf"}' \
  | jq .
```

## Download the enriched copy

The response includes an `enrichedFileUrl` — a short-lived (15 minutes) signed URL that points to your file with metadata embedded into PDF properties or image EXIF (HEIC/AVIF copies are returned renamed but without embedded metadata).

```bash
# Pull the URL out of the response, then download it under its suggested filename
RESPONSE=$(curl -sX POST https://api.gemina.co/api/v1/filetag \
  -H "X-API-Key: ${GEMINA_API_KEY}" \
  -F "file=@your-document.pdf")

URL=$(echo "$RESPONSE" | jq -r .enrichedFileUrl)
NAME=$(echo "$RESPONSE" | jq -r .suggestedFilename)
curl -sL "$URL" -o "$NAME"
echo "Downloaded $NAME"
```

## Supplier and amounts (`invoice_headers`)

A tag does not say who the supplier is or how much the invoice is for. Those come from an `invoice_headers` extraction, run on the document the tag created — no second upload. It is charged per page and needs the free trial or a paid plan (a free account can only tag files).

```bash
DOCUMENT_ID=$(echo "$RESPONSE" | jq -r .documentId)

# 1. Ask for the extraction. HTTP 200: finished. HTTP 202: still running.
ADDED=$(curl -sX POST "https://api.gemina.co/api/v1/documents/${DOCUMENT_ID}/extractions" \
  -H "X-API-Key: ${GEMINA_API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{"extractionTypes": ["invoice_headers"]}')

# 2. Read the result. It prints the document's status first: repeat while that is "in_process".
curl -s "https://api.gemina.co/api/v1/documents/results/$(echo "$ADDED" | jq -r .pollCorrelationId)" \
  -H "X-API-Key: ${GEMINA_API_KEY}" \
  | jq '.status,
        (.data.extractions[]?
         | select(.meta.extractionType == "invoice_headers" and .status == "success")
         | .values
         | {vendorName: .vendorName.value, invoiceDate: .invoiceDate.value,
            totalAmount: .totalAmount.value, currency: .currency.value})'
```

## Smoke-test the MCP endpoint

If you're debugging an MCP client and want to confirm the server itself is reachable with your key:

```bash
curl -X POST https://api.gemina.co/api/v1/mcp/ \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "X-API-Key: ${GEMINA_API_KEY}" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"curl","version":"1"}}}'
```

A 200 response with a `result` object confirms auth + transport. If you see 401, the key is wrong. If you see 404, double-check the trailing slash on `/api/v1/mcp/`.

## What's next

- Try the same flow from an MCP client: [Claude Desktop walkthrough](../claude-desktop)
- Scale up to a whole directory: [bulk-tag-folder](../bulk-tag-folder)
- See the full response shape: [REST docs](https://www.gemina.co/docs/filetag)
