"""Polite multi-page web scraper demo.

Target: https://books.toscrape.com — a public sandbox site built for
scraping practice (no robots.txt restrictions on the catalogue pages).

Demonstrates:
- requests session with browser-like headers and optional proxy support
- pagination following "next" links until exhausted (or --pages limit)
- randomized politeness delays + exponential-backoff retries on 429/5xx
- BeautifulSoup parsing with regex-based price/rating extraction
- data cleaning with pandas (types, dedupe, sorting)
- output to CSV, JSON and SQLite

Usage:
    python scraper.py --pages 5 --out data/
    python scraper.py --pages 0            # all pages
    PROXY=http://127.0.0.1:7890 python scraper.py --pages 3
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import sqlite3
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests
from bs4 import BeautifulSoup

BASE_URL = "https://books.toscrape.com/catalogue/page-1.html"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml",
}

RATING_WORDS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}
PRICE_RE = re.compile(r"[\d]+\.[\d]{2}")


@dataclass
class Book:
    title: str
    price_gbp: float
    rating: int
    in_stock: bool
    url: str


def build_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(HEADERS)
    proxy = os.environ.get("PROXY")
    if proxy:
        session.proxies.update({"http": proxy, "https": proxy})
    return session


def fetch(session: requests.Session, url: str, retries: int = 3) -> str:
    """GET with exponential backoff on rate-limit / server errors."""
    for attempt in range(retries + 1):
        resp = session.get(url, timeout=15)
        if resp.status_code == 200:
            resp.encoding = "utf-8"
            return resp.text
        if resp.status_code in (429, 500, 502, 503) and attempt < retries:
            wait = (2**attempt) + random.uniform(0, 1)
            print(f"  HTTP {resp.status_code}, retrying in {wait:.1f}s...")
            time.sleep(wait)
            continue
        resp.raise_for_status()
    raise RuntimeError(f"Failed to fetch {url}")


def parse_page(html: str, page_url: str) -> tuple[list[Book], str | None]:
    soup = BeautifulSoup(html, "html.parser")
    books: list[Book] = []
    for card in soup.select("article.product_pod"):
        link = card.select_one("h3 a")
        price_text = card.select_one("p.price_color").get_text(strip=True)
        price_match = PRICE_RE.search(price_text)
        rating_class = card.select_one("p.star-rating")["class"]
        rating_word = next((c for c in rating_class if c in RATING_WORDS), "One")
        books.append(
            Book(
                title=link["title"].strip(),
                price_gbp=float(price_match.group()) if price_match else 0.0,
                rating=RATING_WORDS[rating_word],
                in_stock="In stock" in card.select_one("p.instock").get_text(),
                url=urljoin(page_url, link["href"]),
            )
        )
    next_link = soup.select_one("li.next a")
    next_url = urljoin(page_url, next_link["href"]) if next_link else None
    return books, next_url


def scrape(max_pages: int, delay: tuple[float, float]) -> list[Book]:
    session = build_session()
    url: str | None = BASE_URL
    all_books: list[Book] = []
    page = 0
    while url and (max_pages == 0 or page < max_pages):
        page += 1
        print(f"[{page}] {url}")
        html = fetch(session, url)
        books, url = parse_page(html, url)
        all_books.extend(books)
        print(f"    parsed {len(books)} books (total {len(all_books)})")
        if url:
            time.sleep(random.uniform(*delay))  # politeness delay
    return all_books


def save(books: list[Book], out_dir: Path) -> pd.DataFrame:
    out_dir.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame([asdict(b) for b in books])
    df = (
        df.drop_duplicates(subset="url")
        .sort_values(["rating", "price_gbp"], ascending=[False, True])
        .reset_index(drop=True)
    )
    df.to_csv(out_dir / "books.csv", index=False)
    (out_dir / "books.json").write_text(
        json.dumps(df.to_dict("records"), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    with sqlite3.connect(out_dir / "books.db") as conn:
        df.to_sql("books", conn, if_exists="replace", index=False)
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pages", type=int, default=5,
                        help="max pages to scrape (0 = all, default 5)")
    parser.add_argument("--out", type=Path, default=Path("data"))
    parser.add_argument("--min-delay", type=float, default=0.8)
    parser.add_argument("--max-delay", type=float, default=1.8)
    args = parser.parse_args()

    books = scrape(args.pages, (args.min_delay, args.max_delay))
    df = save(books, args.out)
    print(f"\nSaved {len(df)} books to {args.out}/ (books.csv, books.json, books.db)")
    print(df.head(5).to_string(index=False))


if __name__ == "__main__":
    main()
