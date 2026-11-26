# 📊 Earnings Explainer

**Learn to read an earnings report, using any company's real numbers from the SEC.**

Earnings Explainer turns a company's quarterly report into plain English. Pick any
US-listed company and see its key numbers, what each one means, how it has changed since
last quarter and last year, and which patterns are worth a closer look. The app also checks
that the figures add up the way a real report must.

> For learning only. Not investment advice.

## What's on the page

1. **The headline**: five numbers that tell most of the story (revenue, gross margin,
   net income, operating cash and free cash flow), compared with a year ago.
2. **What stands out**: warning signs, good signs and things worth knowing, each with a
   short explanation of why it matters.
3. **Trends**: charts of the last eight quarters, because one quarter can mislead.
4. **The reports**: the income statement, balance sheet, cash flow statement and key ratios,
   line by line, each with a plain-English definition.
5. **Check the numbers**: the built-in rules every report follows (assets = liabilities +
   equity, cash flows add up to the change in cash, and so on), tested against the app's
   own numbers.

When a number is missing, hovering over it explains why. For example, payment networks
like Mastercard don't report a gross margin.

## Run it on your computer

You need Python 3.11 or newer.

```bash
pip install -r requirements.txt
```

**Set your contact email.** The SEC asks every tool that downloads its data to say who
runs it. Create `.streamlit/secrets.toml` with your own email:

```toml
SEC_CONTACT_EMAIL = "you@yourmail.com"
```

This file is listed in `.gitignore`, so it never gets uploaded. Visitors to your site are
never asked for an email.

Then start the app:

```bash
streamlit run app.py
```

It opens at http://localhost:8501.

## Put it online

The easiest way is [Streamlit Community Cloud](https://share.streamlit.io) (free):

1. Push this project to a GitHub repository.
2. On Streamlit Community Cloud, click **Create app** and choose the repository, with
   `app.py` as the main file.
3. Under **Advanced settings**, pick Python 3.12 or newer, and paste
   `SEC_CONTACT_EMAIL = "you@yourmail.com"` into **Secrets**.
4. Click **Deploy**.

The app stays under the SEC's limit of 10 requests per second on its own: it caches each
company for a day, downloads the list of tickers once a day, and queues requests during
busy moments.

## Checking the numbers are right

`verify.py` compares the app's numbers with figures copied from companies' own earnings
releases (about 25 companies and 170 numbers, including tricky cases like Oracle's and
Walmart's fiscal years, Costco's 16-week quarters and banks):

```bash
python verify.py            # every company
python verify.py AAPL MSFT  # just some
```

Run it after any change to `sec_data.py`. To add a company, copy a few numbers from its
earnings release into `KNOWN` at the top of the file.

If a number is missing for a company, the company probably files it under a different
name. `find_tags.py` lists the names it uses:

```bash
python find_tags.py CVX cash 2025-03-31
```

Add a promising name to the right list in `VARIABLES` in `sec_data.py`, then run
`verify.py` again.

## Files

| File | What it does |
|---|---|
| `app.py` | The web page (Streamlit) |
| `sec_data.py` | Downloads filings from the SEC, picks out each quarter's numbers, works out ratios and flags signals. No Streamlit code, so other scripts can use it too |
| `verify.py` | Checks the app's numbers against real earnings releases |
| `find_tags.py` | Finds the name a company uses for a number in its filings |
| `.streamlit/config.toml` | Colours and fonts |
| `.streamlit/secrets.toml` | Your SEC contact email (not uploaded) |

## Where the data comes from

Every number comes from the companies' own filings (10-Q and 10-K reports), through the
SEC's free [EDGAR XBRL API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces).
Numbers are shown as the company first reported them; later restatements aren't shown.
When the app has to work a number out from other lines, it marks it with `*`.

Always check important numbers against the company's own report.

## Credits

Built with the help of Claude (Anthropic).

## License

[MIT](LICENSE)
