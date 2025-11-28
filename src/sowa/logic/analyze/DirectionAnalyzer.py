import logging
import time
from collections import deque
from threading import Thread

import numpy as np
from sympy.abc import delta

from logic.basic import ServoController
from logic.basic.Constants import COM_ID, ENCLOSE, OWNER, TARGET_HOR_ANGLE, TARGET_VERT_ANGLE, ENCLOSE_DETECTED
from logic.basic.Ld06 import LD06
from logic.basic.ServoController import ServoControllerThread


class DirectionAnalyzer(Thread):
    log = logging.getLogger(__name__)

    def __init__(self, lidar: LD06 = None,
                 executor: callable = None,
                 central_angle: float = 270,  # лидар может стоять под углом - определяем угол, который смотри вперед
                 max_angle: float = 60  # сектор, в котором поворачиваем голову
                 ) -> None:
        Thread.__init__(self)
        self.lidar = lidar
        self._executor = executor
        self.__setattr__('daemon', True)
        self.central_angle = central_angle
        self.max_angle = max_angle
        self.running = True
        self.buf = list()
        self.last_angle_enclose = self.central_angle
        self.last_angle_enclose_timer = time.time()


    def run(self):
        while self.running:
            try:
                while self.running:
                    time.sleep(1)
                    data = self.read_lidar()
                    if data:
                        self.buf.append(data)

                    if len(self.buf) > 10:
                        del self.buf[0]

                    if len(self.buf) == 0:
                        continue

                    is_enclose_detected, angle_enclose, angle_vertical = self.find_angle_enclose()
                    command = {
                        COM_ID: ENCLOSE,
                        TARGET_HOR_ANGLE: angle_enclose,
                        ENCLOSE_DETECTED: is_enclose_detected,
                        TARGET_VERT_ANGLE: angle_vertical,
                        OWNER: None
                    }
                    self._executor(command)


            except Exception as e:
                self.log.error(e)

    def find_angle_enclose(self):
        ofs = 2
        last = len(self.buf) - 1
        prev = last - ofs
        last_element = self.buf[last]["data"]

        max_enclose = 0
        angle_vertical = 45
        if time.time() - self.last_angle_enclose_timer > 15:
            self.last_angle_enclose = self.central_angle
            angle_vertical = 0

        angle_enclose = self.last_angle_enclose
        is_enclose_detected = False

        # while prev >= 0:
        prev_element = self.buf[prev]["data"]
        count = np.min([len(last_element), len(prev_element)])
        for i in range(count-1):
            prev_distance = prev_element[i][1]
            if prev_distance > 2000 or prev_distance < 500:
                continue
            last_distance = last_element[i][1]
            # ищем сближение - результат должен быть меньше, чем раньше
            delta = prev_distance - last_distance
            if delta > max_enclose:
                max_enclose = delta
                angle_enclose = last_element[i][0]
        if 300 < max_enclose < 2000:
            # кто-то подошел на полметра ближе
            self.last_angle_enclose = angle_enclose
            self.last_angle_enclose_timer = time.time()
            angle_vertical = 45
            is_enclose_detected = True
            # break
        else:
            angle_enclose = self.last_angle_enclose

        return is_enclose_detected, angle_enclose, angle_vertical

    def read_lidar(self):
        data = self.lidar.get_last()

        if data is None:
            return None

        measure = data["data"]

        filtered_data = []
        for i in range(len(measure)):
            confidence = measure[i][2]
            if confidence > 200:
                filtered_data.append(measure[i])
        filtered_data.sort(key=lambda m: m[0])

        count = 10
        step = self.max_angle / count

        ref_angles_left = []
        for i in range(count):
            angle = round(self.central_angle - (i * step))
            if angle < 0:
                angle += 360
            ref_angles_left.append(angle)

        ref_angles_right = []
        for i in range(count):
            angle = round(self.central_angle + (i * step))
            if angle > 360:
                angle -= 360
            ref_angles_right.append(angle)

        ref_angles = [*ref_angles_left, *ref_angles_right]
        ref_angles.sort()
        ref_angles_set = set(ref_angles)
        mean_data = []
        for i in range(len(ref_angles_set)):
            angle = ref_angles[i]
            for j in range(len(filtered_data)-1):
                if angle == filtered_data[j][0]:
                    mean_data.append(filtered_data[j])

        mean_data.sort(key=lambda m: m[0])
        records = {"timestamp": data["timestamp"], "data": mean_data}
        return records



def main():
    lidar = LD06('COM4')
    servo_controller = ServoControllerThread("COM3")

    def callback(command: dict):
        central_angle: int = 270  # лидар может стоять под углом - определяем угол, который смотри вперед
        angle_enclose = command[TARGET_HOR_ANGLE] if TARGET_HOR_ANGLE in command else central_angle
        angle_vert = command[TARGET_VERT_ANGLE] if TARGET_VERT_ANGLE in command else 0
        enable_face_detection = command[ENCLOSE_DETECTED] if ENCLOSE_DETECTED in command else False
        if servo_controller:
            servo_angle = 100 - (angle_enclose - central_angle + 50)
            servo_controller.set_head_horizontal(servo_angle)
            servo_controller.set_head_vertical(angle_vert)
            time.sleep(0.5)

    direction_analyzer = DirectionAnalyzer(lidar=lidar, executor=callback)

    print('Анализ LD06 на COM3, servo на COM4 (Ctrl-C для выхода)')
    try:
        lidar.start()
        direction_analyzer.start()
        while True:
            try:
                time.sleep(1)
            except Exception as e:
                print(e)
    except KeyboardInterrupt:
        print('\nВыход…')
    except Exception as ex:
        print(ex)
    # finally:

    lidar.ser.close()


if __name__ == '__main__':
    main()
