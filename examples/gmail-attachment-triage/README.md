# gmail-attachment-triage

Pull PDF and image attachments from Gmail, tag them with Gemina, apply Gmail labels by document type, and read the amounts of invoices and receipts. The headline email-automation use case, written as a recurring job: run it as often as you like and no attachment is processed or charged twice.

## What it does

1. Authenticates with Gmail (OAuth2, read-only + labels scope).
2. Searches for messages matching a query (default: `has:attachment newer_than:7d`).
3. Downloads attachments and tags each one with Gemina's `tag_file`, passing the mail message id plus the attachment name as `external_id`.
4. Applies Gmail labels by document type — `Invoices`, `Contracts`, `Receipts`, etc.
5. For invoices and receipts, extracts `invoice_headers` from the tagged document (a tag alone holds no supplier and no amounts), so the amounts exist for later questions and totals.
6. Writes a CSV log of `message_id, sender, filename, external_id, document_type, vendor, date, amount, currency, search_reason, applied_label`.
7. Reads the `search` object on Gemina's replies and reports what it asks (see below).

It talks to the MCP endpoint (`https://api.gemina.co/api/v1/mcp/`) with plain JSON-RPC `tools/call` requests over `requests` — no MCP client library. The tools it calls: `files_create_upload` → PUT → `tag_file`, then `add_document_extractions`, `get_extraction_result` and `get_document`.

## Setup

```bash
cd examples/gmail-attachment-triage
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

You need two credentials:

1. **Gemina API key** — `export GEMINA_API_KEY="..."`. Free key at https://console.gemina.co/registration/create-account.
2. **Google OAuth credentials** — `credentials.json` in this directory. Create at https://console.cloud.google.com/apis/credentials → "OAuth client ID" → "Desktop app". Enable the Gmail API on the same project.

On first run, `triage.py` opens a browser for Google consent and caches a refresh token to `token.json`.

## Run

```bash
python triage.py

# Customize the search query:
python triage.py --query 'has:attachment from:billing@*'

# Dry-run (downloads, tags and reads amounts but doesn't apply labels):
python triage.py --dry-run

# Only tag (skip the charged invoice_headers extraction):
python triage.py --tag-only
```

## Running it again: `external_id`

Every attachment is sent under a stable reference: `<gmail message id>:<attachment name>`. Gemina limits `external_id` to 100 characters, so a longer reference is replaced by `sha256:<hash of it>`.

For 30 days (a server setting) under the same API key:

- **The same attachment again** returns the earlier result. It is not tagged or charged again, and the script reads the amounts back with `get_document` without extracting again.
- **The same attachment again, after its document was purged** (the earlier result is no longer kept) is refused as not found. The script logs it as a failure and moves on; nothing is charged.
- **Anything else under that reference** is refused with `CONFLICT_ERROR`. The script treats that as "already in Gemina": it does not resend, logs the row as `(already in Gemina)`, and moves on. (Two attachments of one message that share a name share a reference, so the second one is reported this way.) Find the stored document with `list_extractions`, filtered by `external_id`.

Use the same API key on every run: the guard is per key.

## The `search` object

Every reply to a document carries a `search` object: whether the account's documents are being saved for search (so that `query_documents` / `aggregate_documents` can find them later), and what to do if not. The script branches on it:

- `search.has_amounts` is `false` on a document that was only tagged. Where the account can extract, `search.amounts_tool` is the ready call that extracts `invoice_headers` from that document — the script makes that call for invoices and receipts.
- `search.reason` says why, and the script follows it:

| `search.reason` | What the script does |
|---|---|
| `saved` | Nothing: the account's documents are being saved for search. |
| `saving_is_off` | Reports Gemina's question — whether to turn on saving documents for search — with the `facts` to tell the user first and the ready calls for a clear yes or no (`after_yes`, `after_no`). |
| `plan_has_no_search` | Reports what Gemina says about it: on a free account that can start the trial, the question about the free trial (`facts`, `after_yes`); otherwise where a plan that includes search can be chosen. |
| `no_credits` | Reports it: the account does not have enough credits to save further documents. |
| `user_declined` | Nothing: the account chose not to save documents for search, and is not asked again. |

The ready calls (`start_trial`, `set_search_saving`) change the account, and Gemina's rule is that they are made only after the user's clear answer. Nobody is present when a script runs, so **`triage.py` never calls them**. It prints each question once at the end of the run, with the facts and the call it did not make, for the account owner to decide — in an MCP client, or in the [console](https://console.gemina.co). The reason of every attachment is also in the CSV (`search_reason`).

## Label mapping

The default mapping (edit `LABEL_MAP` in `triage.py` to customize):

| `metadata.documentType` | Gmail label |
|---|---|
| `invoice` | `FileTag/Invoices` |
| `receipt` | `FileTag/Receipts` |
| `contract` | `FileTag/Contracts` |
| `purchase_order` | `FileTag/POs` |
| _other_ | `FileTag/Other` |

Labels are created if they don't exist. Amounts are read for the types in `AMOUNT_TYPES` (`invoice`, `receipt`).

## Cost estimation

Each attachment uses one tag from the account's monthly tag allowance. The free tier's 1,500 tags/month comfortably covers a small business mailbox. Heavy users (~50 attachments/day) will exhaust it mid-month — see [pricing](https://www.gemina.co/pricing) for paid plans.

The `invoice_headers` extraction is charged per page and needs a trial or a paid plan. A free account can only tag files: the script then labels as usual, leaves the amounts empty, and reports Gemina's question about the free trial. When the account is saving documents for search, each saved extraction is also charged the account's price per saved document (the tag and the `invoice_headers` extraction count separately); `get_account_status` shows that price.

## Privacy

- The script never re-uploads message bodies to Gemina, only attachments.
- `token.json` stores the Google OAuth refresh token. Keep it out of version control (already in `.gitignore`).
- Gemina's privacy guarantees apply: documents never used for training, 7-day deletion, AES-256 at rest.

## What's next

- Schedule with cron / launchd / Task Scheduler to run every 15 minutes.
- Ask across what was filed, from any MCP client: "total spent per supplier this month" (`aggregate_documents`).
- Push the extracted amounts into your accounting system (QuickBooks, Xero, etc.).
- For Outlook/Microsoft 365, an `outlook-attachment-triage` example is _coming soon_.
