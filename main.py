import csv
from model_call import model_call
from table_parse import parse_reviews_table


def save_results_to_csv(
    valid_products: dict,
    failed_products: dict,
    filename: str = "products_comparison.csv",
) -> None:
    headers = ["Статус", "Товар", "Оценка", "Плюсы", "Минусы", "Причина ошибки"]

    # utf-8-sig добавляет BOM, чтобы русский текст корректно открывался в Excel
    with open(filename, mode="w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file, delimiter=";")
        writer.writerow(headers)

        # 1. Блок успешно обработанных товаров (сортируем по убыванию оценки)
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
            writer.writerow([])  # пустая строка для отделения блока
            for product_name, error_reason in failed_products.items():
                writer.writerow([
                    "Ошибка",
                    product_name,
                    "",
                    "",
                    "",
                    error_reason,
                ])


if __name__ == '__main__':
    raw_data = parse_reviews_table()

    for_comparison, rejected = model_call(raw_data)
    save_results_to_csv(for_comparison, rejected, filename="products_comparison.csv")