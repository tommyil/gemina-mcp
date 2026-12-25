"""Pull Gmail attachments, tag them with Gemina, label by document type, and read invoice amounts.

Then, when asked, answer "what did we spend since <date>?" from what Gemina saved.

Usage:
    python triage.py [--query <gmail-search>] [--dry-run] [--tag-only]
    python triage.py --spend-since 2026-12-01 [--spend-only]

Prerequisites:
    - GEMINA_API_KEY env var (get a free key at https://console.gemina.co/registration/create-account)
    - credentials.json in this directory (Google OAuth client, type "Desktop app")
"""

from __future__ import annotations

import argparse
import base64
import csv
import datetime
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import requests
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.modify",
]
MCP_ENDPOINT = "https://api.gemina.co/api/v1/mcp/"
SUPPORTED_MIME = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "image/gif",
    "image/webp",
    "image/heic",
    "image/heif",
    "image/avif",
}
LABEL_MAP = {
    "invoice": "FileTag/Invoices",
    "receipt": "FileTag/Receipts",
    "contract": "FileTag/Contracts",
    "purchase_order": "FileTag/POs",
}
DEFAULT_LABEL = "FileTag/Other"
# Document types whose amounts are read with an invoice_headers extraction.
# A tag alone holds no supplier and no amounts.
AMOUNT_TYPES = {"invoice", "receipt"}
# Gemina's limit on external_id.
EXTERNAL_ID_MAX = 100
# ``search.reason`` values the script says nothing about. "saved": the account's
# documents are being saved for search. "user_declined": the account chose not to
# save them, and is not asked again.
SILENT_REASONS = {None, "saved", "user_declined"}
# An extraction that is still running is polled this often, this many times.
POLL_SECONDS = 3
POLL_ATTEMPTS = 40
# Where the account owner saves the list of the account's own companies.
YOUR_COMPANIES_URL = "https://console.gemina.co/mcp?tab=connect&path=app#your-companies"
# ``meta.leftOut`` of a spending total: what each count is, in the order it is read out.
LEFT_OUT = (
    ("weWerePaid", "where you were paid (one of your companies is the supplier)"),
    ("notOurs", "of other companies (addressed to another company, by a supplier that is not yours)"),
    ("notSpendingTypes", "that are not a payment (quotes, orders, delivery notes, statements, remittance advices)"),
)
# ``meta.countedButUncertain``: documents that ARE in the totals.
UNCERTAIN = (
    ("unknownDirection", "whose direction cannot be told (no buyer is printed, and the supplier is not yours)"),
    ("notYetMarked", "not marked with a direction yet"),
    ("ownCompanyTransfers", "between two of your own companies"),
)
# ``meta.ownCompaniesMarking``: after the list of your companies is saved,
# Gemina marks the documents saved earlier in the background. Until that is
# 'done' a spending total still follows the earlier list, so it is not final.
NOT_FINAL = {
    "in_progress": (
        "Gemina is still marking your saved documents by your companies, so these totals may "
        "still count what you were paid and other companies' documents. Ask again in a few minutes."
    ),
    "not_done": (
        "Marking your saved documents by your companies was not completed, so these totals may "
        "count what you were paid and other companies' documents. Saving the same list once more "
        "(the Your companies list on the console's AI apps & MCP page, Connect tab: "
        f"{YOUR_COMPANIES_URL}, or your AI app) starts it again."
    ),
    None: (
        "Gemina could not tell whether your saved documents are all marked by your companies "
        "yet, so these totals may still count what you were paid and other companies' documents."
    ),
}
# ``meta.leftOut.probablePairs.notCheckedBecause``: why not every pair was compared.
PAIRS_NOT_CHECKED = {
    "too_many_candidates": "there are more possible pairs than one request compares (the oldest were not compared)",
    "too_many_of_one_amount": "too many documents of one amount lie close together to tell apart",
}
MOST_COMPANIES = 20  # the most companies an account saves


class GeminaRefusal(Exception):
    """A tool call Gemina refused. ``error`` is the code (e.g. CONFLICT_ERROR)."""

    def __init__(self, payload: dict):
        self.payload = payload
        self.error = payload.get("error", "")
        super().__init__(payload.get("message") or "Tool call failed.")


def gmail_service():
    """Authenticate (cached) and return a Gmail API client."""
    creds = None
    token_path = Path("token.json")
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        token_path.write_text(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def ensure_label(service, name: str, cache: dict) -> str:
    """Return the label ID for name, creating it if needed."""
    if name in cache:
        return cache[name]
    existing = service.users().labels().list(userId="me").execute().get("labels", [])
    by_name = {lab["name"]: lab["id"] for lab in existing}
    if name in by_name:
        cache[name] = by_name[name]
        return by_name[name]
    created = (
        service.users()
        .labels()
        .create(
            userId="me",
            body={
                "name": name,
                "labelListVisibility": "labelShow",
                "messageListVisibility": "show",
            },
        )
        .execute()
    )
    cache[name] = created["id"]
    return created["id"]


def iter_attachments(service, query: str):
    """Yield (message_id, sender, attachment_id, filename, mime_type) tuples."""
    resp = service.users().messages().list(userId="me", q=query).execute()
    for entry in resp.get("messages", []):
        msg = (
            service.users()
            .messages()
            .get(userId="me", id=entry["id"], format="full")
            .execute()
        )
        sender = next(
            (
                h["value"]
                for h in msg.get("payload", {}).get("headers", [])
                if h["name"].lower() == "from"
            ),
            "",
        )
        for part in walk_parts(msg.get("payload", {})):
            if part.get("filename") and part.get("body", {}).get("attachmentId"):
                mime = part.get("mimeType")
                if mime in SUPPORTED_MIME:
                    yield (
                        entry["id"],
                        sender,
                        part["body"]["attachmentId"],
                        part["filename"],
                        mime,
                    )


def walk_parts(payload):
    yield payload
    for child in payload.get("parts") or []:
        yield from walk_parts(child)


def fetch_attachment(service, message_id: str, attachment_id: str) -> bytes:
    blob = (
        service.users()
        .messages()
        .attachments()
        .get(userId="me", messageId=message_id, id=attachment_id)
        .execute()
    )
    return base64.urlsafe_b64decode(blob["data"])


def external_id(message_id: str, filename: str) -> str:
    """The stable reference of one attachment: the message id plus the attachment name.

    The same on every run, so an attachment that was already sent is not
    processed or charged again. A short hash stands in when the two together
    are longer than Gemina's limit.
    """
    reference = f"{message_id}:{filename}"
    if len(reference) <= EXTERNAL_ID_MAX:
        return reference
    return "sha256:" + hashlib.sha256(reference.encode("utf-8")).hexdigest()


def call_tool(name: str, arguments: dict, api_key: str) -> dict:
    """Call one Gemina MCP tool and return its reply. Raises GeminaRefusal when refused."""
    response = requests.post(
        MCP_ENDPOINT,
        headers={
            "X-API-Key": api_key,
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        },
        timeout=180,
    )
    response.raise_for_status()
    body = response.json()
    if "error" in body:
        raise GeminaRefusal({"error": "PROTOCOL_ERROR", "message": body["error"].get("message")})
    result = body["result"]
    payload = result.get("structuredContent")
    if payload is None:
        text = result["content"][0]["text"] if result.get("content") else ""
        try:
            payload = json.loads(text)
        except ValueError:
            payload = {"message": text}
    if result.get("isError"):
        raise GeminaRefusal(payload)
    return payload


def tag_bytes(filename: str, mime: str, content: bytes, reference: str, api_key: str) -> dict:
    """Upload one attachment and tag it under its reference."""
    slot = call_tool(
        "files_create_upload",
        {
            "filename": filename,
            "mime_type": mime,
            "size_bytes": len(content),
            "sha256": hashlib.sha256(content).hexdigest(),
        },
        api_key,
    )
    upload = slot["upload"]
    requests.put(upload["url"], data=content, headers=upload["headers"], timeout=120).raise_for_status()
    # The slot's reply carries the ready follow-up call (tag_file with the slot's id).
    follow_up = slot["nextToolCall"]
    return call_tool(follow_up["tool"], {**follow_up["arguments"], "external_id": reference}, api_key)


def read_amounts(document_id: str, search: dict, api_key: str) -> tuple[dict, dict]:
    """Return (invoice_headers values, the latest ``search`` object) for a tagged document.

    ``search.has_amounts`` is false on a document that was only tagged. Where the
    account can extract, ``search.amounts_tool`` is the ready call that extracts
    invoice_headers from it (charged). A document that already holds its amounts
    (a re-run) is only read back.
    """
    if search.get("has_amounts") is False:
        ready_call = search.get("amounts_tool")
        if not ready_call:
            # The account cannot extract: ``search.reason`` says what to ask the owner.
            return {}, search
        document = call_tool(ready_call["tool"], ready_call["arguments"], api_key)
        correlation_id = document.get("pollCorrelationId")
        for _ in range(POLL_ATTEMPTS):
            if document.get("status") not in ("pending", "in_process") or not correlation_id:
                break
            time.sleep(POLL_SECONDS)
            document = call_tool("get_extraction_result", {"correlation_id": correlation_id}, api_key)
        search = document.get("search") or search
    else:
        document = call_tool("get_document", {"document_id": document_id}, api_key)
    for extraction in (document.get("data") or {}).get("extractions") or []:
        if (
            extraction.get("meta", {}).get("extractionType") == "invoice_headers"
            and extraction.get("status") == "success"
        ):
            return extraction.get("values") or {}, search
    return {}, search


def field(values: dict, name: str):
    """One extracted field's value, or '' when the document does not have it."""
    value = (values.get(name) or {}).get("value")
    return "" if value is None else value


def note_search(search: dict, questions: dict) -> None:
    """Follow ``search.reason``: keep what Gemina has for the account owner, once per reason.

    Nobody is here to answer, so the script never starts a trial and never turns
    saving on or off: it reports the question at the end of the run.
    """
    reason = search.get("reason")
    if reason in SILENT_REASONS or reason in questions:
        return
    # saving_is_off, plan_has_no_search: a question (or a statement) for the owner.
    # no_credits: a statement. Anything else that carries an instruction is reported too.
    if search.get("instruction"):
        questions[reason] = search


def print_questions(questions: dict) -> None:
    for reason, search in questions.items():
        print(f"\nGemina, for the account owner (search.reason = {reason}):")
        print(f"  {search['instruction']}")
        if search.get("facts"):
            print(f"  facts: {json.dumps(search['facts'])}")
        for answer in ("after_yes", "after_no"):
            ready_call = search.get(answer)
            if ready_call:
                print(
                    f"  {answer}: {ready_call['tool']} {json.dumps(ready_call['arguments'])}"
                    "  (not called: it needs the account owner's answer)"
                )


def counted(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def documents(count: int) -> str:
    return counted(count, "document", "documents")


def company_line(company: dict) -> str:
    """One company as it is shown to the user: its name, its tax number when it has one."""
    line = company["name"]
    if company.get("tax_id"):
        line += f" (tax number {company['tax_id']})"
    if company.get("documents"):
        line += f", the buyer on {documents(company['documents'])}"
    return line


def ask_own_companies(suggested: list, api_key: str, interactive: bool) -> None:
    """Ask the user which companies are theirs, and save only what they answer.

    Gemina's rule: the list is saved only after the user clearly said which
    companies are theirs. So this saves only an answer typed at a terminal,
    confirmed with "yes". With nobody there (cron, a pipe) it changes nothing
    and prints the question for the account owner. The suggestions are guesses.
    """
    print(
        "\nGemina does not know which companies are yours, so it cannot tell what you paid"
        "\nfrom what you were paid. "
        + ("Which of these are your companies?" if suggested else "Which companies are yours?")
    )
    if not suggested:
        print("  (Gemina has no name to suggest: it asks for each company's name and tax number.)")
    for number, company in enumerate(suggested, start=1):
        print(f"  {number}. {company_line(company)}")
    where = (
        "Save them in the Your companies list on the console's AI apps & MCP page "
        f"(Connect tab: {YOUR_COMPANIES_URL}), or tell your AI app which are yours."
    )
    if not interactive:
        print(f"  Nobody is here to answer, so nothing was saved. {where}")
        return
    companies = []
    if not suggested:
        # Nothing to pick from (a new account): ask for each company's name and tax number.
        while len(companies) < MOST_COMPANIES:
            name = input("  The name of a company of yours, or press Enter when there is no other: ").strip()
            if not name:
                break
            company = {"name": name}
            tax_id = input("  Its tax number, or press Enter if it has none: ").strip()
            if tax_id:
                company["tax_id"] = tax_id
            companies.append(company)
    else:
        answer = input("  Type the numbers of your companies (for example 1,3), or press Enter to skip: ")
        try:
            chosen = sorted({int(part) for part in answer.replace(",", " ").split()})
        except ValueError:
            chosen = []
        for number in chosen:
            if 1 <= number <= len(suggested):
                company = {"name": suggested[number - 1]["name"]}
                if suggested[number - 1].get("tax_id"):
                    company["tax_id"] = suggested[number - 1]["tax_id"]
                companies.append(company)
    if not companies:
        print("  Nothing was saved.")
        return
    print("  Save as your companies: " + "; ".join(company_line(company) for company in companies))
    if input('  Type "yes" to save: ').strip().lower() != "yes":
        print("  Nothing was saved.")
        return
    try:
        # The user answered, here and now: the one case in which the script changes the account.
        saved = call_tool("set_own_companies", {"companies": companies, "user_agreed": True}, api_key)
    except (GeminaRefusal, requests.RequestException) as e:
        code = getattr(e, "error", "")
        print(f"  Not saved: {code + ' ' if code else ''}{e}")
        return
    print(f"  Saved. {saved.get('totals', '')}")
    if saved.get("earlier_documents_note"):
        print(f"  {saved['earlier_documents_note']}")


def print_same_payment(same: dict | None) -> None:
    """Read ``meta.countedButUncertain.possiblySamePayment`` out.

    An invoice and a receipt of one amount, close in date, from suppliers that
    do not match. Both ARE in the totals: whether they are one payment or two
    is for you to say, so the script names them and changes nothing.
    """
    if not same:
        return
    days = counted(same["withinDays"], "day", "days")
    what = f"a receipt of the same total and currency, at most {days} apart, from a supplier that does not match"
    if same.get("count"):
        print(
            "  Counted, and possibly one payment: "
            + counted(same["count"], "invoice has", "invoices have")
            + f" {what}. Both documents are counted: you decide whether they are one payment or two."
        )
    else:
        # The key is there with a count of 0 only when not every candidate was compared.
        print(f"  Counted, and possibly one payment: no invoice was found with {what}.")
    candidates = same.get("candidates") or []
    for candidate in candidates:
        invoice_supplier = candidate.get("invoiceSupplierName") or "(no supplier printed)"
        receipt_supplier = candidate.get("receiptSupplierName") or "(no supplier printed)"
        print(
            f"    - {candidate['totalAmount']:,.2f} {candidate['currency']}: "
            f"invoice {candidate['invoiceDocumentId']} from {invoice_supplier}, "
            f"dated {candidate['invoiceIssueDate']}; "
            f"receipt {candidate['receiptDocumentId']} from {receipt_supplier}, "
            f"dated {candidate['receiptIssueDate']}"
        )
    if (same.get("count") or 0) > len(candidates):
        print(f"    - and {same['count'] - len(candidates)} more that the reply does not name")
    if same.get("moreNotChecked"):
        causes = [PAIRS_NOT_CHECKED.get(cause, cause) for cause in same.get("notCheckedBecause") or []]
        print(
            "    Not every invoice and receipt was compared, so there may be more"
            + (f": {'; '.join(causes)}." if causes else ".")
        )


def print_spending(reply: dict, since: str) -> None:
    """Read a spending total out: the totals, then everything ``meta`` says they leave out."""
    meta = reply.get("meta") or {}
    # Companies are saved, and Gemina does not say that every saved document is
    # marked by them yet: the totals may still hold income. Say so before the numbers.
    not_final = meta.get("ownCompaniesSaved") is True and meta.get("ownCompaniesMarking") != "done"
    title = f"Spent since {since} (the '{meta.get('view', 'spending')}' view)"
    print(f"\n{title}, NOT FINAL:" if not_final else f"\n{title}:")
    if not_final:
        print(f"  {NOT_FINAL.get(meta.get('ownCompaniesMarking'), NOT_FINAL[None])}")
    rows = reply.get("rows") or []
    if not rows:
        print("  No document with an amount was counted.")
    for row in rows:
        # One row per currency: Gemina never converts or adds currencies together.
        values = row.get("values") or {}
        currency = (row.get("group") or {}).get("currency") or "(no currency)"
        total = values.get("sum_total_amount")
        amount = "-" if total is None else f"{total:,.2f}"
        print(f"  {amount} {currency}  ({documents(values.get('count') or 0)})")

    if meta.get("ownCompaniesSaved") is False:
        print("  No company of yours is saved: documents are counted whichever way the money went.")
    if "rulesApplied" in meta:
        # Of 'direction', 'type' and 'pairing': a rule that is missing was not applied.
        print(f"  Rules these totals are by: {', '.join(meta['rulesApplied']) or 'none'}.")
    left_out = meta.get("leftOut") or {}
    lines = []
    for key, what in LEFT_OUT:
        # A key that is absent was not applied, which is not zero.
        if key in left_out:
            lines.append(f"{documents(left_out[key])} {what}")
    credit = left_out.get("creditNotesAndRefunds")
    if credit:
        sums = ", ".join(
            f"{entry['totalAmount']:,.2f} {entry['currency']}"
            for entry in credit.get("sums") or []
            if entry.get("totalAmount") is not None
        )
        lines.append(
            counted(credit["count"], "credit note or refund", "credit notes or refunds") + ", not subtracted"
            + (f" (their own sum: {sums})" if sums else "")
        )
    pairs = left_out.get("probablePairs")
    not_compared = ""
    if pairs:
        # A receipt left out for an invoice dated before the dates asked for:
        # that invoice is in the totals of its own date, not in these.
        outside = pairs.get("invoiceOutsidePeriod") or 0
        nearby = f"(same supplier, total and currency, at most {pairs['withinDays']} days apart)"
        if pairs["count"] - outside:
            lines.append(
                counted(pairs["count"] - outside, "receipt", "receipts")
                + f" taken for the payment of an invoice that is counted {nearby}"
            )
        if outside:
            lines.append(
                counted(outside, "receipt", "receipts")
                + " taken for the payment of an invoice dated outside the dates asked for, "
                f"which is not in these totals {nearby}"
            )
        if pairs.get("moreNotChecked"):
            causes = [PAIRS_NOT_CHECKED.get(cause, cause) for cause in pairs.get("notCheckedBecause") or []]
            not_compared = (
                "Not every invoice and receipt was compared, so a receipt may still be counted beside its invoice"
                + (f": {'; '.join(causes)}." if causes else ".")
            )
    lacking = left_out.get("withoutAmounts")
    if lacking:
        line = f"{documents(lacking['count'])} with no amounts (most were only tagged)"
        if "thisConnectionCanExtract" in lacking:
            line += f"; this API key sent {lacking['thisConnectionCanExtract']} of them and can extract their amounts"
            # The price is absent when Gemina cannot say it: never read that as 0.
            if "priceToExtractCredits" in lacking:
                line += (
                    f" for {lacking['priceToExtractCredits']} credits"
                    " (plus the price per saved document while saving for search is on)"
                )
            else:
                line += "; Gemina gives no price for that here"
        lines.append(line)
    if lines:
        print("  Left out of these totals:")
        for line in lines:
            print(f"    - {line}")
    if not_compared:
        print(f"  {not_compared}")
    uncertain = meta.get("countedButUncertain") or {}
    not_sure = [f"{documents(uncertain[key])} {what}" for key, what in UNCERTAIN if uncertain.get(key)]
    if not_sure:
        print("  Counted, although not known to be spending:")
        for line in not_sure:
            print(f"    - {line}")
    print_same_payment(uncertain.get("possiblySamePayment"))
    if meta.get("instruction"):
        print(f"  Gemina's note for whoever reports these totals: {meta['instruction']}")


def spending_question(since: str, api_key: str, interactive: bool) -> None:
    """Answer "what did we spend since <date>?" from the documents saved for search.

    Before the first spending total, read ``get_account_status``: with no
    company of its own saved, the account's totals cannot tell spending from
    income, so the user is asked which companies are theirs first.
    """
    try:
        status = call_tool("get_account_status", {}, api_key)
    except (GeminaRefusal, requests.RequestException) as e:
        print(f"\nNo totals: the account could not be read: {e}")
        return
    if not status.get("own_companies"):
        ask_own_companies(status.get("suggested_companies") or [], api_key, interactive)
    try:
        # No ``view``: 'spending' is the default. No grouping: Gemina adds the
        # currency itself, so there is one row per currency.
        reply = call_tool(
            "aggregate_documents",
            {
                "metrics": [{"op": "sum", "field": "total_amount"}, {"op": "count"}],
                "filters": {"issueDateFrom": since},
            },
            api_key,
        )
    except GeminaRefusal as e:
        # For example DOCUMENT_INTELLIGENCE_NOT_IN_PLAN: the account has no search.
        # What to do about it (a trial, a plan) is the account owner's to decide.
        print(f"\nNo totals: {e.error} {e}")
        return
    except requests.RequestException as e:
        print(f"\nNo totals: {e}")
        return
    print_spending(reply, since)


def iso_date(value: str) -> str:
    return datetime.date.fromisoformat(value).isoformat()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--query",
        default="has:attachment newer_than:7d",
        help='Gmail search query. Default: "has:attachment newer_than:7d"',
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Tag attachments and read amounts but don't apply Gmail labels.",
    )
    parser.add_argument(
        "--tag-only",
        action="store_true",
        help="Only tag: don't run the (charged) invoice_headers extraction.",
    )
    parser.add_argument(
        "--spend-since",
        type=iso_date,
        metavar="YYYY-MM-DD",
        help='After the run, answer "what did we spend since this date?" from the documents '
        "Gemina saved for search.",
    )
    parser.add_argument(
        "--spend-only",
        action="store_true",
        help="With --spend-since: only answer the question, don't read mail.",
    )
    parser.add_argument(
        "--log",
        type=Path,
        default=Path("output") / "triage.csv",
        help="CSV path for the activity log. Default: output/triage.csv",
    )
    args = parser.parse_args()

    api_key = os.environ.get("GEMINA_API_KEY")
    if not api_key:
        print("error: set GEMINA_API_KEY", file=sys.stderr)
        return 2
    if args.spend_only:
        if not args.spend_since:
            parser.error("--spend-only needs --spend-since")
        spending_question(args.spend_since, api_key, sys.stdin.isatty())
        return 0
    if not Path("credentials.json").exists():
        print("error: credentials.json not found (see README)", file=sys.stderr)
        return 2

    service = gmail_service()
    args.log.parent.mkdir(parents=True, exist_ok=True)

    label_cache: dict = {}
    questions: dict = {}
    seen = 0
    tagged = 0
    with_amounts = 0
    already = 0

    with args.log.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "message_id",
                "sender",
                "filename",
                "external_id",
                "document_type",
                "vendor",
                "date",
                "amount",
                "currency",
                "search_reason",
                "applied_label",
            ]
        )

        for message_id, sender, att_id, filename, mime in iter_attachments(
            service, args.query
        ):
            seen += 1
            content = fetch_attachment(service, message_id, att_id)
            reference = external_id(message_id, filename)
            try:
                result = tag_bytes(filename, mime, content, reference, api_key)
            except GeminaRefusal as e:
                if e.error == "CONFLICT_ERROR":
                    # A document was already sent under this reference: it is in
                    # Gemina. Don't send it again; list_extractions finds it by
                    # external_id.
                    already += 1
                    writer.writerow(
                        [message_id, sender, filename, reference, "", "", "", "", "", "", "(already in Gemina)"]
                    )
                    print(f"  have {filename}: already in Gemina (external_id {reference})")
                else:
                    print(f"  FAIL {filename}: {e.error} {e}", file=sys.stderr)
                continue
            except requests.RequestException as e:
                print(f"  FAIL {filename}: {e}", file=sys.stderr)
                continue

            metadata = result.get("metadata", {})
            doc_type = (metadata.get("documentType") or "").strip().lower().replace(" ", "_")
            search = result.get("search") or {}

            values: dict = {}
            if doc_type in AMOUNT_TYPES and not args.tag_only:
                try:
                    values, search = read_amounts(result["documentId"], search, api_key)
                except (GeminaRefusal, requests.RequestException) as e:
                    print(f"  WARN {filename}: amounts not read: {e}", file=sys.stderr)
                if values:
                    with_amounts += 1
            note_search(search, questions)

            label_name = LABEL_MAP.get(doc_type, DEFAULT_LABEL)
            applied = label_name if not args.dry_run else f"(dry-run) {label_name}"

            if not args.dry_run:
                label_id = ensure_label(service, label_name, label_cache)
                service.users().messages().modify(
                    userId="me",
                    id=message_id,
                    body={"addLabelIds": [label_id]},
                ).execute()

            writer.writerow(
                [
                    message_id,
                    sender,
                    filename,
                    reference,
                    doc_type,
                    field(values, "vendorName"),
                    metadata.get("date") or "",
                    field(values, "totalAmount"),
                    field(values, "currency"),
                    search.get("reason", ""),
                    applied,
                ]
            )
            tagged += 1
            print(f"  ok   {filename} → {doc_type or '?'} → {applied}")

    print(
        f"\nDone. seen={seen} tagged={tagged} with_amounts={with_amounts} "
        f"already_in_gemina={already}  log={args.log}"
    )
    print_questions(questions)
    if args.spend_since:
        spending_question(args.spend_since, api_key, sys.stdin.isatty())
    return 0


if __name__ == "__main__":
    sys.exit(main())
