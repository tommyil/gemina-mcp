"""Demo: load a folder with GeminaFileTagLoader and print the resulting Documents."""

from __future__ import annotations

import sys

from gemina_loader import GeminaFileTagLoader


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--with-amounts"]
    if not args:
        print("Usage: python ingest.py <input_dir> [--with-amounts]", file=sys.stderr)
        return 2

    # --with-amounts also extracts invoice_headers from invoices and receipts (charged per page).
    loader = GeminaFileTagLoader(directory=args[0], with_amounts="--with-amounts" in sys.argv)
    documents = list(loader.lazy_load())

    print(f"Loaded {len(documents)} document(s).\n")
    for doc in documents:
        print(f"--- {doc.metadata.get('filename')} ---")
        for key, value in doc.metadata.items():
            print(f"  {key}: {value}")
        print(doc.page_content)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
