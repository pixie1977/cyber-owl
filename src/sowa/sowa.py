#!/usr/bin/python3
import os
import sys
import time
import tracemalloc

import pygame
import torch

from FaceDetectionProcessor import FaceDetectionProcessor
from SpeechToText import STT
from TextToSpeech import TTS
from logic.BehaviourAutomat import BehaviourAutomat
from logic.TimeParserML import re_train_model
from logic.UserAlarmDetectorML import init_parse_time_model
from logic.analyze.DirectionAnalyzer import DirectionAnalyzer
from logic.analyze.FaceAnalyzer import FaceAnalyzer
from logic.basic.Camera import Camera
from logic.basic.Ld06 import LD06
from logic.basic.ServoController import ServoControllerThread
from utils.Utils import Utils
from utils.WordsTimedCache import WordsTimedCache

# log
log = Utils.create_logger(__name__)

# load Vosk library
CURRENT_DIRECTORY = os.path.dirname(os.path.abspath(__file__))
# DATA_DIRECTORY = os.path.join(CURRENT_DIRECTORY, 'data')
time_model_path = os.path.join(CURRENT_DIRECTORY, '../resources/models/time-parser/time_parser_model_weights.pth')
stoi_path = os.path.join(CURRENT_DIRECTORY, '../resources/models/time-parser/time_parser_stoi.json')

re_train_model(model_path=time_model_path)
init_parse_time_model(model_path=time_model_path, stoi_path=stoi_path)

# init PyGame for audio output
pygame.init()
pygame.mixer.init()
pygame.mixer.music.set_volume(1.0)

# starting the monitoring
tracemalloc.start()

word_cache = WordsTimedCache(5)

cap = Camera()
servo_controller = ServoControllerThread("COM3")#"/dev/ttyACM0")
# face_detection_processor = FaceDetectionProcessor(
#     face_analyzer=face_analyzer,
#     servo_controller=servo_controller,
# )
device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
tts = TTS()
stt = STT(model_path="../resources/models/vosk-model-ru-0.22",
          model_spk_path="../resources/models/vosk-model-spk-0.4",
          voices_dir_path="../resources/voices",
          samplerate=16000)

behaviour_automat = BehaviourAutomat(
    tts=tts,
    servo_controller=servo_controller
)

face_analyzer = FaceAnalyzer(cap=cap, executor=behaviour_automat.push_command)

lidar = LD06('COM4')
direction_analyzer = DirectionAnalyzer(lidar=lidar, executor=behaviour_automat.push_command)

# показывает размер занимаемой памяти
def show_memory():
    currentMem, peakMem = tracemalloc.get_traced_memory()
    log.info('==== currentMem: ' + str(currentMem) + ', peakMem: ' + str(peakMem))


# основной callback программы - реакция на распознанный текст


if __name__ == '__main__':
    try:
        servo_controller.sowa_sleep()
        servo_controller.start()
        face_analyzer.start()
        # face_detection_processor.start()
        servo_controller.sowa_ready()
        behaviour_automat.start()
        lidar.start()
        direction_analyzer.start()
        log.info("listen...")
        stt.listen(behaviour_automat.push_command)

        while True:
            time.sleep(10)
    except Exception as e:
        log.error('main()::exception: %s', e)

    log.info('\nПрограмма завершена')
    # face_detection_processor.face_detection_processorstop()
    face_analyzer.stop()
    servo_controller.stop()
    cap.close()
    stt.close()
    tts.close()
    tracemalloc.stop()
    sys.exit()
