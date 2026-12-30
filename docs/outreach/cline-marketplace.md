# Cline MCP Marketplace

## Comment for cline/mcp-marketplace#1646 (the open FileTag submission)

Update for the reviewer: this submission has been renamed. The server is now
**Gemina** (was "FileTag"; FileTag is its tagging group, which the free tier covers
with a monthly tag allowance).

- **Repo:** https://github.com/tommyil/gemina-mcp (unchanged). README and
  `llms-install.md` are updated; Cline installs it as a remote server with
  `"type": "streamableHttp"` per the README's Cline section.
- **Registry name:** `co.gemina/gemina` 2.0.0 in the official MCP Registry
  (`co.gemina/filetag` is deprecated and points at it).
- **Auth:** OAuth 2.1 (DCR + CIMD; connect with no headers and sign in) **or**
  an `X-API-Key` header for headless use. Free tier needs no credit card.
- **Tools:** four groups on one endpoint, `https://api.gemina.co/api/v1/mcp/`:
  - FileTag (uses the monthly tag allowance): `files_create_upload`, `tag_file`,
    `tag_url`, `tag_document`, `get_filetag_result`
  - Extraction (charged per page): `extract_document`, `extract_url`,
    `get_extraction_result`, `add_document_extractions`, `list_extractions`,
    `get_extraction`, `get_document`, `submit_extraction_feedback`,
    `list_templates`, `suggest_template`, `create_template`,
    `update_template` (the last two only after the user agreed),
    `resume_tutorial_request` (slots come from the shared `files_create_upload`)
  - Search and totals: `query_documents`, `aggregate_documents`,
    `index_document`
  - Account: `get_account_status`, `start_trial`, `set_search_saving`,
    `set_own_companies` (the last three change the account and are called only
    after the user's clear answer)
  - plus 2 prompts: `explain_filename_patterns`, `explain_upload_flow`
- **Credential-free review:** `https://api.gemina.co/api/v1/mcp/public/`
  serves `initialize` / `tools/list` / `prompts/list` anonymously (refuses
  `tools/call`), so the tool surface can be inspected without an account.
- **Logo:** https://www.gemina.co/assets/gemina-logo.png (400x400 PNG).

Please treat this issue as the canonical submission and use the name
"Gemina". Happy to provide a test key if you want to exercise `tools/call`.

## Close comment for cline/mcp-marketplace#1617 (duplicate)

Duplicate of #1646 (same server, now named Gemina); closing this one so the
submission is tracked in a single issue.
