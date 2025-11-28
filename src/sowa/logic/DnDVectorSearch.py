import os

import numpy as np
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from data.ContextCommon import CONTEXT_COMMON
from data.ContextDnD import get_context_dnd, number_to_words
from data.Dice import Dice

CURRENT_DIRECTORY = os.path.dirname(os.path.abspath(__file__))


class DnDVectorSearch:
    def __init__(
            self,
            text: dict,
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
    def find_answer(self, question):
        new_question_vector = self._vectorizer.transform([question])
        similarities = cosine_similarity(new_question_vector, self._vectorized_questions)
        print("similarities: " + str(similarities))
        most_similar_index = np.argmax(similarities)
        similarity_score = 0
        if most_similar_index > 0:
            similarity_score = similarities[0][most_similar_index]
        s_answer = ""
        try:
            if similarity_score > 0.5:
                pre_answer = self._answers[most_similar_index]
                modificators = pre_answer.split('d')
                count = int(modificators[0])
                g_count = int(modificators[1])
                dice = Dice(g_count)
                if count == 1 and g_count == 20 and "спас" in question.lower():
                    d20 = Dice()
                    roll_result = d20.roll(with_remark=True)
                    s_answer = "Спасброс+ок! Результ+ат... " + number_to_words(roll_result[0]) + ". " + roll_result[1]
                else:
                    roll_result = dice.roll(times=count)
                    s_answer = "Бросаем Дэ " + number_to_words(g_count) + ". " + number_to_words(
                        count) + " раз. С+умма получилась " + number_to_words(roll_result[0])
            else:
                s_answer = None
        except BaseException as e:
            print(e)
        return s_answer


def main() -> None:
    vs = DnDVectorSearch(get_context_dnd())
    print("🔎 Cosin QA demo. /help – команды.")

    while True:
        try:
            user_in = input("\n› ").strip()
        except (EOFError, KeyboardInterrupt):
            break

        if not user_in:
            continue
        if user_in == "/exit":
            break

        print(vs.find_answer(user_in))


if __name__ == "__main__":
    main()
