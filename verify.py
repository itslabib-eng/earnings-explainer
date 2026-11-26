"""
verify.py — checks the app's numbers against figures copied from real reports.

Run it after any change to sec_data.py:
    python verify.py            # all companies
    python verify.py AAPL MSFT  # just some

To add a company: open its earnings release, copy a few numbers into KNOWN
below (in millions of dollars, exactly as reported), and run again.
Use None for a line the app should leave blank (like gross margin for a
company that doesn't report one).

Fiscal years are the COMPANY's own. For example, Apple's fiscal 2025 Q4 ended
in September 2025, and Walmart's fiscal 2026 Q2 ended in July 2025.
"""

import sys
import time

import sec_data as sd

EMAIL = sd.contact_email()   # from .streamlit/secrets.toml, same as the app

# (ticker, fiscal year, quarter, why this one is a useful test):
#     {variable: value in $ millions from the company's own earnings release}
KNOWN = {
    # ---- The two we started with ----
    ("RIVN", 2026, 3, "Loss-making; cash flow only filed year-to-date"): {
        "Revenue": 2155, "Gross profit": 176, "Operating income": -881, "Net income": -913,
        "Operating cash flow": -758, "Capital expenditures": 366, "Free cash flow": -1124,
        "Cash and cash equivalents": 3509, "Inventory": 1779, "Accounts payable": 1038,
        "Property, plant and equipment": 5605, "Long-term debt": 4446,
        "Shareholders' equity": 5718,
    },
    ("RIVN", 2026, 2, "Previous quarter"): {
        "Revenue": 1658, "Gross profit": 179, "Operating cash flow": -487,
        "Capital expenditures": 362,
    },
    ("RIVN", 2025, 3, "Year-ago quarter"): {
        "Revenue": 1558, "Gross profit": 24, "Net income": -1173,
        "Operating cash flow": 26, "Capital expenditures": 447,
    },
    ("BE", 2026, 3, "Splits SG&A into two lines"): {
        "Revenue": 1235.8, "Gross margin": 0.338, "Operating cash flow": -27,
    },
    ("BE", 2025, 3, "Year-ago quarter"): {"Revenue": 519.0},

    # ---- Big tech ----
    ("AAPL", 2025, 4, "Q4 from the annual report; fiscal year ends in September"): {
        "Revenue": 102466, "Cost of revenue": 54125, "Gross profit": 48341,
        "Operating income": 32427, "Net income": 27466, "Cash and cash equivalents": 35934,
        "Total assets": 359241, "Shareholders' equity": 73733,
    },
    ("MSFT", 2026, 1, "Fiscal year ends in June"): {
        "Revenue": 77673, "Gross profit": 53630, "Operating income": 37961,
        "Net income": 27747, "Operating cash flow": 45057,
        "Cash and cash equivalents": 28849, "Total assets": 636351,
    },
    ("AMZN", 2024, 4, "Calendar Q4 from the annual report"): {
        "Revenue": 187792, "Operating income": 21203, "Net income": 20004,
        "Operating cash flow": 45636, "Capital expenditures": 27834,
        "Cash and cash equivalents": 78779, "Total assets": 624894,
        "Shareholders' equity": 285970,
    },
    ("GOOGL", 2025, 1, "Q1: no year-to-date subtraction needed"): {
        "Revenue": 90234, "Operating income": 30606, "Net income": 34540,
        "Operating cash flow": 36150, "Capital expenditures": 17197,
        "Cash and cash equivalents": 23264, "Total assets": 475374,
        "Shareholders' equity": 345267,
    },
    ("META", 2025, 3, "One-off tax charge: net income far below operating income"): {
        "Revenue": 51242, "Operating income": 20535, "Net income": 2709,
        "Operating cash flow": 29999, "Capital expenditures": 18829,
        "Cash and cash equivalents": 10187, "Total assets": 303844,
        "Shareholders' equity": 194066,
    },
    ("NVDA", 2026, 2, "Fiscal year ends in January"): {
        "Revenue": 46743, "Cost of revenue": 12890, "Gross profit": 33853,
        "Operating income": 28440, "Net income": 26422, "Operating cash flow": 15365,
        "Total assets": 140740, "Shareholders' equity": 100131,
    },
    ("NVDA", 2027, 2, "A recent 2026 quarter"): {
        "Revenue": 96221, "Gross profit": 72142, "Operating income": 63734,
        "Net income": 59688, "Operating cash flow": 24077, "Total assets": 320272,
        "Shareholders' equity": 228984,
    },
    ("NFLX", 2024, 4, "Reports in thousands, not millions"): {
        "Revenue": 10246.513, "Cost of revenue": 5767.364, "Operating income": 2272.766,
        "Net income": 1868.607, "Operating cash flow": 1536.894,
        "Cash and cash equivalents": 7804.733, "Total assets": 53630.374,
    },
    ("ORCL", 2026, 1, "Fiscal year ends in May"): {
        "Revenue": 14926, "Operating income": 4277, "Net income": 2927,
        "Cash and cash equivalents": 10445, "Total assets": 180449,
    },

    # ---- Retail and consumer ----
    ("WMT", 2026, 2, "Fiscal year ends in January; cash flow only six-month"): {
        "Revenue": 177402, "Operating income": 7286, "Net income": 7026,
        "Cash and cash equivalents": 9431, "Total assets": 270837,
        "Shareholders' equity": 90110,
    },
    ("COST", 2025, 4, "16-week quarter, 52-week fiscal year ending August"): {
        "Revenue": 86156, "Operating income": 3341, "Net income": 2610,
        "Cash and cash equivalents": 14161, "Total assets": 77099,
    },
    ("HD", 2025, 3, "Fiscal year ends around February 1"): {
        "Revenue": 41352, "Cost of revenue": 27537, "Gross profit": 13815,
        "Operating income": 5353, "Net income": 3601, "Cash and cash equivalents": 1684,
        "Inventory": 26203, "Total assets": 106274, "Shareholders' equity": 12116,
    },
    ("NKE", 2026, 1, "Fiscal year ends in May"): {
        "Revenue": 11720, "Cost of revenue": 6777, "Gross profit": 4943,
        "Net income": 727, "Cash and cash equivalents": 7024, "Inventory": 8114,
        "Accounts receivable": 4962, "Total assets": 37334,
        "Shareholders' equity": 13468,
    },
    ("KO", 2025, 3, "Has minority owners: net income attributable differs"): {
        "Revenue": 12455, "Cost of revenue": 4797, "Gross profit": 7658,
        "Operating income": 3982, "Net income": 3696,
    },
    ("PG", 2025, 4, "Q4 from the annual report; fiscal year ends in June"): {
        "Revenue": 20889, "Cost of revenue": 10631, "Gross profit": 10258,
        "Operating income": 4355, "Net income": 3615,
    },

    # ---- Energy, industrials, healthcare, banking ----
    ("XOM", 2025, 2, "Oil major: 'revenue' includes other income"): {
        "Revenue": 81506, "Net income": 7082, "Operating cash flow": 11550,
        "Capital expenditures": 6283, "Cash and cash equivalents": 14352,
        "Total assets": 447597,
    },
    ("CVX", 2025, 1, "Oil major"): {
        "Revenue": 47610, "Net income": 3500, "Cash and cash equivalents": 4638,
        "Total assets": 256397,
    },
    ("TSLA", 2025, 2, "Carmaker, like Rivian"): {
        "Revenue": 22496, "Gross profit": 3878, "Operating income": 923,
        "Net income": 1172, "Operating cash flow": 2540, "Capital expenditures": 2394,
        "Total assets": 128567,
    },
    ("BA", 2025, 3, "Big operating loss"): {
        "Revenue": 23270, "Operating income": -4781, "Net income": -5337,
        "Operating cash flow": 1123, "Cash and cash equivalents": 6173,
        "Total assets": 150023,
    },
    ("JNJ", 2024, 4, "Q4 from the annual report"): {
        "Revenue": 22520, "Net income": 3431,
    },
    ("PFE", 2025, 3, "Pharma: large R&D"): {
        "Revenue": 16654, "Cost of revenue": 4172, "Research and development": 2546,
        "Net income": 3541,
    },
    ("JPM", 2025, 2, "Bank: no gross profit or current assets. Figure is rounded"): {
        "Net income": 15000,
    },
    ("MCD", 2025, 3, "No gross profit; only part of its costs filed as 'cost of goods'"): {
        "Revenue": 7078, "Operating income": 3357, "Net income": 2278,
        "Gross profit": None, "Gross margin": None,
    },
    ("MA", 2026, 3, "Payment network: no cost of revenue at all, so no gross margin"): {
        "Gross profit": None, "Gross margin": None,
    },
}


def matches(app_value, report_value, name):
    """Reports round numbers, so allow 0.5% (or $1M, or 0.2 points for ratios)."""
    if report_value is None:                                   # should be left blank
        return app_value is None
    if app_value is None:
        return False
    if sd.UNITS.get(name) != "USD":
        return abs(app_value - report_value) <= 0.002          # a ratio like 0.338
    report_dollars = report_value * 1e6
    return abs(app_value - report_dollars) <= max(0.005 * abs(report_dollars), 1e6)


def show(value, name):
    if value is None:
        return "missing"
    if sd.UNITS.get(name) != "USD":
        return f"{value:.3f}"
    return f"{value / 1e6:,.1f}"


def main(only=None):
    if EMAIL is None:
        sys.exit(f"Set your email first: SEC_CONTACT_EMAIL in {sd.SECRETS_FILE}")
    print(f"Using sec_data.py version {getattr(sd, 'VERSION', 'old (before 2026-11-25c)')}")
    facts_cache = {}
    passed = failed = missing = 0
    problems = []
    for (ticker, year, quarter, why), expected in KNOWN.items():
        if only and ticker not in only:
            continue
        try:
            if ticker not in facts_cache:
                _, facts_cache[ticker] = sd.load_company(ticker, EMAIL)
                time.sleep(0.2)          # stay well under the SEC's 10 requests/second
            end, values = sd.quarter_values(facts_cache[ticker], year, quarter)
        except Exception as e:
            print(f"\n{ticker} fiscal {year} Q{quarter}: could not load ({e})")
            problems.append(f"{ticker} {year} Q{quarter}: could not load")
            failed += len(expected)
            continue

        print(f"\n{ticker} fiscal {year} Q{quarter} — {why}")
        if end is None:
            print("  QUARTER NOT FOUND")
            problems.append(f"{ticker} {year} Q{quarter}: quarter not found")
            failed += len(expected)
            continue
        print(f"  quarter ends {end}")
        for name, report_value in expected.items():
            app_value = values.get(name)
            ok = matches(app_value, report_value, name)
            shown_report = "blank" if report_value is None else f"{report_value:,}"
            if ok:
                passed += 1
                status = "PASS"
            elif report_value is None:
                failed += 1
                status = "FAIL"
                problems.append(f"{ticker} {year} Q{quarter}: {name} should be blank, "
                                f"app shows {show(app_value, name)}")
            elif app_value is None:
                missing += 1
                status = "MISS"
                problems.append(f"{ticker} {year} Q{quarter}: {name} missing")
            else:
                failed += 1
                status = "FAIL"
                problems.append(f"{ticker} {year} Q{quarter}: {name} "
                                f"report {report_value:,} vs app {show(app_value, name)}")
            print(f"  {status}  {name:<30} report {shown_report:>12}   app {show(app_value, name):>12}")
        for ok, msg in sd.quality_checks(values):
            if not ok:
                print(f"  CHECK FAILED: {msg}")

    print("\n" + "=" * 60)
    print(f"{passed} passed, {failed} wrong, {missing} missing")
    if problems:
        print("\nTo look into:")
        for p in problems:
            print("  -", p)


if __name__ == "__main__":
    main(set(a.upper() for a in sys.argv[1:]) or None)
