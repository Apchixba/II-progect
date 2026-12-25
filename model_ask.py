import dotenv
import os
from langchain_gigachat import GigaChat
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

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


llm = GigaChat(
    credentials=KEY,
    scope="GIGACHAT_API_PERS",
    model="GigaChat-2",
    tempreture=0.3,
    verify_ssl_certs=False,
)

structured_llm = llm.with_structured_output(ComparisonBatchResult)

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

chain = prompt | structured_llm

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

blocks = []
for product, reviews in raw_data.items():
    sorted_reviews = sorted(reviews, key=lambda x: int(x["likes"]), reverse=True)
    reviews_text = "\n".join(
        f"  - [Лайков: {r['likes']}] {r['text']}" for r in sorted_reviews
    )
    blocks.append(f"Товар: {product}\nОтзывы:\n{reviews_text}")

all_products_data = "\n\n---\n\n".join(blocks)

response: ComparisonBatchResult = chain.invoke({"all_products_data": all_products_data})

final_dict = {
    item.product_name: {
        "плюсы": item.pros,
        "минусы": item.cons,
        "оценка": round(item.rating, 1),
    }
    for item in response.products
}

if __name__ == '__main__':
    print(final_dict)