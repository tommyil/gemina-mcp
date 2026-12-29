# Install Gemina (MCP)

> Machine-readable install guide for AI agents. Connect Gemina to any MCP-compatible client — tag, rename, and enrich any PDF or image (FileTag; uses the monthly tag allowance), run Core-OCR extraction, and search and total the documents your account saved for search. Free tier: 1,500 FileTag tags/month, no credit card.

**Canonical location:** This file is the single source of truth for installing the Gemina MCP server. The website's `/llms.txt` points here. Agents should ingest the raw markdown at:

`https://raw.githubusercontent.com/tommyil/gemina-mcp/main/llms-install.md`

- Source repository: https://github.com/tommyil/gemina-mcp
- Product page: https://www.gemina.co/product/agents
- Full docs (markdown): https://www.gemina.co/docs/mcp.md
- MCP manifest (JSON): https://www.gemina.co/.well-known/mcp.json
- Site index: https://www.gemina.co/llms.txt

---

## 1. Prerequisites

- An MCP-compatible client that speaks **Streamable HTTP** (Claude Desktop, Cursor, Claude Code, VS Code, Cline, Codex CLI, Windsurf, OpenClaw, Hermes-Agent, Grok, Gemini CLI, n8n, Copilot Studio, Zapier, ChatGPT, MCP Inspector — or any other client supporting the spec). Muse connects through a Custom Connector that it sets up itself: see its section.
- A Gemina account. Create one free (no credit card) at: https://console.gemina.co/registration/create-account
- **Default auth is OAuth sign-in** — the client discovers the authorization server from the MCP URL and the user signs in from the app. No key to paste.
- **Headless (CI, servers, scripts, or a client that doesn't prompt to sign in):** an API key from the console, sent as a header.

## 2. Endpoint

| Field | Value |
|---|---|
| MCP URL | `https://api.gemina.co/api/v1/mcp/` |
| Transport | Streamable HTTP |
| Auth (default) | OAuth 2.1 sign-in — discovery via RFC 9728 / RFC 8414; Dynamic Client Registration (DCR) and Client ID Metadata Documents (CIMD) both accepted; scope `mcp`; access tokens 1 h, rotating refresh tokens 30 d |
| OAuth discovery | `https://api.gemina.co/.well-known/oauth-protected-resource/api/v1/mcp` and `https://api.gemina.co/.well-known/oauth-authorization-server/api/v1/mcp` |
| Connected apps | Each OAuth-connected app gets its own API key named `<app> (OAuth)`; list and revoke under Console → API Keys → Connected apps (https://console.gemina.co) |
| Auth header (headless) | `X-API-Key: <your-api-key>` *(or)* `Authorization: Bearer <your-api-key>` |
| Free tier | 1,500 FileTag tags/month. A free account can only tag files: extraction needs the free trial or a paid plan, and search and totals need a plan that includes search — see https://www.gemina.co/pricing |
| Rate limit | ~10 calls/second per API key (OAuth-connected apps count against their own key) |
| File types | PDF, PNG, JPEG, GIF, WebP, HEIC, AVIF — up to 50 MB |

## 3. Tools exposed

One server, four tool groups, and two prompts. Anonymous discovery (`tools/list`, `prompts/list`) is served at `https://api.gemina.co/api/v1/mcp/public/`.

Six rules for an agent, before any tool:

1. For money questions later (totals, spend by supplier), extract `invoice_headers`. Tagging alone saves no supplier and no amounts.
2. A reply to a document you send (not a failed or empty one) has a `search` object: are the account's documents saved for search, and what to do if not. Branch on its `reason`.
3. Never start a trial or turn saving documents for search on or off without the user's clear answer. Ask in the user's own language: these change the account.
4. For a recurring job (daily mail invoices), pass your own stable reference as `external_id` (mail: message id plus attachment name). See [`external_id`](#recurring-jobs-external_id) below.
5. Before the first spending total, read `get_account_status`: with no `own_companies`, ask the user which `suggested_companies` are theirs, or, when none is suggested, for each company's name and tax number, and save them with `set_own_companies`. With no user present, change nothing and report the question.
6. Send a file once. For more from it, use its document id: `tag_document` tags it, `add_document_extractions` extracts more. Sending it again makes a second document.

**FileTag (uses the account's monthly tag allowance)**

- **`files_create_upload`** — Reserve a pre-signed upload slot for a file you hold. Returns the slot's id (pass it as `file_id`), a PUT URL, the headers to echo on the PUT (slot expires in 5 minutes), and a ready follow-up call: `tag_file` by default, `extract_document` when `purpose='extract'`. One slot type — any slot works with either tool, once.
- **`tag_file`** — Tag a previously-uploaded file by `file_id`. Returns the file's descriptive properties (title, type, date, description, tags, author, document number, comments, copyright), six suggested filename patterns, a short-lived enriched-file URL, and the document id to pass to `add_document_extractions`. No supplier and no amounts. Optional `external_id`.
- **`tag_url`** — Fetch and tag a publicly-accessible HTTPS URL server-side (no private IPs, no redirects, 50 MB cap). Same response shape as `tag_file`. Optional `external_id`; left out, the file name at the end of the URL is the reference.
- **`tag_document`** — Tag a document Gemina already stores (by document id, from an extraction) — no re-upload. Same response shape as `tag_file`. Uses the tag allowance once: a document that already has a tag returns it, and nothing is used. Only documents this connection sent and whose content is still retained.
- **`get_filetag_result`** — Read a finished tag again by document id and renew its download link. Uses no tag allowance and no credits. The document must have been sent by this connection and still be retained.

**Extraction (Core-OCR, charged per page; needs the free trial or a paid plan)**

- **`extract_document`** — Run extraction on an uploaded slot (from `files_create_upload`) with one or more `extraction_types`: `invoice_headers`, `invoice_line_items`, `custom_template`, `ocr` (runs only on the `praetorian` model), or the legacy `document_details_hebrew` / `document_line_items_hebrew` (praetorian-only, not recommended). Recommended, not enforced: `velox` for headers, `invictus` with thinking for line items. Optional `external_id`; `allow_duplicate=true` processes and charges a file again even though its `external_id` was used before.
- **`extract_url`** — The same extraction for a PDF or image at a public URL. It does not tag the file first. Optional `external_id`.
- **`get_extraction_result`** — Poll an asynchronous extraction by `meta.correlationId`; returns the result or `IN_PROCESS`. Only requests this connection made can be polled.
- **`add_document_extractions`** — Run more extraction types on a document Gemina already stores (by document id from `tag_file`, `extract_document`, or `get_document`) — no re-upload; charged like an extraction (per page; the monthly tag allowance does not cover it). The usual order: tag first, then add `invoice_headers` on the same document when the user will ask about money — it is what gives a tagged document its supplier and amounts. Serves two workflows. Leave `wait` at its default to hold the call briefly and read the extracted values in the same turn (poll `pollCorrelationId` with `get_extraction_result` if it is still running). Pass `wait=false` to return immediately when you only need the document filed for later questions — the extraction still runs to completion, and its outcome is visible afterwards via `get_document`. Both modes cost the same. Every structured type (not plain `ocr`) is saved for search when the account is saving documents for search, so the document becomes answerable by `query_documents` / `aggregate_documents`.
- **`list_templates`** — List the account's templates: the fields and tables each one reads, whether it is ready to use, and the `documentType` its documents are found by in search. It is null for a template with a `document_type` field of its own: filter by the types its documents have, because a null filter filters nothing. A template with `included: true` comes with Gemina and cannot be changed: make a new one. Changes nothing; not charged.
- **`suggest_template`** — Suggest a template from a sample: reads one document this connection sent and proposes a name, fields and tables. Nothing is saved. Not charged; an account has 20 suggestions a day, and the plan must have room for one more template.
- **`create_template`** — Save a new template (`user_agreed=true`), only after the user saw its name and fields and agreed. Field types: `string`, `number`, `boolean`, `date` (saved as `YYYY-MM-DD` when the document makes the day clear, else as printed; a period is two fields) and `array`; tables are rows that repeat. Ready at once for `custom_template` extractions. Creating is not charged; each extraction with it is, per page and, on some plans, for each field in the result past a number of them (every table cell is one, an empty one too). The plan says how many templates an account can have.
- **`update_template`** — Change a template (`user_agreed=true`), only after the user agreed. Only what is passed changes (`set_fields`, `remove_fields`, `set_tables`, `remove_tables`, `name`, `description`), and a field or table passed in `set_fields` or `set_tables` replaces the whole one: to add a column, read the template with `list_templates` and send the table with all of its columns. `version` is the one it had when it was read: when the template was changed since, nothing is saved. It holds for documents extracted from then on; a new name gives a new `documentType`, so keep the one `list_templates` gave before and ask for both (`documentTypes`). An agent cannot delete a template: that is done in the console.
- **`list_extractions`** — List what this connection sent, newest first: one row per successful extraction or tag. Filter by `external_id` (the reference the document was sent with), `end_user_id`, or date window; paginate with `skip`/`limit`. Documents sent through another connection are not listed here; `query_documents` searches the whole account.
- **`get_extraction`** — Fetch one extraction by id, including the full extracted data. Only extractions of documents this connection sent.
- **`get_document`** — Fetch one document by id, including all of its extractions. Only documents this connection sent.
- **`submit_extraction_feedback`** — Submit your review of a completed extraction — the extraction-quality feedback loop. Send every field you checked, corrected or confirmed. Fields you leave out are treated as not reviewed: they are not scored and keep their extracted values. Send `null` for a field that is blank on the document or should be removed. Tables (such as `taxes` or line items) are reviewed as a whole: to review one, send every cell of every row you keep, even cells you didn't change; a populated cell you leave out of a reviewed table is counted as unconfirmed (it lowers strict precision and means the submission is not an exact match; accuracy only counts the fields you sent). For a row you add, build its keys from `meta.validationFeedback.rowMutableTables[].keyTemplate`. This tool accepts only `data`: row deletions and insertions that shift existing rows need the REST endpoint (`PUT /api/v1/documents/extractions/{id}/feedback` with `rowSources`). A table you send no cells for is left as extracted. Use the keys from the extraction's `meta.validationFeedback.validationSchema` (returned by `get_extraction`) unchanged, e.g. `{"label:total_amount|ptr:/total_amount/value": 118.0, "label:vendor_name|ptr:/vendor_name/value": "ACME Ltd"}`. Returns a per-field comparison summary (correct/incorrect/missing counts). Accuracy is the share of the fields you sent that we got right. Each extraction accepts feedback once.
- **`resume_tutorial_request`** — Only for Gemina's Get started guide: recovers a guided request that was interrupted. Never call it on a normal poll.

**Search and totals (needs a plan that includes search)**

Ask questions and run spend analytics across every document of the account that was saved for search, whichever connection sent it — no re-upload. A document is saved when it is processed while the account is saving documents for search (the console calls this setting "Document indexing"). A tagged document saves its descriptive properties only: no supplier, no amounts. A structured extraction (`invoice_headers`, `invoice_line_items`, `custom_template`, the legacy Hebrew types) saves the extracted fields. Plain `ocr` text is never saved. A question is not charged; questions are rate-limited. An empty answer does not prove there is no data: the documents may not have been saved for search.

- **`query_documents`** — Search the documents saved for search: `structured` (exact filters over the saved fields), `semantic` (by meaning, over the saved fields and tag properties, not a document's full text), or `hybrid` (keywords and meaning together, best default for a free-text question). Each document comes back once, however many extractions of it are saved (its tag and its `invoice_headers`, for example): with the fields of all of them, its amounts as `aggregate_documents` counts them, and its own `direction`. `meta.count` and `skip` count documents, and `top_k` is the most documents a search by meaning or a hybrid search returns, nearest first: fewer come back when fewer match. A document is found when one of its saved extractions matches all of the filters. `direction` is which way the money went by the account's own companies: `we_paid`, `we_were_paid`, `not_ours` or `unknown` — `unknown` for every document until the account saves its companies. A supplier or a buyer is one of the account's companies when its tax number is the same number or its name is the same (case, punctuation and a legal suffix at the end do not count); a tax number that differs does not rule out an equal name. `filters` take `direction` and `buyerTaxId` (the tax number of the company the document was issued to; an exact match) beside the supplier, type, date, amount and reference keys. `field_filters` filter by any saved field, a custom template's included (`path`, `op`, `value`; `op` is `eq`, `neq`, `in`, `contains`, `gt`, `gte`, `lt`, `lte`, `exists` or `missing`; numbers, and dates written `YYYY-MM-DD`), and `sort_by` with `sort_order` puts the documents in the order of a field (structured mode): contracts that end in the next three months, the soonest first. Lists and table columns (named `table_column`) work with `contains`, `exists` and `missing` only, and search holds their first 20 values: read the document itself when every row matters. `missing` is of the whole document. `meta.filterFieldsMissing` names filtered fields that no saved document has, and `meta.sortFieldMissing` is true when none found has the field sorted by: check the names before answering.
- **`aggregate_documents`** — Sums/averages/min/max/counts over the documents saved for search, optionally grouped (vendor, buyer, currency, document type, expense type, month, year, ...) and filtered by the `filters` of `query_documents` (not its `field_filters`). Parameters: `metrics`, `group_by`, `filters`, `limit`, `view` (`spending`, the default, or `all`) and `pair_receipts` (default `true`). A number field of a custom template can be totalled: name it as the metric's `structuredField` (`field` takes it too, unless it is the name of an invoice amount, `lineTotal` or `measurableQuantity`), and filter by the template's `documentType`. Such totals always count every document (`view` `all`), and a `direction` filter tells what is paid from what is received when the document names one of the account's companies: in an invoice extraction, or in a template's fields named `vendor_name`, `vendor_tax_id`, `buyer_name` or `buyer_tax_id` (otherwise it is `unknown`: count those too before giving a total), and they are not in one call with the invoice amounts or the line items. They are per currency when the template has a field named `currency`; under a null currency different currencies may be added together. `meta.withoutFields` counts the documents with no number in the field.
  - **The `spending` view** is the totals of what the account paid. It leaves out documents that are not a payment (`quote`, `purchase_order`, `order_confirmation`, `delivery_note`, `account_statement`, `remittance_advice`); credit notes and refunds (`credit_note`, `refund_receipt`: not subtracted, reported with their own count and sums per currency); and, when the account has saved its own companies, documents where the account was paid (`we_were_paid`) and documents of other companies (`not_ours`). A document of a supplier that is not the account's with no buyer printed (most shop receipts) is counted as spending, and counted apart as not known. With no company saved it leaves out neither and says so: spending cannot be told from income. `view='all'` counts every document the filters match.
  - **An invoice and its receipt count once.** In the spending view a `receipt` or `payment_confirmation` is left out when an `invoice`, `proforma_invoice` or `down_payment_invoice` that the request's filters ask for, dates aside, has the same supplier, total and currency and an issue date at most 7 days from it (an `invoice_receipt` is both in one document and never pairs). A receipt whose invoice the filters do not ask for (another payment method, type or spelling of the supplier's name) is counted. `meta.leftOut.probablePairs` has their count and the two documents of the first 20 pairs; `invoiceOutsidePeriod` there counts, and marks, the receipts left out for an invoice dated outside the dates asked for, which is in the totals of its own date and not in these; `moreNotChecked` with `notCheckedBecause` (`too_many_candidates`, `too_many_of_one_amount`) says when not every candidate was compared, and why. Documents pointed at with `documentIds` pair among themselves only. `pair_receipts=false` counts the receipts too.
  - **The reply says what it did.** `meta.view`; `meta.rulesApplied`: the view's rules the totals are by, of `direction`, `type` and `pairing`; `meta.ownCompaniesSaved` (`true`, `false`, or `null` when it could not be read); `meta.ownCompaniesMarking`, only when a company is saved: whether the documents saved before the list was saved are all marked by it yet (`done`, `in_progress`, `not_done`, or `null` when it could not be read); `meta.leftOut`, each document once: `weWerePaid`, `notOurs` (both absent when the direction rule was not applied), `notSpendingTypes`, `creditNotesAndRefunds` (`count`, `sums`), `probablePairs`, `withoutAmounts`; `meta.countedButUncertain`: documents that are in the totals and are not known to be spending (`unknownDirection`, `notYetMarked`, `ownCompanyTransfers`, present when the direction rule was applied), and `possiblySamePayment` (below); `meta.directionRuleSkipped`, only for a request with an `endUserId` filter (below); `meta.instruction`: what to tell the user, in the user's own language.
  - **Possibly one payment from two suppliers.** `meta.countedButUncertain.possiblySamePayment`, when there, names invoices (`invoice`, `proforma_invoice`, `down_payment_invoice`) and receipts (`receipt`, `payment_confirmation`) with the same total, currency and end user, issue dates at most 1 day apart, in no pair, from suppliers not known to be one (other names, a missing name, or other tax numbers, as a supplier's invoice and a payment company's confirmation of it have). **Both are counted** and no total changes. It has `count`, `withinDays` and `candidates`, the first 20, each with `invoiceDocumentId`, `receiptDocumentId`, `invoiceSupplierName`, `receiptSupplierName`, `totalAmount`, `currency`, `invoiceIssueDate` and `receiptIssueDate`; `moreNotChecked` with `notCheckedBecause` says when not every candidate was compared. Tell the user which documents they are and let the user decide whether they are one payment or two. Not looked for with `view: "all"`, with `pair_receipts=false`, or in totals of line items.
  - **One end user's documents.** A request with an `endUserId` filter is about one end user's documents, which the account's own companies say nothing about: the rule on directions is not applied to it. The totals count that end user's documents whichever way the money went, the type and pairing rules still apply, and `meta.directionRuleSkipped` is `"end_user_scope"`; `meta.ownCompaniesSaved` and `meta.ownCompaniesMarking` are then absent. Do not ask the user to save companies for this.
  - **Right after the companies are saved, a total may not be final.** Until `meta.ownCompaniesMarking` is `done` the totals follow the earlier list and may still count what the account was paid and documents of other companies: say so, and for `in_progress` ask again shortly. For `not_done`, saving the same list once more with `set_own_companies` starts the marking again: ask the user before you do.
  - **A `direction` filter** (`we_paid`, `we_were_paid`, `not_ours`, `unknown`) asks for one direction and replaces the view's own rule on directions: "what were we paid" is `direction: "we_were_paid"`. A `documentType` or `documentTypes` filter asks for those types and replaces the view's rule on types: asked for quotes, the totals are of the quotes.
  - **What a total covers.** Money comes back per currency and is never converted: unless you filter by one `currency`, the server adds currency to the grouping and says so in `meta.currencyGroupingAdded`. A sum covers only the documents that have that amount (a document that was only tagged has none); a count counts each document once and includes documents without amounts. When you ask for a sum, average, minimum or maximum of an amount, `meta.withoutAmounts` says how many documents lack at least one of the amounts you asked for and so are missing from a total, and `meta.withoutAmountsNote` says what to do about them. `meta.leftOut.withoutAmounts` has that `count` with `thisConnectionCanExtract` (how many of them this connection sent and can read the amounts of with `add_document_extractions`) and `priceToExtractCredits` (what `invoice_headers` on all of those is charged; while saving documents for search is on, each is also charged the price per saved document, which that price leaves out). Each is absent when it cannot be told, never 0: tell the user the price before you ask.
  - **Net and VAT.** For `invoice_headers`, `net_amount` is the amount before tax and `vat_amount` is the sum of the invoice's taxes on the sale (VAT, GST, sales, service and consumption taxes), not of withholding tax, customs, excise or purchase tax. Both are filled for documents saved for search since server version 2.2.0, and for an older document once it is saved again (`index_document`).
  - **Grouping.** `group_by` takes `buyer_tax_id` beside `buyer_name`: for spend per company the account buys as, group by `buyer_tax_id` when documents carry it. Grouped by `vendor_name`, documents with the same supplier tax number are one row, under the name on the most recent of them, and `meta.vendorNamesMerged` says how many other spellings were merged in; two suppliers that share a name and have different tax numbers are two rows of one name (add `vendor_tax_id` to the grouping). A merged row is the total of every spelling of one supplier and carries no tax number, and no one filter gives exactly its documents: `vendorName` with the row's name finds the documents printed with that spelling alone; `vendorTaxId` (each number as written: add `vendor_tax_id` to the grouping to see them) misses the row's documents that print no tax number; `vendorNames` with every spelling also finds another supplier's documents printed with one of those names. Copies of one invoice count once (`meta.duplicatesIgnored`).
- **`index_document`** — Save one document for search by hand, for a document that was processed while saving was off. Every extraction saved for the first time is charged the price per saved document: ask the user before calling it. It saves nothing while saving is off or the plan has no search.

**Account**

- **`get_account_status`** — Read what the account has: its kind (free, trial, plan or contract) and plan name, when the trial or billing period ends, the credits left, the tags left this month, whether saving documents for search is on, the price per saved document, the account's own companies (`own_companies`) and, when none is saved, names to ask the user about (`suggested_companies`: the company of the account's profile and the buyers its saved documents name most often; each is a guess), and the account's `search` object. Changes nothing and is not charged. Read it before a large batch, when a reply says the account does not have enough credits, and before the first spending total.
- **`start_trial`** — `start_trial(user_agreed)`. Start the account's free trial. Call it ONLY after the user clearly said yes in this conversation; without `user_agreed=true` nothing is started. Once per account, cannot be undone, no payment card. When the trial includes search it also turns on saving documents for search for the whole account.
- **`set_search_saving`** — `set_search_saving(enabled, user_answered)`. Turn saving documents for search on or off for the whole account. Call it ONLY after the user clearly answered in this conversation: `enabled=true` on a clear yes, `enabled=false` on a clear no (so the account is not asked again), both with `user_answered=true`. If the answer is unclear, call nothing. On an account without search and on a contract account it changes nothing.
- **`set_own_companies`** — `set_own_companies(companies, user_agreed)`. Save which companies are the account's own: the companies the user buys and sells as. Call it ONLY after the user clearly said which companies are theirs in this conversation; without `user_agreed=true` nothing is saved. `companies` is the whole list and replaces the saved one: each company has a `name` and, when it has one, its tax or VAT number as `tax_id`; an empty list removes every company; at most 20. Every saved document is then marked with the way its money went, and the spending totals of `aggregate_documents` leave out what the account was paid and other companies' documents. Documents saved earlier are marked again in the background: `earlier_documents` in the reply says whether that was started (`being_marked_again`), could not be started (`not_queued`: the list is saved all the same, and saving it once more starts it) or was not needed (`not_changed`). It changes no plan and is not charged. The list can be changed 10 times an hour per account; past that nothing is saved and the refusal (`OWN_COMPANIES_CHANGED_TOO_OFTEN`) says how many seconds to wait.

`start_trial` and `set_search_saving` change the account. The `search` object and the refusals give the question to ask and the ready call. When a connected app or an API key makes the change, the account owner is told by email. They are not listed for, and refuse, a connection that may not change the account: today a connected app that signs in from ChatGPT. There the account owner makes these changes in the Gemina console.

`set_own_companies` changes no plan and costs nothing, so every connection is listed it, a ChatGPT connection too, and the account owner is sent no email. It is still the user who knows which companies are theirs: ask first, and with no user present change nothing and report the question.

**Prompts**

- **`explain_filename_patterns`** — The six filename patterns FileTag returns and how to choose between them.
- **`explain_upload_flow`** — The three-step upload flow: `files_create_upload` → PUT → `tag_file` or `extract_document`.

### The `search` object

Replies of `tag_file`, `tag_url`, `get_filetag_result`, `extract_document`, `extract_url`, `get_extraction_result` and `add_document_extractions` carry a `search` object (a reply whose `status` is failed or empty has none); so do the replies of `get_account_status`, `start_trial` and `set_search_saving`.

- `saved` — `true`, `false`, or `null` when it is not known.
- `reason` — one of `saved` (the account's documents are being saved), `plan_has_no_search` (the account's plan does not include search), `plan_paused` (the plan is paused, usually because a payment failed: nothing is saved), `saving_is_off`, `user_declined` (the account chose not to save: do not ask again), `type_not_saved` (plain `ocr` text is never saved), `no_credits` (not enough credits to save more; `saved` is null), `unknown` (it could not be read; `saved` is null).
- `instruction` — when there is something to do: what to ask or tell the user, in the user's own language, once per conversation.
- `facts` — what to tell the user first.
- `after_yes` / `after_no` — the calls to make on the user's clear yes or clear no. If the answer is unclear, call nothing.
- `has_amounts` / `note` / `amounts_tool` — on the reply of a document that was only tagged: `has_amounts` is false and, where the account can extract, `amounts_tool` is the ready call that extracts `invoice_headers` from that document (charged).

It is the account's state at the time of the reply, not a record that the document in the reply was saved. A connection that may not change the account gets the plain statement, without `facts`, `after_yes` or `after_no`.

### One file, one document: `this_document`

A finished reply of `extract_document`, `extract_url`, `get_extraction_result` and `add_document_extractions` has a `this_document` object: the `document_id` the file is stored under, and a `note` with what to call for more from it (`tag_document`, `add_document_extractions`).

### Recurring jobs: `external_id`

`external_id` (on `tag_file`, `tag_url`, `extract_document`, `extract_url`; at most 100 characters) is your own stable reference for a file — for mail, the message id plus the attachment name. For 30 days after a file is sent under a reference (a server setting; 30 by default), on this connection (one API key, or one connected app's sign-in):

- the same file sent the same way under that reference (tagged again, or sent for the same extraction types) returns the earlier result, not processed and not charged again;
- anything else under it (a different file, other extraction types, a tag under a reference that was used to extract) is refused with `CONFLICT_ERROR`. A document with that reference is already in Gemina: do not send it again, find it with `list_extractions` (filter `external_id`). When it is the same file, the refusal has its `document_id` and, where there is one to make, the ready call in `next_tool_call`.

Tagging and extraction share the references: to extract a file that was tagged, use `add_document_extractions` on its document id; to tag a file that was extracted, use `tag_document` on it. Only `extract_document` takes `allow_duplicate=true` (process and charge again). An earlier send that failed on Gemina's side does not count. Left out, nothing guards: every call is processed as new (except `tag_url`, see above).

## 4. Client-specific install snippets

Each client has two forms. **OAuth (default):** no header — the client discovers Gemina's authorization server from the MCP URL and prompts the user to sign in. **API key (headless):** the `X-API-Key` header variant; replace `<paste-your-key-here>` with the actual API key. `Authorization: Bearer <key>` works equivalently if the client prefers bearer tokens. Most clients need nothing beyond the URL. Three need an explicit second step (Codex CLI, OpenClaw and Hermes-Agent — see their sections), and Cline has no documented OAuth path for remote servers as of 2026-08-27.

### Claude Desktop / claude.ai

**OAuth (default):** claude.ai and Claude Desktop use the same Connectors flow — no config file, no `mcp-remote`, no API key. Gemina creates a key for the app when the user approves it.

```text
URL: https://api.gemina.co/api/v1/mcp/

1. Customize → Connectors
2. Add → Add custom connector
3. Paste the URL
4. Sign in
```

Sign in with the Gemina account when prompted and approve the consent page. Tools appear in new chats immediately.

**API key (fallback):** Claude Desktop's `claude_desktop_config.json` does not support remote HTTP MCP servers directly — the file schema is stdio-only — and the Connectors UI cannot supply an `X-API-Key` header. To use a specific API key, go through the `mcp-remote` stdio bridge.

**Prerequisites**

- Node.js 18+ (on PATH, or use the absolute path to `npx` in the `command` field).
- In Claude Desktop, **Settings → Capabilities**, enable: *Code execution and file creation* → *Allow network egress* → *Domain allowlist: All domains* (or add `storage.googleapis.com` explicitly, where signed enriched-file URLs live). Without egress, tag results return correctly but Claude can't download the enriched-file URL — error: "Host not in allowlist". Capability changes only apply to new chats.

**Config**

File: `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS) or `%APPDATA%\Claude\claude_desktop_config.json` (Windows). In Claude Desktop, **Settings → Developer → Edit Config** opens it.

```json
{
  "mcpServers": {
    "gemina": {
      "command": "npx",
      "args": [
        "-y",
        "mcp-remote",
        "https://api.gemina.co/api/v1/mcp/",
        "--header",
        "X-API-Key:${GEMINA_API_KEY}"
      ],
      "env": {
        "GEMINA_API_KEY": "<paste-your-key-here>"
      }
    }
  }
}
```

**Notes**

- No space after `X-API-Key:` in the `--header` arg — `npx` shell-split workaround.
- Env-var indirection keeps the literal API key out of `args` (where it would otherwise show in process listings).
- Windows + `spawn npx ENOENT`: replace `"command": "npx"` with the absolute path from `where npx` (forward slashes work in JSON, e.g. `"C:/Program Files/nodejs/npx.cmd"`).

### Claude Code

**OAuth (default):** register, then run `/mcp` and sign in — Claude Code opens the Gemina sign-in in the browser.

```bash
claude mcp add --transport http gemina https://api.gemina.co/api/v1/mcp/
# then run /mcp and sign in
```

In Claude Code: `/mcp` → select **gemina** → **Authenticate** → browser sign-in → approve consent.

**API key (headless):**

```bash
claude mcp add --transport http gemina https://api.gemina.co/api/v1/mcp/ \
  --header "X-API-Key: <paste-your-key-here>"
```

### Cursor

File: `~/.cursor/mcp.json`. Cursor accepts remote Streamable HTTP servers directly.

**OAuth (default):**

```json
{
  "mcpServers": {
    "gemina": {
      "url": "https://api.gemina.co/api/v1/mcp/"
    }
  }
}
```

**API key (headless):**

```json
{
  "mcpServers": {
    "gemina": {
      "url": "https://api.gemina.co/api/v1/mcp/",
      "headers": {
        "X-API-Key": "<paste-your-key-here>"
      }
    }
  }
}
```

### VS Code

File: `.vscode/mcp.json` per workspace.

**OAuth (default):**

```json
{
  "servers": {
    "gemina": {
      "type": "http",
      "url": "https://api.gemina.co/api/v1/mcp/"
    }
  }
}
```

**API key (headless):**

```json
{
  "servers": {
    "gemina": {
      "type": "http",
      "url": "https://api.gemina.co/api/v1/mcp/",
      "headers": {
        "X-API-Key": "<paste-your-key-here>"
      }
    }
  }
}
```

### Cline

In Cline's MCP settings (gear icon → MCP Servers → Edit Config). The `type` field is required for Cline to recognize a remote Streamable HTTP server; omitting it falls back to the legacy `sse` transport.

**Cline is API-key only.** As of 2026-08-27 Cline has no documented OAuth path for remote MCP servers — its MCP docs never mention OAuth, and the one release note that does (v4.1.7) names the legacy SSE transport, not `streamableHttp`.

**API key (headless):**

```json
{
  "mcpServers": {
    "gemina": {
      "type": "streamableHttp",
      "url": "https://api.gemina.co/api/v1/mcp/",
      "headers": {
        "X-API-Key": "<paste-your-key-here>"
      }
    }
  }
}
```

### Codex CLI

**OAuth (default):**

```bash
codex mcp add gemina --url https://api.gemina.co/api/v1/mcp/
codex mcp login gemina
```

`codex mcp add` detects OAuth on the URL and usually starts the browser sign-in by itself; `codex mcp login` is the documented guarantee. Do **not** paste a bare `[mcp_servers.gemina]` block for OAuth — Codex will connect to the server *unauthenticated* and every tool call fails. Verified against codex-cli 0.150.1 on 2026-08-27.

For the API-key lane, append to `~/.codex/config.toml`:

**API key (headless):**

```toml
[mcp_servers.gemina]
url = "https://api.gemina.co/api/v1/mcp/"
http_headers = { "X-API-Key" = "<paste-your-key-here>" }
```

### Windsurf

File: `~/.codeium/windsurf/mcp_config.json`. Note: the field is `serverUrl`, not `url`.

**OAuth (default):**

```json
{
  "mcpServers": {
    "gemina": {
      "serverUrl": "https://api.gemina.co/api/v1/mcp/"
    }
  }
}
```

**API key (headless):**

```json
{
  "mcpServers": {
    "gemina": {
      "serverUrl": "https://api.gemina.co/api/v1/mcp/",
      "headers": {
        "X-API-Key": "<paste-your-key-here>"
      }
    }
  }
}
```

### OpenClaw

**OAuth (default):**

```bash
openclaw mcp set gemina '{"url":"https://api.gemina.co/api/v1/mcp/","transport":"streamable-http","auth":"oauth"}'
openclaw mcp login gemina
```

Both lines are required. `mcp set` stores the server with `auth: "oauth"`; `mcp login` runs the flow — OpenClaw does not start OAuth off a 401 on its own. Headless: `openclaw mcp login gemina --code <code>`. Check with `openclaw mcp doctor gemina --probe`.

**API key (headless):**

```bash
openclaw mcp set gemina '{"url":"https://api.gemina.co/api/v1/mcp/","transport":"streamable-http","headers":{"X-API-Key":"<paste-your-key-here>"}}'
```

### Hermes-Agent

Append under `mcp_servers` in `~/.hermes/config.yaml`:

**OAuth (default):**

```yaml
mcp_servers:
  gemina:
    url: "https://api.gemina.co/api/v1/mcp/"
    auth: oauth
```

Then run `hermes mcp login gemina` from a **fresh** terminal, not inside a live session — the in-session config reload times out at 30s, too short for a browser sign-in. The `auth: oauth` line is what turns OAuth on; Hermes never infers it from a 401.

**API key (headless):**

```yaml
mcp_servers:
  gemina:
    url: "https://api.gemina.co/api/v1/mcp/"
    headers:
      X-API-Key: "<paste-your-key-here>"
```

### Grok

xAI's coding agent. Install with `curl -fsSL https://x.ai/cli/install.sh | bash`. OAuth triggers a browser flow on first use; tokens cache in `~/.grok/mcp_credentials.json`. On grok.com instead: **Connectors → New Connector → Custom**, paste the URL.

**OAuth (default):**

```bash
grok mcp add --transport http gemina https://api.gemina.co/api/v1/mcp/
```

**API key (headless):**

```bash
grok mcp add --transport http gemina https://api.gemina.co/api/v1/mcp/ \
  --header "X-API-Key: <paste-your-key-here>"
```

### Gemini CLI

Google's terminal agent. Add `-s user` to install Gemina for every project. Nothing to configure for OAuth — the default `dynamic_discovery` provider registers itself off the 401 and opens your browser; tokens cache in `~/.gemini/mcp-oauth-tokens.json`. Re-run the sign-in with `/mcp auth gemina`.

**OAuth (default):**

```bash
gemini mcp add --transport http gemina https://api.gemina.co/api/v1/mcp/
```

**API key (headless):**

```bash
gemini mcp add --transport http \
  --header "X-API-Key: <paste-your-key-here>" \
  gemina https://api.gemina.co/api/v1/mcp/
```

### n8n

Workflow automation, cloud or self-hosted. Use the **MCP Client Tool** node under an AI Agent, or **MCP Client** for a plain workflow step. For OAuth, create an *MCP OAuth2 API* credential and leave Dynamic Client Registration on with Resource URL empty — n8n registers itself with Gemina. Needs MCP Client Tool node v1.2 or later.

**OAuth (default):**

```text
URL: https://api.gemina.co/api/v1/mcp/

1. Add the MCP Client Tool node (under an AI Agent), or MCP Client for a plain step
2. MCP Endpoint URL: paste the URL above
3. Server Transport: HTTP Streamable
4. Authentication: MCP OAuth2
5. Credentials -> create an "MCP OAuth2 API" credential; leave Dynamic Client
   Registration on and Resource URL empty
6. Click sign in, approve Gemina in the browser, then set Tools to Include
```

**API key (headless):**

```text
URL: https://api.gemina.co/api/v1/mcp/

1. Add the MCP Client Tool node (under an AI Agent), or MCP Client for a plain step
2. MCP Endpoint URL: paste the URL above
3. Server Transport: HTTP Streamable
4. Authentication: Header Auth -> Name: X-API-Key, Value: <paste-your-key-here>
5. Set Tools to Include (All, or a subset)
```

### Copilot Studio

Microsoft's agent builder — a browser wizard, no config file. *Dynamic discovery* is the right lane: Gemina publishes DCR and the discovery documents, so no client ID, secret or endpoint URL has to be typed. Copilot Studio supports the Streamable transport only. MCP access flows through Power Platform connectors, so tenant DLP policies apply.

**OAuth (default):**

```text
URL: https://api.gemina.co/api/v1/mcp/

1. In your agent: Tools -> Add a tool -> New tool -> Model Context Protocol
2. Server name: Gemina
3. Server URL: paste the URL above
4. Authentication: OAuth 2.0 -> Type: Dynamic discovery
5. Create -> Create a new connection -> Add to agent
```

**API key (headless):**

```text
URL: https://api.gemina.co/api/v1/mcp/

1. In your agent: Tools -> Add a tool -> New tool -> Model Context Protocol
2. Server name: Gemina
3. Server URL: paste the URL above
4. Authentication: API key -> Type: Header -> Name: X-API-Key
5. Create -> Create a new connection (paste <paste-your-key-here>) -> Add to agent
```

### Zapier

Connects Gemina's tools to 8,000+ apps through the **MCP Client** app (Beta). A connection form, not a config file.

> **Bearer only.** Zapier has no custom-header field, so the key goes in the *Bearer Token* box — Gemina accepts it as `Authorization: Bearer`. There is no `X-API-Key` lane here.

**OAuth (default):**

```text
URL: https://api.gemina.co/api/v1/mcp/

1. Apps -> + Add connection -> MCP Client -> Add connection
2. Server URL: paste the URL above
3. Transport: Streamable HTTP
4. OAuth: Yes (leave Bearer Token blank)
5. Continue, then sign in to Gemina in the tab that opens
```

**API key (headless):**

```text
URL: https://api.gemina.co/api/v1/mcp/

1. Apps -> + Add connection -> MCP Client -> Add connection
2. Server URL: paste the URL above
3. Transport: Streamable HTTP
4. OAuth: No
5. Bearer Token: <paste-your-key-here>
```

### Muse

Meta's personal AI agent. You ask Muse in chat to create a Custom Connector, as Meta's help page "How Muse works with Connectors" (https://www.meta.com/help/artificial-intelligence/1687253048996149/) describes. Meta does not review Custom Connectors.

**OAuth (default):**

```text
URL: https://api.gemina.co/api/v1/mcp/

1. Ask Muse: "Create a Custom Connector for Gemina. Its MCP server is at https://api.gemina.co/api/v1/mcp/. It uses Streamable HTTP and OAuth sign-in."
2. Sign in to Gemina when Muse asks you to.
3. Ask Muse to list the Gemina tools it can use.
4. Ask Muse to use Gemina for your first task.
```

**API key:**

```text
URL: https://api.gemina.co/api/v1/mcp/

1. Ask Muse: "Create a Custom Connector for Gemina. Its MCP server is at https://api.gemina.co/api/v1/mcp/. It uses Streamable HTTP and an API key in the X-API-Key header."
2. Give the key only when Muse asks for it for its Secure Credentials Store, never in ordinary chat.
3. Ask Muse to list the Gemina tools it can use.
4. Ask Muse to use Gemina for your first task.
```

### ChatGPT

Add Gemina as a custom MCP app in ChatGPT on the web. Needs Developer mode and a Pro, Plus, Business, Enterprise or Edu account.

> **OAuth only.** ChatGPT cannot send a custom header or an API key to a remote MCP server, so there is no headless lane here — sign in instead, or use Codex CLI if you need a specific key.
>
> **No account changes from ChatGPT.** A ChatGPT connection is not offered `start_trial` or `set_search_saving`, and is not offered a trial, a plan or a price: the account owner makes those changes in the Gemina console (https://console.gemina.co).

**Setup steps:**

```text
URL: https://api.gemina.co/api/v1/mcp/

1. Settings -> Security and login -> turn on Developer mode
2. Go to chatgpt.com/plugins and select +
3. Name it "Gemina" and paste the URL above under Connection
4. Create, then sign in to Gemina when ChatGPT prompts
```

### OpenAI Responses API

For embedding Gemina in your own product: one tool entry turns the whole Gemina surface into an OpenAI-side capability.

> **API key only.** This is a server-side lane with no browser, so there is no OAuth sign-in to run — the API forwards a credential you already hold.

**API key:**

```bash
curl https://api.openai.com/v1/responses \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $OPENAI_API_KEY" \
  -d '{
    "model": "gpt-5.6",
    "input": "Extract the totals from the invoice I uploaded.",
    "tools": [{
      "type": "mcp",
      "server_label": "gemina",
      "server_url": "https://api.gemina.co/api/v1/mcp/",
      "headers": { "X-API-Key": "<paste-your-key-here>" },
      "require_approval": "never"
    }]
  }'
```

### MCP Inspector (debugging)

Inspector v2 takes the server on the command line — the v1 "Auth Settings → Quick OAuth Flow" UI no longer exists. Needs Node 22.19+.

**OAuth:**

```bash
npx @modelcontextprotocol/inspector \
  --server-url https://api.gemina.co/api/v1/mcp/ \
  --transport http

# Open the printed URL (it carries a one-time session token), then click Connect.
# Gemina answers 401, the Inspector discovers the authorization server,
# registers itself and opens your browser to sign in.
```

**API key:**

```bash
npx @modelcontextprotocol/inspector \
  --server-url https://api.gemina.co/api/v1/mcp/ \
  --transport http \
  --header "X-API-Key: <paste-your-key-here>"
```

## 5. Verify the install

Smoke-test the endpoint directly with curl. curl has no browser to sign in with, so this uses an API key — a valid response confirms the key, the network path, and the MCP server are all working. (OAuth clients discover the authorization server at `https://api.gemina.co/.well-known/oauth-authorization-server/api/v1/mcp`.)

```bash
curl -X POST https://api.gemina.co/api/v1/mcp/ \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "X-API-Key: <paste-your-key-here>" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"curl","version":"1"}}}'
```

Then, from your agent, try the end-to-end flow:

```python
# 1. Reserve an upload slot
slot = mcp.call("files_create_upload", filename="invoice.pdf",
                mime_type="application/pdf", size_bytes=len(file_bytes))

# 2. PUT the file to the signed URL, echoing the returned headers
http_put(slot["upload"]["url"], file_bytes, headers=slot["upload"]["headers"])

# 3. Tag it (the slot's reply also carries this call, ready to make)
result = mcp.call("tag_file", file_id=slot["fileId"], external_id="your-own-reference")
# → descriptive properties, six filename patterns, enriched-file URL, a `search` object

# Or, if the file is already at a public HTTPS URL:
result = mcp.call("tag_url", url="https://example.com/invoice.pdf")

# 4. For questions about money, add the amounts to the same document (charged)
mcp.call("add_document_extractions", document_id=result["documentId"],
         extraction_types=["invoice_headers"])
```

A successful `tag_file` call returns this JSON (abridged):

```json
{
  "documentId": "…",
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
  "filenamePatterns": {
    "dateFirst": "2026-02-15_invoice_12345.pdf",
    "typeFirst": "invoice_12345_2026-02-15.pdf",
    "vendorFirst": "Acme-Corp_invoice_2026-02-15.pdf",
    "dateFirstFull": "2026-02-15_Acme-Corp_invoice_12345.pdf",
    "typeFirstFull": "invoice_Acme-Corp_12345_2026-02-15.pdf",
    "vendorFirstFull": "Acme-Corp_invoice_12345_2026-02-15.pdf"
  },
  "enrichedFileUrl": "https://storage.googleapis.com/…",
  "enrichedFileExpiresAt": "2026-02-15T12:15:00Z",
  "search": {
    "saved": true,
    "reason": "saved",
    "has_amounts": false,
    "note": "…",
    "amounts_tool": {
      "tool": "add_document_extractions",
      "arguments": { "document_id": "…", "extraction_types": ["invoice_headers"] }
    }
  }
}
```

## 6. REST alternative

If your client doesn't speak MCP, tagging is available via REST. One call; the response is the same tag result, without the `search` object, which only MCP replies carry:

```bash
curl -X POST https://api.gemina.co/api/v1/filetag \
  -H "X-API-Key: <paste-your-key-here>" \
  -F "file=@invoice.pdf"
```

The same API key works for both MCP and REST.

## 7. Privacy & retention

- Documents are deleted when your retention period ends. You set it in Settings, up to your plan's limit; some plans have no limit. The free FileTag tier has a fixed period. An account that signs up to connect an AI app starts with the longest period its plan allows, and a longer plan extends it, for earlier documents too, until you choose one.
- Documents are never used to train AI models — Gemina's or anyone else's.
- AES-256 at rest, TLS 1.3 in transit.
- GDPR & CCPA compliant. Configurable data residency on paid plans.

## 8. Troubleshooting

- **401 / auth errors (API key)** — Confirm the key is pasted without quotes inside the value, and that the header name is exactly `X-API-Key` (case-insensitive) or `Authorization: Bearer <key>`.
- **OAuth: "Dynamic Client Registration rejected" / registration failed** — Make sure the URL ends with the trailing slash (`/api/v1/mcp/`) and update the client to a version that supports MCP OAuth (DCR or CIMD).
- **OAuth: token expired / calls start failing with 401 after a while** — Access tokens last 1 hour and refresh tokens 30 days; if the refresh lapsed, re-authenticate (Claude Code: `/mcp` → gemina → Authenticate; other clients: reconnect the server).
- **OAuth: key revoked** — If the app's key was revoked under Console → API Keys → Connected apps, reconnect the server from the app to get a new one.
- **OAuth: consent page says the request expired** — Start the sign-in again from the app (not by reloading the consent page).
- **Client can't connect to MCP** — Verify your client supports **Streamable HTTP** transport (not stdio). The endpoint URL must end with a trailing slash: `/api/v1/mcp/`.
- **Out of tags** — The monthly tag allowance is renewed every month; `get_account_status` shows the tags left and when they are renewed. Upgrade at https://www.gemina.co/pricing or wait for the renewal.
- **File too large / unsupported type** — Limit is 50 MB. Supported: PDF, PNG, JPEG, GIF, WebP, HEIC, AVIF.

## 9. Get help

- Email: info@gemina.co
- Docs: https://www.gemina.co/docs/mcp
- Console (manage API keys, connected apps, billing, usage): https://console.gemina.co
