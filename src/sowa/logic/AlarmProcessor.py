# -*- coding: utf-8 -*-
# alarm_ru.py
import datetime as dt
import os
import re
import threading
import time
from typing import List

from pygame import mixer  # Load the popular external library

import TextToSpeech
from data.AlarmRecord import AlarmRecord
from logic.UserAlarmDetectorVector import detect_alarm_command
from utils.ShuffleBag import ShuffleBag

try:
    import winsound  # Для Windows-пищалки
except ImportError:
    winsound = None

# --- 1. Словарь русских числительных 0-59 ----------------------------------
ONES = {
    'ноль': 0, 'нуль': 0, 'один': 1, 'одна': 1, 'два': 2, 'две': 2,
    'три': 3, 'четыре': 4, 'пять': 5, 'шесть': 6, 'семь': 7,
    'восемь': 8, 'девять': 9
}
TEENS = {
    'десять': 10, 'одиннадцать': 11, 'двенадцать': 12, 'тринадцать': 13,
    'четырнадцать': 14, 'пятнадцать': 15, 'шестнадцать': 16,
    'семнадцать': 17, 'восемнадцать': 18, 'девятнадцать': 19
}
TENS = {
    'двадцать': 20, 'тридцать': 30, 'сорок': 40, 'пятьдесят': 50
}

TIME_WORDS = set(ONES) | set(TEENS) | set(TENS)

CURRENT_DIRECTORY = os.path.dirname(os.path.abspath(__file__))
SIGNAL_FILES_DIR = os.path.join(CURRENT_DIRECTORY, '../../resources/alarms')
ALARM_FILES = os.listdir(SIGNAL_FILES_DIR)

ALARM_SHUFFLE = ShuffleBag(ALARM_FILES)

mutex = threading.Lock()

def get_random_signal_file():
    return os.path.join(SIGNAL_FILES_DIR, ALARM_SHUFFLE.pick())


def play_alarm(file_name: str):
    mutex.acquire()
    mixer.init()
    mixer.music.load(file_name)
    mixer.music.play()
    while mixer.music.get_busy():
        # Пауза, чтобы не загружать процессор
        time.sleep(1)
    time.sleep(1)
    mutex.release()

def word_to_number(words):
    """
    Преобразует список слов («семнадцать», «два», …) в число 0-59.
    Возвращает (число, сколько_слов_было_съедено).
    """
    if not words:
        raise ValueError('пустой список')

    w0 = words[0]
    # 0–9
    if w0 in ONES:
        return ONES[w0], 1

    # 10–19
    if w0 in TEENS:
        return TEENS[w0], 1

    # 20–59
    if w0 in TENS:
        base = TENS[w0]
        if len(words) > 1 and words[1] in ONES:
            return base + ONES[words[1]], 2
        return base, 1

    raise ValueError(f'Неизвестное числительное: {w0!r}')


class AlarmProcessor(object):
    def __init__(self, tts: TextToSpeech = None):
        self.alarms: List[AlarmRecord] = []
        self._tts = tts

    def parse_time_from_text(self, text):
        """
        Принимает строку (русский запрос), возвращает (hours, minutes, остаток фразы - сообщение).
        Понимает:
          а) цифры  «16:10», «16 10»
          б) слова  «шестнадцать десять», «двадцать один ноль пять»
        """
        text = text.lower()

        # а) Цифровой вариант
        m = re.search(r'(d{1,2})[:s](d{2})', text)
        if m:
            h, mnt = map(int, m.groups())
            return h % 24, mnt % 60

        # б) Словами
        tokens = re.findall(r'[а-яё]+', text)
        for i in range(len(tokens)):
            if tokens[i] in TIME_WORDS:
                try:
                    hour, skip1 = word_to_number(tokens[i:])
                    minute_token = tokens[i + skip1:]
                    minute, skip2 = word_to_number(minute_token)
                    split_index = 0
                    if minute % 10 > 0:
                        split_index = 1
                    msg = text.split(minute_token[split_index])[1]
                    return hour % 24, minute % 60, msg
                except ValueError:
                    continue
        raise ValueError('Время не распознано')

    # --- 3. Установка «будильника» ----------------------------------------------
    def wait_and_alarm(self, target: dt.datetime, intent: str = None, msg: str = None):
        """ Блокируется до target и затем подаёт сигнал. """
        now = dt.datetime.now()
        delta = (target - now).total_seconds()
        if delta <= 0:
            print('⚠️  Указанное время уже прошло — сигнал через 10 с.')
            delta = 10
        print(f'⏰ Будильник установлен на {target:%H:%M}. Остаётся {int(delta)} с.')
        while delta > 0:
            time.sleep(10)
            delta -= 10

        file_name = get_random_signal_file()
        for _ in range(2):
            play_alarm(file_name)
            time.sleep(0.5)
        print(f'🔔 {intent}! {msg}')
        if self._tts:
            rs_ssml_text = f"""
                           <speak>
                           <prosody pitch="low">
                           {msg}
                           </prosody>
                           </speak>
                           """
            self._tts.text2speech(rs_ssml_text)

    def set_alarm(self, text):
        h, mnt, msg = self.parse_time_from_text(text)
        now = dt.datetime.now()
        target = now.replace(hour=h, minute=mnt, second=0, microsecond=0)
        self.set_alarm_dt(target, msg)

    def set_alarm_dt(self, target: dt.datetime, intent: str, msg: str):
        now = dt.datetime.now()
        if target <= now:
            target += dt.timedelta(days=1)  # На завтра
        threading.Thread(target=self.wait_and_alarm, args=(target, intent, msg), daemon=True).start()


# --- 4. Точка входа ----------------------------------------------------------
if __name__ == '__main__':

    alarm_processor = AlarmProcessor()
    try:
        phrase = input('> ').strip()
        alarm = detect_alarm_command(phrase)
        alarm_processor.set_alarm_dt(alarm['time'], alarm['intent'], alarm['phrase'])
        # Держим главный поток живым:
        while threading.active_count() > 1:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print('nОтмена.')
