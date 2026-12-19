"""Collect a paginated JSON API into one csv.

Works with the common page/limit style APIs. The items can sit at the
top level of the response (a plain list) or under a key like "docs"
or "results" -- pass --items-key for that.

Example (Open Library search):
    python3 collect.py "https://openlibrary.org/search.json?q=python" \
        --items-key docs --total-key numFound \
        --fields title,author_name,first_publish_year,key \
        --id-field key --limit 20 --max-pages 3 --out books.csv
"""

import argparse
import csv
import json
import sys
import time
import urllib.parse
import urllib.request

HEADERS = {"User-Agent": "api-pagination-collector/1.0"}


def fetch(url, tries=3):
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        except Exception as err:  # network hiccup, 5xx, bad json...
            last = err
            if attempt < tries - 1:
                time.sleep(2 * (attempt + 1))
    raise last


def page_url(base, page_param, page, limit_param, limit):
    parts = urllib.parse.urlparse(base)
    query = dict(urllib.parse.parse_qsl(parts.query))
    query[page_param] = str(page)
    if limit_param:
        query[limit_param] = str(limit)
    return urllib.parse.urlunparse(parts._replace(query=urllib.parse.urlencode(query)))


def clean(value):
    # csv cells need plain text: lists like author_name came out as
    # "['Justin Seitz', 'Tim Arnold']" before this
    if value is None:
        return ""
    if isinstance(value, list):
        return "; ".join(clean(v) for v in value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, str):
        return value.strip()
    return value


def get_items(data, items_key):
    if isinstance(data, list):
        return data, None
    items = data.get(items_key, []) if items_key else []
    return items, data


def main():
    ap = argparse.ArgumentParser(description="Collect paginated JSON API results into a csv")
    ap.add_argument("url", help="api url, query string is fine")
    ap.add_argument("--items-key", default="", help="key holding the list, e.g. docs/results")
    ap.add_argument("--total-key", default="", help="key holding total count, e.g. numFound/total")
    ap.add_argument("--page-param", default="page")
    ap.add_argument("--limit-param", default="limit")
    ap.add_argument("--limit", type=int, default=20, help="items per page")
    ap.add_argument("--max-pages", type=int, default=10)
    ap.add_argument("--fields", default="", help="comma separated fields to keep, empty = all")
    ap.add_argument("--id-field", default="", help="dedupe on this field")
    ap.add_argument("--delay", type=float, default=0.5, help="seconds between pages")
    ap.add_argument("--out", default="out.csv")
    args = ap.parse_args()

    fields = [f.strip() for f in args.fields.split(",") if f.strip()]
    rows = []
    seen = set()
    total = None

    for page in range(1, args.max_pages + 1):
        url = page_url(args.url, args.page_param, page, args.limit_param, args.limit)
        data = fetch(url)
        items, root = get_items(data, args.items_key)
        if root is not None and args.total_key:
            total = root.get(args.total_key)
        if not items:
            print(f"page {page}: no items, stopping")
            break

        new = 0
        for item in items:
            if not isinstance(item, dict):
                item = {"value": item}
            key = item.get(args.id_field) if args.id_field else None
            if key is not None:
                key = str(key)  # id can be a list on some apis, unhashable
                if key in seen:
                    continue
                seen.add(key)
            if not fields:
                fields = list(item.keys())
            rows.append({f: clean(item.get(f, "")) for f in fields})
            new += 1
        print(f"page {page}: {len(items)} items, {new} new (total so far {len(rows)})")

        if len(items) < args.limit:
            break
        if total is not None and len(rows) >= total:
            break
        time.sleep(args.delay)

    if not rows:
        print("nothing collected", file=sys.stderr)
        return 1

    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {len(rows)} rows to {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
