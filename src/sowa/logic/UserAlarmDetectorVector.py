# coding: utf-8
import datetime
import re
from datetime import datetime, timedelta

from num2words import num2words
from rapidfuzz import fuzz

from logic.VectorSearch import VectorSearch
from utils.TimeToWords import plural

# ---------------------------------------------------------------------
# 1.   НАМЕРЕНИЕ  (fuzzy-поиск по коротким шаблонам)
# ---------------------------------------------------------------------
INTENT_PATTERNS = {
    'meeting': [
        'забукай встреч',
        'забукай время',
        'назнач встреч',
        'назначить встреч',
        'организуй встреч',
        'создай встреч',
        'договори',
        'давай встретимся'
    ],
    'alarm': [
        'поставь будильник',
        'заведи будильник',
        'разбуди меня',
        'будильник на'
    ],
    'reminder': [
        'напомни',
        'напомнить',
        'напоминание',
        'ремайнд',
        'не забудь',
        'уведоми меня',
        'подсвети мне'
    ]
}
FUZZY_THR = 80  # минимальный % совпадения RapidFuzz

# ---------------------------------------------------------------------
# 2.   ВСПОМОГАТЕЛЬНЫЕ СЛОВАРИ ЧИСЕЛ
# ---------------------------------------------------------------------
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

GEN_HOUR = {  # genitivus ordinals → next hour (nom.)
    'первого': 1, 'второго': 2, 'третьего': 3, 'четвертого': 4, 'пятого': 5,
    'шестого': 6, 'седьмого': 7, 'восьмого': 8, 'девятого': 9, 'десятого': 10,
    'одиннадцатого': 11, 'двенадцатого': 12,
}

NUM_WORDS = {**ONES, **TEENS, **TENS}

# Примеры вопросов и ответов
CONTEXT_TIME_DELTA_MINUTES = {
    "через минуту": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': 1},
    "через одну минуту": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': 1},
    "через минутку": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': 1},
    "через одну минутку": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': 1},
    "одну минуту": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': 1},
    "одну минутку": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': 1},
    "пару минут": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': 2},
    "через пару минут": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': 2},
    "спустя пару минут": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': 2},
    "через пару минуток": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': 2},
    "спустя пару минуток": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': 2},
    "пару минуток": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': 2},
    "без одной": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': -1},
    "без одной минуты": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': -1},
    "без двух": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': -2},
    "без двух минут": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': -2},
    "без трех": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': -3},
    "без трех минут": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': -3},
    "без пяти": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': -5},
    "без пяти минут": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': -5},
    "без десяти": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': -10},
    "без десяти минут": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': -10},
    "без пятнадцати": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': -15},
    "без пятнадцати минут": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': -15},
    "без двадцати": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': -20},
    "без двадцати минут": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': -20},
    "без двадцати пяти": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': -25},
    "без двадцати пяти минут": {'hours': None, 'minutes': None, 'delta_hours': None, 'delta_minutes': -25}
}
for minutes in range(59):
    new_context_key = ' '.join(
        ['через', num2words(minutes, lang='ru'), plural('минута', minutes, with_charges=False)])
    new_context_val = {'hours': None, 'minutes': minutes, 'delta_hours': None, 'delta_minutes': None}
    CONTEXT_TIME_DELTA_MINUTES[new_context_key] = new_context_val

CONTEXT_TIME_DELTA_HOURS = {
    "через четверть часа": {'hours': None, 'minutes': None, 'delta_hours': 0, 'delta_minutes': 15},
    "через полчаса": {'hours': None, 'minutes': None, 'delta_hours': 0, 'delta_minutes': 30},
    "через час": {'hours': None, 'minutes': None, 'delta_hours': 1, 'delta_minutes': None},
    "через часок": {'hours': None, 'minutes': None, 'delta_hours': 1, 'delta_minutes': None},
    "через два часа": {'hours': None, 'minutes': None, 'delta_hours': 2, 'delta_minutes': None},
    "через пару часов": {'hours': None, 'minutes': None, 'delta_hours': 2, 'delta_minutes': None},
    "через пару часиков": {'hours': None, 'minutes': None, 'delta_hours': 2, 'delta_minutes': None},
    "часа через два": {'hours': None, 'minutes': None, 'delta_hours': 2, 'delta_minutes': None},
    "два часа спустя": {'hours': None, 'minutes': None, 'delta_hours': 2, 'delta_minutes': None},
    "через три часа": {'hours': None, 'minutes': None, 'delta_hours': 3, 'delta_minutes': None},
    "через тройку часиков": {'hours': None, 'minutes': None, 'delta_hours': 3, 'delta_minutes': None},
    "часа через три": {'hours': None, 'minutes': None, 'delta_hours': 3, 'delta_minutes': None},
    "три часа спустя": {'hours': None, 'minutes': None, 'delta_hours': 3, 'delta_minutes': None},
    "через четыре часа": {'hours': None, 'minutes': None, 'delta_hours': 4, 'delta_minutes': None},
    "через четыре часика": {'hours': None, 'minutes': None, 'delta_hours': 4, 'delta_minutes': None},
    "часа через четыре": {'hours': None, 'minutes': None, 'delta_hours': 4, 'delta_minutes': None},
    "четыре часа спустя": {'hours': None, 'minutes': None, 'delta_hours': 4, 'delta_minutes': None},
    "через пять часов": {'hours': None, 'minutes': None, 'delta_hours': 5, 'delta_minutes': None},
    "через пять часиков": {'hours': None, 'minutes': None, 'delta_hours': 5, 'delta_minutes': None},
    "часов через пять": {'hours': None, 'minutes': None, 'delta_hours': 5, 'delta_minutes': None},
    "пять часов спустя": {'hours': None, 'minutes': None, 'delta_hours': 5, 'delta_minutes': None},
    "через шесть часов": {'hours': None, 'minutes': None, 'delta_hours': 6, 'delta_minutes': None},
    "через шесть часиков": {'hours': None, 'minutes': None, 'delta_hours': 6, 'delta_minutes': None},
    "часов через шесть": {'hours': None, 'minutes': None, 'delta_hours': 6, 'delta_minutes': None},
    "шесть часов спустя": {'hours': None, 'minutes': None, 'delta_hours': 6, 'delta_minutes': None},
}

CONTEXT_TIME_HALF_HOURS = {
    "полпервого": {'hours': 0, 'minutes': 30, 'delta_hours': 0, 'delta_minutes': 0},
    "полвторого": {'hours': 1, 'minutes': 30, 'delta_hours': 0, 'delta_minutes': 0},
    "полтретьего": {'hours': 2, 'minutes': 30, 'delta_hours': 0, 'delta_minutes': 0},
    "полчетвертого": {'hours': 3, 'minutes': 30, 'delta_hours': 0, 'delta_minutes': 0},
    "полпятого": {'hours': 4, 'minutes': 30, 'delta_hours': 0, 'delta_minutes': 0},
    "полшестого": {'hours': 5, 'minutes': 30, 'delta_hours': 0, 'delta_minutes': 0},
    "полседьмого": {'hours': 6, 'minutes': 30, 'delta_hours': 0, 'delta_minutes': 0},
    "полвосьмого": {'hours': 7, 'minutes': 30, 'delta_hours': 0, 'delta_minutes': 0},
    "полдевятого": {'hours': 8, 'minutes': 30, 'delta_hours': 0, 'delta_minutes': 0},
    "полдесятого": {'hours': 9, 'minutes': 30, 'delta_hours': 0, 'delta_minutes': 0},
    "пол-одиннадцатого": {'hours': 10, 'minutes': 30, 'delta_hours': 0, 'delta_minutes': 0},
    "полодиннадцатого": {'hours': 10, 'minutes': 30, 'delta_hours': 0, 'delta_minutes': 0},
    "полдвенадцатого": {'hours': 11, 'minutes': 30, 'delta_hours': 0, 'delta_minutes': 0},
}

CONTEXT_TIME_HOURS = {
    "полдень": {'hours': 12, 'minutes': 0, 'delta_hours': 0, 'delta_minutes': 0},
    "полночь": {'hours': 0, 'minutes': 0, 'delta_hours': 0, 'delta_minutes': 0},
    "час ровно": {'hours': 1, 'minutes': 0, 'delta_hours': 0, 'delta_minutes': 0},
}
# набиваем контекст вариантами
for key in NUM_WORDS:
    val = NUM_WORDS[key]

    new_context_key: str = ' '.join([num2words(val, lang='ru'), 'ровно'])
    new_context_val: dict = {'hours': val, 'minutes': 0, 'delta_hours': None, 'delta_minutes': None}
    CONTEXT_TIME_HOURS[new_context_key] = new_context_val

    new_context_key: str = ' '.join([num2words(val, lang='ru'), plural('час', val, with_charges=False), 'ровно'])
    new_context_val: dict = {'hours': val, 'minutes': 0, 'delta_hours': None, 'delta_minutes': None}
    CONTEXT_TIME_HOURS[new_context_key] = new_context_val

    new_context_key = ' '.join([num2words(val, lang='ru'), plural('час', val, with_charges=False), 'ноль-ноль'])
    new_context_val = {'hours': val, 'minutes': 0, 'delta_hours': None, 'delta_minutes': None}
    CONTEXT_TIME_HOURS[new_context_key] = new_context_val

    new_context_key = ' '.join([num2words(val, lang='ru'), plural('час', val, with_charges=False), 'ноль ноль'])
    new_context_val = {'hours': val, 'minutes': 0, 'delta_hours': None, 'delta_minutes': None}
    CONTEXT_TIME_HOURS[new_context_key] = new_context_val

    new_context_key = ' '.join(['без одной минуты', num2words(val, lang='ru'), num2words(0, lang='ru')])
    new_context_val = {'hours': val, 'minutes': 0, 'delta_hours': None, 'delta_minutes': -1}
    CONTEXT_TIME_HOURS[new_context_key] = new_context_val

    for delta_key in CONTEXT_TIME_DELTA_MINUTES:
        delta_key_words = re.findall(r'[а-яё0-9]+', delta_key.lower())
        if 'без' in delta_key_words:
            delta_val = CONTEXT_TIME_DELTA_MINUTES[delta_key]
            delta_val_minutes = delta_val['delta_minutes']
            new_context_key = ' '.join([delta_key, num2words(val, lang='ru')])
            new_context_val = {'hours': val, 'minutes': 0, 'delta_hours': None, 'delta_minutes': delta_val_minutes}
            CONTEXT_TIME_HOURS[new_context_key] = new_context_val

    for minutes in range(9):
        new_context_key = ' '.join(
            [num2words(val, lang='ru'), plural('час', val, with_charges=False), 'ноль', num2words(minutes, lang='ru')])
        new_context_val = {'hours': val, 'minutes': minutes, 'delta_hours': None, 'delta_minutes': None}
        CONTEXT_TIME_HOURS[new_context_key] = new_context_val

    for minutes in range(59):
        if minutes % 5 == 0:
            new_context_key = ' '.join(
                [num2words(val, lang='ru'), plural('час', val, with_charges=False), num2words(minutes, lang='ru')])
            new_context_val = {'hours': val, 'minutes': minutes, 'delta_hours': None, 'delta_minutes': None}
            CONTEXT_TIME_HOURS[new_context_key] = new_context_val

CONTEXT_TIME = {**CONTEXT_TIME_DELTA_MINUTES, **CONTEXT_TIME_HOURS, **CONTEXT_TIME_DELTA_HOURS,
                **CONTEXT_TIME_HALF_HOURS}

alarm_vector_search = VectorSearch(CONTEXT_TIME)

# нечеткий поиск
def equ(text, needed, ratio_ref: int = 70):
    ratio = fuzz.ratio(text, needed)
    return ratio >= ratio_ref


def detect_intent(text: str) -> tuple[str | None, str | None]:
    """
    Возвращает (intent, сработавший_шаблон) либо (None, None)
    """
    text_l = text.lower()
    best = (0, None, None)  # score, intent, pattern
    for intent, patterns in INTENT_PATTERNS.items():
        for p in patterns:
            sc = fuzz.partial_ratio(p, text_l)
            if sc > best[0]:
                best = (sc, intent, p)
    return (best[1], best[2]) if best[0] >= FUZZY_THR else (None, None)


def word2num(w: str) -> int | None:
    return NUM_WORDS.get(w.lower())


# ---------------------------------------------------------------------
# 4.   ОБЪЕДИНЁННЫЙ parser времени
# ---------------------------------------------------------------------
def parse_time(text: str, base_arg: datetime | None = None, phrase: str | None = None) -> tuple[
    datetime | None, str | None]:
    """
    Возвращает (datetime, matched_substring) либо (None,None)
    """

    words = re.findall(r'[а-яё0-9]+', text.lower())
    phrase_words = []
    if phrase:
        phrase_words = re.findall(r'[а-яё0-9]+', phrase.lower())
    words_to_exclude = ["", "без", "что", "в", "на", "мне", "напомни", "будильник",
                        "встреча", "встречу", "встретимся", "напомни", "поставь", "организуй",
                        "забукай", "завтра", "послезавтра", "давай", "давайте", "", ""]

    filtered_words = []
    word_len = len(words)
    i = 0
    while i < word_len:
        word = words[i]
        if word in words_to_exclude:
            i += 1
            continue

        if word in phrase_words:
            i += 1
            continue

        filtered_words.append(word)
        i += 1

    filtered_text = ' '.join(filtered_words)

    base = base_arg or datetime.now()
    reminder = base
    time_modificator = alarm_vector_search.find_answer(filtered_text)
    if time_modificator:
        hours = time_modificator['hours']
        if hours:
            reminder = reminder.replace(hour=hours)

        minutes = time_modificator['minutes']
        if minutes:
            reminder = reminder.replace(minute=minutes)

        d_hours = time_modificator['delta_hours']
        if d_hours:
            reminder = reminder + timedelta(hours=d_hours)

        d_minutes = time_modificator['delta_minutes']
        if d_minutes:
            reminder = reminder + timedelta(minutes=d_minutes)

    # if reminder <= datetime.now():
    #     reminder = reminder + timedelta(hours=12)

    return reminder, None


# ---------------------------------------------------------------------
# 5.   ИЗВЛЕЧЕНИЕ ТЕКСТА НАПОМИНАНИЯ
# ---------------------------------------------------------------------
def extract_message(text: str, intent_pat: str) -> str | None:
    """
    Обрезаем шаблон намерения и найденный кусок времени; чистим служебные слова
    """
    t = text.lower()
    # убираем часть до конца шаблона 'напомни …'
    idx = t.find(intent_pat)
    if idx != -1:
        remainder = text[idx + len(intent_pat):]
    else:
        remainder = text

    words = re.findall(r'[а-яё0-9]+', remainder.lower())

    words_to_exclude = ["", "без", "сегодня", "завтра", "что", "в", "на", "через", "минуту", "минутку", "минут", "час",
                        "часа", "часов", "ноль",
                        "четверть", "полчаса", "ровно", "ноль-ноль", "ноль ноль", "пару",
                        "мне", "забукай", "встреча", "встречу", "напомни", "поставь", "организуй", ""]
    for key in CONTEXT_TIME_HALF_HOURS.keys():
        words_to_exclude.append(key)
    filtered_words = []
    word_len = len(words)
    i = 0
    while i < word_len:
        word = words[i]
        if "без" == word:
            i += 2
            continue
        if word in words_to_exclude:
            i += 1
            continue
        d_Word = word2num(word)
        if not d_Word:
            filtered_words.append(word)
        i += 1
    remainder = ' '.join(filtered_words)

    return remainder or None


# ---------------------------------------------------------------------
# 6.   ОСНОВНАЯ ТОЧКА ВХОДА
# ---------------------------------------------------------------------
def detect_alarm_command(text: str,
                         now: datetime | None = None) -> dict | None:
    """
    Разбирает фразу пользователя.
    Возвращает:
      {'intent': 'meeting'|'alarm'|'reminder',
       'time':   datetime | None,
       'phrase': str|None }    # только для reminder
    или None, если не распознано.
    """
    now = now or datetime.now()

    intent, ipat = detect_intent(text)
    if not intent:
        return None

    phrase = extract_message(text, ipat)
    dt, time_frag = parse_time(text, base_arg=now, phrase=phrase)
    if (datetime.now() - dt).seconds < 60:
        return None
    return {'intent': intent, 'time': dt, 'phrase': phrase}


# ---------------------------------------------------------------------
# 7.   ДЕМО
# ---------------------------------------------------------------------
if __name__ == '__main__':
    samples = [
        'Будильник на семнадцать ноль ноль',
        'Будильник на семнадцать ноль один',
        'Забукай встречу через четверть часа встречаемся с Ивановыми',
        'Напомни в одиннадцать тридцать попить воды',
        'Напомни через минутку попить воды',
        'Напомни завтра в девять ноль-ноль позвонить маме',
        'Напомни завтра в девять ноль ноль позвонить маме',
        'Будильник на восемь ноль ноль',
        'Напомни через пару минут попить воды',
        'Напомни завтра без десяти двенадцать позвонить маме',
        'Через полчаса напомни мне сделать зарядку',
        'Давай встретимся часов через пять',
        'Поставь будильник на девять ровно',
        'Через полчаса напомни выпить таблетку',
        'Организуй встречу полтретьего с командой',
        'Давай встретимся без пятнадцати шесть',
        'Будильник через два часа',
        'Напомни завтра в девять ровно позвонить папе',
        'Поставь будильник на шесть сорок пять',
        'Организуй встречу в пятницу в пятнадцать тридцать с клиентом',
        'Давай встретимся через два часа',
        'Давай встретимся через пару часов',
        'Давай встретимся часа через три',
    ]

    base = datetime.now().replace(day=1, hour=11, minute=0, second=0, microsecond=0)

    for s in samples:
        res = detect_alarm_command(s, base)
        print(f'Фраза: {s!r}')
        if res:
            print('  intent :', res['intent'])
            print('  time   :', res['time'])
            if res['phrase'] is not None:
                print('  phrase :', res['phrase'])
        else:
            print('  → не распознано')
        print('-' * 60)
