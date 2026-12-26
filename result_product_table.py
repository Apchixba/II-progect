import csv
import io
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font


def results_to_csv(valid_products: dict, failed_products: dict) -> str:
    headers = ["Статус", "Товар", "Оценка", "Плюсы", "Минусы", "Причина ошибки"]
    output = io.StringIO(newline="")
    writer = csv.writer(output, delimiter=";")
    writer.writerow(headers)

    sorted_valid = sorted(
        valid_products.items(),
        key=lambda x: x[1]["оценка"],
        reverse=True,
    )
    for product_name, data in sorted_valid:
        pros_str = "; ".join(data["плюсы"]) if data["плюсы"] else "-"
        cons_str = "; ".join(data["минусы"]) if data["минусы"] else "-"
        writer.writerow([
            "Успешно",
            product_name,
            data["оценка"],
            pros_str,
            cons_str,
            "",
        ])

    if failed_products:
        writer.writerow([])
        for product_name, error_reason in failed_products.items():
            writer.writerow([
                "Ошибка",
                product_name,
                "",
                "",
                "",
                error_reason,
            ])

    return output.getvalue()


def save_results_to_csv(
    valid_products: dict,
    failed_products: dict,
    filename: str = "products_comparison.csv",
) -> None:
    with open(filename, mode="w", encoding="utf-8-sig", newline="") as file:
        file.write(results_to_csv(valid_products, failed_products))



def results_to_xlsx(valid_products: dict, failed_products: dict) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Сравнение товаров"

    headers = ["Статус", "Товар", "Оценка", "Плюсы", "Минусы", "Причина ошибки"]
    ws.append(headers)

    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal="center", vertical="center")

    sorted_valid = sorted(
        valid_products.items(),
        key=lambda x: x[1]["оценка"],
        reverse=True,
    )
    for product_name, data in sorted_valid:
        pros_str = "; ".join(data["плюсы"]) if data["плюсы"] else "-"
        cons_str = "; ".join(data["минусы"]) if data["минусы"] else "-"
        ws.append([
            "Успешно",
            product_name,
            data["оценка"],
            pros_str,
            cons_str,
            "",
        ])

    if failed_products:
        ws.append([])
        for product_name, error_reason in failed_products.items():
            ws.append([
                "Ошибка",
                product_name,
                "",
                "",
                "",
                str(error_reason),
            ])

    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="center")

    column_widths = {
        "A": 12,
        "B": 25,
        "C": 10,
        "D": 55,
        "E": 55,
        "F": 50,
    }
    for col_letter, width in column_widths.items():
        ws.column_dimensions[col_letter].width = width

    output = io.BytesIO()
    wb.save(output)
    return output.getvalue()


def save_results_to_xlsx(
    valid_products: dict,
    failed_products: dict,
    filename: str = "products_comparison.xlsx",
) -> None:
    with open(filename, mode="wb") as file:
        file.write(results_to_xlsx(valid_products, failed_products))