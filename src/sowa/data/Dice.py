import random
from statistics import mean
from typing import List, Union, Tuple, Optional, Literal

import numpy as np

from data.MerovinjanReplicsForDnD import MerovinJanReplicsForDnD

STAT_MODE = Literal['max', 'min', 'avg']


class Dice:
    """
    Класс для броска игральных кубиков (d4, d6, d20 …).
    Позволяет:
        • бросать один кубик произвольное число раз;
        • получать max/min/avg по серии бросков;
        • при броске d20 сопровождать значения 1 и 20 едкими репликами в стиле Меровиньяна.
    """

    def __init__(self, sides: int = 20) -> None:
        self._REPLICS_SHUFFLE = MerovinJanReplicsForDnD()
        if sides < 2:
            raise ValueError("У кубика должно быть минимум две грани.")
        self.sides = sides
        random.seed()

    # ===============  СЕРВИСНЫЕ МЕТОДЫ  =================

    def _single_roll(self) -> int:
        """Бросок одного кубика."""
        return random.randint(1, self.sides)

    def _maybe_merovingian(self, value: int, enable: bool) -> Optional[str]:
        """Возвращает едкую реплику, если это d20 и значение граничное."""
        if enable and self.sides == 20 and value in (1, 20):
            return self._REPLICS_SHUFFLE.get_comment(value)
        return None

    # ===============  ПУБЛИЧНЫЙ ИНТЕРФЕЙС  ==============

    def roll(
            self,
            times: int = 1,
            stat: STAT_MODE = None,
            with_remark: bool = True
    ) -> Union[int, float, List[int], Tuple[Union[int, float, List[int]], str]]:
        """
        Бросить кубик `times` раз.
        Параметры:
            times      – сколько раз бросать (>=1);
            stat       – None | 'max' | 'min' | 'avg';
            with_remark – добавлять ли реплику для критических d20.
        Возвращает:
            • если times == 1 и stat is None  -> int  (+ опц. реплика);
            • если times  > 1   и stat is None  -> List[int];
            • если stat задан ('max'|'min'|'avg') -> соответствующее значение;
            • если добавлена реплика -> кортеж (результат, реплика).
        """
        if times < 1:
            raise ValueError("Количество бросков должно быть положительным.")

        rolls: List[int] = [self._single_roll() for _ in range(times)]

        # --- Статистика по запросу ---
        result: Union[int, float, List[int]]
        if stat is None:
            result = rolls[0] if times == 1 else np.sum(rolls)
        elif stat == "max":
            result = max(rolls)
        elif stat == "min":
            result = min(rolls)
        elif stat == "avg":
            result = round(mean(rolls), 2)
        else:
            raise ValueError("Статистика может быть только 'max', 'min' или 'avg'.")

        # --- Реплика от Меровиньяна ---
        remark = None
        if times == 1:  # реплика только при одиночном броске
            remark = self._maybe_merovingian(rolls[0], with_remark)

        return (result, remark) if remark else (result, "")

    # ===============  УДОБНЫЕ АЛИАСЫ  ===================

    def max(self, times: int) -> int:
        return self.roll(times=times, stat="max")  # type: ignore

    def min(self, times: int) -> int:
        return self.roll(times=times, stat="min")  # type: ignore

    def avg(self, times: int) -> float:
        return self.roll(times=times, stat="avg")  # type: ignore


# ====================  ПРИМЕР ИСПОЛЬЗОВАНИЯ  ====================

if __name__ == "__main__":
    d6 = Dice(6)
    print("Бросаем d6 три раза:", d6.roll(times=3))  # [2, 5, 6]
    print("Максимум из пяти бросков d6:", d6.max(5))  # 5 или 6
    print("Среднее из десяти бросков d6:", d6.avg(10))  # 3.4 …

    d20 = Dice()  # по умолчанию 20 граней
    print("Одиночный d20:", d20.roll())  # 1–20
    print("Крит с репликой:", d20.roll(with_remark=True))  # (20, "Voilà! …") или (1, "Какая пикантная …")
    print("Минимум из четырёх d20:", d20.min(4))  # 1–20
