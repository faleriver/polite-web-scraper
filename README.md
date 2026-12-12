# Polite Web Scraper Demo

A small, production-minded Python scraper built with **requests** and
**BeautifulSoup**, targeting [books.toscrape.com](https://books.toscrape.com)
— a public sandbox site designed for scraping practice.

## What it demonstrates

- **Session + headers** — browser-like `User-Agent` / `Accept-Language`,
  optional proxy via the `PROXY` environment variable
- **Pagination** — follows `next` links until exhausted or `--pages` limit
- **Anti-bot basics (polite side)** — randomized delays between requests,
  exponential-backoff retries on HTTP 429/5xx
- **Parsing** — BeautifulSoup selectors + regex extraction for prices,
  star-rating words mapped to integers
- **Data cleaning** — pandas: type coercion, dedupe by URL, sorting
- **Storage** — writes CSV, JSON **and** SQLite (`books.db`) in one run

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python scraper.py --pages 5 --out data/   # first 5 pages (100 books)
python scraper.py --pages 0               # entire catalogue (50 pages)
PROXY=http://127.0.0.1:7890 python scraper.py --pages 3
```

## Sample output

Console:

```
[1] https://books.toscrape.com/catalogue/page-1.html
    parsed 20 books (total 20)
...
Saved 100 books to data/ (books.csv, books.json, books.db)
```

`data/books.csv` (first rows, sorted by rating desc, price asc):

```csv
title,price_gbp,rating,in_stock,url
Princess Between Worlds (Wide-Awake Princess #5),13.34,5,True,https://books.toscrape.com/catalogue/princess-between-worlds-wide-awake-princess-5_919/index.html
Princess Jellyfish 2-in-1 Omnibus, Vol. 01 (Princess Jellyfish 2-in-1 Omnibus #1),13.61,5,True,https://books.toscrape.com/catalogue/...
Sophie's World,15.94,5,True,https://books.toscrape.com/catalogue/sophies-world_966/index.html
```

A committed sample run (5 pages / 100 books) lives in [`data/`](data/).

## Notes

- Delays are deliberate: the scraper never hammers the target, and backs
  off automatically when rate-limited.
- For JavaScript-rendered pages I would swap the fetch layer for
  Playwright while keeping the same parse/clean/store pipeline.
