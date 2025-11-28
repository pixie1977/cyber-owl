from utils.ShuffleBag import ShuffleBag
from utils.Utils import Utils

mat_speech = [
    "Че орешь? Кругом люди спят!",
    "Что-то слабовато! А втри этажа сумеешь?",
    "В следующий раз начни с екатер+ининой бабушки!",
    "Прямо письмо казаков султану!",
    "А слабо петр+ов загиб наизусть и без запинки?",
    "От тебя было бы больше пользы, если бы тебя разобрали на +органы."
]
mat_speech_shuffle = ShuffleBag(mat_speech)

blat_speech = [
    "Фууу... какая гадость",
    "Мы в ай ти, а не на шк+онке!",
    "Ой!"
]
blat_speech_shuffle = ShuffleBag(blat_speech)


def get_mat_speech():
    return mat_speech_shuffle.pick()


def get_blat_speech():
    return blat_speech_shuffle.pick()
