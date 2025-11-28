# Примеры вопросов и ответов
from functools import lru_cache

DND_MARKERS = ['кинь', 'кинуть', 'брось', 'бросить', 'бросай', 'бросок', 'спасбросок', 'спас-бросок']

CONTEXT_DND = None

PREFIX1 = "Сова кинь "
PREFIX2 = "Сова брось "

UNITS_M = {0: 'ноль', 1: 'один', 2: 'два', 3: 'три', 4: 'чет+ыре',
           5: 'пять', 6: 'шесть', 7: 'семь', 8: 'в+осемь', 9: 'д+евять'}

UNITS_COUNT = {0: 'ноль', 1: 'один', 2: 'два', 3: 'три', 4: 'чет+ыре', 5: 'пять', 6: 'шесть', 7: 'семь', 8: 'в+осемь',
               9: 'д+евять', 10: 'д+есять', 11: 'од+иннадцать', 12: 'двен+адцать', 13: 'трин+адцать',
               14: 'чет+ырнадцать',
               15: 'пятн+адцать', 16: 'шестн+адцать', 17: 'семн+адцать', 18: 'восемн+адцать', 19: 'девятн+адцать'}

TEENS = {10: 'д+есять', 11: 'од+иннадцать', 12: 'двен+адцать', 13: 'трин+адцать',
         14: 'чет+ырнадцать', 15: 'пятн+адцать', 16: 'шестн+адцать',
         17: 'семн+адцать', 18: 'восемн+адцать', 19: 'девятн+адцать'}

UNITS_DICE = {2: 'два', 4: 'чет+ыре', 6: 'шесть', 8: 'в+осемь', 10: 'д+есять', 12: 'двен+адцать',
              20: 'дв+адцать', 100: 'сто'}

TENS = {20: 'дв+адцать', 30: 'три+дцать', 40: 'с+орок', 50: 'пятьдес+ят', 60: 'шестьдес+ят', 70: 'семьдес+ят',
        80: 'восемьдес+ят', 90: 'девян+осто'}

HUNDREDS = {100: 'сто', 200: 'дв+ести', 300: 'тр+иста',
            400: 'чет+ыреста', 500: 'пятьс+от', 600: 'шестьс+от',
            700: 'семьс+от', 800: 'восемьс+от', 900: 'девятьсот',
            1000: 'т+ысяча'}


# --- Вспомогательные функции -------------------------------------------------
@lru_cache(maxsize=None)
def number_to_words(n: int) -> str:
    """0‥59 → слова c учётом рода."""
    if n < 0 or n >= 1000:
        raise ValueError('n должно быть 0‥100')

    if n < 10:
        return UNITS_M[n]
    elif 10 <= n < 20:
        return TEENS[n]
    elif n > 100:
        hundreds, _ = divmod(n, 100)
        words = HUNDREDS[hundreds * 100]
        sub_n = n - (hundreds * 100)
        if sub_n == 0:
            pass
        elif 10 <= sub_n < 20:
            words += ' ' + TEENS[sub_n]
        else:
            tens, units = divmod(sub_n, 10)
            words += ' ' + TENS[tens * 10]
            if units:
                words += ' ' + UNITS_M[units]
    else:
        tens, units = divmod(n, 10)
        words = TENS[tens * 10]
        if units:
            words += ' ' + UNITS_M[units]
    return words


def init_context_dnd():
    res = {}
    for i in range(1, 100):
        for key in UNITS_DICE:
            s_num = number_to_words(i)
            for prefix in [PREFIX1, PREFIX2]:
                q = f'{prefix}{s_num} дэ {UNITS_DICE[key]}'.replace('+', '')
                v = f'{i}d{key}'
                res[q] = v

    for prefix in [PREFIX1, PREFIX2]:
        q = f'{prefix} спасбросок'
        v = '1d20'
        res[q] = v

    for prefix in [PREFIX1, PREFIX2]:
        q = f'{prefix} на попадание'
        v = '1d20'
        res[q] = v
    return res


def get_context_dnd():
    global CONTEXT_DND
    if CONTEXT_DND is None:
        CONTEXT_DND = init_context_dnd()
    return CONTEXT_DND

def main() -> None:
    print(number_to_words(1))
    print(number_to_words(11))
    print(number_to_words(21))
    print(number_to_words(51))
    print(number_to_words(99))
    print(number_to_words(111))
    print(number_to_words(599))
    print(number_to_words(600))
    print(number_to_words(999))


if __name__ == "__main__":
    main()