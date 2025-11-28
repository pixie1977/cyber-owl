import random
import re
import time
from collections import deque
from enum import Enum
from threading import Thread

from chatterbot.conversation import Statement
from fuzzywuzzy import fuzz

import TextToSpeech
from data.ContextCommon import get_common_context
from data.ContextDnD import DND_MARKERS, get_context_dnd
from data.ContextEnableOrDisable import get_enable_speech, get_disable_speech
from data.ContextExpression import get_mat_speech, get_blat_speech
from data.ContextPsychology import get_young_woman_phrase, get_woman_phrase, get_young_man_phrase, get_man_phrase, \
    get_psychology_phrase
from logic.AlarmProcessor import AlarmProcessor
from logic.DnDVectorSearch import DnDVectorSearch
from logic.UserAlarmDetectorML import detect_alarm_command_ml
from logic.VectorSearchWithChatBot import VectorSearchWithChatBot
from logic.basic import ServoController
from logic.basic.Constants import INC_TEXT, ENCLOSE, IN_BAG, DETECTED_FACES, COM_ID, FACES, TARGET_HOR_ANGLE, \
    TARGET_VERT_ANGLE, ENCLOSE_DETECTED
from utils.ExpressionLanguageDetector import RussianExpressionLanguageDetector
from utils.ShuffleBag import ShuffleBag
from utils.TimeToWords import time_to_text
from utils.Utils import Utils

BEHAVIOUR_STATE = Enum("BEHAVIOUR_STATE", ["SLEEP", "READY", "PROCESSING"])

log = Utils.create_logger(__name__)

common_vector_response = VectorSearchWithChatBot(get_common_context())
dnd_vector_response = DnDVectorSearch(get_context_dnd())
expression_detector = RussianExpressionLanguageDetector()


class BehaviourAutomat(Thread):
    last_phrase_response: str = ""
    last_time_response = time.time()
    is_processing_enable: bool = True
    is_running: bool = True
    last_angle_inclose_timer = time.time()
    enable_face_detection = True

    def __init__(self,
                 tts: TextToSpeech = None,
                 servo_controller: ServoController = None,
                 ):
        Thread.__init__(self)
        self.__setattr__('daemon', True)
        self.tts = tts
        self.servo_controller = servo_controller
        self.alarm_processor = AlarmProcessor(tts=tts)
        self.commands = deque(maxlen=100)
        self.state = BEHAVIOUR_STATE.READY
        self.process_strategy = {
            INC_TEXT: self.process_text,
            ENCLOSE: self.process_distance,
            IN_BAG: self.process_in_bag,
            DETECTED_FACES: self.process_faces
        }

    def push_command(self, command: dict = None):
        self.commands.append(command)

    def run(self):
        while self.is_running:
            try:
                while self.is_running:
                    if len(self.commands) > 0:
                        command = self.commands.pop()
                        if COM_ID in command.keys():
                            id = command[COM_ID]
                            if id in self.process_strategy.keys():
                                self.process_strategy[id](command=command)
                    else:
                        self.commands.clear()
                        time.sleep(0.1)
            except Exception as e:
                log.error(e)
        pass

    def process_text(self, command: dict = None):

        text = ""
        owner = None

        if "text" in command.keys():
            text = command["text"]

        if "owner" in command.keys():
            owner = command["owner"]

        log.debug(f"> {text}")

        try:

            if equ(text, self.last_phrase_response) == True:
                return

            if (self.is_processing_enable == False) & (equ(text, "ну погнали") == True):
                rs_text = get_enable_speech()
                self.last_phrase_response = rs_text
                rs_ssml_text = f"""
                                <speak>
                                {rs_text}
                                </speak>
                                """
                self.tts.text2speech(rs_ssml_text)
                log.debug(f"- {rs_ssml_text}")
                self.is_processing_enable = True
                return

            if not self.is_processing_enable:
                return

            if text:
                if self.process_expression(text):
                    self.last_time_response = time.time()
                    return

            cropped_text = text
            if self.last_time_response_delta() > 10:
                cropped_text = find_and_crop_by_keywords(["сова", "чучело"], text)

            # noinspection PyUnreachableCode
            if equ(cropped_text, "ну-ка выключи"):
                rs_text = get_disable_speech()
                self.last_phrase_response = rs_text
                rs_ssml_text = f"""
                            <speak>
                            <prosody pitch="x-low">
                            {rs_text}
                            </prosody>
                            </speak>
                            """
                self.tts.text2speech(rs_ssml_text)
                log.debug(f"- {rs_ssml_text}")
                self.is_processing_enable = False

            elif text:
                answer = None

                reminder = detect_alarm_command_ml(text)
                if reminder:
                    alarm_time = reminder['time']
                    alarm_msg = reminder['phrase']
                    self.alarm_processor.set_alarm_dt(alarm_time, reminder['intent'], alarm_msg)
                    s_alarm_time = time_to_text(alarm_time)
                    answer = fr'Пр+инято! Напоминание установлено на {s_alarm_time}. '
                    if alarm_msg:
                        answer += f'Сообщ+ение: {alarm_msg}.'

                if answer is None and find_by_keywords_only(DND_MARKERS, text):
                    answer = dnd_vector_response.find_answer(cropped_text)

                if answer is None:
                    answer = common_vector_response.find_answer(cropped_text)

                if answer is None:
                    answer = ''  # "Непонятно"
                    now_time = time.time()
                    if now_time - self.last_time_response < 2:
                        return
                    else:
                        self.last_time_response = now_time

                if isinstance(answer, list):
                    index = random.randint(0, len(answer) - 1)
                    s_answer = answer[index]
                elif isinstance(answer, str):
                    s_answer = answer
                elif type(answer) == ShuffleBag:
                    s_answer = answer.pick()
                elif type(answer) == Statement:
                    s_answer = answer.text
                else:
                    s_answer = answer()
                substring_to_find = "<speak>"
                if substring_to_find in s_answer:
                    print("Substring found." + s_answer)
                    rs_ssml_text = s_answer
                else:
                    print("Substring not found." + s_answer)
                    self.last_phrase_response = s_answer
                    rs_ssml_text = f"""
                               <speak>
                               <prosody pitch="low">
                               {s_answer}
                               </prosody>
                               </speak>
                               """

                self.tts.text2speech(rs_ssml_text)
                self.last_time_response = time.time()
        except Exception as e:
            log.error(e)

    def process_distance(self, command: dict = None):
        central_angle: float = 270  # лидар может стоять под углом - определяем угол, который смотри вперед
        angle_enclose = command[TARGET_HOR_ANGLE] if TARGET_HOR_ANGLE in command else central_angle
        angle_vert = command[TARGET_VERT_ANGLE] if TARGET_VERT_ANGLE in command else 0
        enable_face_detection = command[ENCLOSE_DETECTED] if ENCLOSE_DETECTED in command else False
        if enable_face_detection == True:
            self.enable_face_detection = True
        if self.servo_controller:
            servo_angle = 100 - (angle_enclose - central_angle + 50)
            self.servo_controller.set_head_horizontal(servo_angle)
            self.servo_controller.set_head_vertical(angle_vert)
            time.sleep(0.5)
        pass

    def process_in_bag(self, command: dict = None):
        pass

    def process_faces(self, command: dict = None):

        if not self.is_processing_enable:
            return

        if self.enable_face_detection == False:
            return
        try:
            faces = command[FACES]
            first_face = faces[0]
            age = int(first_face["age"])
            gender = first_face["dominant_gender"].lower()
            emotion = first_face["dominant_emotion"].lower()
            is_woman = gender == "woman"
            is_young = age < 35
            if emotion == "happy" or emotion == "surprise":
                self.servo_controller.sowa_happy()
                time.sleep(2)
                self.servo_controller.sowa_sleep()
            if emotion == "angry" or emotion == "sad":
                self.servo_controller.set_left_wing(100)
                rs_text = ""
                if is_woman == True and is_young == True:
                    rs_text = get_young_woman_phrase()

                if is_woman == True and is_young == False:
                    rs_text = get_woman_phrase()

                if is_woman == False and is_young == True:
                    rs_text = get_young_man_phrase()

                if is_woman == False and is_young == False:
                    rs_text = get_man_phrase()

                rs_text += " " + get_psychology_phrase()
                rs_ssml_text = ssml_wrapper_x_low(rs_text)
                self.tts.text2speech(rs_ssml_text)
                log.debug(f"- {rs_ssml_text}")
                self.servo_controller.set_left_wing(0)

                self.enable_face_detection = False
        except Exception as e:
            log.error(e)

    def process_expression(self, text: str) -> bool:
        try:
            expression_res = expression_detector.analyze(text)
            expression_counts = expression_res['counts']
            mat = expression_counts['mat'] if 'mat' in expression_counts else None
            if mat:
                self.servo_controller.sowa_lw_sign(mat)
                rs_text = get_mat_speech()
                rs_ssml_text = ssml_wrapper_x_low(rs_text)
                self.tts.text2speech(rs_ssml_text)
                log.debug(f"- {rs_ssml_text}")
                return True

            blat = expression_counts['blat'] if 'blat' in expression_counts else None
            if blat:
                self.servo_controller.sowa_lw_sign(blat)
                rs_text = get_blat_speech()
                rs_ssml_text = ssml_wrapper_x_low(rs_text)
                self.tts.text2speech(rs_ssml_text)
                log.debug(f"- {rs_ssml_text}")
                return True
        except Exception as ex:
            log.error(ex)

        return False

    def last_time_response_delta(self):
        return time.time() - self.last_time_response


# нечеткий поиск
def equ(text, needed):
    return fuzz.ratio(text, needed) >= 50


def ssml_wrapper_x_low(rs_text):
    rs_ssml_text = f"""
                   <speak>
                   <prosody pitch="x-low">
                   {rs_text}
                   </prosody>
                   </speak>
                   """
    return rs_ssml_text


def find_by_keywords_only(key_words: list, text: str, threshold: int = 60) -> str:
    for key_word in key_words:
        res = Utils.fuzzy_find_fw(key_word, text.lower(), threshold=threshold)
        if res:
            return text

    print(f'Совпадений ключевых слов не найдено. Запрос не рассматривается.')
    return ""


def find_and_crop_by_keywords(key_words: list, text: str, threshold: int = 60) -> str:
    for key_word in key_words:
        res = Utils.fuzzy_find_fw(key_word, text.lower(), threshold=threshold)
        if res:
            for pos, frag, sc in res:
                log.debug(f'  "{frag}" (позиция {pos}, сходство {sc}%)')
                words = re.findall(r'[а-яё]+', text)
                cropped_words = words[pos:]
                cropped_text_local = ' '.join(cropped_words)
                return cropped_text_local

    print(f'Совпадений ключевых слов не найдено. Запрос не рассматривается.')
    return ""
