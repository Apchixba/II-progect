import dotenv
import os
from langchain_gigachat import GigaChat
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field, ValidationError


dotenv.load_dotenv()
KEY = os.getenv('KEY')


class ProductReviewSummary(BaseModel):
    """Сводка плюсов, минусов и калиброванной оценки одного товара."""
    product_name: str = Field(description="Точное название товара из входных данных")
    pros: list[str] = Field(
        description="До 4 главных плюсов. Короткие унифицированные фразы (2-4 слова), например: 'Автономность: до 30 часов'"
    )
    cons: list[str] = Field(
        description="До 4 главных минусов. Короткие унифицированные фразы (2-4 слова), например: 'Сборка: скрипит шарнир'"
    )
    rating: float = Field(
        description=(
            "Калиброванная оценка от 1.0 до 5.0 (шаг 0.1) для сравнения товаров между собой. "
            "5.0 — восторженные отзывы с лайками, нет существенных минусов; "
            "4.0 — хорошие отзывы, но есть мелкие минусы с лайками; "
            "3.0 — серьезные недостатки с большим числом лайков; "
            "1.0–2.0 — массовые жалобы на брак или неработоспособность."
        )
    )

class ComparisonBatchResult(BaseModel):
    """Список проанализированных товаров для их сравнения между собой."""
    products: list[ProductReviewSummary] = Field(
        description="Список результатов анализа по каждому переданному товару"
    )


def create_product_data(raw_data):
    blocks = []
    for product, reviews in raw_data.items():
        sorted_reviews = sorted(reviews, key=lambda x: int(x["likes"]), reverse=True)
        reviews_text = "\n".join(
            f"  - [Лайков: {r['likes']}] {r['text']}" for r in sorted_reviews
        )
        blocks.append(f"Товар: {product}\nОтзывы:\n{reviews_text}")

    return "\n\n---\n\n".join(blocks)


def validate_and_branch(
    raw_data: dict[str, list[dict]],
    chain,
    all_products_data: str,
) -> tuple[dict, dict]:
    valid_products = {}
    failed_products = {}

    try:
        response = chain.invoke({"all_products_data": all_products_data})
        if not response or not getattr(response, "products", None):
            raise ValueError("Модель вернула пустой ответ или пустой список products")
    except (ValidationError, ValueError) as e:
        for product_name in raw_data:
            reason = f"Ошибка формата JSON от модели: {e}"
            failed_products[product_name] = reason
            print(f"[ОШИБКА] {product_name}: {reason}")
        return valid_products, failed_products
    except Exception as e:
        for product_name in raw_data:
            reason = f"Ошибка вызова GigaChat API: {e}"
            failed_products[product_name] = reason
            print(f"[ОШИБКА] {product_name}: {reason}")
        return valid_products, failed_products

    parsed_map = {
        item.product_name.strip().lower(): item for item in response.products
    }

    for product_name in raw_data:
        item = parsed_map.get(product_name.strip().lower())
        errors = []

        if item is None:
            errors.append("Товар отсутствует в ответе модели")
        else:
            if not item.pros and not item.cons:
                errors.append("Пустые списки плюсов и минусов")
            if not isinstance(item.rating, (int, float)) or not (1.0 <= item.rating <= 5.0):
                errors.append(f"Некорректная оценка: {item.rating}")

        if errors:
            reason = "; ".join(errors)
            failed_products[product_name] = reason
            print(f"[ОШИБКА] Товар '{product_name}' пропущен. Причина: {reason}")
        else:
            valid_products[product_name] = {
                "плюсы": item.pros,
                "минусы": item.cons,
                "оценка": round(float(item.rating), 1),
            }

    return valid_products, failed_products

def model_call(raw_data):
    llm = GigaChat(
    credentials=KEY,
    scope="GIGACHAT_API_PERS",
    model="GigaChat-2",
    tempreture=0.3,
    verify_ssl_certs=False,
    )

    prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        "Ты аналитик маркетплейса. Твоя задача — проанализировать отзывы о нескольких товарах "
        "так, чтобы их можно было объективно сравнить между собой.\n"
        "Правила:\n"
        "1. Учитывай количество лайков как вес мнения покупателей.\n"
        "2. Оценивай все товары по единой строгой шкале относительно друг друга.\n"
        "3. Используй одинаковые термины для схожих характеристик у разных товаров "
        "(например, у обоих пиши 'Уровень шума: ...', а не у одного 'шумная помпа', у другого 'громко работает').",
    ),
    ("human", "Данные по товарам и отзывам:\n\n{all_products_data}"),
    ])

    structured_llm = llm.with_structured_output(ComparisonBatchResult)

    chain = prompt | structured_llm

    return validate_and_branch(raw_data, chain, create_product_data(raw_data))


if __name__ == '__main__':
    raw_data = {
    "Наушники ProSound": [
        {"text": "Отличный звук и шумодав, заряд держат 30 часов.", "likes": "42"},
        {"text": "Через месяц начал скрипеть шарнир.", "likes": "15"},
        {"text": "Пришли в мятой коробке.", "likes": "1"},
    ],
    "Наушники BassLite": [
        {"text": "Звук средний, басов маловато, но за свои деньги норм.", "likes": "30"},
        {"text": "Очень крепкий пластик, ронял много раз — ничего не скрипит.", "likes": "25"},
    ],
    }


    for_comparison, rejected = model_call(raw_data)

    if len(for_comparison) >= 2:
        print("Передано на сравнение:", for_comparison)
    else:
        print("Недостаточно валидных товаров для сравнения. Отклоненные:", rejected)