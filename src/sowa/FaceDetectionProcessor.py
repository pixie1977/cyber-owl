import logging
from threading import Thread
from time import sleep

from logic.basic import ServoController
from logic.analyze.FaceAnalyzer import FaceAnalyzer


class FaceDetectionProcessor(Thread):
    log = logging.getLogger(__name__)

    def __init__(self,
                 face_analyzer: FaceAnalyzer = None,
                 servo_controller: ServoController = None) -> None:
        super().__init__()
        self.daemon = True
        self._face_analyzer = face_analyzer
        self._servo_controller = servo_controller
        self._is_running_process = True

    # запуск потока
    def run(self) -> None:
        try:
            if self._face_analyzer:
                self.process()
        finally:
            self.log.info('Face analyze stopped...')

    def process(self):
        while self._is_running_process:
            try:
                emotion_code, gender = self._face_analyzer.getFirstEmotionCode()
                emotion = self._face_analyzer.getFirstEmotion()
                if emotion:
                    print('Emotion detected: ' + emotion_code)
                    sleep(5)
                else:
                    sleep(1)
            except Exception as e:
                self.log.error(e)
                sleep(5)

        self.on_quit()

    # закрываем объекты
    def on_quit(self):
        pass

    def stop(self):
        self._is_running_process = False
        pass
