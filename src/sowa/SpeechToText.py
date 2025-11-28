import logging
import os
from time import sleep

import sounddevice as sd
import vosk
import sys
import queue
import json

from logic.basic.Constants import COM_ID, INC_TEXT, TEXT, OWNER


class STT:
    _is_active = True
    _log = logging.getLogger(__name__)
    def __init__(self,
                 model_path: str = "model",
                 model_spk_path: str = "spk",
                 voices_dir_path: str = "voices",
                 samplerate: int = 16000,
                 sound_device_index: int = 0,
    ):
        self._rec = vosk.KaldiRecognizer(vosk.Model(model_path), samplerate)
        self._q = queue.Queue()
        self._samplerate = samplerate
        self._sound_device_index = sound_device_index
        # self.rec = RussianSpeakerRecognizer(
        #     asr_model_dir=model_path,
        #     spk_model_dir=model_spk_path,
        #     threshold=0.2,  # подстройте под свои микрофоны
        #     device="cpu",  # либо "cuda", если у вас GPU с CUDA 10.x
        # )

        # Заполняем базу
        # voices_files = os.listdir(voices_dir_path)
        # eugen_sample = os.path.join(CURRENT_DIRECTORY, '../../resources/voices/eugen2-norm.wav')
        # for voice_file_name in voices_files:
        #     voice = os.path.join(voices_dir_path, voice_file_name)
        #     self.rec.enroll(voice_file_name, voice)

        # Сохраним базу на диск
        # rec.save_db("speakers.pkl")

        # Позднее можем её загрузить:
        # rec.load_db("speakers.pkl")


        self._is_active = True

    def q_clear(self):
        self._q.queue.clear()

    def q_callback(self, indata, _, __, status):
        if status:
            print(status, file=sys.stderr)
        self._q.put(bytes(indata))

    def pause(self):
        self._is_active = False

    def continue_listen(self):
        print("Skipped: " + str(json.loads(self._rec.Result())))
        while not self._q.empty():
            try:
                self._q.get(block=False)  # Use block=False to avoid blocking if the queue becomes empty
                self._q.task_done()  # Call task_done if you are using q.join()
                self.q_clear()
            except queue.Empty:
                # This can happen in a race condition if another thread gets the last item
                continue
        self._is_active = True

    def listen(self, executor: callable):
        while self._is_active:
            try:
                with sd.RawInputStream(
                        samplerate=self._samplerate,
                        blocksize=16000,
                        device=self._sound_device_index,
                        dtype='int16',
                        channels=1,
                        callback=self.q_callback
                ):
                    while self._is_active:
                        data = self._q.get()
                        # name, score = self.rec.recognize(data)
                        if self._rec.AcceptWaveform(data) & self._is_active:
                            text = json.loads(self._rec.Result())["text"]
                            command = {
                                COM_ID: INC_TEXT,
                                TEXT: text,
                                OWNER: None
                            }
                            executor(command)
            except Exception as e:
                self._log.exception(e)
                sleep(1)

    def close(self):
        self._is_active = False
