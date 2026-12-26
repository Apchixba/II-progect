import csv
import io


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