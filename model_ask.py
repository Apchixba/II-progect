import dotenv
import os, getpass

dotenv.load_dotenv()
KEY = os.getenv('KEY')

from langchain_gigachat import GigaChat

llm = GigaChat(
    credentials=KEY,
    scope="GIGACHAT_API_PERS",
    model="GigaChat-2",
    verify_ssl_certs=False,
)

response = llm.invoke("Ответь одним предложением: что такое LangChain?")
print(response.content)