import os
import random

import numpy as np
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from data.ContextCommon import CONTEXT_COMMON

CURRENT_DIRECTORY = os.path.dirname(os.path.abspath(__file__))

def get_greetengs():
    return "Добрый день"

def get_who_am_i():
    return "ИИ Агент Платежей"

def get_what_i_can():
    return "Искать платежи и определять их статус"

def get_all_payments():
    pass


# Примеры вопросов и ответов
CONTEXT_COMMON = {
    "Python?": "Python — это высокоуровневый язык программирования.",
    "векторный поиск": "Векторный поиск — это метод поиска, который использует векторы для представления данных.",
    "триграммы": "Триграммы — это последовательности из трёх последовательных элементов.",
    "машинное обучение": "Машинное обучение — это область искусственного интеллекта, которая изучает методы и алгоритмы, позволяющие компьютерным системам самостоятельно обучаться.",

    "Ты кто": get_who_am_i,
    "Ты ваще кто": get_who_am_i,
    "Что ты такое": get_who_am_i,
    "На чем ты сделан": "Я написан на Python с использованием технологии векторного поиска",
    "Что ты умеешь": get_what_i_can,

    # Приветствия
    "привет": get_greetengs,
    "хай": get_greetengs,
    "хаюшки": get_greetengs,
    "салют": get_greetengs,
    "здорова": get_greetengs,
    "здорово": get_greetengs,
    "здравствуй": get_greetengs
}

class VectorSearch:
    def __init__(
        self,
        text : dict,
    ) -> None:
        self._context = text
        self._vectorizer = None
        self._vectorized_questions = None
        self._answers = None
        self._refresh_context()

    def _refresh_context(self):
        questions = list(self._context.keys())
        self._answers = list(self._context.values())

        # Создаем триграммы с помощью CountVectorizer
        self._vectorizer = CountVectorizer(ngram_range=(3, 3), analyzer='char')
        self._vectorized_questions = self._vectorizer.fit_transform(questions)

    # Функция для поиска ответа на вопрос
    def find_raw_answer(self, question):
        new_question_vector = self._vectorizer.transform([question])
        similarities = cosine_similarity(new_question_vector, self._vectorized_questions)
        print("Косинусное сходство с заданными вопросами: "+str(similarities))
        most_similar_index = np.argmax(similarities)
        similarity_score = 0
        if most_similar_index > 0:
            similarity_score = similarities[0][most_similar_index]
        s_answer = "Нерелевантно"
        try:
            if similarity_score > 0.5:
                s_answer = self._answers[most_similar_index]
        except BaseException  as e:
            print(e)
        return s_answer

    def find_answer(self, question):
        raw_answer = self.find_raw_answer(question)

        # если это список - выбираем случайный элемент
        if isinstance(raw_answer, list):
            index = random.randint(0, len(raw_answer) - 1)
            s_answer = raw_answer[index]
        # если строка - передаем как есть
        elif isinstance(raw_answer, str):
            s_answer = raw_answer
        # во всех спорных случаях считаем, что это ссылка на какую-то поисковую функцию и просто вызываем ее
        else:
            s_answer = raw_answer()
        return s_answer

def main() -> None:
    vs = VectorSearch(CONTEXT_COMMON)
    print("🔎 Payments Cosin QA demo. /exit or /q – выход.")

    while True:
        try:
            user_in = input("\n› ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not user_in:
            continue
        if user_in == "/exit":
            break
        if user_in == "/й":
            break

        print(vs.find_answer(user_in))


if __name__ == "__main__":
    main()
