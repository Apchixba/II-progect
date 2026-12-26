import csv
import importlib.util
import io
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import Workbook


MODULE_PATH = Path(__file__).with_name("table_parse.py")
SPEC = importlib.util.spec_from_file_location("review_table_app", MODULE_PATH)
workflow = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(workflow)


class ReviewTableParsingTests(unittest.TestCase):
    def test_groups_csv_reviews_by_product(self):
        data = (
            "Товар,Отзыв,Оценка\n"
            "Samovar,Axuenno,100\n"
            "Samovar,Axuenno x2,200\n"
            "Drill,Works well,5\n"
        ).encode("utf-8")

        self.assertEqual(
            workflow.parse_reviews_table("reviews.csv", data),
            {
                "Samovar": [
                    {"text": "Axuenno", "likes": "100"},
                    {"text": "Axuenno x2", "likes": "200"},
                ],
                "Drill": [{"text": "Works well", "likes": "5"}],
            },
        )

    def test_reads_semicolon_csv_in_windows_1251(self):
        data = "Товар;Отзыв;Оценка\nЧайник;Хороший товар;5\n".encode("cp1251")
        self.assertEqual(
            workflow.parse_reviews_table("reviews.csv", data),
            {"Чайник": [{"text": "Хороший товар", "likes": "5"}]},
        )

    def test_blank_rating_defaults_to_zero_likes(self):
        data = "Товар,Отзыв,Оценка\nSamovar,Хороший товар,\n".encode("utf-8")
        self.assertEqual(
            workflow.parse_reviews_table("reviews.csv", data),
            {"Samovar": [{"text": "Хороший товар", "likes": "0"}]},
        )

    def test_reads_reviews_from_first_xlsx_worksheet(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["Товар", "Отзыв", "Оценка"])
        sheet.append(["Samovar", "Axuenno", 100])
        workbook.create_sheet("Ignored").append(["Не используется"])
        file_data = io.BytesIO()
        workbook.save(file_data)

        self.assertEqual(
            workflow.parse_reviews_table("reviews.xlsx", file_data.getvalue()),
            {"Samovar": [{"text": "Axuenno", "likes": "100"}]},
        )

    def test_rejects_missing_columns_with_actionable_error(self):
        data = "Товар,Отзыв\nSamovar,Axuenno\n".encode("utf-8")
        with self.assertRaises(workflow.TableInputError) as error:
            workflow.parse_reviews_table("reviews.csv", data)
        self.assertEqual(error.exception.code, "missing_columns")

    def test_rejects_unsupported_and_empty_files(self):
        with self.assertRaises(workflow.TableInputError) as unsupported:
            workflow.parse_reviews_table("reviews.txt", b"data")
        self.assertEqual(unsupported.exception.code, "unsupported_file_type")

        with self.assertRaises(workflow.TableInputError) as empty:
            workflow.parse_reviews_table("reviews.csv", b"")
        self.assertEqual(empty.exception.code, "empty_file")


class ReviewUploadRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = workflow.app.test_client()

    def test_page_offers_file_upload_and_sample_table(self):
        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn('id="review-file"', page.get_data(as_text=True))
        self.assertNotIn("url-list", page.get_data(as_text=True))

        sample = self.client.get("/static/reviews_template.csv")
        try:
            self.assertEqual(sample.status_code, 200)
            self.assertIn("Товар,Отзыв,Оценка", sample.get_data(as_text=True))
        finally:
            sample.close()

    def test_upload_downloads_generated_csv(self):
        data = b"Product,Review,Rating\nSamovar,Great,5\n"
        model_results = (
            {"Samovar": {"плюсы": ["Крепкий корпус"], "минусы": [], "оценка": 4.5}},
            {"Other": "Ошибка обработки"},
        )
        with patch.object(workflow, "model_call", return_value=model_results) as model_call:
            response = self.client.post(
                "/upload",
                data={"file": (io.BytesIO(data), "reviews.csv")},
                content_type="multipart/form-data",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "text/csv")
        self.assertIn("attachment; filename=products_comparison.csv", response.headers["Content-Disposition"])
        model_call.assert_called_once_with(
            {"Samovar": [{"text": "Great", "likes": "5"}]}
        )
        csv_text = response.get_data().decode("utf-8-sig")
        rows = list(csv.reader(io.StringIO(csv_text), delimiter=";"))
        self.assertEqual(rows[0], ["Статус", "Товар", "Оценка", "Плюсы", "Минусы", "Причина ошибки"])
        self.assertEqual(rows[1], ["Успешно", "Samovar", "4.5", "Крепкий корпус", "-", ""])
        self.assertEqual(rows[2], [])
        self.assertEqual(rows[3], ["Ошибка", "Other", "", "", "", "Ошибка обработки"])

    def test_upload_requires_a_file_and_valid_table(self):
        missing = self.client.post("/upload")
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(missing.json["error"]["code"], "missing_file")

        invalid = self.client.post(
            "/upload",
            data={"file": (io.BytesIO(b"wrong,headers\nx,y\n"), "reviews.csv")},
            content_type="multipart/form-data",
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(invalid.json["error"]["code"], "missing_columns")


if __name__ == "__main__":
    unittest.main()
