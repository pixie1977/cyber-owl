# coding: utf-8
import datetime
import re
from datetime import datetime, timedelta

from dateparser.search import search_dates
from rapidfuzz import fuzz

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
FUZZY_THR = 75  # минимальный % совпадения RapidFuzz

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

GEN_HOUR = {
    'первого': 1, 'второго': 2, 'третьего': 3, 'четвертого': 4, 'пятого': 5,
    'шестого': 6, 'седьмого': 7, 'восьмого': 8, 'девятого': 9, 'десятого': 10,
    'одиннадцатого': 11, 'двенадцатого': 12,
}

NUM_WORDS = {**ONES, **TEENS, **TENS}

SPECIAL_MINUTES = {
    "ноль ноль": 0,
    "ноль-ноль": 0,
    "через минуту": 1,
    "через минутку": 1,
    "одну минуту": 1,
    "одну минутку": 1,
    "пару минут": 2,
    "пару минуток": 2,
    "без пяти": -5,
    "без пяти минут": -5,
    "без десяти": -10,
    "без десяти минут": -10,
    "без двадцати": -20,
    "без двадцати минут": -20,
    "без двадцати пяти": -25,
    "без двадцати пяти минут": -25,
}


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
# 3.   ПАРСИНГ ОСОБЫХ РУССКИХ ФОРМ ВРЕМЕНИ
# ---------------------------------------------------------------------
def _parse_half(text: str, base: datetime) -> tuple[datetime | None, str | None]:
    """
    'полвторого', 'полтретьего' => baseDate HH:30
    """
    m = re.search(r'\bпол([а-я]+)\b', text.lower())
    if not m:
        return None, None
    gen = m.group(1)
    hour = GEN_HOUR.get(gen)
    if not hour:
        return None, None
    # 'полвторого' -> 1:30   => hour-1
    h = (hour - 1) or 12
    dt = base.replace(hour=h % 24, minute=30, second=0, microsecond=0)
    if dt <= base:  # если уже прошло, сдвигаем сутки
        dt += timedelta(days=1)
    return dt, m.group(0)


def _parse_bez(text: str, base: datetime) -> tuple[datetime | None, str | None]:
    """
    'без десяти двенадцать' → 11:50
    """
    pattern = r'\bбез\s+(\d{1,2}|[а-я]+)\s+(?:минут[ы][у][ку][ок]?|мин\.?)?\s+([а-я]+|\d{1,2})\b'
    m = re.search(pattern, text.lower())
    if not m:
        # если не нашли по регулярке - ищем по таблице
        words = re.findall(r'[а-яё0-9]+', text.lower())
        len_words = len(words)
        if len_words > 3:
            for i in range(len(words) - 3):
                test_phrase = ' '.join(words[i:i + 2])
                if test_phrase in SPECIAL_MINUTES:
                    test_slice_index = 3
                    test_phrase_with_minutes = ' '.join(words[i:i + 3])
                    if test_phrase_with_minutes in SPECIAL_MINUTES:
                        test_slice_index = 4
                    delta_minutes = SPECIAL_MINUTES[test_phrase]
                    if 'ноль ноль' == test_phrase:
                        hours = word2num(words[i - 1])
                    else:
                        hours = word2num(words[test_slice_index + 1])
                    res_date = base
                    if hours:
                        res_date = res_date.replace(hour=hours)
                    if delta_minutes:
                        res_date = res_date + timedelta(minutes=delta_minutes)
                    msg = ' '.join(words[(test_slice_index + 2):])
                    return res_date, msg
        return None, None
    mins_raw, hour_raw = m.groups()

    # минуты
    mins = int(mins_raw) if mins_raw.isdigit() else word2num(mins_raw)
    # час
    if hour_raw.isdigit():
        hour = int(hour_raw) % 24
    else:
        hour = word2num(hour_raw) or GEN_HOUR.get(hour_raw) or 0
    if not mins or not hour:
        return None, None

    target = datetime.combine(base.date(), datetime.min.time())
    target = target.replace(hour=(hour - 1) % 24, minute=60 - mins)
    if target <= base:
        target += timedelta(days=1)
    return target, m.group(0)


def _parse_exact_hour(text: str, base: datetime) -> tuple[datetime | None, str | None]:
    """
    '9 ровно',  '13 ровно'  -> HH:00
    """
    m = re.search(r'\b(\d{1,2})\s+ровно\b', text.lower())
    if not m:
        return None, None
    hour = int(m.group(1)) % 24
    dt = base.replace(hour=hour, minute=0, second=0, microsecond=0)
    if dt <= base:
        dt += timedelta(days=1)
    return dt, m.group(0)


SPECIAL_PARSERS = (_parse_half, _parse_bez, _parse_exact_hour)


# ---------------------------------------------------------------------
# 4.   ОБЪЕДИНЁННЫЙ parser времени
# ---------------------------------------------------------------------
def parse_time(text: str, base: datetime | None = None) -> tuple[datetime | None, str | None]:
    """
    Возвращает (datetime, matched_substring) либо (None,None)
    """
    base = base or datetime.now()

    # 1. собственные регулярки
    for fn in SPECIAL_PARSERS:
        dt, span = fn(text, base)
        if dt:
            return dt, span

    # 2. dateparser.search – ищем любые даты/интервалы
    res = search_dates(text, languages=['ru'], settings={
        'RELATIVE_BASE': base, 'PREFER_DATES_FROM': 'future'
    })
    if res:
        # берём первый фрагмент, ушедший в будущее
        for frag, dt in res:
            if dt > base:
                return dt, frag

    # 3. Специальные случаи

    if 'ноль-ноль' in text.lower() or 'ноль ноль' in text.lower():
        words = re.findall(r'[а-яё0-9]+', text.lower())
        len_words = len(words)
        if len_words > 2:
            for i in range(len(words) - 1):
                if equ(words[i], 'ноль') and equ(words[i + 1], 'ноль'):
                    hour = word2num(words[i - 1])
                    return base.replace(hour=hour, minute=0, second=0, microsecond=0), 'ровно'
    if 'через полчаса' in text.lower():
        return base + timedelta(minutes=30), 'через полчаса'
    if 'через полчасика' in text.lower():
        return base + timedelta(minutes=30), 'через полчаса'
    if 'через четверть часа' in text.lower():
        return base + timedelta(minutes=15), 'через пятнадцать минут'
    if 'через четверть часика' in text.lower():
        return base + timedelta(minutes=15), 'через пятнадцать минут'
    if 'полдень' in text.lower():
        return base.replace(hour=12, minute=0, second=0, microsecond=0)
    if 'полночь' in text.lower():
        return base.replace(hour=0, minute=0, second=0, microsecond=0) + base.timedelta(days=1)

    return None, None


# ---------------------------------------------------------------------
# 5.   ИЗВЛЕЧЕНИЕ ТЕКСТА НАПОМИНАНИЯ
# ---------------------------------------------------------------------
def extract_message(text: str, intent_pat: str, time_frag: str | None) -> str | None:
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

    words_to_exclude = ["", "без", "сегодня", "завтра", "что", "в", "на", "через", "минуту", "минутку", "час", "ровно",
                        "ноль", "ноль-ноль", "мне"]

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

    # исправляем последовательность слов вида "часов через пять" -> "через пять часов"
    # иначе резко усложняются проверки
    words = re.findall(r'[а-яё0-9]+', text.lower())
    for i in range(len(words) - 2):
        if equ(words[i], 'час') and equ(words[i + 1], 'через'):
            words[i], words[i + 1] = words[i + 1], words[i]
            words[i + 1], words[i + 2] = words[i + 2], words[i + 1]
    text = ' '.join(words)

    intent, ipat = detect_intent(text)
    if not intent:
        return None

    dt, time_frag = parse_time(text, base=now)
    phrase = None
    if intent == 'reminder':
        phrase = extract_message(text, ipat, time_frag)

    return {'intent': intent, 'time': dt, 'phrase': phrase}


# ---------------------------------------------------------------------
# 7.   ДЕМО
# ---------------------------------------------------------------------
if __name__ == '__main__':
    samples = [
        'Напомни в одиннадцать тридцать попить воды',
        'Напомни через минутку попить воды',
        'Напомни завтра в девять ноль-ноль позвонить маме',
        'Напомни завтра в девять ноль ноль позвонить маме',
        'Будильник на восемь ноль ноль',
        'Напомни через пару минут попить воды',
        'Забукай встречу через четверть часа встречаемся с Ивановыми',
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
