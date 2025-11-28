from functools import lru_cache

import torch

from omegaconf import OmegaConf

from logic.basic.SoundDeviceProvider import play_sound_mixer, play_sound
from utils.Utils import Utils

# константы голосов, поддерживаемых в silero
SPEAKER_AIDAR = "aidar"
SPEAKER_BAYA = "baya"
SPEAKER_KSENIYA = "kseniya"
SPEAKER_XENIA = "xenia"
SPEAKER_RANDOM = "random"

# константы девайсов для работы torch
DEVICE_CPU = "cpu"
DEVICE_CUDA = "cuda"
DEVICE_VULKAN = "vulkan"
DEVICE_OPENGL = "opengl"
DEVICE_OPENCL = "opencl"

log = Utils.create_logger(__name__)

try:
    torch.hub.download_url_to_file('https://raw.githubusercontent.com/snakers4/silero-models/master/models.yml',
                                   'latest_silero_models.yml',
                                   progress=False)
except Exception as e:
    log.error(e)

models = OmegaConf.load('latest_silero_models.yml')

available_languages = list(models.tts_models.keys())
log.info(f'Available languages {available_languages}')

for lang in available_languages:
    _models = list(models.tts_models.get(lang).keys())
    log.info(f'Available models for {lang}: {_models}')


class TTS:

    is_busy = False

    def __init__(
            self, speaker: str = SPEAKER_KSENIYA,
            device: str = DEVICE_CPU,
            samplerate: int = 48000,
    ):
        # подгружаем модель
        model, example_text = torch.hub.load(repo_or_dir='snakers4/silero-models',
                                             model='silero_tts',
                                             language='ru',
                                             speaker='v4_ru')
        device_torch = torch.device(device)
        model.to(device_torch)
        self._model = model
        self._speaker = speaker
        self._samplerate = samplerate

    def text2speech(self, text_in: str):
        # генерируем аудио из текста
        audio = self._generate_audio(text_in)
        # проигрываем то что получилось
        play_sound(audio, self._samplerate)

    @lru_cache(maxsize=None)
    def _generate_audio(self, text_in: str):
        # генерируем аудио из текста
        if text_in.__contains__("<speak>"):
            return self._model.apply_tts(
                ssml_text=text_in,
                speaker=self._speaker,
                sample_rate=self._samplerate
            )
        else:
            return self._model.apply_tts(
                text=text_in,
                speaker=self._speaker,
                sample_rate=self._samplerate
            )

    def close(self):
        pass


if __name__ == '__main__':
    text = """
          <speak>
          <p>
              Когда я просыпаюсь, <prosody rate="x-slow">я говорю довольно медленно</prosody>.
              Пот+ом я начинаю говорить своим обычным голосом,
              <prosody pitch="x-high"> а могу говорить тоном выше </prosody>,
              или <prosody pitch="x-low">наоборот, ниже</prosody>.
              Пот+ом, если повезет – <prosody rate="fast">я могу говорить и довольно быстро.</prosody>
              А еще я умею делать паузы любой длины, например, две секунды <break time="2000ms"/>.
              <p>
                Также я умею делать паузы между параграфами.
              </p>
              <p>
                <s>И также я умею делать паузы между предложениями</s>
                <s>Вот например как сейчас</s>
              </p>
          </p>
          </speak>
          """
    tts = TTS()
    tts.text2speech(text_in=text)
