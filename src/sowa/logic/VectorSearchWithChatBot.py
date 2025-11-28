import os

import numpy as np
from chatterbot import ChatBot
from chatterbot.trainers import ChatterBotCorpusTrainer
from sklearn.feature_extraction.text import CountVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from data.ContextCommon import CONTEXT_COMMON

CURRENT_DIRECTORY = os.path.dirname(os.path.abspath(__file__))

class VectorSearchWithChatBot:
    def __init__(
        self,
        text : dict,
    ) -> None:
        self._context = text
        self._vectorizer = None
        self._vectorized_questions = None
        self._answers = None
        self._refresh_context()

        # self.bot = bot = ChatBot(
        #     'Sowa Bot',
        #     logic_adapters=[
        #         'chatterbot.logic.BestMatch',
        #         'chatterbot.logic.MathematicalEvaluation',
        #     ]
        # )
        #
        # # Start by training our bot with the ChatterBot corpus data
        # trainer = ChatterBotCorpusTrainer(bot)
        # corpus_path = os.path.join(CURRENT_DIRECTORY, '../../resources/corpus')
        # trainer.train(
        #     corpus_path
        # )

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
        print("similarities: "+str(similarities))
        most_similar_index = np.argmax(similarities)
        similarity_score = 0
        if most_similar_index > 0:
            similarity_score = similarities[0][most_similar_index]
        s_answer = ""
        try:
            if similarity_score > 0.5:
                s_answer = self._answers[most_similar_index]
            else:
                s_answer = None
        except BaseException  as e:
            print(e)
        return s_answer

def main() -> None:
    vs = VectorSearchWithChatBot(CONTEXT_COMMON)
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
