# Changelog

All notable changes to this repository — and to the Gemina MCP server's public contract — will be documented here. We follow [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) format and [Semantic Versioning](https://semver.org/spec/v2.0.0.html) for the server's response shape.

## [2.4.0] - 2026-12-30

Server contract 2.4.0 (`serverInfo.version`), live.

### Added
- **Four template tools.** `list_templates()` reads the account's templates. `suggest_template(document_id)` reads one stored document and proposes a name, fields and tables; it saves nothing, is not charged, and an account has 20 suggestions a day (past that: `TEMPLATE_SUGGESTIONS_USED_UP` with `retry_after_seconds`). `create_template` and `update_template` save only with `user_agreed=true`, after the user agreed to the fields; `update_template` also takes the `version` the template had when it was read, and saves nothing when it was changed since. No tool deletes a template.
- **A `date` field type in templates**, saved as `YYYY-MM-DD` when the document makes the day clear. Anything else is kept as printed: a text that is no date, a period, a date that can be two days (03/04/2026).
- **`query_documents` filters and sorts by any saved field**: `field_filters` (`eq`, `neq`, `in`, `contains`, `gt`, `gte`, `lt`, `lte`, `exists`, `missing`) and `sort_by` with `sort_order`. `meta.sortFieldMissing` says, on the first page, when no document found has the field asked to sort by, and `meta.filterFieldsMissing` names filtered fields that no saved document has. Sorting is for structured mode.
- **`aggregate_documents` totals a custom template's numbers**: a metric's `field` can be the name of a number field of a template (`structuredField` when that is also the name of a built-in metric, as `totalAmount` or `lineTotal`), with a `documentType` filter. Always of view `all`, per currency (the template's field named `currency`), not in one call with the invoice amounts or the line items. `meta.withoutFields` says how many of the documents counted have no number in the field; a name none of them has is refused.
- **Accounts that sign up to connect an AI app** start with their documents kept for the longest period the plan allows and saving for search turned on; the saving itself needs a plan with search, and credits. The first replies to a document that is being saved ask the agent to say so once (`search.instruction`). Other accounts are not changed.

### Changed
- `server.json`: `version` 2.3.0 → 2.4.0.

## [2.3.0] - 2026-12-27

Server contract 2.3.0 (`serverInfo.version`), live.

### Added
- **`tag_document(document_id)`**: tags a document Gemina already stores, with no second upload, and returns what `tag_file` returns. It uses the monthly tag allowance once; a document that already has a tag returns it, and nothing is used.
- **`this_document` on finished extraction replies** (`extract_document`, `extract_url`, `get_extraction_result`, `add_document_extractions`): the `document_id` the file is stored under and a `note` with what to call for more from it.
- **The refusal of a file already sent under an `external_id` names the stored document** (`document_id`) and, where there is one to make, the call in `next_tool_call` (`tag_document` or `add_document_extractions`).
- **A sixth rule in the server's instructions**: send a file once.

### Changed
- **Totals count copies of one file once** (`aggregate_documents`), also when the document prints no supplier tax number. Before, only the same supplier tax number, invoice number and date told a copy. Of the copies, the newest that has amounts is counted. Two documents that only look alike are never merged.
- `server.json`: `version` 2.2.0 → 2.3.0.

## [2.2.0] - 2026-12-25

Server contract 2.2.0 (`serverInfo.version`).

### Added
- **Three account tools.** `get_account_status()` reads what the account has — its kind and plan, the credits left, the tags left this month, whether it is saving documents for search and the price per saved document — and changes nothing. `start_trial(user_agreed)` starts the account's free trial (once per account, no payment card; when the trial includes search it also turns on saving documents for search). `set_search_saving(enabled, user_answered)` turns saving documents for search on or off for the whole account, and records a clear no so the account is not asked again. The last two change the account: an agent calls them only after the user's clear answer in the conversation, each refuses a call that does not say the user answered, and the account owner is told by email when a connected app or an API key makes the change. They are not listed for, and refuse, a connected app that signs in from ChatGPT (a server setting names the hosts); there the account owner makes these changes in the Gemina console.
- **A `search` object on every reply to a document** (`tag_file`, `tag_url`, `get_filetag_result`, `extract_document`, `extract_url`, `get_extraction_result`, `add_document_extractions`; not on a reply whose status is failed or empty), and on the replies of the three account tools. It says whether the account's documents are being saved for search (`saved`), why not (`reason`: `saved`, `plan_has_no_search`, `saving_is_off`, `user_declined`, `type_not_saved`, `no_credits`, `unknown`), and what to do: `instruction`, the `facts` to tell the user first, and the ready calls for the user's clear yes or no (`after_yes`, `after_no`). On the reply of a document that was only tagged it also has `has_amounts: false` and, where the account can extract, `amounts_tool`: the ready call that extracts `invoice_headers` from that document. It is the account's state at the time of the reply, not a record that the document was saved.
- **`aggregate_documents` says how many matching documents have no amounts.** When a sum, average, minimum or maximum of an amount is asked for, `meta.withoutAmounts` counts the matching documents that are in no total (most were only tagged), and `meta.withoutAmountsNote` says what to do about them.
- `README.md` and `llms-install.md` describe the `search` object and the `external_id` duplicate guard, and list the Account group.
- **A fourth account tool: `set_own_companies(companies, user_agreed)`.** It saves which companies are the account's own: `companies` is the whole list (`[{"name", "tax_id"}]`, `tax_id` optional, at most 20) and replaces the saved one; an empty list removes every company. An agent calls it only after the user clearly said which companies are theirs, and a call without `user_agreed=true` saves nothing. It changes no plan and is not charged, so, unlike `start_trial` and `set_search_saving`, it is listed for every connection (a ChatGPT connection too) and the account owner is sent no email. The reply says whether the list changed (`changed`) and what became of the documents saved earlier (`earlier_documents`: `being_marked_again`, `not_queued` or `not_changed`). The list can be changed 10 times an hour per account; past that nothing is saved and the refusal is `OWN_COMPANIES_CHANGED_TOO_OFTEN` with `retry_after_seconds`. It returns no `search` object.
- **`get_account_status` returns the account's own companies** (`own_companies`) and, while none is saved, `suggested_companies`: the company of the account's profile and the buyers the account's saved documents name most often, each a guess to ask the user about.
- **Every saved document has a `direction`**: `we_paid`, `we_were_paid`, `not_ours` or `unknown`, by comparing its supplier and its buyer with the account's own companies (the same tax number, or the same name whatever the tax numbers; nothing is guessed). It is `unknown` for every document until the account saves a company. Each `query_documents` hit carries it, and `query_documents` and `aggregate_documents` take a `direction` filter.
- **`aggregate_documents` has a `view`: `spending` (the default) or `all`.** The spending view leaves out documents that are not a payment (quotes, purchase orders, order confirmations, delivery notes, account statements, remittance advices); credit notes and refunds, which are not subtracted and are reported with their own count and sums per currency; and, once the account saved a company of its own, documents where the account was paid and other companies' documents. A document whose direction cannot be told is still counted. The reply's `meta` says what was done: `view`, `rulesApplied`, `ownCompaniesSaved`, `ownCompaniesMarking`, `leftOut` (`weWerePaid`, `notOurs`, `notSpendingTypes`, `creditNotesAndRefunds`, `probablePairs`, `withoutAmounts`), `countedButUncertain` (`unknownDirection`, `notYetMarked`, `ownCompanyTransfers`) and `instruction`. `view: "all"` counts every document the filters match, as before.
- **An invoice and its receipt are counted once** in the spending view: a receipt is left out when an invoice that the request's filters ask for, dates aside, has the same supplier, total and currency and an issue date at most 7 days from it; a receipt whose invoice the filters do not ask for is counted. `meta.leftOut.probablePairs` has their count and the two documents of the first 20 pairs; `invoiceOutsidePeriod` counts, and marks, the receipts left out for an invoice dated outside the dates asked for, which is not in these totals; `moreNotChecked` with `notCheckedBecause` (`too_many_candidates`, `too_many_of_one_amount`) says when not every candidate was compared; documents pointed at with `documentIds` pair among themselves only. New parameter `pair_receipts` (default `true`); `false` counts both.
- **What it costs to fill in documents with no amounts.** `meta.leftOut.withoutAmounts` is an object: `count` (the same number as `meta.withoutAmounts`, which stays), `thisConnectionCanExtract` (how many of them this connection sent and can run `add_document_extractions` on) and `priceToExtractCredits` (what `invoice_headers` on all of those is charged; it leaves out the price per saved document). Each is absent when it cannot be told, never 0; the price is not given to a contract account or to a ChatGPT connection.
- **Net and VAT totals of invoice headers.** For `invoice_headers`, `net_amount` is the amount before tax and `vat_amount` is the sum of the invoice's taxes on the sale (VAT, GST, sales, service and consumption taxes; not withholding tax, customs, excise or purchase tax). Until now such a document had a `total_amount` only, so a sum of either left it out. Both are filled for documents saved for search since this version, and for an older document once it is saved again (`index_document`); `meta.withoutAmounts` of a net or VAT total counts the documents that lack the amount.
- **The buyer's tax number**: filter `buyerTaxId` on `query_documents` and `aggregate_documents`, and grouping `buyer_tax_id` on `aggregate_documents`.
- **`search.reason` can be `plan_paused`**: the account's paid plan is paused, usually because a payment failed, and nothing is saved.
- **A fifth rule in the server's instructions**: before the first spending total the agent reads `get_account_status`, and with no `own_companies` it asks the user which `suggested_companies` are theirs, or, when none is suggested, for each company's name and tax number, and saves them with `set_own_companies`. `llms-install.md` lists the five rules.
- **A spending total says when it is not final yet: `meta.ownCompaniesMarking`** (`done`, `in_progress`, `not_done`, or `null` when it could not be read; present when a company is saved). After the list of companies is saved, the documents saved earlier are marked by it in the background; until that is `done` the totals follow the earlier list and may still count what the account was paid and other companies' documents, and `meta.instruction` tells the agent to say so.
- **`meta.rulesApplied`** names the view's rules the totals are by, of `direction`, `type` and `pairing`. A filter of the request stands in for the view's rule on the same thing: a `direction` filter replaces the rule on directions, and a `documentType` or `documentTypes` filter replaces the rule on types (asked for the quotes, the spending view answers with the quotes).
- **`top_k` of `query_documents` is the most documents a search returns**, nearest first, not a promise of that many: fewer come back when fewer match.
- **A merged supplier row cannot be reproduced by one filter**, and the description of `aggregate_documents` says so: `vendorName` finds one spelling alone, `vendorTaxId` misses the row's documents that print no tax number, and `vendorNames` with every spelling also finds another supplier's documents printed with one of those names.
- `README.md` and `llms-install.md` have setup steps for **Muse**, Meta's personal AI agent: the user asks Muse in chat to create a Custom Connector for Gemina.
- `README.md`, `llms-install.md`, `glama.json` and `docs/outreach/*` list `set_own_companies` and describe the spending view, what it leaves out and how the reply says so.

### Changed
- **`external_id` is described as the duplicate guard for recurring jobs** on `tag_file`, `tag_url`, `extract_document` and `extract_url` (the guard itself is not new). For 30 days (a server setting; 30 by default), under one API key or one connected app's sign-in, the same file sent the same way under the same reference returns the earlier result and is not charged again; anything else under it is refused with `CONFLICT_ERROR`, whose message now tells an agent that the document is already in Gemina and how to find it (`list_extractions`, filter `external_id`). Limit: 100 characters. For mail, use the message id plus the attachment name.
- **One vocabulary.** "Saved for search" / "saving documents for search" (the console calls the setting "Document indexing"), "a plan that includes search", "account", "this connection". The server's instructions and tool descriptions use it, and so does this repo: "indexed collection", "Document Intelligence plan" and "tenant" are gone, and the Document Intelligence tool group is listed as **Search and totals**. No listing states a count of the tools any more: the count went stale each time a tool was added.
- **Tagging is described as using the monthly tag allowance**, not as free, and a tag is described as what it is: the file's descriptive properties, with no supplier and no amounts. For questions about money, extract `invoice_headers` (`add_document_extractions` on the tagged document). The FileTag and extraction samples in `README.md` and `llms-install.md` now show the keys the server returns.
- `list_extractions`, `get_extraction`, `get_document` and `get_extraction_result` are described as seeing only what this connection sent; `query_documents` and `aggregate_documents` cover the whole account. `index_document` is described as saving one document for search by hand, with what it charges.
- **Listing fix:** `extract_url`, `get_filetag_result` and `resume_tutorial_request` were already on the server and missing from this repo's listings (`README.md`, `llms-install.md`, `glama.json`, `docs/outreach/*`). They are listed now. `glama.json` groups every tool under FileTag, Extraction, Search and totals, or Account, and states how each group is charged in place of a free/paid tier per tool.
- **`examples/gmail-attachment-triage` is now a recurring job over the MCP endpoint.** It passes the mail message id plus the attachment name as `external_id` (a hash when longer than 100 characters), tags each attachment, extracts `invoice_headers` from invoices and receipts so the amounts exist, treats `CONFLICT_ERROR` as "already in Gemina", and reads the `search` object: it never calls `start_trial` or `set_search_saving`, and reports the question for the account owner.
- `server.json`: `version` 2.1.0 → 2.2.0.
- **An agent's totals are spending totals by default (a change of behaviour).** A call to `aggregate_documents` that sends no `view` now gets the spending view described above, with no change on the agent's side: its totals leave out what the 2.1.0 totals counted, and `meta.leftOut` says how many of each. Send `view: "all"` for the totals as they were.
- **`query_documents` returns one hit per document (a change of behaviour).** Before, a document with several saved extractions (its tag and its `invoice_headers`, for example) came back once per extraction. Now it is one hit with the fields of all of them, and its amounts are the ones `aggregate_documents` counts. `meta.count`, `skip` and `limit` count documents. A document is found when one of its saved extractions matches all of the filters.
- **Grouped by `vendor_name`, one supplier is one row (a change of behaviour).** Documents with the same supplier tax number are one row, whatever name each prints, under the name on the most recent of them; `meta.vendorNamesMerged` says how many other spellings were merged in. Names are not compared loosely: two spellings with no tax number are still two rows. The sums of all rows together are what they were.
- **The refusal of search or totals on an account without search** (`query_documents`, `aggregate_documents`) is JSON-RPC code `-32002` with `error: "DOCUMENT_INTELLIGENCE_NOT_IN_PLAN"`. Before, it was `-32001` with `error: "DocumentIntelligenceNotInPlanError"`: a client that matched on either old value must change.
- **Fields no longer in a tool reply** (and in no published output schema): `userId`, `apiKeyId`, `apiKeyName`, `ownerId`, `imageUrl`, `thumbnailUrl`, `storageLocation`, `latencySeconds`, `normalizedWidth`, `normalizedHeight`, `normalizedMegapixels`, `servedAt`, `servedAtTimestamp`, `createdAtTimestamp`. Nothing that the 2.1.0 schemas require was removed.
- **`examples/gmail-attachment-triage` has a question step** (`--spend-since`): it reads `get_account_status`, asks which companies are the account's own when none is saved (it saves them only on an answer typed at the terminal, and with nobody there it changes nothing and reports the question), then calls `aggregate_documents` and prints the totals per currency with what `meta.leftOut` and `meta.countedButUncertain` say.

### Fixed
- **The REST examples read the keys the server returns.** `examples/bulk-tag-folder`, `examples/curl-quickstart`, `examples/langchain-loader`, `examples/llamaindex-reader` and `assets/sample-output/invoice.example.json` used snake_case keys and took a supplier and an amount from a tag, which the server does not return. They now use the camelCase reply (`documentId`, `suggestedFilename`, `enrichedFileUrl`, `metadata.documentType`, ...). The curl quickstart tags a URL through `POST /api/v1/files/tag-url` (`POST /api/v1/filetag` takes a file only) and shows the `invoice_headers` extraction that gives a tagged document its supplier and amounts (`POST /api/v1/documents/{documentId}/extractions`). The LangChain loader and the LlamaIndex reader take `with_amounts=True`, which runs that extraction on invoices and receipts and adds `vendorName`, `invoiceNumber`, `invoiceDate`, `totalAmount` and `currency` to the metadata; the default stays tag only.

### Note, 2026-12-25 (API 1.21.0)

The server contract is still 2.2.0: no tool and no parameter changed, so `server.json` is not bumped. Two things changed in the replies of `aggregate_documents`, and its description says both.

- **Added: `meta.countedButUncertain.possiblySamePayment`.** In the spending view, an invoice (`invoice`, `proforma_invoice`, `down_payment_invoice`) and a receipt (`receipt`, `payment_confirmation`) are named when they have the same total, currency and end user, issue dates at most 1 day apart, are both in the totals, are in no pair, and their suppliers do not match: the names differ, a name is missing, or the tax numbers differ (a supplier's invoice and a payment company's confirmation of it, for example). **Both stay counted and no total changes.** The key has `count`, `withinDays` (1) and `candidates`, the first 20, each with `invoiceDocumentId`, `receiptDocumentId`, `invoiceSupplierName`, `receiptSupplierName`, `totalAmount`, `currency`, `invoiceIssueDate` and `receiptIssueDate`; `moreNotChecked` with `notCheckedBecause` says when not every candidate was compared. It is absent when none was found and every candidate was compared, and `countedButUncertain` can now be there holding this key alone. `meta.instruction` adds one sentence when there are some: tell the user which documents they are and let the user decide. Not looked for with `view: "all"`, with `pair_receipts=false`, or in totals of line items.
- **Changed: totals of one end user's documents (a change of behaviour).** A request with an `endUserId` filter is no longer given the rule on directions: the account's own companies describe the account, not its end users. Its totals now count that end user's documents whichever way the money went, where before, on an account that saved a company of its own, what was marked `we_were_paid` or `not_ours` was left out. The type and pairing rules still apply. `meta.directionRuleSkipped` is `"end_user_scope"` (absent in every other reply), `meta.rulesApplied` has no `direction`, `meta.leftOut` has no `weWerePaid` and no `notOurs`, and `meta.ownCompaniesSaved` and `meta.ownCompaniesMarking` are absent. Grouping by `end_user_id` without the filter is unchanged.
- **The list of the account's own companies moved in the console**: it is the **Your companies** list on the console's **AI apps & MCP** page (Connect tab), no longer under Settings. `README.md` and `examples/gmail-attachment-triage` say so.
- `README.md` and `llms-install.md` describe both changes. `examples/gmail-attachment-triage` prints the documents of `possiblySamePayment` under its totals: both stay counted, and the user decides.

## [2.1.0 follow-ups] - 2026-09-09

Recorded under `[Unreleased]` between 2026-09-07 and 2026-09-09 and kept as written. The server already had these changes at contract 2.1.0, and `server.json` was not bumped for them; they are not part of 2.2.0.

### Removed
- **`files_create_extraction_upload`** (server 2026-09-09). It minted exactly the same upload slot as `files_create_upload` and only changed the returned `next_tool_call` recipe. Use `files_create_upload` — pass `purpose='extract'` to get an `extract_document` recipe; any slot works with either `tag_file` or `extract_document`. The server now exposes **13 tools** (this repo's listing copy had also been missing `add_document_extractions`; fixed). No MCP backwards compatibility is kept for the removed name; `server.json` stays at 2.1.0 pending a coordinated version bump with the API.

### Changed
- **Model choice guidance is now in the tool text**, as a recommendation the agent may override: `velox` for `invoice_headers`; `invictus` with `thinking=true` for `invoice_line_items` (and when both are requested). Plain `ocr` runs only on `praetorian`; the Hebrew types (`document_details_hebrew` / `document_line_items_hebrew`) are legacy, praetorian-only and not recommended for new work. Requests naming an unsupported model/type pair are now rejected at request time — before the slot, the blob, or the idempotency key (`external_id`) is consumed — instead of failing inside the pipeline.
- `tag_file` now states that its `document_id` is the handle for `add_document_extractions`; `list_extractions` and `query_documents` describe when to use which.

### Added
- **`add_document_extractions` now takes `wait`** (optional, defaults to `true` — the existing behaviour). Agents hit this tool with two different intents: some need the extracted values in the same turn, others only want the document filed so they can search it later. `wait=false` returns immediately with `newExtractionIds` and `pollCorrelationId` instead of holding the call; the extraction and its indexing still run to completion server-side, and the outcome — including a failure — shows up afterwards in `get_document` / `list_extractions`. Both modes are billed identically (paid per extraction; no re-upload). The tool's description and title now also name the payoff for the second workflow: a structured extraction is what puts a document into the searchable collection with the full field set, queryable via `query_documents` / `aggregate_documents` (indexing stays opt-in, plan-gated and best-effort; plain `ocr` is not indexed).

### Changed
- Listing copy refreshed across `README.md`, `llms-install.md`, `docs/outreach/*`, and `glama.json`: tool count 13 → 14 (documents `add_document_extractions`), Document Intelligence repositioned as document Q&A and spend analytics with example queries, and indexing claims made precise (indexing is opt-in and best-effort — FileTag + structured extractions are submitted for indexing, plain OCR is not, and indexing can skip on no credits or fieldless output). No server contract change.

## [2.1.0] - 2026-09-06

### Added
- **`add_document_extractions`** — the server now advertises a 14th tool: run more extraction types on a document Gemina already stores (addressed by its document id from `tag_file`, `extract_document`, or `get_document`), no re-upload. Paid per extraction; poll `pollCorrelationId` with `get_extraction_result`.
- **`serverInfo`** now carries the server version, website, and icon; every tool parameter carries a description. Registry manifest `version` aligned to the server contract (2.1.0).

## [2.0.2] - 2026-08-30

- Registry description repositioned from "invoice OCR" to any-document extraction, search and tagging (custom templates); canonical listing copy in `docs/outreach/listing-copy.md` (data residency: EU, US, Israel, Asia).

## [2.0.1] - 2026-08-28

### Changed
- Registry manifest: icon and documentation now point at the live website (`www.gemina.co/assets/gemina-logo.png`, `www.gemina.co/docs/mcp`) instead of the 2.0.0 stand-ins. No server changes.

## [2.0.0] - 2026-08-27

### Changed
- **OAuth 2.1 sign-in (DCR + CIMD) is the default; API key remains supported.** README, `llms-install.md`, the Claude Desktop walkthrough, and the integration-help issue template now lead with the OAuth form of every client snippet (no headers — the client discovers the authorization server via RFC 9728/8414 and prompts a browser sign-in) and keep the `X-API-Key` snippet as the headless lane. Claude Desktop / claude.ai install through **Settings → Connectors → Add custom connector** with no `mcp-remote`; the bridge stays documented as the API-key fallback. Reverses the 2026-05 'Connectors UI cannot be used' guidance (33ff119). Each connected app gets its own key, `<app> (OAuth)`, under Console → API Keys → Connected apps.
- CI (`validate.yml`): the trailing-slash guard now exempts the RFC 9728/8414 discovery URLs (`/.well-known/oauth-protected-resource/api/v1/mcp` and `/.well-known/oauth-authorization-server/api/v1/mcp`), whose resource path legitimately has no trailing slash.
- **Rebrand: the server is "Gemina" (FileTag = free tier).** All prose now names the product "Gemina" — one unified MCP server whose free tier is FileTag (`tag_file`/`tag_url`) and whose paid tiers add extraction and document intelligence. Tool names, the `/api/v1/filetag` REST path, the `GeminaFileTagReader`/`GeminaFileTagLoader` classes, the `filetag_document_id` metadata key, and the `FileTag/*` Gmail labels are user-facing contracts and are unchanged. Commit 2f19d3d already renamed the config identifier to `gemina` for this reason.
- Documented the full tool surface: 13 tools across three groups (FileTag, Extraction, Document Intelligence) plus 2 prompts, in README, `llms-install.md`, and the Claude Desktop walkthrough. Previously only the three FileTag tools were listed.
- The "1,500/month" claim is now scoped to the free tier's FileTag tags rather than the server as a whole. Paid pricing lives at https://www.gemina.co/pricing.
- Removed `assets/filetag-og.png` (byte-identical duplicate of `assets/social-preview.png`, unreferenced).
- CI (`validate.yml`): new guard fails on any `/api/v1/mcp/` URL missing its trailing slash; JSON-snippet validation now covers README.md code blocks as well as `llms-install.md`.

### Added
- Registry manifests for the rename: `server.json` is now `co.gemina/gemina` 2.0.0 (OAuth-first, `X-API-Key` optional); `server.legacy.json` republishes `co.gemina/filetag` as 1.0.3 pointing at the new name. `glama.json` lists all 13 tools grouped free/paid plus OAuth metadata. `docs/publish-checklist.md` and `docs/outreach/` hold the publish-day runbook and directory drafts.
- HEIC, HEIF, and AVIF input support (`image/heic`, `image/heif`, `image/avif`; extensions `.heic`, `.heif`, `.hif`, `.avif`). Advertised in `glama.json` `supportedFileTypes`, README, `llms-install.md`, and all example scripts. Enriched copies of HEIC/AVIF inputs are returned renamed but without embedded metadata.

### Fixed
- Cline install snippet now includes `"type": "streamableHttp"` (required for Cline to recognize the remote MCP server). README and `llms-install.md` both updated; `llms-install.md` gains a dedicated Cline section.
- Claude Desktop install instructions rewritten end-to-end. Confirmed via live testing:
    - Custom Connectors UI (**Customize → Connectors**) is OAuth-only and does not accept `X-API-Key` — it cannot authenticate against Gemina. README and `llms-install.md` drop the UI path entirely and make the `mcp-remote` stdio bridge the only documented option. *(Superseded in this same release: OAuth via Connectors is now the default install path; `mcp-remote` remains the API-key fallback — see Changed above.)*
    - Added prerequisites: Node.js 18+ and the **Settings → Capabilities → Allow network egress** toggle (with `storage.googleapis.com` in the allowlist or "All domains" selected). Without egress, tag results return correctly but Claude can't download the enriched-file URL — fails with "Host not in allowlist". Capability changes only apply to new chats.
    - Added Windows-specific guidance for `spawn npx ENOENT`: replace `"command": "npx"` with the absolute path from `where npx`.

### Changed
- Renamed the MCP server identifier back to `gemina` (from the short-lived `FileTag`). Lowercase matches the ecosystem convention used in every official MCP example (`filesystem`, `brave-search`, `github`, `postgres`) and aligns with the endpoint URL (`api.gemina.co`). Future-proofs the local-config key for when the MCP surface expands beyond FileTag to cover the full Gemina platform — by then a per-feature identifier would be misleading. Affects every install snippet (Claude Desktop, Cursor, Claude Code CLI, VS Code, Cline, Codex CLI, Windsurf, OpenClaw, Hermes-Agent); endpoint URL and product naming unchanged.

## [1.0.2] — 2026-05-19

### Changed
- Moved registry icon from `raw.githubusercontent.com/tommyil/gemina-mcp/...` to `https://www.gemina.co/assets/filetag-logo.png`. Stable, branded URL that survives any future repo rename or org move.

## [1.0.1] — 2026-05-19

### Added
- `icons` array on `server.json` pointing at the 400×400 logo so registry-aware clients (Smithery, Glama, Cline) can render it in listings.

### Changed
- Bumped `server.json` schema to `2025-12-11/server.schema.json` (was draft `2025-06-18`).
- Stripped `server.json` to schema-compliant fields only; trimmed `description` to ≤100 chars to pass registry validation.
- Migrated the rich metadata (vendor, tools, supported file types, rate limits, pricing, keywords) into `glama.json`.

## [1.0.0] — 2026-05-19

### Added
- Initial public release of the discovery and install repository.
- README with quick install snippets for nine MCP clients (Claude Desktop, Cursor, Claude Code, VS Code, Cline, Windsurf, Codex CLI, OpenClaw, Hermes-Agent).
- `llms-install.md` for AI agent auto-discovery.
- MCP registry manifest (`server.json`) and Glama manifest (`glama.json`).
- Example workflows: `curl-quickstart`, `bulk-tag-folder`, `claude-desktop`, `gmail-attachment-triage`, `llamaindex-reader`, `langchain-loader`.
- GitHub Actions workflows for linting examples, validating install snippets, and weekly link checks.
- 400×400 PNG logos (`assets/logo.png` and `assets/logo-dark.png`) for marketplace listings.
- Synthetic sample PDFs (`assets/sample-input/{invoice,receipt,contract}.pdf`) and a ReportLab generator script.

## Server contract — release history

The Gemina MCP server is a hosted service; only server-side changes that affect clients or break backward compatibility are recorded here.

- **2026-12** — Server contract 2.2.0 (built, not yet released): account tools (`get_account_status`, `start_trial`, `set_search_saving`), the `search` object on replies to a document, `meta.withoutAmounts` on `aggregate_documents`. Also: `set_own_companies`, spending totals on `aggregate_documents` (`view`, `meta.leftOut`), one hit per document on `query_documents`, net and VAT totals of invoice headers. See [2.2.0] above.
- **2026-08** — Tool surface expanded from 3 to 13 tools (+ 2 prompts) on the same endpoint. Added Extraction: `files_create_extraction_upload`, `extract_document`, `get_extraction_result`, `list_extractions`, `get_extraction`, `get_document`, `submit_extraction_feedback`; Document Intelligence: `query_documents`, `aggregate_documents`, `index_document`. Prompts: `explain_filename_patterns`, `explain_upload_flow`. FileTag tools and auth unchanged.
- **2026-05** — Public launch. Endpoint: `https://api.gemina.co/api/v1/mcp/`. Tools: `files_create_upload`, `tag_file`, `tag_url`. Auth: `X-API-Key` or `Authorization: Bearer`. Free tier: 1,500 calls/month.

[2.4.0]: https://github.com/tommyil/gemina-mcp/compare/9c51a7b...HEAD
[2.3.0]: https://github.com/tommyil/gemina-mcp/compare/v2.0.2...9c51a7b
[2.0.0]: https://github.com/tommyil/gemina-mcp/compare/v1.0.2...v2.0.0
[1.0.2]: https://github.com/tommyil/gemina-mcp/compare/v1.0.1...v1.0.2
[1.0.1]: https://github.com/tommyil/gemina-mcp/compare/v1.0.0...v1.0.1
[1.0.0]: https://github.com/tommyil/gemina-mcp/releases/tag/v1.0.0
