# Product review table importer

The local Flask app no longer requests Ozon pages or accepts product URLs. Upload a CSV or Excel `.xlsx` file containing the reviews you want to process.

## Run

Requires Python 3.10+:

```bash
python -m pip install -r requirements.txt
python 1-3.py
```

Open `http://127.0.0.1:8000` and upload a table. The first row must contain the columns `Товар`, `Отзыв`, and `Оценка` (headers are case-insensitive; common English equivalents are accepted). For Excel files, only the first worksheet is read. CSV files may use UTF-8 or Windows-1251 encoding.

The importer accepts files up to 10 MiB and tables with up to 10,000 data rows. Empty product names and review texts are reported as row errors; a blank rating is returned as `null`. Repeated product names are grouped together. Download [the sample CSV](static/reviews_template.csv) from the page.

After processing, a download button appears for `products_comparison.csv`, which contains each product's comparison result or its error.

The parser function `parse_reviews_table(filename, data)` returns a mapping of product names to review objects:

```python
{
    "Samovar": [
        {"text": "Axuenno", "likes": "100"}
    ]
}
```

The `likes` value is read from the table's `Оценка` column; a blank rating defaults to `"0"`.

## Tests

```bash
python -m unittest test_1-3.py
```
