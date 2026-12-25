# gmail-attachment-triage

Pull PDF and image attachments from Gmail, tag them with Gemina, apply Gmail labels by document type, and read the amounts of invoices and receipts. Then ask “what did we spend since Monday?” and get a spending total that says what it left out. The headline email-automation use case, written as a recurring job: run it as often as you like and no attachment is processed or charged twice.

## What it does

1. Authenticates with Gmail (OAuth2, read-only + labels scope).
2. Searches for messages matching a query (default: `has:attachment newer_than:7d`).
3. Downloads attachments and tags each one with Gemina's `tag_file`, passing the mail message id plus the attachment name as `external_id`.
4. Applies Gmail labels by document type — `Invoices`, `Contracts`, `Receipts`, etc.
5. For invoices and receipts, extracts `invoice_headers` from the tagged document (a tag alone holds no supplier and no amounts), so the amounts exist for later questions and totals.
6. Writes a CSV log of `message_id, sender, filename, external_id, document_type, vendor, date, amount, currency, search_reason, applied_label`.
7. Reads the `search` object on Gemina's replies and reports what it asks (see below).
8. With `--spend-since`, answers “what did we spend since that date?”: it asks which companies are yours when Gemina does not know, then prints the spending totals per currency and what they leave out (see [The question step](#the-question-step-what-did-we-spend)).

It talks to the MCP endpoint (`https://api.gemina.co/api/v1/mcp/`) with plain JSON-RPC `tools/call` requests over `requests` — no MCP client library. The tools it calls: `files_create_upload` → PUT → `tag_file`, then `add_document_extractions`, `get_extraction_result` and `get_document`; for the question step, `get_account_status` and `aggregate_documents`, and `set_own_companies` only after you typed which companies are yours.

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

# After the run, answer "what did we spend since 1 December?":
python triage.py --spend-since 2026-12-01

# Only ask the question (no mail is read):
python triage.py --spend-since 2026-12-01 --spend-only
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
| `plan_paused` | Reports it: the account's paid plan is paused, usually because a payment failed, and nothing is saved until the account owner resumes it. |
| `plan_has_no_search` | Reports what Gemina says about it: on a free account that can start the trial, the question about the free trial (`facts`, `after_yes`); otherwise where a plan that includes search can be chosen. |
| `no_credits` | Reports it: the account does not have enough credits to save further documents. |
| `user_declined` | Nothing: the account chose not to save documents for search, and is not asked again. |

The ready calls (`start_trial`, `set_search_saving`) change the account, and Gemina's rule is that they are made only after the user's clear answer. Nobody is present when a script runs, so **`triage.py` never calls them**. (The one change the script can make is saving your own companies in the question step, and only on an answer you typed.) It prints each question once at the end of the run, with the facts and the call it did not make, for the account owner to decide — in an MCP client, or in the [console](https://console.gemina.co). The reason of every attachment is also in the CSV (`search_reason`).

## The question step: “what did we spend?”

`--spend-since YYYY-MM-DD` asks Gemina for the total spent since that date, over the documents the account saved for search (whichever connection sent them). It needs a plan that includes search; a question is not charged. Three calls, in this order:

1. **`get_account_status`** — reads the account, and changes nothing. Its `own_companies` is the list of companies saved as the account's own. Without it Gemina cannot tell what you paid from what you were paid.
2. **If `own_companies` is empty, the script asks you.** It prints Gemina's `suggested_companies` (the company of the account's profile and the buyers your saved documents name most often — each is a guess) and asks which are yours; when Gemina has none to suggest (a new account), it asks for each company's name and tax number. It calls `set_own_companies(companies, user_agreed=true)` **only** when you typed the answer at a terminal and then typed `yes`. Any other answer saves nothing. When nobody is at the terminal (cron, a pipe), it changes nothing and prints the question for the account owner, who can save it in the [**Your companies**](https://console.gemina.co/mcp?tab=connect&path=app#your-companies) list on the console's **AI apps & MCP** page (Connect tab). A list that is already saved is never asked about or replaced.
3. **`aggregate_documents`** — a sum of `total_amount` and a count, filtered by `issueDateFrom`. The script sends no `view`: `spending` is the default. It sends no grouping either: Gemina adds the currency itself, so there is one row per currency. Totals are never converted or added across currencies. The date is the one printed on the document, not the day it was mailed: a document whose date was not read is in no dated total, and a document that was not saved for search is in no total at all.

Then it reads the reply's `meta` out, because a spending total is only as good as what you know it leaves out:

| In `meta` | What the script prints |
|---|---|
| `ownCompaniesMarking` | Printed first, before any number, unless it is `done`: the total is headed **NOT FINAL**. Right after your companies are saved, Gemina marks the documents saved earlier in the background (`in_progress`); until that is done the totals follow the earlier list and may still count what you were paid and other companies' documents. Ask again in a few minutes. `not_done` means the marking was not completed: saving the same list once more starts it again, which the script never does by itself. |
| `ownCompaniesSaved: false` | No company of yours is saved, so documents are counted whichever way the money went. |
| `rulesApplied` | Which of the view's rules the totals are by: `direction`, `type`, `pairing`. A rule that is missing was not applied. |
| `leftOut.weWerePaid`, `leftOut.notOurs` | Documents where you were paid, and documents of other companies. Absent (not zero) while no company is saved. |
| `leftOut.notSpendingTypes` | Documents that are not a payment: quotes, orders, delivery notes, statements, remittance advices. |
| `leftOut.creditNotesAndRefunds` | Credit notes and refunds. They are **not subtracted**: their own sum per currency is printed beside the count. |
| `leftOut.probablePairs` | Receipts taken for the payment of an invoice that is counted (same supplier, total and currency, at most 7 days apart), so the two are counted once. Receipts whose invoice is dated before `--spend-since` (`invoiceOutsidePeriod`) are printed on a line of their own: that invoice is not in these totals. When not every invoice and receipt was compared (`moreNotChecked`), the script says so and why (`notCheckedBecause`). |
| `leftOut.withoutAmounts` | Documents with no amounts (most were only tagged), how many of them this API key sent and can extract, and what that would cost in credits. A price that is absent is printed as “no price”, never as 0. The script does not run that extraction: it is charged, so it is yours to decide. |
| `countedButUncertain` | Documents that **are** in the totals although they are not known to be spending: a direction that cannot be told (no buyer is printed, and the supplier is not yours), a document not marked yet, a document between two of your own companies. |
| `countedButUncertain.possiblySamePayment` | An invoice and a receipt with the same total and currency, at most 1 day apart, from suppliers that do not match (other names, other tax numbers, or no name): a supplier's invoice and a payment company's confirmation of it, for example. **Both are counted**, and nothing is left out for it. The script prints the two document ids, both supplier names, the amount and both dates of each (the reply names the first 20), and says when not every invoice and receipt was compared, also when none was found. Whether they are one payment or two is yours to decide. |
| `instruction` | Gemina's own sentence for whoever reports the totals. |

```text
Spent since 2026-12-18 (the 'spending' view):
  1,930.50 EUR  (7 documents)
  836.19 USD  (2 documents)
  Rules these totals are by: direction, type, pairing.
  Left out of these totals:
    - 4 documents where you were paid (one of your companies is the supplier)
    - 1 document of other companies (addressed to another company, by a supplier that is not yours)
    - 2 documents that are not a payment (quotes, orders, delivery notes, statements, remittance advices)
    - 1 credit note or refund, not subtracted (their own sum: 120.00 USD)
    - 1 receipt taken for the payment of an invoice that is counted (same supplier, total and currency, at most 7 days apart)
    - 3 documents with no amounts (most were only tagged); this API key sent 3 of them and can extract their amounts for 6 credits (plus the price per saved document while saving for search is on)
  Counted, although not known to be spending:
    - 2 documents whose direction cannot be told (no buyer is printed, and the supplier is not yours)
  Counted, and possibly one payment: 1 invoice has a receipt of the same total and currency, at most 1 day apart, from a supplier that does not match. Both documents are counted: you decide whether they are one payment or two.
    - 240.00 EUR: invoice c2e9a7b4-1d3f-4b6a-8e5c-9f0a1b2c3d4e from Acme Hosting Ltd, dated 2026-12-19; receipt e7f6a5b4-c3d2-4e1f-a0b9-8c7d6e5f4a3b from Globex Payments, dated 2026-12-19
```

Asked right after your companies were saved, the same total is headed differently:

```text
Spent since 2026-12-18 (the 'spending' view), NOT FINAL:
  Gemina is still marking your saved documents by your companies, so these totals may still count what you were paid and other companies' documents. Ask again in a few minutes.
  1,930.50 EUR  (7 documents)
  …
```

(The numbers above are made up.) To count every document instead, an agent calls `aggregate_documents` with `view: "all"`; to count receipts beside their invoices, with `pair_receipts: false`. On an account without search the call is refused with `DOCUMENT_INTELLIGENCE_NOT_IN_PLAN`: the script prints the refusal and does not start a trial.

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
- Ask across what was filed, from any MCP client: "total spent per supplier this month" (`aggregate_documents`, grouped by `vendor_name`).
- Push the extracted amounts into your accounting system (QuickBooks, Xero, etc.).
- For Outlook/Microsoft 365, an `outlook-attachment-triage` example is _coming soon_.
