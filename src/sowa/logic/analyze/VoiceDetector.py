import json
import os
import pickle
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
import soundfile as sf
import torch
from vosk import KaldiRecognizer, Model, SpkModel

CURRENT_DIRECTORY = os.path.dirname(os.path.abspath(__file__))


class RussianSpeakerRecognizer:
    """
    Простая оф-лайн идентификация русскоговорящих пользователей.
    Для каждого говорящего хранится массив x-vector-эмбеддингов.
    """

    def __init__(
            self,
            asr_model_dir: str,
            spk_model_dir: str,
            sample_rate: int = 16000,
            threshold: float = 0.6,
            device: str = "cpu",
    ):
        """
        asr_model_dir  – распакованная папка с ru-ASR-моделью Vosk.
        spk_model_dir  – распакованная папка `vosk-model-spk-*`.
        sample_rate    – 16 кГц (поддерживается моделью).
        threshold      – минимальный cosine-score для «совпало».
        device         – "cpu" или "cuda" (CUDA 10.x).
        """
        self.sample_rate = sample_rate
        self.threshold = threshold
        self.device = torch.device(device)

        self._asr = Model(str(asr_model_dir))
        self._spk = SpkModel(str(spk_model_dir))

        # база: {имя: [torch.Tensor(128)]}
        self._db: Dict[str, List[torch.Tensor]] = {}

        # инициализируем рекогнайзер с поддержкой speaker embedding
        self._rec = KaldiRecognizer(self._asr, self.sample_rate, self._spk)
        self._rec.SetWords(False)

    # -------------------- публичное API -------------------- #

    def enroll(self, name: str, wav_path: str) -> None:
        """Добавить (или дополнить) спикера новым эталоном."""
        vec = self._extract_xvector(wav_path)
        self._db.setdefault(name, []).append(vec)

    def recognize(self, wav_path: str) -> Tuple[Optional[str], float]:
        """Вернёт (имя_спикера | None, score)."""
        if not self._db:
            raise RuntimeError("База пуста. Сначала вызовите enroll().")

        probe = self._extract_xvector(wav_path)  # (128,)
        best_name, best_score = None, -1.0

        return self.get_score(best_name, best_score, probe)

    def recognize(self, data: bytes) -> Tuple[Optional[str], float]:
        """Вернёт (имя_спикера | None, score)."""
        if not self._db:
            raise RuntimeError("База пуста. Сначала вызовите enroll().")

        probe = self._parse_bytes(data)  # (128,)
        best_name, best_score = None, -1.0

        return self.get_score(best_name, best_score, probe)

    def list_speakers(self) -> List[str]:
        return list(self._db.keys())

    def save_db(self, file: str) -> None:
        with open(file, "wb") as f:
            # переводим все в CPU-numpy, чтобы не тащить CUDA-тензоры в файл
            serializable = {k: [v.cpu().numpy() for v in lst] for k, lst in self._db.items()}
            pickle.dump(serializable, f)

    def load_db(self, file: str) -> None:
        with open(file, "rb") as f:
            raw = pickle.load(f)
        self._db = {k: [torch.as_tensor(v, device=self.device) for v in lst] for k, lst in raw.items()}

    # -------------------- утилиты -------------------- #
    def get_score(self, best_name, best_score, probe):
        for name, ref_vectors in self._db.items():
            # берём среднее из всех эталонов пользователя
            ref_mean = torch.vstack(ref_vectors).mean(dim=0)
            score = self._cosine(probe, ref_mean)
            if score > best_score:
                best_name, best_score = name, score
        if best_score < self.threshold:
            return None, float(best_score)
        return best_name, float(best_score)

    def _parse_bytes(self, bytes_data: bytes) -> torch.Tensor:
        # потоково кормим модель кусками по 4000 сэмплов
        chunk_size = 4000
        idx = 0

        while idx < len(bytes_data):
            chunk = bytes_data[idx: idx + chunk_size]
            self._rec.AcceptWaveform(chunk)
            idx += chunk_size

        res = json.loads(self._rec.FinalResult())
        if "spk" not in res:
            raise RuntimeError("Не удалось извлечь x-vector (слишком мало речи?)")

        vec_np = np.asarray(res["spk"], dtype=np.float32)
        return torch.from_numpy(vec_np).to(self.device)

    def _extract_xvector(self, wav_path: str) -> torch.Tensor:
        """
        Получаем x-vector размером 128 через KaldiRecognizer.
        Файл обязан быть mono 16 кГц (8-, 16-, 24-b
        it PCM или FLAC).
                """
        data, sr = sf.read(str(wav_path), dtype="int16")
        if sr != self.sample_rate:
            raise ValueError(f"Ожидается {self.sample_rate} Гц, в файле {sr} Гц")

        return self._parse_bytes(data)

    @staticmethod
    def _cosine(a: torch.Tensor, b: torch.Tensor) -> float:
        return float(torch.nn.functional.cosine_similarity(a, b, dim=0, eps=1e-9).item())


# ------------------------ демо ------------------------ #

if __name__ == "__main__":
    """
    Пример использования.
    Все файлы: mono 16 кГц.
    """
    model_path = os.path.join(CURRENT_DIRECTORY, '../../../resources/vosk-model-ru-0.22')
    model_spk_path = os.path.join(CURRENT_DIRECTORY, '../../../resources/vosk-model-spk-0.4')
    rec = RussianSpeakerRecognizer(
        asr_model_dir=model_path,
        spk_model_dir=model_spk_path,
        threshold=0.2,  # подстройте под свои микрофоны
        device="cpu",  # либо "cuda", если у вас GPU с CUDA 10.x
    )

    # Заполняем базу
    eugen_sample = os.path.join(CURRENT_DIRECTORY, '../../resources/voices/master2.wav')
    rec.enroll("Женя", eugen_sample)

    # Сохраним базу на диск
    rec.save_db("speakers.pkl")

    # Позднее можем её загрузить:
    # rec.load_db("speakers.pkl")

    # Пробуем опознать
    test_sample = os.path.join(CURRENT_DIRECTORY, '../../resources/voices/test.wav')
    name, score = rec.recognize(test_sample)
    if name:
        print(f"Говорит {name}  (score={score:.3f})")
    else:
        print(f"Голос не распознан (лучший score={score:.3f})")
'''
Краткие рекомендации:
• Длина эталонных записей ≥ 5с, отсутствие музыки и шумов заметно влияет на точность.
• Значение `threshold` зависит от аппаратуры и условий записи; подберите его эмпирически(обычно 0.55 - 0.65).
• Если планируется работа на GPU, запустите скрипт с переменной окружения `CUDA_VISIBLE_DEVICES = 0` и передайте `device = "cuda"`.
• Базу спикеров полезно периодически дозаполнять новыми записями: чем разнообразнее акустические условия, тем лучше обобщение.
'''
