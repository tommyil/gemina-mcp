# mcp.so listing

**Title:** Gemina

**Tagline (short):** Extract, search and tag any document — invoices, receipts, contracts, forms, or your own templates. One sign-in, a free monthly tag allowance, data residency in the EU, US, Israel or Asia.

**Server URL:** https://api.gemina.co/api/v1/mcp/
**Transport:** Streamable HTTP (remote, hosted)
**Repository:** https://github.com/tommyil/gemina-mcp
**Homepage:** https://www.gemina.co/product/agents
**Docs:** https://www.gemina.co/docs/mcp
**Logo:** https://www.gemina.co/assets/gemina-logo.png
**Registry name:** co.gemina/gemina
**Tags:** invoice-ocr, document-extraction, document-search, oauth, pdf, metadata, tagging, rag, document-ai

**Description:**

Gemina is a hosted MCP server for working with documents of any kind — invoices, receipts, contracts, forms, statements, delivery notes, or any other PDF or image. Define your own custom templates to extract exactly the fields you need from any document type. One endpoint, four tool groups.

• FileTag (monthly tag allowance; the free tier includes 1,500 tags/month, no credit card): turn any PDF or image into descriptive properties, six suggested filenames, and a copy with the properties embedded — no supplier, no amounts. Upload a file (files_create_upload → tag_file) or point at a public URL (tag_url), or tag a document already stored (tag_document).

• Extraction (charged per page): OCR for any document, custom templates for your own fields, plus ready-made invoice headers and line items (extract_document, extract_url, get_extraction_result, add_document_extractions, list_extractions, get_extraction, get_document, submit_extraction_feedback). An agent can also make a template for your own kind of document, once you agree to its fields (list_templates, suggest_template, create_template, update_template). With your own external_id, the same file is not processed or charged twice (30 days by default).

• Search and totals: ask questions and run spend analytics across every document your account saved for search, no re-upload — structured, semantic or hybrid search (query_documents), filtered by any saved field (structured search also sorts by one), and sums, averages and counts grouped by vendor, currency, type or month — “total spent per vendor last quarter” (aggregate_documents). A total is a spending total unless the agent asks for every document: it leaves out quotes, orders and statements, credit notes and refunds, a receipt taken for the payment of an invoice and, once you saved your own companies, what you were paid and other companies' documents — and the reply says how many of each it left out. Per currency, never converted. A number field of your own template can be totalled too, over every document that has it. Tags and structured extractions are saved while saving documents for search is on; plain OCR text never is.

• Account: get_account_status reads the plan, credits and tags left, and the companies saved as the account's own. start_trial and set_search_saving change the account: an agent calls them only after the user's clear answer, and a search object on each document reply says what to ask. set_own_companies saves which companies are yours, also only after you say so.

Sign in with your Gemina account — no keys to paste. A free account tags files; Extraction needs the free trial or a paid plan, and Search and totals need a plan that includes search. Supports PDF, PNG, JPEG, GIF, WebP, HEIC/HEIF and AVIF up to 50 MB. You choose the data-center region per account: EU, US, Israel or Asia.
