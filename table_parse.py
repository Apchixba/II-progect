"""Flask app for importing product reviews from CSV and Excel tables."""

from __future__ import annotations

import csv
import base64
import io
from pathlib import Path
from zipfile import BadZipFile

from flask import Flask, jsonify, render_template, request, send_file
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from model_call import model_call
from result_product_table import results_to_csv, results_to_xlsx


HOST = "127.0.0.1"
PORT = 8000
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_REQUEST_BYTES = MAX_UPLOAD_BYTES + 256 * 1024
MAX_REVIEW_ROWS = 10_000
SUPPORTED_EXTENSIONS = {".csv", ".xlsx"}
COLUMN_ALIASES = {
    "product": {"товар", "название товара", "product", "product_name", "name"},
    "review": {"отзыв", "текст отзыва", "review", "review_text", "text"},
    "rating": {"оценка", "оценка отзыва", "rating", "review_rating", "ocenka"},
}

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_REQUEST_BYTES


def parse_reviews_table(filename: str, data: bytes) -> dict[str, list[dict[str, str | None]]]:
    extension = Path(filename).suffix.casefold()
    if extension not in SUPPORTED_EXTENSIONS:
        raise TableInputError("unsupported_file_type", "Загрузите файл CSV или Excel .xlsx.")
    if not data:
        raise TableInputError("empty_file", "Загруженный файл пуст.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise TableInputError("file_too_large", "Размер файла не должен превышать 10 МиБ.")

    if extension == ".csv":
        return _parse_csv(data)
    return _parse_xlsx(data)


class TableInputError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _cell_text(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        clean = value.strip()
        return clean or None
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    clean = str(value).strip()
    return clean or None


def _column_indexes(headers) -> dict[str, int]:
    indexes = {}
    for index, value in enumerate(headers):
        header = _cell_text(value)
        if header is None:
            continue
        normalized = header.casefold()
        for field, aliases in COLUMN_ALIASES.items():
            if normalized in aliases:
                indexes.setdefault(field, index)
                break

    missing = [field for field in COLUMN_ALIASES if field not in indexes]
    if missing:
        names = {"product": "Товар", "review": "Отзыв", "rating": "Оценка"}
        missing_names = ", ".join(names[field] for field in missing)
        raise TableInputError(
            "missing_columns",
            f"В таблице не найдены обязательные столбцы: {missing_names}.",
        )
    return indexes


def _parse_rows(rows) -> dict[str, list[dict[str, str | None]]]:
    iterator = iter(rows)
    headers = next(iterator, None)
    if not headers:
        raise TableInputError("empty_table", "Таблица пуста или в ней нет строки заголовков.")
    indexes = _column_indexes(headers)
    products: dict[str, list[dict[str, str | None]]] = {}
    review_count = 0

    for row_number, row in enumerate(iterator, start=2):
        if row_number > MAX_REVIEW_ROWS + 1:
            raise TableInputError(
                "too_many_rows",
                f"В таблице может быть не более {MAX_REVIEW_ROWS} строк с данными.",
            )
        values = list(row)
        if not any(_cell_text(value) for value in values):
            continue

        def value_for(field: str) -> str | None:
            index = indexes[field]
            return _cell_text(values[index]) if index < len(values) else None

        product = value_for("product")
        review = value_for("review")
        rating = value_for("rating")
        if product is None:
            raise TableInputError("missing_product", f"Не указано название товара в строке {row_number}.")
        if review is None:
            raise TableInputError("missing_review", f"Не указан текст отзыва в строке {row_number}.")

        products.setdefault(product, []).append({"text": review, "likes": rating or "0"})
        review_count += 1

    if review_count == 0:
        raise TableInputError("no_reviews", "В таблице нет строк с отзывами.")
    return products


def _parse_csv(data: bytes) -> dict[str, list[dict[str, str | None]]]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = data.decode("cp1251")
        except UnicodeDecodeError as exc:
            raise TableInputError("invalid_encoding", "CSV должен быть в UTF-8 или Windows-1251.") from exc

    try:
        sample = text[:4096]
        try:
            delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
        except csv.Error:
            header_line = text.splitlines()[0] if text.splitlines() else ""
            delimiter = max((",", ";", "\t"), key=header_line.count)
        return _parse_rows(csv.reader(io.StringIO(text), delimiter=delimiter))
    except csv.Error as exc:
        raise TableInputError("invalid_csv", "Не удалось прочитать CSV-файл.") from exc


def _parse_xlsx(data: bytes) -> dict[str, list[dict[str, str | None]]]:
    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except (BadZipFile, InvalidFileException, OSError, ValueError) as exc:
        raise TableInputError("invalid_xlsx", "Не удалось прочитать Excel-файл .xlsx.") from exc

    try:
        return _parse_rows(workbook.active.iter_rows(values_only=True))
    finally:
        workbook.close()


@app.errorhandler(404)
def handle_not_found(_error):
    return jsonify({"error": {"code": "not_found", "message": "Используйте страницу загрузки таблицы."}}), 404


@app.errorhandler(413)
def handle_request_too_large(_error):
    return jsonify({"error": {"code": "file_too_large", "message": "Размер файла не должен превышать 10 МиБ."}}), 413


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/upload")
def upload_reviews():
    uploaded_file = request.files.get("file")
    if uploaded_file is None or not uploaded_file.filename:
        return jsonify({"error": {"code": "missing_file", "message": "Выберите таблицу с отзывами."}}), 400

    output_format = request.args.get("format", "csv")
    if output_format not in {"csv", "xlsx", "both"}:
        return jsonify({"error": {"code": "unsupported_format", "message": "Формат выгрузки не поддерживается."}}), 400

    data = uploaded_file.read(MAX_UPLOAD_BYTES + 1)
    try:
        products = parse_reviews_table(uploaded_file.filename, data)

        if not products or not any(products.values()):
            raise TableInputError("empty_file", "Загруженный файл пуст.")

        for_comparison, rejected = model_call(products)
        csv_data = results_to_csv(for_comparison, rejected).encode("utf-8-sig")
        xlsx_data = (
            results_to_xlsx(for_comparison, rejected)
            if output_format in {"xlsx", "both"}
            else None
        )
    except TableInputError as exc:
        return jsonify({"error": {"code": exc.code, "message": str(exc)}}), 400

    if output_format == "both":
        return jsonify({
            "files": [
                {
                    "name": "products_comparison.csv",
                    "type": "text/csv",
                    "data": base64.b64encode(csv_data).decode("ascii"),
                },
                {
                    "name": "products_comparison.xlsx",
                    "type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    "data": base64.b64encode(xlsx_data).decode("ascii"),
                },
            ],
        })

    if output_format == "xlsx":
        return send_file(
            io.BytesIO(xlsx_data),
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name="products_comparison.xlsx",
        )

    return send_file(
        io.BytesIO(csv_data),
        mimetype="text/csv",
        as_attachment=True,
        download_name="products_comparison.csv",
    )


def main() -> None:
    print(f"Review table app listening at http://{HOST}:{PORT}")
    app.run(host=HOST, port=PORT, threaded=True)


if __name__ == "__main__":
    main()
