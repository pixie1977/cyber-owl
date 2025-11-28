from pathlib import Path

MODEL_PATH = Path("~/llm/models/tinyllama-1.1b-chat.Q4_K_M.gguf").expanduser()

# Загружаем модель. Параметры (n_ctx, n_threads) подгоните под свою Raspberry.
llm = Llama(
    model_path=str(MODEL_PATH),
    n_ctx=2048,  # длина контекста (токенов)
    n_threads=4,  # ядра CPU
    temperature=0.2,  # делаем генерацию менее «творческой»
)

PROMPT_TEMPLATE = """\
Ты — русскоязычный помощник. 

Контекст:
{context}

Вопрос: {question}
Ответ:"""


def answer_with_context(context: str, question: str, max_tokens: int = 128) -> str:
    """
    Находит ответ на `question`, используя только указанный `context`.
    Возвращает сгенерированный текст (без вспомогательных маркеров).
    """
    full_prompt = PROMPT_TEMPLATE.format(context=context, question=question)

    output = llm(
        prompt=full_prompt,
        max_tokens=max_tokens,
        stop=["Информация не найдена", "\n\n"],  # останавливаемся на возможном конце
    )

    # llama_cpp возвращает словарь. Берём текст ответа.
    return output["choices"][0]["text"].strip()


# ----------------- DEMO -----------------
if __name__ == "__main__":
    sample_context = (
        "Raspberry Pi — это серия одноплатных компьютеров, разработанных "
        "благотворительным фондом Raspberry Pi Foundation. Первая модель вышла в 2012 году. "
        "Модели отличаются объёмом оперативной памяти, количеством USB-портов "
        "и тактовой частотой CPU."
    )

    q1 = "В каком году появилась первая Raspberry Pi?"
    q2 = "Сколько видеовыходов у Raspberry Pi 4?"

    for q in (q1, q2):
        print(f"\nQ: {q}")
        print("A:", answer_with_context(sample_context, q))
