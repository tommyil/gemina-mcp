"""Demo: load a folder with GeminaFileTagReader and print the resulting Documents."""

from __future__ import annotations

import sys
from pathlib import Path

from gemina_reader import GeminaFileTagReader


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--with-amounts"]
    if not args:
        print("Usage: python ingest.py <input_dir> [--with-amounts]", file=sys.stderr)
        return 2

    # --with-amounts also extracts invoice_headers from invoices and receipts (charged per page).
    reader = GeminaFileTagReader(with_amounts="--with-amounts" in sys.argv)
    documents = reader.load_data(input_dir=Path(args[0]))

    print(f"Loaded {len(documents)} document(s).\n")
    for doc in documents:
        print(f"--- {doc.metadata.get('filename')} ---")
        for key, value in doc.metadata.items():
            print(f"  {key}: {value}")
        print(doc.text)
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
