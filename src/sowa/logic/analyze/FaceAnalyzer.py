import threading
from time import sleep

import cv2
from deepface import DeepFace

from logic.basic.Camera import Camera
from logic.basic.Constants import DETECTED_FACES, COM_ID, OWNER, FACES


# CURRENT_DIRECTORY = os.path.dirname(os.path.abspath(__file__))
# DATA_DIRECTORY = os.path.join(CURRENT_DIRECTORY, 'data')

class FaceAnalyzer(threading.Thread):
    def __init__(self, cap: Camera, executor:callable = None):
        threading.Thread.__init__(self)
        self.__setattr__('daemon', True)
        self._detector_backend = "retinaface"  # или 'opencv', 'mediapipe', 'ssd' и т.д.
        self._cap = cap
        self._executor = executor
        self._running = True
        self._result = None

    def decode_emotion(self, raw_emotion: str, gender: str):
        match raw_emotion:
            case 'angry':
                if gender == 'Man':
                    return 'сердитый'
                else:
                    return 'сердитая'
            case 'disgust':
                if gender == 'Man':
                    return 'презрительный'
                else:
                    return 'презрительная'
            case 'fear':
                if gender == 'Man':
                    return 'испуганный'
                else:
                    return 'испуганная'
            case 'happy':
                if gender == 'Man':
                    return 'счастливый'
                else:
                    return 'счастливая'
            case 'sad':
                if gender == 'Man':
                    return 'печальный'
                else:
                    return 'печальная'
            case 'surprise':
                if gender == 'Man':
                    return 'удивленный'
                else:
                    return 'удивленная'
            case _:  # Default case, similar to 'else'
                if gender == 'Man':
                    return 'спокойный'
                else:
                    return 'спокойная'

    def getFirstEmotionCode(self):
        if self.result is None:
            return None
        face = self.result[0]
        emotion = face['dominant_emotion']
        gender = face['dominant_gender']
        return emotion, gender

    def getFirstEmotion(self):
        if self.result is None:
            return None
        face = self.result[0]
        gender = face['dominant_gender']
        emotion = face['dominant_emotion']

        return self.decode_emotion(emotion, gender)

    def stop(self):
        self._running = False

    def run(self):
        while self._running:
            frame_bgr = self._cap.getFrame()
            if frame_bgr is None:
                pass
            frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)

            try:
                result = DeepFace.analyze(
                    img_path=frame_rgb,  # можно передать и frame_bgr
                    actions=("age", "gender", "emotion"),
                    detector_backend=self._detector_backend,
                    enforce_detection=False,  # чтобы не падать, если лицо не найдено
                    anti_spoofing=True
                )
                self.result = result
                command = {
                    COM_ID: DETECTED_FACES,
                    FACES: result,
                    OWNER: None
                }
                if self._executor is not None:
                    self._executor(command)
            except Exception as e:
                # логируем или пропускаем кадр
                print(e)
                sleep(1)
