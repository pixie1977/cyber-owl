import os

from chatterbot import ChatBot
from chatterbot.trainers import ChatterBotCorpusTrainer

bot = ChatBot(
    'Math & Time Bot',
    logic_adapters=[
        {
            'import_path': 'logic.SowaTimeAdapter.SowaTimeLogicAdapter'
        },
        {
            'import_path': 'logic.SowaHumorAdapter.SowaHumorLogicAdapter'
        },
        {
            'import_path': 'logic.SowaGreetingsAdapter.SowaGreetingsLogicAdapter'
        },
        'chatterbot.logic.BestMatch',
        'chatterbot.logic.MathematicalEvaluation',
    ]
)

# Start by training our bot with the ChatterBot corpus data
trainer = ChatterBotCorpusTrainer(bot)

CURRENT_DIRECTORY = os.path.dirname(os.path.abspath(__file__))
corpus_path = os.path.join(CURRENT_DIRECTORY, '../../resources/corpus')
trainer.train(
    corpus_path
)

def main() -> None:
    print("🤖  Оф-лайн чат-бот запущен. Пишите 'выход' для завершения.\n")
    try:
        while True:
            user_msg = input("Вы: ").strip()
            if user_msg.lower() in {"выход", "quit", "exit"}:
                print("До встречи!")
                break
            if not user_msg:
                continue

            answer  = bot.get_response(user_msg)

            print(f"Бот: {answer}\n")
    except (KeyboardInterrupt, EOFError):
        print("\nДо встречи!")

if __name__ == "__main__":
    main()
