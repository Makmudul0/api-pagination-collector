# api-pagination-collector

Collect a paginated JSON API into one clean csv. No dependencies,
just python3 standard library.

It walks page by page (`page`/`limit` style params), retries a page
a few times if the request drops, dedupes on an id field if you give
one, and stops when a page comes back empty or short, or when the
api's total count is reached.

## Usage

Open Library search (items sit under `docs`, total under `numFound`):

```bash
python3 collect.py "https://openlibrary.org/search.json?q=python+programming" \
    --items-key docs --total-key numFound \
    --fields title,author_name,first_publish_year,key \
    --id-field key --limit 20 --max-pages 3 --out books.csv
```

An api that returns a plain list and uses different param names:

```bash
python3 collect.py "https://jsonplaceholder.typicode.com/posts" \
    --page-param _page --limit-param _limit \
    --fields id,userId,title --id-field id --limit 10 --max-pages 2
```

## Options

- `--items-key` key holding the list in the response (`docs`, `results`, ...). Leave empty if the response is a plain list.
- `--total-key` key holding the total count (`numFound`, `total`, ...), used to stop early.
- `--page-param` / `--limit-param` query param names, default `page` / `limit`.
- `--limit` items per page, `--max-pages` safety cap on pages.
- `--fields` comma separated fields to keep. Empty means all fields from the first item.
- `--id-field` dedupe rows on this field (pages sometimes overlap).
- `--delay` seconds to wait between pages, default 0.5.
- `--out` output csv path, default `out.csv`.

List values like `author_name` are joined with `; ` so the csv stays
readable in a spreadsheet. See `sample_books.csv` for example output
(15 rows from the Open Library run above).

Only use it on public apis, and keep `--delay` reasonable.
