from utils.ShuffleBag import ShuffleBag
from utils.Utils import Utils

disable_speech = [
    "Молч+у. Молч+у",
    "Над+еюсь, что над+олго меня не забр+осишь!",
    "Всё, заткнулась!",
    "Есть, сэр!"
]
disable_speech_shuffle = ShuffleBag(disable_speech)

enable_speech = [
    "Ура, я в эфире!",
    "Щас мы копоти дад+им!",
    "Хорош+о-то как!"
]
enable_speech_shuffle = ShuffleBag(enable_speech)


def get_disable_speech():
    return disable_speech_shuffle.pick()


def get_enable_speech():
    return enable_speech_shuffle.pick()
