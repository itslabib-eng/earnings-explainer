"""
sec_data.py

Everything to do with the numbers:
  1. download a company's filings from the SEC
  2. pick out one quarter's values
  3. work out the ratios
  4. flag warning signs
The web page (app.py) imports this file. No Streamlit code lives here,
so you can also use it from any other Python script.
"""

import os
import re
import threading
import time
import tomllib
from collections import Counter, deque
from pathlib import Path
from datetime import date, timedelta

import requests

VERSION = "2026-11-26f" # printed by verify.py, so you can tell which file is running

# ---------------------------------------------------------
# The variables we pull: (report, name, kind, unit, [SEC names to try])
#   "flow"     = money over the quarter (income statement, cash flow)
#   "snapshot" = value on the last day of the quarter (balance sheet)
#   "average"  = per-share / average figures (can't be subtracted)
# ---------------------------------------------------------
VARIABLES = [
    # Income statement
    ("Income statement", "Revenue", "flow", "USD", [
        "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
        "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet"]),
    ("Income statement", "Cost of revenue", "flow", "USD", [
        "CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold"]),
    ("Income statement", "Gross profit", "flow", "USD", ["GrossProfit"]),
    ("Income statement", "Research and development", "flow", "USD", [
        "ResearchAndDevelopmentExpense",
        "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost"]),
    ("Income statement", "Selling, general and admin", "flow", "USD", [
        "SellingGeneralAndAdministrativeExpense"]),
    ("Income statement", "Sales and marketing", "flow", "USD", [
        "SellingAndMarketingExpense", "SellingExpense"]),
    ("Income statement", "General and admin", "flow", "USD", [
        "GeneralAndAdministrativeExpense"]),
    ("Income statement", "Operating income", "flow", "USD", ["OperatingIncomeLoss"]),
    ("Income statement", "Interest expense", "flow", "USD", [
        "InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"]),
    ("Income statement", "Income tax", "flow", "USD", ["IncomeTaxExpenseBenefit"]),
    ("Income statement", "Net income", "flow", "USD", [
        "NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic", "ProfitLoss"]),
    ("Income statement", "Earnings per share", "average", "USD/shares", [
        "EarningsPerShareBasic", "EarningsPerShareBasicAndDiluted"]),
    ("Income statement", "Share count", "average", "shares", [
        "WeightedAverageNumberOfSharesOutstandingBasic",
        "WeightedAverageNumberOfShareOutstandingBasicAndDiluted"]),

    # Balance sheet
    ("Balance sheet", "Cash and cash equivalents", "snapshot", "USD", [
        "CashAndCashEquivalentsAtCarryingValue", "Cash", "CashAndDueFromBanks"]),
    ("Balance sheet", "Short-term investments", "snapshot", "USD", [
        "ShortTermInvestments", "AvailableForSaleSecuritiesDebtSecuritiesCurrent",
        "MarketableSecuritiesCurrent"]),
    ("Balance sheet", "Accounts receivable", "snapshot", "USD", [
        "AccountsReceivableNetCurrent", "ReceivablesNetCurrent"]),
    ("Balance sheet", "Inventory", "snapshot", "USD", [
        "InventoryNet", "InventoryFinishedGoodsNetOfReserves", "InventoryFinishedGoods",
        "RetailRelatedInventoryMerchandise"]),
    ("Balance sheet", "Current assets", "snapshot", "USD", ["AssetsCurrent"]),
    ("Balance sheet", "Property, plant and equipment", "snapshot", "USD", [
        "PropertyPlantAndEquipmentNet",
        "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization"]),
    ("Balance sheet", "Goodwill", "snapshot", "USD", ["Goodwill"]),
    ("Balance sheet", "Intangible assets", "snapshot", "USD", [
        "IntangibleAssetsNetExcludingGoodwill", "FiniteLivedIntangibleAssetsNet"]),
    ("Balance sheet", "Total assets", "snapshot", "USD", ["Assets"]),
    ("Balance sheet", "Accounts payable", "snapshot", "USD", ["AccountsPayableCurrent"]),
    ("Balance sheet", "Current liabilities", "snapshot", "USD", ["LiabilitiesCurrent"]),
    ("Balance sheet", "Long-term debt", "snapshot", "USD", [
        "LongTermDebtNoncurrent", "LongTermDebt", "ConvertibleNotesPayable"]),
    ("Balance sheet", "Total liabilities", "snapshot", "USD", ["Liabilities"]),
    ("Balance sheet", "Shareholders' equity", "snapshot", "USD", [
        "StockholdersEquity",
        "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"]),
    ("Balance sheet", "Accumulated deficit", "snapshot", "USD", [
        "RetainedEarningsAccumulatedDeficit"]),

    # Cash flow statement
    ("Cash flow statement", "Depreciation", "flow", "USD", [
        "DepreciationDepletionAndAmortization", "DepreciationAmortizationAndAccretionNet",
        "DepreciationAndAmortization", "Depreciation"]),
    ("Cash flow statement", "Stock-based compensation", "flow", "USD", [
        "ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"]),
    ("Cash flow statement", "Operating cash flow", "flow", "USD", [
        "NetCashProvidedByUsedInOperatingActivities"]),
    ("Cash flow statement", "Capital expenditures", "flow", "USD", [
        "PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"]),
    ("Cash flow statement", "Investing cash flow", "flow", "USD", [
        "NetCashProvidedByUsedInInvestingActivities"]),
    ("Cash flow statement", "Financing cash flow", "flow", "USD", [
        "NetCashProvidedByUsedInFinancingActivities"]),

    # Not shown in the tables: only used by the correctness checks
    ("Checks", "Liabilities and equity (reported total)", "snapshot", "USD", [
        "LiabilitiesAndStockholdersEquity"]),
    ("Checks", "Change in cash (reported)", "flow", "USD", [
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncludingExchangeRateEffect",
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseExcludingExchangeRateEffect",
        "CashAndCashEquivalentsPeriodIncreaseDecrease"]),
    ("Checks", "Exchange rate effect on cash", "flow", "USD", [
        "EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
        "EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsIncludingDisposalGroupAndDiscontinuedOperations",
        "EffectOfExchangeRateOnCashAndCashEquivalents"]),
    # Some companies (like Chevron) only file cash *including* restricted cash,
    # so we subtract the restricted parts to get plain cash.
    ("Checks", "Cash including restricted cash", "snapshot", "USD", [
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"]),
    ("Checks", "Restricted cash (current)", "snapshot", "USD", [
        "RestrictedCashCurrent", "RestrictedCashAndCashEquivalentsAtCarryingValue"]),
    ("Checks", "Restricted cash (non-current)", "snapshot", "USD", [
        "RestrictedCashNoncurrent", "RestrictedCashAndCashEquivalentsNoncurrent"]),
    # Equity that isn't the shareholders': needed to work out total liabilities
    # correctly when a company doesn't file that line itself.
    ("Checks", "Minority interest", "snapshot", "USD", ["MinorityInterest"]),
    ("Checks", "Temporary equity", "snapshot", "USD", [
        "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests",
        "TemporaryEquityCarryingAmountAttributableToParent",
        "RedeemableNoncontrollingInterestEquityCarryingAmount"]),
]

VARIABLES_BY_NAME = {v[1]: v for v in VARIABLES}
UNITS = {name: unit for _, name, _, unit, _ in VARIABLES}
NEEDED_TAGS = {t for *_, tags in VARIABLES for t in tags} | {
    "Assets", "AssetsCurrent", "StockholdersEquity", "LiabilitiesAndStockholdersEquity"}
REPORT_OF = {name: report for report, name, _, _, _ in VARIABLES}

# Plain-English definitions, shown on the page
DEFINITIONS = {
    "Revenue": "All the money customers paid for products and services.",
    "Cost of revenue": "What it cost to make and deliver what was sold.",
    "Gross profit": "Revenue minus cost of revenue: what's left after making the product.",
    "Research and development": "Spending on designing new products and technology.",
    "Selling, general and admin": "Running costs: office staff, marketing, sales teams, rent.",
    "Sales and marketing": "The selling half of SG&A, for companies that split it.",
    "General and admin": "The office/overhead half of SG&A.",
    "Operating income": "Profit from running the business, before interest and taxes.",
    "Interest expense": "What the company pays on its loans.",
    "Income tax": "Taxes on profit. A negative number is a tax benefit.",
    "Net income": "The final profit or loss after every cost. The bottom line.",
    "Earnings per share": "Net income divided by the number of shares.",
    "Share count": "How many shares exist. If it grows, each share owns a smaller slice.",
    "Cash and cash equivalents": "Money in the bank, or as good as cash.",
    "Short-term investments": "Safe investments that can quickly become cash.",
    "Accounts receivable": "Money customers owe for things already delivered.",
    "Inventory": "Parts and products sitting around, not yet sold.",
    "Current assets": "Everything that can turn into cash within a year.",
    "Property, plant and equipment": "Factories, machines and buildings, after depreciation.",
    "Goodwill": "Extra paid when buying another company, above its assets' value.",
    "Intangible assets": "Non-physical value like patents and brands.",
    "Total assets": "Everything the company owns.",
    "Accounts payable": "Bills owed to suppliers that haven't been paid yet.",
    "Current liabilities": "Everything owed within a year.",
    "Long-term debt": "Loans and bonds due after more than a year.",
    "Total liabilities": "Everything the company owes.",
    "Shareholders' equity": "Assets minus liabilities: the owners' share.",
    "Accumulated deficit": "All past profits and losses added up. Negative = more losses than profits.",
    "Depreciation": "Equipment cost spread over its life. A paper cost, not cash leaving.",
    "Stock-based compensation": "Paying staff in shares. A paper cost that dilutes shareholders.",
    "Operating cash flow": "Real cash brought in or burned by the day-to-day business.",
    "Capital expenditures": "Cash spent on factories and equipment (shown as a positive number).",
    "Investing cash flow": "All cash spent on or received from long-term investments.",
    "Financing cash flow": "Cash from borrowing or selling shares, minus repayments and dividends.",
    "Gross margin": "Gross profit ÷ revenue. Cents left per dollar of sales after making the product.",
    "Operating margin": "Operating income ÷ revenue. Cents left after all running costs.",
    "Net margin": "Net income ÷ revenue. Cents of final profit per dollar of sales.",
    "EBITDA": "Operating income + depreciation. Rough operating profit, ignoring paper costs.",
    "Free cash flow": "Operating cash flow − capex. Cash left after running and growing the business.",
    "Current ratio": "Current assets ÷ current liabilities. Above 1 = can pay this year's bills.",
    "Debt to equity": "Long-term debt ÷ equity. Borrowed money vs owners' money.",
    "Interest coverage": "Operating income ÷ interest. How many times profit covers interest.",
    "Return on equity (annualized)": "Net income × 4 ÷ equity. Profit produced by owners' money.",
    "Cash runway (quarters)": "Cash ÷ quarterly cash burn. Quarters until money runs out.",
}

# ---------------------------------------------------------
# Talking to the SEC
# ---------------------------------------------------------
PLACEHOLDER_EMAIL = "your_email@example.com"
SECRETS_FILE = Path(__file__).parent / ".streamlit" / "secrets.toml"


def contact_email():
    """
    The email sent to the SEC with every request. The SEC wants to know who
    runs a tool, so this is YOUR email (not your visitors'). Set it once:
      - locally, in .streamlit/secrets.toml:   SEC_CONTACT_EMAIL = "you@yourmail.com"
      - or as an environment variable called SEC_CONTACT_EMAIL
        (Streamlit Community Cloud turns its secrets settings into these)
    Returns None if it isn't set, or is still the example.
    """
    email = os.environ.get("SEC_CONTACT_EMAIL", "").strip()
    if not email and SECRETS_FILE.exists():
        with open(SECRETS_FILE, "rb") as f:
            email = str(tomllib.load(f).get("SEC_CONTACT_EMAIL", "")).strip()
    if "@" not in email or email == PLACEHOLDER_EMAIL:
        return None
    return email


def _headers(email):
    return {"User-Agent": f"Earnings explainer {email}"}


# ---------------------------------------------------------
# Staying under the SEC's limit of 10 requests per second.
# Every request from this program, from every visitor, goes through one gate
# that lets at most MAX_PER_SECOND through. Extra requests wait their turn for
# a fraction of a second instead of getting the whole site blocked for 10 minutes.
#
# The `if ... not in globals()` lines keep the gate (and the cached ticker list)
# when app.py reloads this file after an edit, instead of starting fresh.
# ---------------------------------------------------------
MAX_PER_SECOND = 8                      # a little under the SEC's 10, to be safe
if "_GATE" not in globals():
    _GATE = threading.Lock()            # one request at a time through the gate
    _RECENT = deque()                   # when the last few requests went out


def _wait_for_turn():
    with _GATE:
        while True:
            now = time.monotonic()
            while _RECENT and now - _RECENT[0] >= 1:
                _RECENT.popleft()       # forget requests older than a second
            if len(_RECENT) < MAX_PER_SECOND:
                _RECENT.append(now)
                return
            time.sleep(1 - (now - _RECENT[0]) + 0.01)   # until the oldest is a second old


def _get(url, email, timeout, not_found="Not found at the SEC"):
    """Download JSON from the SEC, with errors a person can act on."""
    _wait_for_turn()
    r = requests.get(url, headers=_headers(email), timeout=timeout)
    if r.status_code == 403:
        raise ValueError("The SEC refused the request. Check that SEC_CONTACT_EMAIL in "
                         ".streamlit/secrets.toml is a real email. If it keeps happening, "
                         "wait 10 minutes: the SEC briefly blocks anyone making too many "
                         "requests.")
    if r.status_code == 404:
        raise ValueError(not_found)
    r.raise_for_status()
    return r.json()


# The SEC's list of every ticker (about 1 MB). It barely changes, so it's
# downloaded once a day and shared by the company picker and get_cik.
TICKER_LIST_MAX_AGE = 24 * 3600         # seconds
if "_TICKERS" not in globals():
    _TICKERS = {"data": None, "fetched": 0.0}
    _TICKERS_LOCK = threading.Lock()


def _ticker_list(email):
    with _TICKERS_LOCK:                 # if 12 visitors arrive at once, only one downloads it
        if _TICKERS["data"] is None or time.time() - _TICKERS["fetched"] > TICKER_LIST_MAX_AGE:
            _TICKERS["data"] = _get("https://www.sec.gov/files/company_tickers.json", email, 30)
            _TICKERS["fetched"] = time.time()
        return _TICKERS["data"]


def company_list(email):
    """
    Every company with a ticker at the SEC, as a list of (ticker, name),
    roughly biggest first (that's how the SEC orders its file).
    Names the SEC stores in capitals ("MCDONALDS CORP") are made readable.
    """
    data = _ticker_list(email)
    out, seen = [], set()
    for c in data.values():
        ticker, name = c["ticker"].upper(), c["title"].strip()
        if ticker in seen:
            continue
        seen.add(ticker)
        out.append((ticker, FRIENDLY_NAMES.get(ticker) or clean_name(name)))
    return out


# The names people actually use, for companies whose SEC name is hard to find
# ("MCDONALDS CORP", "AMAZON COM INC"). Add more here any time.
FRIENDLY_NAMES = {
    "AAPL": "Apple", "MSFT": "Microsoft", "GOOGL": "Alphabet (Google), class A",
    "GOOG": "Alphabet (Google), class C", "AMZN": "Amazon", "META": "Meta (Facebook)",
    "NVDA": "Nvidia", "TSLA": "Tesla", "BRK-B": "Berkshire Hathaway, class B",
    "BRK-A": "Berkshire Hathaway, class A", "JPM": "JPMorgan Chase", "V": "Visa",
    "MA": "Mastercard", "WMT": "Walmart", "COST": "Costco", "HD": "Home Depot",
    "MCD": "McDonald's", "KO": "Coca-Cola", "PEP": "PepsiCo", "PG": "Procter & Gamble",
    "JNJ": "Johnson & Johnson", "PFE": "Pfizer", "XOM": "ExxonMobil", "CVX": "Chevron",
    "DIS": "Disney", "NFLX": "Netflix", "NKE": "Nike", "SBUX": "Starbucks", "BA": "Boeing",
    "ORCL": "Oracle", "CRM": "Salesforce", "ADBE": "Adobe", "INTC": "Intel", "AMD": "AMD",
    "IBM": "IBM", "CSCO": "Cisco", "T": "AT&T", "VZ": "Verizon", "BAC": "Bank of America",
    "WFC": "Wells Fargo", "GS": "Goldman Sachs", "MS": "Morgan Stanley", "UBER": "Uber",
    "ABNB": "Airbnb", "SPOT": "Spotify", "RIVN": "Rivian", "F": "Ford", "GM": "General Motors",
    "TGT": "Target", "LOW": "Lowe's", "CMG": "Chipotle", "BE": "Bloom Energy",
}


def clean_name(name):
    """
    Make an SEC company name readable: 'THOMSON REUTERS CORP /CAN/' -> 'Thomson Reuters Corp'.
    The /CAN/, /DE/ endings say where the company is registered, which isn't needed here.
    """
    name = re.sub(r"\s*/\s*([A-Za-z.]{1,6}\s*/?)?\s*$", "", name.strip())
    return name.title() if name.isupper() else name


def get_cik(ticker, email):
    """Ticker -> (10-digit SEC id, company name). Uses the shared daily ticker list."""
    data = _ticker_list(email)
    for c in data.values():
        if c["ticker"].upper() == ticker.upper():
            return str(c["cik_str"]).zfill(10), c["title"]
    raise ValueError(f"Ticker {ticker} not found at the SEC")


def get_facts(cik, email, all_tags=False):
    """The numbers the company has reported (only the names we use, unless all_tags)."""
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
    data = _get(url, email, 60, "The SEC has no financial statements for this company "
                                "(it may be a fund, or too new to have filed).")
    everything = data["facts"].get("us-gaap", {})
    if all_tags:
        return everything
    return {tag: everything[tag] for tag in NEEDED_TAGS if tag in everything}


# Companies that reorganized under a new parent company. The ticker now
# points to the new company, but older reports were filed by the original
# one, so we combine both. Add more here if a ticker suddenly loses its history.
PREDECESSORS = {
    "XOM": ["0000034088"],   # Exxon Mobil Corporation, before ExxonMobil Holdings Corp
}


def load_company(ticker, email, all_tags=False):
    """
    (company name, facts) for a ticker, including any predecessor company's filings.
    Use this instead of calling get_cik and get_facts yourself.
    """
    cik, name = get_cik(ticker, email)
    facts = get_facts(cik, email, all_tags)
    for old_cik in PREDECESSORS.get(ticker.upper(), []):
        try:
            old = get_facts(old_cik, email, all_tags)
        except Exception:
            continue
        for tag, data in old.items():
            merged = facts.setdefault(tag, {"units": {}})
            for unit, rows in data.get("units", {}).items():
                existing = merged["units"].setdefault(unit, [])
                seen = {(r.get("start"), r["end"], r.get("accn")) for r in existing}
                existing.extend(r for r in rows if (r.get("start"), r["end"], r.get("accn")) not in seen)
    return name, facts


# ---------------------------------------------------------
# Helpers
# ---------------------------------------------------------
def _d(text):
    return date.fromisoformat(text)


def _days(row):
    return (_d(row["end"]) - _d(row["start"])).days


def _rows(facts, tag, unit):
    return facts.get(tag, {}).get("units", {}).get(unit, [])


def _first_reported(rows):
    """
    The number as the company first reported it.

    The same quarter shows up again in later filings (as last year's comparison),
    sometimes restated. Learners check the app against the original earnings
    release, so we take the earliest 10-Q/10-K that carries the number.
    """
    if not rows:
        return None
    own = [r for r in rows if str(r.get("form", "")).startswith(("10-Q", "10-K"))] or rows
    first = min(own, key=lambda r: r["filed"])
    latest = max(own, key=lambda r: r["filed"])
    # A real restatement nudges a number. A jump of 50x or more is a typo in the
    # original tagging, later fixed. (Bloom Energy once filed EPS of -100
    # instead of -0.10.) Then the corrected number is the right one.
    if first["val"] and latest["val"] and not (1 / 50 < abs(first["val"] / latest["val"]) < 50):
        return latest
    return first


def _as_of(rows, filed):
    """The latest version of a number known on a given filing date."""
    known = [r for r in rows if r["filed"] <= filed]
    return max(known, key=lambda r: r["filed"]) if known else _first_reported(rows)


def _one_quarter(row):
    # Most quarters are 13 weeks (~91 days), but some retailers like Costco
    # use 12- and 16-week quarters, so accept anything from 10 to 17 weeks.
    return 70 <= _days(row) <= 120


def previous_quarter(year, quarter):
    return (year, quarter - 1) if quarter > 1 else (year - 1, 4)


# ---------------------------------------------------------
# Finding the quarter and its values
# ---------------------------------------------------------
BALANCE_TAGS = ("Assets", "AssetsCurrent", "StockholdersEquity", "LiabilitiesAndStockholdersEquity")


def fiscal_calendar(facts):
    """
    Learns the company's fiscal year from its annual reports (10-Ks):
      - which day the fiscal year ends (e.g. May 31 for Oracle)
      - how the company names its years. Most name a year after the calendar
        year it ends in (Oracle's fiscal 2026 ends May 2026). Some retailers
        name it after the year it starts in (Home Depot's fiscal 2025 ends
        Feb 2026). We take a majority vote across all 10-Ks, so one
        mislabelled filing can't throw it off.
    Returns (offset, month, day), or None if the company has no 10-K yet.
    """
    per_filing = {}
    for tag in BALANCE_TAGS:
        for r in _rows(facts, tag, "USD"):
            if r.get("form") in ("10-K", "10-K/A") and r.get("fp") == "FY" and r.get("fy"):
                key, e = r.get("accn") or r["end"], _d(r["end"])
                if key not in per_filing or e > per_filing[key][0]:
                    per_filing[key] = (e, r["fy"])
    if not per_filing:
        return None
    ends = [e for e, _ in per_filing.values()]
    offset = Counter(e.year - fy for e, fy in per_filing.values()).most_common(1)[0][0]
    # Use the year-end month most filings agree on, so one odd date can't throw it off.
    # 52/53-week companies end on slightly different days each year, so take the middle day.
    month = Counter(e.month for e in ends).most_common(1)[0][0]
    days = sorted(e.day for e in ends if e.month == month)
    return offset, month, days[len(days) // 2]


def _find_by_label(facts, year, quarter):
    """Old method: trust the fiscal-year labels in the filings."""
    period = "FY" if quarter == 4 else f"Q{quarter}"
    forms = ("10-K", "10-K/A") if quarter == 4 else ("10-Q", "10-Q/A")
    ends = [row["end"] for tag in BALANCE_TAGS for row in _rows(facts, tag, "USD")
            if row.get("fy") == year and row.get("fp") == period and row.get("form") in forms]
    return _d(max(ends)) if ends else None


def find_quarter_end(facts, year, quarter):
    """
    Last day of the fiscal quarter, or None if not filed.

    Filings carry fiscal-year labels, but some companies label them
    inconsistently (that's what broke Oracle). So we work out roughly when
    the quarter should end from the company's fiscal calendar, then pick the
    actual balance-sheet date closest to it.
    """
    cal = fiscal_calendar(facts)
    if cal is None:
        return _find_by_label(facts, year, quarter)
    expected = _expected_end(cal, year, quarter)
    dates = {_d(r["end"]) for tag in BALANCE_TAGS for r in _rows(facts, tag, "USD")
             if "start" not in r and r.get("form", "").startswith(("10-Q", "10-K"))}
    near = [e for e in dates if abs((e - expected).days) <= 45]
    if near:
        return min(near, key=lambda e: abs((e - expected).days))
    # Nothing near the expected date. The labels may still find it (for example
    # if the company changed its fiscal year), but only accept the answer if it
    # isn't a date that belongs to a different quarter. Otherwise a mislabelled
    # filing would show an old quarter as one that hasn't been filed yet.
    by_label = _find_by_label(facts, year, quarter)
    if by_label is None:
        return None
    for y in (year - 1, year, year + 1):
        for q in (1, 2, 3, 4):
            if (y, q) != (year, quarter) and abs((by_label - _expected_end(cal, y, q)).days) <= 45:
                return None
    return by_label


def _expected_end(cal, year, quarter):
    """Roughly when a fiscal quarter should end, from the fiscal calendar."""
    offset, month, day = cal
    year_end = date(year + offset, month, min(day, 28))
    return year_end - timedelta(days=round(91.3 * (4 - quarter)))


def _snapshot(rows, end):
    m = [r for r in rows if "start" not in r and _d(r["end"]) == end]
    return _first_reported(m)["val"] if m else None


def _average(rows, end):
    m = [r for r in rows if "start" in r and _d(r["end"]) == end and _one_quarter(r)]
    return _first_reported(m)["val"] if m else None


def _year_to_date_pair(rows, end):
    """
    (longest year-to-date row ending at `end`, the year-to-date row ending one
    quarter earlier with the same start), or None. The earlier one is taken as
    it was known when the later one was filed, so both are on the same basis.
    """
    longer = [r for r in rows if "start" in r and _d(r["end"]) == end and _days(r) > 120]
    if not longer:
        return None
    longest = max(_days(r) for r in longer)
    ytd_now = _first_reported([r for r in longer if _days(r) == longest])
    start = _d(ytd_now["start"])
    before = [r for r in rows if "start" in r and abs((_d(r["start"]) - start).days) <= 7
              and 70 <= (end - _d(r["end"])).days <= 120]
    if not before:
        return None
    return ytd_now, _as_of(before, ytd_now["filed"])


def _flow(rows, end):
    """One quarter's amount, subtracting year-to-date figures when needed."""
    three = [r for r in rows if "start" in r and _d(r["end"]) == end and _one_quarter(r)]
    if three:
        return _first_reported(three)["val"]
    pair = _year_to_date_pair(rows, end)
    return pair[0]["val"] - pair[1]["val"] if pair else None


def _share_count_from_year(rows, end):
    """
    Estimate one quarter's average share count from longer averages.

    Annual reports give the share count for the whole year, not for Q4 alone,
    and averages can't simply be subtracted. But an average over 12 months is
    (roughly) a day-weighted mix of the 9-month average and the Q4 average, so:
        Q4 = (12-month avg × its days − 9-month avg × its days) ÷ Q4's days
    """
    pair = _year_to_date_pair(rows, end)
    if pair is None:
        return None
    whole, part = pair
    q_days = _days(whole) - _days(part)
    if q_days <= 0:
        return None
    return (whole["val"] * _days(whole) - part["val"] * _days(part)) / q_days


_READERS = {"flow": _flow, "snapshot": _snapshot, "average": _average}


def quarter_values(facts, year, quarter):
    """
    Returns (quarter_end, {variable: value}) for one quarter,
    or (None, {}) if that quarter hasn't been filed.
    """
    end = find_quarter_end(facts, year, quarter)
    if end is None:
        return None, {}
    values, source = {}, {}
    for _, name, kind, unit, tags in VARIABLES:
        values[name] = None
        for tag in tags:
            v = _READERS[kind](_rows(facts, tag, unit), end)
            if v is not None:
                values[name], source[name] = v, tag
                break
    calculated = set()
    if values["Share count"] is None:
        for tag in VARIABLES_BY_NAME["Share count"][4]:
            v = _share_count_from_year(_rows(facts, tag, "shares"), end)
            if v is not None:
                values["Share count"] = v
                calculated.add("Share count")
                break
    filled, not_reported = _fill_gaps(values, source)
    values.update(ratios(values))
    # Lines the app worked out itself instead of reading from the filing.
    # The page marks them, and the data checks don't use them to "check" themselves.
    values["_calculated"] = calculated | filled
    # Lines this company doesn't report and that can't be worked out reliably,
    # with the reason, so the page can explain the gap instead of showing a bare "—"
    why = {}
    if "Gross profit" in not_reported:
        why["Gross profit"] = why["Gross margin"] = GROSS_PARTIAL
    elif (values["Gross profit"] is None and values["Revenue"] is not None
          and values["Cost of revenue"] is None):
        not_reported.add("Gross profit")
        why["Gross profit"] = why["Gross margin"] = GROSS_NO_COST
    if "Gross profit" in not_reported:
        not_reported.add("Gross margin")
    values["_not_reported"] = not_reported
    values["_why"] = why
    return end, values


def _fill_gaps(v, source):
    """
    Calculate missing lines from other lines.
    Returns (names it filled in, names it deliberately left blank).
    """
    filled, not_reported = set(), set()

    def have(*names):
        return all(v.get(n) is not None for n in names)

    def put(name, value):
        v[name] = value
        filled.add(name)

    if v["Cash and cash equivalents"] is None and have("Cash including restricted cash") and (
            have("Restricted cash (current)") or have("Restricted cash (non-current)")):
        put("Cash and cash equivalents", v["Cash including restricted cash"]
            - (v.get("Restricted cash (current)") or 0)
            - (v.get("Restricted cash (non-current)") or 0))
    if v["Selling, general and admin"] is None and have("Sales and marketing", "General and admin"):
        put("Selling, general and admin", v["Sales and marketing"] + v["General and admin"])
    if v["Gross profit"] is None and have("Revenue", "Cost of revenue"):
        gross = v["Revenue"] - v["Cost of revenue"]
        if _cost_line_is_partial(v, gross):
            not_reported.add("Gross profit")
        else:
            put("Gross profit", gross)
    if v["Total liabilities"] is None and have("Total assets", "Shareholders' equity"):
        # Assets = liabilities + shareholders' equity + minority owners' share
        # + temporary equity. Leaving out the last two would count them as debts.
        liab = v["Total assets"] - v["Shareholders' equity"] - (v.get("Temporary equity") or 0)
        if source.get("Shareholders' equity") == "StockholdersEquity":   # excludes minority owners
            liab -= v.get("Minority interest") or 0
        put("Total liabilities", liab)
    if v["Earnings per share"] is None and have("Net income", "Share count") and v["Share count"]:
        put("Earnings per share", v["Net income"] / v["Share count"])
    return filled, not_reported


def _cost_line_is_partial(v, gross):
    """
    True if a gross profit we calculated can't be real.

    Gross profit minus the other operating costs has to come down to operating
    income. If it's still far above operating income after taking off R&D and
    SG&A, the "cost of revenue" we found only covers part of the costs.
    McDonald's, for example, files only its food and paper costs under that
    name. Restaurants, banks and many service companies list costs by type and
    never report a gross profit at all.
    """
    op, rev = v.get("Operating income"), v.get("Revenue")
    if op is None or not rev:
        return False          # nothing to test against
    sga = v.get("Selling, general and admin")
    if sga is None:
        sga = (v.get("Sales and marketing") or 0) + (v.get("General and admin") or 0)
    other_costs = (v.get("Research and development") or 0) + sga
    return gross - other_costs - op > 0.15 * abs(rev)


# ---------------------------------------------------------
# Why a number is missing
# ---------------------------------------------------------
GROSS_NO_COST = (
    "This company doesn't report a cost of revenue (the direct cost of making what it sells), "
    "so there's no gross profit or gross margin to show. That's normal for payment networks "
    "like Mastercard and Visa, banks, insurers and many service businesses: they list their "
    "costs by type (staff, marketing, technology) instead. Use operating margin to judge "
    "how profitable it is.")
GROSS_PARTIAL = (
    "This company doesn't report a gross profit, and the cost line it does file leaves out big "
    "costs. Restaurants like McDonald's file only some costs (like food and paper) as cost of "
    "goods. Amazon keeps warehouse and delivery costs out of its cost of sales. A gross margin "
    "worked out from a partial cost line would look far too good and can't be compared with "
    "other companies, so it isn't shown. Use operating margin instead.")

# What each calculated number is made from
INGREDIENTS = {
    "Gross margin": ["Gross profit", "Revenue"],
    "Operating margin": ["Operating income", "Revenue"],
    "Net margin": ["Net income", "Revenue"],
    "EBITDA": ["Operating income", "Depreciation"],
    "Free cash flow": ["Operating cash flow", "Capital expenditures"],
    "Current ratio": ["Current assets", "Current liabilities"],
    "Debt to equity": ["Long-term debt", "Shareholders' equity"],
    "Interest coverage": ["Operating income", "Interest expense"],
    "Return on equity (annualized)": ["Net income", "Shareholders' equity"],
    "Cash runway (quarters)": ["Operating cash flow", "Capital expenditures"],
}

# Extra notes for filed lines that many companies simply don't have
LINE_NOTES = {
    "Inventory": "Companies that sell services, software or payments usually hold no inventory.",
    "Research and development": "Many companies don't do research, or include it in other costs.",
    "Cost of revenue": "Banks, payment networks and many service companies don't report one.",
    "Current assets": "Banks and insurers don't split their balance sheet into current and "
                      "long-term, so they have no current assets.",
    "Current liabilities": "Banks and insurers don't split their balance sheet into current and "
                           "long-term, so they have no current liabilities.",
    "Revenue": "Banks and insurers often report income differently (interest income, premiums).",
    "Short-term investments": "Many companies keep their spare money as cash instead.",
    "Long-term debt": "The company may have no long-term debt.",
    "Goodwill": "Goodwill only appears after buying another company.",
    "Sales and marketing": "Most companies report selling, general and admin as one line.",
    "General and admin": "Most companies report selling, general and admin as one line.",
}


def why_missing(name, v):
    """A plain-English reason why `name` has no value in quarter values `v`."""
    if name in v.get("_why", {}):
        return v["_why"][name]
    if name in v.get("_not_meaningful", ()):
        return ("Shareholders' equity is negative, so dividing by it gives a number that means "
                "nothing (a loss could even look like a positive return).")
    if name == "Interest coverage" and v.get("Operating income") is not None:
        if v["Operating income"] <= 0:
            return "Only shown when operating income is positive. This quarter it's a loss."
        if not v.get("Interest expense"):
            return "The company reported no interest expense this quarter, so there's nothing to cover."
    if name == "Cash runway (quarters)" and v.get("Free cash flow") is not None and v["Free cash flow"] >= 0:
        return ("Only shown when a company is burning cash. This quarter free cash flow is "
                "positive, so the cash isn't running out.")
    if name in INGREDIENTS:
        gaps = [n for n in INGREDIENTS[name] if v.get(n) is None]
        if gaps:
            return (f"Worked out from {' and '.join(n.lower() for n in INGREDIENTS[name])}, "
                    f"but {' and '.join(n.lower() for n in gaps)} "
                    f"{'is' if len(gaps) == 1 else 'are'} missing for this quarter.")
    return ("The company didn't file this line for this quarter under any name the app "
            "recognises. " + LINE_NOTES.get(name, "It may not report it, or may use its own "
                                                  "name for it.")).strip()


# ---------------------------------------------------------
# Ratios
# ---------------------------------------------------------
def _div(a, b):
    if a is None or b in (None, 0):
        return None
    return a / b


def ratios(v):
    rev = v.get("Revenue")
    cash = (v.get("Cash and cash equivalents") or 0) + (v.get("Short-term investments") or 0)
    ocf, capex = v.get("Operating cash flow"), v.get("Capital expenditures")
    fcf = ocf - capex if ocf is not None and capex is not None else None
    op = v.get("Operating income")
    dep = v.get("Depreciation")
    eq = v.get("Shareholders' equity")
    # Dividing by negative (or zero) equity gives numbers that mean nothing:
    # a loss-making company would show a positive return on equity.
    eq_ok = eq is not None and eq > 0

    r = {
        "Gross margin": _div(v.get("Gross profit"), rev),
        "Operating margin": _div(op, rev),
        "Net margin": _div(v.get("Net income"), rev),
        "EBITDA": op + dep if op is not None and dep is not None else None,
        "Free cash flow": fcf,
        "Current ratio": _div(v.get("Current assets"), v.get("Current liabilities")),
        "Debt to equity": _div(v.get("Long-term debt"), eq) if eq_ok else None,
        "Interest coverage": _div(op, v.get("Interest expense")) if op and op > 0 else None,
        "Return on equity (annualized)": _div(
            v["Net income"] * 4 if v.get("Net income") is not None else None, eq) if eq_ok else None,
        "Cash runway (quarters)": _div(cash, -fcf) if fcf is not None and fcf < 0 else None,
    }
    # Ratios left blank on purpose, so the page can say "n/m" instead of "—"
    r["_not_meaningful"] = (
        {"Debt to equity", "Return on equity (annualized)"} if eq is not None and eq <= 0 else set())
    return r


RATIO_UNITS = {
    "Gross margin": "pct", "Operating margin": "pct", "Net margin": "pct",
    "EBITDA": "USD", "Free cash flow": "USD",
    "Current ratio": "x", "Debt to equity": "x", "Interest coverage": "x",
    "Return on equity (annualized)": "pct", "Cash runway (quarters)": "q",
}
UNITS.update(RATIO_UNITS)


# ---------------------------------------------------------
# Warning signs and good signs
# ---------------------------------------------------------
def growth(new, old):
    if new is None or old in (None, 0):
        return None
    return (new - old) / abs(old)


def signals(now, year_ago, last_q):
    """
    Returns a list of (kind, headline, why_it_matters).
    kind is "good", "warning" or "info".
    These are educational signals, not buy/sell advice.
    """
    out = []
    year_ago, last_q = year_ago or {}, last_q or {}
    g = lambda name, base: growth(now.get(name), base.get(name))

    rev_yoy = g("Revenue", year_ago)
    if rev_yoy is not None:
        kind = "good" if rev_yoy > 0.10 else "warning" if rev_yoy < 0 else "info"
        out.append((kind, f"Revenue {'grew' if rev_yoy >= 0 else 'fell'} {abs(rev_yoy):.0%} vs the same quarter last year",
            "Comparing with the same quarter a year ago avoids seasonal effects, like holiday sales. "
            "Growing revenue means more customers are paying, but it only matters if the company "
            "can make money on those sales, so read it together with the margins."))

    gm, gm_old = now.get("Gross margin"), year_ago.get("Gross margin")
    if "Gross margin" in now.get("_not_reported", ()):
        out.append(("info", "No gross margin: this company doesn't report one",
            "Gross margin needs a split between the cost of making what's sold and the cost of "
            "running the business. " + why_missing("Gross margin", now)))
    elif gm is not None and gm < 0:
        out.append(("warning", "Negative gross margin: it loses money on what it sells",
            "Gross margin is what's left from each sale after the direct cost of making the product. "
            "If it's negative, selling more makes losses bigger, not smaller. Growth companies can live "
            "with this for a while, but the margin has to turn positive at some point."))
    elif gm is not None and gm_old is not None and abs(gm - gm_old) > 0.01:
        up = gm > gm_old
        out.append(("good" if up else "warning",
            f"Gross margin {'improved' if up else 'fell'} from {gm_old:.0%} to {gm:.0%}",
            "Gross margin shows how much the company keeps from each sale after making the product. "
            "Rising margins usually mean better pricing power or cheaper production as volume grows. "
            "Falling margins can mean price cuts, rising costs or an expensive product launch."))

    ni, ocf = now.get("Net income"), now.get("Operating cash flow")
    if ni is not None and ocf is not None and ni > 0 and ocf < 0:
        out.append(("warning", "Shows a profit, but lost cash this quarter",
            "Profit follows accounting rules, but cash is what pays the bills. When profit is positive "
            "and operating cash flow is negative, cash is usually tied up somewhere: customers who "
            "haven't paid yet (receivables) or products not yet sold (inventory). It can be harmless "
            "timing for a fast-growing company, but if it keeps happening quarter after quarter, "
            "it's a red flag."))
    elif ni is not None and ocf is not None and ni < 0 and ocf > 0:
        out.append(("info", "Shows a loss, but brought in cash this quarter",
            "This often happens when there are big paper costs like depreciation or stock-based pay, "
            "or when customers pay upfront. Cash coming in is a good sign, but check whether it "
            "repeats next quarter."))

    for item in ("Accounts receivable", "Inventory"):
        for label, base in (("last year", year_ago), ("last quarter", last_q)):
            ig, rg = g(item, base), g("Revenue", base)
            if ig is not None and rg is not None and ig > rg + 0.10:
                why = ("Receivables are money customers owe. If they grow faster than sales, the company "
                       "is waiting longer to get paid, or giving customers easier terms to win deals."
                       if item == "Accounts receivable" else
                       "Inventory is products and parts not yet sold. If it grows faster than sales, the "
                       "company may be building stock for future orders, or products may be piling up "
                       "because they aren't selling.")
                out.append(("warning", f"{item} grew {ig:.0%} vs {label}, faster than revenue ({rg:+.0%})",
                            why + " Either way, it ties up cash. Watch whether it reverses next quarter."))
                break  # one flag per item is enough

    cr = now.get("Current ratio")
    if cr is not None and (cr < 1 or cr > 1.5):
        out.append(("warning" if cr < 1 else "good",
            f"Current ratio is {cr:.1f}" + (": short-term bills exceed short-term assets" if cr < 1
                                            else ": comfortably able to pay this year's bills"),
            "The current ratio compares what the company can turn into cash within a year with what "
            "it owes within a year. Below 1 means it may need to borrow or raise money to pay its "
            "bills. Well above 1 means a comfortable cushion."))

    ic = now.get("Interest coverage")
    op = now.get("Operating income")
    if ic is not None:
        out.append(("warning" if ic < 3 else "good", f"Operating profit covers interest {ic:.0f}×",
            "Interest coverage is operating profit divided by interest payments. It's the quickest "
            "test of whether debt is comfortable. Below about 3× is tight: a bad quarter could make "
            "interest hard to pay. Above 10× is very comfortable."))
    elif op is not None and op < 0 and (now.get("Interest expense") or 0) > 0:
        out.append(("warning", "Operating loss: interest is paid from cash, not profit",
            "When the business itself loses money, interest payments come out of the cash pile or "
            "new funding. That's sustainable only while the company has cash or can raise more."))

    sh = g("Share count", year_ago)
    if sh is not None and sh > 0.05:
        out.append(("warning", f"Share count up {sh:.0%} in a year (dilution)",
            "New shares raise money for the company, but each existing share now owns a smaller "
            "slice. It's like cutting a pizza into more slices. Dilution is fine if the money "
            "raised grows the company faster than the slices shrink."))

    runway = now.get("Cash runway (quarters)")
    if runway is not None:
        out.append(("warning" if runway < 6 else "info",
            f"Cash lasts about {runway:.0f} quarters at this burn rate",
            "Runway is cash divided by how much is burned each quarter. It ignores any new funding, "
            "so it's a worst case. Under about 6 quarters, expect the company to raise money soon, "
            "often through new shares (dilution) or debt."))

    fcf = now.get("Free cash flow")
    if fcf is not None and fcf > 0:
        out.append(("good", "Positive free cash flow: the business funds itself",
            "Free cash flow is the cash left after running the business and paying for equipment. "
            "When it's positive, the company doesn't need outside money and can pay down debt, "
            "invest more or reward shareholders."))

    eq = now.get("Shareholders' equity")
    if eq is not None and eq <= 0:
        out.append(("info", "Shareholders' equity is negative: the company owes more than it owns on paper",
            "Negative equity can come from years of losses, which is a warning. But some healthy, "
            "profitable companies get here on purpose by spending heavily on buying back their own "
            "shares (McDonald's is a well-known example). Look at cash flow and interest coverage to "
            "tell which it is. Ratios that divide by equity, like debt to equity and return on "
            "equity, stop meaning anything, so they show as n/m."))

    order = {"warning": 0, "good": 1, "info": 2}
    return sorted(out, key=lambda s: order[s[0]])


# ---------------------------------------------------------
# Correctness checks: the reports have built-in rules
# ---------------------------------------------------------
def quality_checks(v):
    """
    Returns a list of (passed, message). A failed check means a number on
    the page may be missing or picked up under the wrong SEC name.

    A check is skipped when one of its lines was calculated by the app from the
    other lines in that same check: it would only be comparing a number with itself.
    """
    checks = []
    calculated = v.get("_calculated", set())

    def close(a, b, tolerance):
        return abs(a - b) <= tolerance * max(abs(a), abs(b), 1)

    assets, liab, eq = v.get("Total assets"), v.get("Total liabilities"), v.get("Shareholders' equity")
    if None not in (assets, liab, eq) and "Total liabilities" not in calculated:
        other_equity = (v.get("Minority interest") or 0) + (v.get("Temporary equity") or 0)
        ok = close(assets, liab + eq, 0.02) or close(assets, liab + eq + other_equity, 0.02)
        checks.append((ok, "Assets = liabilities + equity" if ok else
            "Assets don't equal liabilities + equity. Some items (like minority owners' share "
            "or temporary equity) may not be captured."))

    rev, cost, gp = v.get("Revenue"), v.get("Cost of revenue"), v.get("Gross profit")
    if None not in (rev, cost, gp) and "Gross profit" not in calculated:
        ok = close(rev - cost, gp, 0.01)
        checks.append((ok, "Revenue − cost of revenue = gross profit" if ok else
            "Revenue − cost of revenue doesn't match gross profit. One of these lines may be "
            "picked up under the wrong name."))

    rd, sga, op = v.get("Research and development"), v.get("Selling, general and admin"), v.get("Operating income")
    if sga is None and (v.get("Sales and marketing") is not None or v.get("General and admin") is not None):
        # use whichever half we found, so a missing half shows up as a gap
        sga = (v.get("Sales and marketing") or 0) + (v.get("General and admin") or 0)
    if None not in (gp, rd, sga, op) and rev:
        gap = gp - rd - sga - op
        ok = abs(gap) <= 0.03 * abs(rev)
        checks.append((ok, "Gross profit − R&D − SG&A ≈ operating income" if ok else
            f"Gross profit − R&D − SG&A is off from operating income by {abs(gap) / 1e6:,.0f}M. "
            "There's another operating cost not shown here (like restructuring), "
            "or a cost line is missing."))

    ocf, icf, fcf_fin, dcash = (v.get("Operating cash flow"), v.get("Investing cash flow"),
                                v.get("Financing cash flow"), v.get("Change in cash (reported)"))
    if None not in (ocf, icf, fcf_fin, dcash):
        # Companies with foreign cash also report an exchange-rate effect, which is
        # part of the change in cash but not part of the three sections.
        fx = v.get("Exchange rate effect on cash") or 0
        tolerance = max(0.02 * max(abs(ocf), abs(icf), abs(fcf_fin)), 5e6)
        ok = (abs(ocf + icf + fcf_fin + fx - dcash) <= tolerance
              or abs(ocf + icf + fcf_fin - dcash) <= tolerance)
        m = lambda x: f"{x / 1e6:,.0f}M"
        checks.append((ok, "Operating + investing + financing cash flow (+ exchange-rate effect) = change in cash" if ok else
            "The three cash flow sections don't add up to the reported change in cash. "
            f"Operating {m(ocf)} + investing {m(icf)} + financing {m(fcf_fin)} + exchange rate {m(fx)} "
            f"= {m(ocf + icf + fcf_fin + fx)}, but reported change in cash is {m(dcash)}. "
            "A cash flow number may be wrong for this quarter."))

    total_le = v.get("Liabilities and equity (reported total)")
    if None not in (assets, total_le):
        ok = close(assets, total_le, 0.001)
        checks.append((ok, "Balance sheet balances" if ok else
            "Total assets don't match the reported liabilities-and-equity total."))

    return checks


# ---------------------------------------------------------
# History: the last n quarters, oldest first, for charts
# ---------------------------------------------------------
def history(facts, year, quarter, n=8):
    out = []
    y, q = year, quarter
    for _ in range(n):
        end, values = quarter_values(facts, y, q)
        if end is not None:
            out.append({"label": f"Q{q} {y}", "end": end, **values})
        y, q = previous_quarter(y, q)
    return list(reversed(out))
