"""
find_tags.py — find the name a company uses for a number in its SEC filings.

When the app says a line is missing, the company probably files it under a
different name. This lists every name containing your search word, with its
value on (or for the quarter ending on) a date.

    python find_tags.py CVX cash 2025-03-31
    python find_tags.py BE compensation 2026-09-30

Copy a promising name into the right list in sec_data.py's VARIABLES,
then run verify.py again.
"""

import sys

import sec_data as sd

EMAIL = sd.contact_email()   # from .streamlit/secrets.toml, same as the app


def main(ticker, word, end_date):
    if EMAIL is None:
        sys.exit(f"Set your email first: SEC_CONTACT_EMAIL in {sd.SECRETS_FILE}")
    name, facts = sd.load_company(ticker, EMAIL, all_tags=True)
    print(f"{name}: names containing '{word}' with a value at {end_date}\n")
    found = 0
    for tag in sorted(facts):
        if word.lower() not in tag.lower():
            continue
        for unit, rows in facts[tag]["units"].items():
            for r in rows:
                if r["end"] != end_date:
                    continue
                period = "balance on that day" if "start" not in r else f"{r['start']} to {r['end']}"
                print(f"  {tag}\n      {r['val']:,} {unit}   ({period}, {r.get('form')})")
                found += 1
                break
    if not found:
        print("  Nothing found. Try a shorter word, or check the date is a quarter end.")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(__doc__)
    else:
        main(sys.argv[1].upper(), sys.argv[2], sys.argv[3])
