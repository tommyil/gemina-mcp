<div align="center">
  <img src="assets/logo/logo.svg" alt="Gemina" width="120" />

# Gemina — MCP server

**Tag, extract, and search your documents from any MCP client. Free tier: 1,500 FileTag tags/month, no credit card.**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Free tier](https://img.shields.io/badge/free%20tier-1%2C500%20tags%2Fmonth-brightgreen.svg)](https://www.gemina.co/filetag)
[![MCP](https://img.shields.io/badge/MCP-Streamable%20HTTP-purple.svg)](https://modelcontextprotocol.io)
[![Last commit](https://img.shields.io/github/last-commit/tommyil/gemina-mcp.svg)](https://github.com/tommyil/gemina-mcp/commits/main)

[Install](#quick-install) • [Examples](./examples) • [Product page](https://www.gemina.co/product/agents) • [Full docs](https://www.gemina.co/docs/mcp)

</div>

---

## What is this?

This repository is the **discovery, install, and examples surface** for Gemina's MCP server. The server itself is hosted at `https://api.gemina.co/api/v1/mcp/` — there is no daemon to run locally. Point your MCP-compatible client at the endpoint, sign in with your Gemina account (or paste an API key for headless use), and tag your first document in under a minute.

One server, four tool groups: **FileTag** (tag, rename, and enrich any PDF or image — uses the account's monthly tag allowance, which the free tier includes), **Extraction** (Core-OCR: invoice headers, line items, full text, custom templates), **Search and totals** (ask questions and run spend analytics over the documents your account saved for search — no re-upload), and **Account** (read what the account has; start the free trial or turn saving documents for search on or off, only after the user's clear answer). See [Tools](#tools) for the full list.

The server itself is closed-source (operated by Gemina). Everything in this repo — install snippets, examples, integration code — is MIT-licensed and contributions are welcome.

## What you get

One sign-in, four tool groups. Tagging and extraction take any PDF or image up to 50 MB (PDF, PNG, JPEG, GIF, WebP, HEIC/HEIF, AVIF).

**1. FileTag — tag, rename, enrich (monthly tag allowance; the free tier includes 1,500 tags/month).** Send a document, get its descriptive properties (title, type, date, description, tags, author, document number), six suggested filenames, and a downloadable copy with those properties embedded in the file itself. A tag holds no supplier and no amounts — for questions about money, extract `invoice_headers`. Tools: `files_create_upload` → `tag_file`, or `tag_url`; `get_filetag_result` reads a finished tag again.

**2. Extraction — pull the fields out (charged per page; needs the free trial or a paid plan).** Ready-made models for invoice headers and invoice line items (plus legacy Hebrew document details and line items); and **custom templates** — you define the fields, Gemina extracts them from any document type: contracts, forms, statements, delivery notes, IDs, anything. Tools: `files_create_upload` (`purpose='extract'`) → `extract_document` (or `extract_url` for a public URL) → `get_extraction_result`, `list_extractions`, `get_extraction`, `get_document`, `add_document_extractions` (run more extraction types on a stored document — no re-upload; wait for the values, or `wait=false` and just file it for later questions), `submit_extraction_feedback` (send your review back: the fields you checked, corrected or confirmed).

**3. Search and totals — ask your archive (needs a plan that includes search).** Ask questions and run spend analytics across every document your account saved for search — no re-upload. A document is saved when it is processed while the account is saving documents for search (the console calls this setting “Document indexing”): a tag saves its descriptive properties, a structured extraction saves the extracted fields, and plain OCR text is never saved. Search by vendor, date, amount, type or free text (`query_documents`); get sums, averages and counts grouped by vendor, currency, type or month (`aggregate_documents`) — e.g. “total spent per vendor last quarter”. A question is not charged; questions are rate-limited. Tools: `query_documents`, `aggregate_documents`, `index_document`.

**4. Account — what the account has, and the two changes an agent can make.** `get_account_status` reads the plan, the credits left, the tags left this month and whether the account is saving documents for search. `start_trial` and `set_search_saving` change the account, so an agent calls them only after the user's clear answer in the conversation — and every reply to a document carries a `search` object that says whether the account's documents are being saved for search and, if not, what to ask. See [Tools](#tools).

<details>
<summary><b>Sample: FileTag output</b> (abridged — <code>tag_file</code>)</summary>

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

A tag holds no supplier and no amounts: `search.has_amounts` is `false`, and `search.amounts_tool` is the ready call that extracts `invoice_headers` from the same document.

</details>

<details>
<summary><b>Sample: extraction output</b> (abridged — <code>extract_document</code> with <code>invoice_headers</code>)</summary>

```json
{
  "status": "success",
  "meta": { "documentId": "…", "externalId": "your-own-reference", "correlationId": "…" },
  "data": {
    "extractions": [
      {
        "status": "success",
        "meta": { "extractionId": "…", "extractionType": "invoice_headers", "modelType": "velox" },
        "values": {
          "vendorName":     { "value": "Acme Office Supplies Ltd." },
          "invoiceNumber":  { "value": "12345" },
          "invoiceDate":    { "value": "2026-02-15" },
          "currency":       { "value": "USD" },
          "subtotalAmount": { "value": 692.31 },
          "totalAmount":    { "value": 810.00 }
        }
      }
    ]
  },
  "search": { "saved": true, "reason": "saved" }
}
```

With `custom_template`, `values` contains exactly the fields you defined in the template.

</details>

<details>
<summary><b>Sample: search and totals</b> (abridged — <code>aggregate_documents</code>)</summary>

```json
{
  "rows": [
    { "group": { "vendor_name": "Acme Office Supplies Ltd.", "currency": "USD" }, "values": { "sum_total_amount": 810.0, "count": 1 } },
    { "group": { "vendor_name": "BluePeak Cafe",            "currency": "USD" }, "values": { "sum_total_amount": 26.19, "count": 1 } }
  ],
  "meta": {
    "currencyGroupingAdded": true,
    "duplicatesIgnored": 0,
    "withoutAmounts": 3,
    "withoutAmountsNote": "…"
  }
}
```

`meta.withoutAmounts` says how many of the matching documents have no amounts (most were only tagged) and so are in no total.

</details>

## Quick install

**Sign in with your Gemina account** — no API key to copy. Every snippet below points your client at the endpoint; the client discovers Gemina's authorization server and opens a browser sign-in. Don't have an account? Create one free (no credit card) at **https://console.gemina.co/registration/create-account**.

Running headless (CI, servers, scripts, or a client that doesn't prompt to sign in)? Use the **API-key form** shown under each client instead.

**Endpoint:** `https://api.gemina.co/api/v1/mcp/` · **Transport:** Streamable HTTP · **Auth:** OAuth 2.1 sign-in (default) *or* `X-API-Key` header (headless)

<details>
<summary><b>How OAuth sign-in works</b> (click to expand)</summary>

- Clients discover the authorization server from the MCP URL via RFC 9728 (protected-resource metadata) and RFC 8414 (authorization-server metadata):
  - `https://api.gemina.co/.well-known/oauth-protected-resource/api/v1/mcp`
  - `https://api.gemina.co/.well-known/oauth-authorization-server/api/v1/mcp`
- Dynamic Client Registration (DCR) and Client ID Metadata Documents (CIMD) are both supported — no pre-registration, no client ID/secret to paste.
- Scope: `mcp`. Access tokens last 1 hour; refresh tokens rotate and last 30 days.
- Each connected app gets its own API key named `<app> (OAuth)`. See and revoke them under **Console → API Keys → Connected apps** at https://console.gemina.co.
- Most hosts need nothing beyond the URL. Three need an explicit second step — **Codex CLI**, **OpenClaw** and **Hermes-Agent** (see their sections) — and three can't sign in at all: **Cline** (no documented OAuth for remote servers as of 2026-08-27), **curl** and the **OpenAI Responses API** (no browser). **ChatGPT** is the mirror case: it signs in, but cannot send an API key.

</details>

<details>
<summary><b>Claude Desktop / claude.ai</b></summary>

**Recommended: OAuth via Connectors.** claude.ai and Claude Desktop use the same flow — no config file, no `mcp-remote`, no API key. Gemina creates a key for the app when you approve it.

```text
URL: https://api.gemina.co/api/v1/mcp/

1. Customize → Connectors
2. Add → Add custom connector
3. Paste the URL
4. Sign in
```

Sign in with your Gemina account when prompted and approve the consent page. The Gemina tools appear in new chats immediately.

**Fallback: API key via `mcp-remote`.** Claude Desktop's Connectors UI doesn't accept custom headers, so an API key has to go through the `mcp-remote` stdio bridge. Use this only if you need a specific key (headless or shared machines).

**Prerequisites**

1. **Node.js 18+** — install from [nodejs.org](https://nodejs.org/) (Windows: ensure "Add to PATH" stays checked; macOS/Linux: standard installer).
2. **Claude Desktop capabilities** — open **Settings → Capabilities** and turn on:
    - Code execution and file creation
    - Allow network egress
    - Domain allowlist: **All domains** (or add `storage.googleapis.com` to the narrow allowlist — that's where signed enriched-file URLs are hosted).

   Without network egress, `tag_file`/`tag_url` return JSON correctly but Claude can't fetch the enriched-file URL from storage and you'll see "Host not in allowlist". Settings only apply to **new** chats — start a fresh conversation after toggling.

**Config**

In Claude Desktop, **Settings → Developer → Edit Config** opens `claude_desktop_config.json` at:

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`

Merge the `mcpServers` block alongside any existing config:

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

Save → fully quit Claude Desktop (Cmd+Q / right-click tray → Quit) → relaunch. First launch may take 10–30s while `npx` downloads `mcp-remote`.

**Notes**

- No space after `X-API-Key:` in the `--header` arg — it's the documented workaround for `npx`'s shell-split parsing.
- The env-var indirection (`${GEMINA_API_KEY}`) keeps the literal key out of `args`, where it could leak via process listings.
- **Windows + `spawn npx ENOENT`**: Claude Desktop doesn't inherit your shell's PATH. Replace `"command": "npx"` with the absolute path from `where npx` in PowerShell (forward slashes work in JSON), e.g. `"C:/Program Files/nodejs/npx.cmd"`.

</details>

<details>
<summary><b>Claude Code (CLI)</b></summary>

**OAuth (default):** register the server, then run `/mcp` and sign in — Claude Code opens the Gemina sign-in in your browser.

```bash
claude mcp add --transport http gemina https://api.gemina.co/api/v1/mcp/
# then run /mcp and sign in
```

Inside Claude Code: `/mcp` → select **gemina** → **Authenticate** → sign in with your Gemina account in the browser → approve the consent page.

**API key (headless):**

```bash
claude mcp add --transport http gemina https://api.gemina.co/api/v1/mcp/ \
  --header "X-API-Key: <paste-your-key-here>"
```

</details>

<details>
<summary><b>Cursor</b></summary>

File: `~/.cursor/mcp.json` (all projects) or `.cursor/mcp.json` (one project). Cursor registers itself dynamically and opens your browser on the first 401 — no client ID or secret in the file.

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

</details>

<details>
<summary><b>VS Code</b></summary>

File: `.vscode/mcp.json` (per workspace), or run **MCP: Open User Configuration** from the Command Palette for all of them. VS Code registers dynamically and opens a browser on first connection; confirm the trust prompt, then find the account under **Accounts → Manage Trusted MCP Servers**.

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

</details>

<details>
<summary><b>Cline</b></summary>

In Cline's MCP settings (gear icon → MCP Servers → Edit Config), add:

**OAuth (default):**

> **Cline is API-key only.** As of 2026-08-27 Cline has no documented OAuth path
> for remote MCP servers — its MCP docs never mention OAuth, and the one release
> note that does (v4.1.7) names the legacy SSE transport, not `streamableHttp`.
> Use the API-key form below.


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

</details>

<details>
<summary><b>Windsurf</b></summary>

File: `~/.codeium/windsurf/mcp_config.json`, or the MCPs icon in the Cascade panel. Remote servers take `serverUrl` (`url` also works), then reload the MCP list. Now shipped as **Devin Desktop** — the Windsurf docs redirect there.

The docs say Cascade "supports OAuth for each transport type" but describe no explicit sign-in step, so if no browser prompt appears, use the API-key form.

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

</details>

<details>
<summary><b>Codex CLI</b></summary>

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

</details>

<details>
<summary><b>OpenClaw</b></summary>

**OAuth (default):**

```bash
openclaw mcp set gemina '{"url":"https://api.gemina.co/api/v1/mcp/","transport":"streamable-http","auth":"oauth"}'
openclaw mcp login gemina
```

Both lines are required. `mcp set` stores the server with `auth: "oauth"`; `mcp login` runs the flow — OpenClaw does not start OAuth off a 401 on its own. On a headless box, pass the code back with `openclaw mcp login gemina --code <code>`, and check it with `openclaw mcp doctor gemina --probe`.

**API key (headless):**

```bash
openclaw mcp set gemina '{"url":"https://api.gemina.co/api/v1/mcp/","transport":"streamable-http","headers":{"X-API-Key":"<paste-your-key-here>"}}'
```

</details>

<details>
<summary><b>Hermes-Agent</b></summary>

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

</details>

<details>
<summary><b>Grok</b></summary>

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

</details>

<details>
<summary><b>Gemini CLI</b></summary>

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

</details>

<details>
<summary><b>n8n</b></summary>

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

</details>

<details>
<summary><b>Copilot Studio</b></summary>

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

</details>

<details>
<summary><b>Zapier</b></summary>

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

</details>

<details>
<summary><b>ChatGPT</b></summary>

Add Gemina as a custom MCP app in ChatGPT on the web. Needs Developer mode and a Pro, Plus, Business, Enterprise or Edu account.

> **OAuth only.** ChatGPT cannot send a custom header or an API key to a remote MCP server, so there is no headless lane here — sign in instead, or use Codex CLI if you need a specific key.
>
> **No account changes from ChatGPT.** A ChatGPT connection is not offered `start_trial` or `set_search_saving`, and is not offered a trial, a plan or a price: the account owner makes those changes in the [Gemina console](https://console.gemina.co).

**Setup steps:**

```text
URL: https://api.gemina.co/api/v1/mcp/

1. Settings -> Security and login -> turn on Developer mode
2. Go to chatgpt.com/plugins and select +
3. Name it "Gemina" and paste the URL above under Connection
4. Create, then sign in to Gemina when ChatGPT prompts
```

</details>

<details>
<summary><b>OpenAI Responses API</b></summary>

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

</details>

For the full machine-readable install guide (used by agents), see [`llms-install.md`](./llms-install.md).

## Free tier

**Free tier: 1,500 FileTag tags per month. No credit card required.** Sign up at [gemina.co/filetag](https://www.gemina.co/filetag), then sign in from your MCP client — or grab an API key for headless use. The same key works for both MCP and the REST API.

A free account can only tag files, and each tag uses the monthly tag allowance. Extraction needs the free trial (once per account, no card) or a paid plan; search and totals need a plan that includes search. Paid plans also add larger monthly tag allowances, configurable data residency, and longer retention. See [pricing](https://www.gemina.co/pricing).

## Tools

One endpoint, four tool groups, and two prompts. Anonymous discovery (`tools/list`, `prompts/list`) is available at `https://api.gemina.co/api/v1/mcp/public/`. The tools are listed for every API key; a connected app that may not change the account (ChatGPT — see [Account](#account-tools)) is not listed `start_trial` and `set_search_saving`. Which account can use what: tagging uses the account's monthly tag allowance; extraction needs the free trial or a paid plan; search and totals need a plan that includes search (see [pricing](https://www.gemina.co/pricing)).

**FileTag (uses the monthly tag allowance)**

| Tool | What it does |
|---|---|
| `files_create_upload` | Reserve a pre-signed PUT slot for a file you hold (the slot expires in 5 minutes). Returns the slot's id (pass it as `file_id`), the upload URL, the headers to echo on the PUT, and a ready follow-up call — `tag_file` by default, `extract_document` with `purpose='extract'`. One slot type: any slot works with either tool, once. |
| `tag_file` | Tag an uploaded file: its descriptive properties (title, type, date, description, tags, author, document number), six filename patterns, and a short-lived URL to a renamed copy with those properties embedded. No supplier and no amounts. Takes `external_id`. |
| `tag_url` | Fetch a public HTTPS URL server-side and tag it — the bytes never pass through the model context. Takes `external_id`. |
| `get_filetag_result` | Read a finished tag again and renew its download link. Uses no tag allowance and no credits. |

**Extraction (Core-OCR, charged per page)**

| Tool | What it does |
|---|---|
| `extract_document` | Run one or more extraction types on an uploaded slot (from `files_create_upload`): `invoice_headers`, `invoice_line_items`, `custom_template`, `ocr` (plain text; runs only on the `praetorian` model), plus the legacy `document_details_hebrew` / `document_line_items_hebrew` (praetorian-only, not recommended for new work). Model choice is a recommendation, not a rule: `velox` for headers, `invictus` with thinking for line items. Takes `external_id`; `allow_duplicate=true` processes and charges a file again. |
| `extract_url` | The same extraction for a PDF or image at a public URL. It does not tag the file first. Takes `external_id`. |
| `get_extraction_result` | Poll an asynchronous extraction by `meta.correlationId`. |
| `add_document_extractions` | Run more extraction types on a document Gemina already stores (by document id, from a tag or an earlier extraction) — no re-upload; charged like an extraction. `invoice_headers` is what gives a tagged document its supplier and amounts. Two modes: wait for the values (default), or `wait=false` to file the document for later questions and return at once. |
| `list_extractions` | List what this connection sent, newest first: one row per successful extraction or tag. Filter by `external_id`, `end_user_id` or dates; paginate. |
| `get_extraction` | Fetch one extraction by id, including the full extracted data. |
| `get_document` | Fetch one document by id, including all of its extractions. |
| `submit_extraction_feedback` | Send back the field values you checked, corrected or confirmed — the extraction-quality feedback loop. Fields you leave out are not reviewed. |
| `resume_tutorial_request` | Only for Gemina's Get started guide: recovers a guided request that was interrupted. |

`list_extractions`, `get_extraction`, `get_document` and `get_extraction_result` see only what this connection sent (this API key or connected app), not the rest of the account.

**Search and totals (needs a plan that includes search)**

| Tool | What it does |
|---|---|
| `query_documents` | Search the account's documents that were saved for search, whichever connection sent them: `structured` filters, `semantic` similarity, or `hybrid` (best default for a free-text question). Search by meaning covers the saved fields and tag properties, not a document's full text. Not charged; rate-limited. |
| `aggregate_documents` | Sums/averages/min/max/counts over the documents saved for search, grouped by vendor, buyer, currency, document type, expense type, month, year, and more. Money comes back per currency and is never converted. A total covers only the documents that have amounts: `meta.withoutAmounts` says how many matching documents have none. Not charged; rate-limited. |
| `index_document` | Save one document for search by hand — for a document that was processed while saving was off. Each extraction saved for the first time is charged the price per saved document, so ask the user first. |

An empty answer does not prove there is no such document: it may not have been saved for search. The `search` object and `get_account_status` say whether the account is saving.

<a name="account-tools"></a>**Account**

| Tool | What it does |
|---|---|
| `get_account_status` | Read what the account has: its kind (free, trial, plan or contract) and plan, the credits left, the tags left this month, whether saving documents for search is on, and the price per saved document. Changes nothing and is not charged. |
| `start_trial` | Start the account's free trial — `start_trial(user_agreed=true)`, only after the user clearly said yes. Once per account, cannot be undone, no payment card. When the trial includes search it also turns on saving documents for search. |
| `set_search_saving` | Turn saving documents for search on or off for the whole account — `set_search_saving(enabled, user_answered=true)`, only after the user clearly answered. A clear no is recorded with `enabled=false`, so the account is not asked again. |

`start_trial` and `set_search_saving` change the account. An agent calls them only after the user's clear answer in the conversation, and each refuses a call that does not say the user answered. When a connected app or an API key makes the change, the account owner gets an email saying what was changed and by which connection. They are not offered to ChatGPT connections (a connected app whose sign-in returns to chatgpt.com or chat.openai.com — a server setting); there the account owner makes these changes in the Gemina console. API keys are never restricted. On a contract account `set_search_saving` changes nothing: the account owner turns saving documents for search on or off in the console, under Settings.

**Prompts:** `explain_filename_patterns` (the six filename patterns and when to use each) · `explain_upload_flow` (`files_create_upload` → PUT → `tag_file` or `extract_document`).

### The `search` object

Every reply to a document — from `tag_file`, `tag_url`, `get_filetag_result`, `extract_document`, `extract_url`, `get_extraction_result` and `add_document_extractions` — carries a `search` object, unless the reply's status is failed or empty. The three account tools return it too. It says whether the account's documents are being saved for search and, if not, why and what to do:

| Key | Meaning |
|---|---|
| `saved` | `true`, `false`, or `null` when it is not known. |
| `reason` | `saved` · `plan_has_no_search` (the account's plan does not include search) · `saving_is_off` · `user_declined` (the account chose not to save: do not ask again) · `type_not_saved` (plain `ocr` text is never saved) · `no_credits` (not enough credits to save more; `saved` is `null`) · `unknown` (it could not be read; `saved` is `null`). |
| `instruction` | When there is something to do: what the agent should ask or tell the user, in the user's own language, once per conversation. |
| `facts` | What to tell the user first (for example the price per saved document, or what the free trial gives). |
| `after_yes`, `after_no` | The ready calls to make on the user's clear yes or clear no (`start_trial` or `set_search_saving`). If the answer is unclear, call nothing. |
| `has_amounts`, `note`, `amounts_tool` | On the reply of a document that was only tagged: `has_amounts` is `false`, and where the account can extract, `amounts_tool` is the ready call that extracts `invoice_headers` from that document (charged). |

It is the account's state at the time of the reply, not a record that the document in the reply was saved. A connection that may not change the account gets the plain statement, without `facts`, `after_yes` or `after_no`.

### Recurring jobs: `external_id`

`external_id` on `tag_file`, `tag_url`, `extract_document` and `extract_url` is your own stable reference for a file, up to 100 characters — for mail, the message id plus the attachment name. It guards a recurring job (say, a daily sweep of invoice mail) against processing one file twice. For 30 days after a file is sent under a reference (a server setting; 30 is the default), on the same connection (one API key, or one connected app's sign-in):

- **The same file, sent the same way** (tagged again, or sent for the same extraction types) returns the earlier result. It is not processed and not charged again.
- **Anything else under that reference** — a different file, other extraction types, or a tag under a reference that was used to extract (and the reverse) — is refused with `CONFLICT_ERROR`. A document with that reference is already in Gemina: do not send it again; find it with `list_extractions` (filter `external_id`).

To extract from a file that was tagged, use `add_document_extractions` on its document id, not an extraction under the same reference. `extract_document` alone takes `allow_duplicate=true`, which processes and charges the file again. An earlier send that failed on Gemina's side does not count: the file is processed again. Without an `external_id` nothing guards and every call is processed as new — except `tag_url`, where the file name at the end of the URL is then the reference, so pass your own. [`examples/gmail-attachment-triage`](./examples/gmail-attachment-triage) shows the whole pattern.

The full reference for each group is in [`llms-install.md`](./llms-install.md#3-tools-exposed).

## Use cases

| Use case | Tools | Example |
|---|---|---|
| 🧾 **Invoice / receipt data entry** | `extract_document` (`invoice_headers`, `invoice_line_items`) → your accounting, ERP or spreadsheet | [`examples/bulk-tag-folder`](./examples/bulk-tag-folder) |
| 📄 **Any document, your fields** | `extract_document` with a `custom_template` (contracts, forms, statements, delivery notes, IDs) | — define the template in the [console](https://console.gemina.co) |
| 📊 **Questions over your archive** | `query_documents`, `aggregate_documents` ("total spend with vendor X in Q2") | — |
| 📥 **Email attachment triage** | `tag_file` with an `external_id` per attachment, route by document type, then `add_document_extractions` (`invoice_headers`) for the amounts — safe to re-run | [`examples/gmail-attachment-triage`](./examples/gmail-attachment-triage) |
| 🔍 **RAG ingestion** | FileTag metadata on vector-store entries so retrieval can filter by type, date, tags | [`examples/llamaindex-reader`](./examples/llamaindex-reader) · [`examples/langchain-loader`](./examples/langchain-loader) |
| 📁 **Bulk document filing** | FileTag: walk a directory, rename every file to a consistent pattern | [`examples/bulk-tag-folder`](./examples/bulk-tag-folder) |
| ⚡ **Quickstart (curl)** | First tag in three minutes, no MCP client needed | [`examples/curl-quickstart`](./examples/curl-quickstart) |
| 🖥️ **Claude Desktop walkthrough** | Step-by-step setup with screenshots | [`examples/claude-desktop`](./examples/claude-desktop) |

## Why Gemina, not a raw LLM call?

A naive "ask the model to read this PDF" pipeline breaks in production: hallucinated vendor names, inconsistent dates, no stable schema, no line-item arithmetic, no feedback loop, nothing to search afterwards.

| | Raw LLM | Gemina |
|---|---|---|
| Structured output | Free text, requires parsing | Stable JSON schema per extraction type, or your own template fields |
| Line items | Rows guessed from text | Column-aware line-item extraction with totals reconciliation |
| Hallucinations | Frequent | Cross-checked, refuses when unsure; corrections fed back with `submit_extraction_feedback` |
| Search & totals | Build your own index | Tags and structured extractions are saved for search while the account is saving documents for search; `query_documents` / `aggregate_documents` |
| Filing | DIY | Six filename patterns + metadata-embedded copy (FileTag) |
| Recurring jobs | Track what you already sent | `external_id`: the same file is not processed or charged twice |
| Data residency | Wherever the model runs | You pick the region per account: EU, US, Israel or Asia |
| Cost | $$ per call | Free tier: first 1,500 FileTag tags/month |

## Privacy & trust

- **No model training.** Your documents are never used to train AI models — Gemina's or anyone else's.
- **7-day deletion.** Files are deleted within 7 days of upload (configurable per plan).
- **Encryption.** AES-256 at rest, TLS 1.3 in transit.
- **Compliance.** GDPR and CCPA compliant. Configurable data residency on paid plans.

Full details on the [Gemina Trust Center](https://www.gemina.co/trust-center).

## Documentation

- 📖 **Full docs:** [gemina.co/docs/mcp](https://www.gemina.co/docs/mcp) — REST + MCP reference
- 🤖 **Agent install guide:** [`llms-install.md`](./llms-install.md) — machine-readable, used by AI agents auto-discovering the server
- 🔌 **MCP manifest:** [gemina.co/.well-known/mcp.json](https://www.gemina.co/.well-known/mcp.json)
- 🏷️ **REST endpoint reference:** [gemina.co/docs.md](https://www.gemina.co/docs.md)

## Community & support

- 🐛 [Bug reports](https://github.com/tommyil/gemina-mcp/issues/new?template=bug.yml)
- 🆘 [Integration help](https://github.com/tommyil/gemina-mcp/issues/new?template=integration_help.yml)
- 💬 [Discussions](https://github.com/tommyil/gemina-mcp/discussions)
- ✉️ Email: [info@gemina.co](mailto:info@gemina.co)
- 🔒 Security: see [SECURITY.md](./SECURITY.md)

## For aggregators and directory listings

The `Dockerfile` at the repo root is **not for end users.** It exists so directory operators (e.g. Glama's `/mcp/servers/` tier) can build a container that introspects the public tool surface without provisioning credentials. The container runs [`mcp-remote`](https://www.npmjs.com/package/mcp-remote) against `https://api.gemina.co/api/v1/mcp/public/` — a read-only discovery endpoint that serves `initialize` / `tools/list` / `prompts/list` to anonymous callers but refuses `tools/call`. End users should follow the **Quick install** section above and connect to the authenticated endpoint by signing in (or with their personal API key).

## Contributing

Examples PRs welcome — see [CONTRIBUTING.md](./CONTRIBUTING.md). The server itself is closed-source, so PRs that touch the actual MCP server logic will be declined, but bug reports against the live server are very welcome.

## License

The contents of this repository — install snippets, example code, documentation, configuration files, and sample assets — are released under the [MIT License](./LICENSE).

The Gemina MCP server itself is a hosted closed-source service operated by Gemina (https://gemina.co) and is **not** covered by this license. Use of the server is governed by [Gemina's Terms of Service](https://www.gemina.co/terms-of-service) and [Privacy Policy](https://www.gemina.co/privacy-policy).
