import queue
import logging
from threading import Thread
from time import sleep

from pymodbus.client import ModbusSerialClient



# 4 - rw
# 2 - lw
# 1 - head hor
# 0 - head ver

HV = 0
HH = 1
LW = 2
RW = 4



class ServoControllerThread(Thread):

    log = logging.getLogger(__name__)

    def __init__(self, port: str = None) -> None:
        super().__init__()
        self.daemon = True
        self._command_queue = queue.Queue()
        self._port = port
        self._client = None
        if self._port is not None:
            try:
                self._client = ModbusSerialClient(port=self._port, timeout=1.5)
                res = self._client.connect()
                if res == False:
                    self._client = None
            except Exception as e:
                self.log.error(e)
                self._client = None
        self.is_running_process = True

    # запуск потока
    def run(self) -> None:
        try:
            if self._client is not None:
                self.process()
        finally:
            self.log.info('RecordAudio stopped...')

    def process(self):

        while self.is_running_process:

            try:
                if not self._command_queue.empty():
                    command = self._command_queue.get()
                    command_id = command["id"]
                    str_command_id = str(command_id).lower()
                    val = int(command["value"])
                    if command_id is None or val is None:
                        pass

                    if str_command_id == "rw" or command_id == RW:
                        self.set_right_wing(val)

                    if str_command_id == "lw" or command_id == LW:
                        self.set_right_wing(val)

                    if str_command_id == "hh" or command_id == HH:
                        self.set_head_horizontal(val)

                    if str_command_id == "hv" or command_id == HV:
                        self.set_head_vertical(val)

                    if str_command_id == "wait":
                        val = float(val)/1000
                        sleep(val)
                else:
                    sleep(0.1)
            except Exception as e:
                self.log.error(e)
                self.on_quit()
                pass
        self.on_quit()

    # закрываем объекты
    def on_quit(self):
        self._client.close()

    def set_head_vertical(self, value: int = 55) -> None:
        if self._client is not None:
            self._client.write_register(address=HV, value=value)

    def set_head_horizontal(self, value: int = 55) -> None:
        if self._client is not None:
            self._client.write_register(address=HH, value=value)

    def set_right_wing(self, value: int = 55) -> None:
        if self._client is not None:
            self._client.write_register(address=RW, value=value)

    def set_left_wing(self, value: int = 55) -> None:
        if self._client is not None:
            self._client.write_register(address=LW, value=value)

    def add_command(self, command: dict) -> None:
        self._command_queue.put(command)

    def sowa_sleep(self) -> None:
        self.log.debug("DO SOWA SLEEP")
        commands = [
            {"id": HH, "value": 55},
            {"id": HV, "value": 0},
            {"id": LW, "value": 0},
            {"id": RW, "value": 0},
        ]
        for command in commands:
            self.add_command(command)

    def sowa_happy(self) -> None:
        self.log.debug("DO SOWA HAPPY")
        commands = [
            {"id": HH, "value": 55},
            {"id": HV, "value": 30},
            {"id": LW, "value": 100},
            {"id": RW, "value": 95},
        ]
        for command in commands:
            self.add_command(command)

    def sowa_ready(self) -> None:
        self.log.debug("DO SOWA HAPPY")
        commands = [
            {"id": HH, "value": 55},
            {"id": HV, "value": 30},
            {"id": LW, "value": 0},
            {"id": RW, "value": 95},
        ]
        for command in commands:
            self.add_command(command)

    def sowa_lw_sign(self, count:int = 3) -> None:
        self.log.debug("DO SOWA LW SIGN")
        commands = []
        for i in range(count):
            commands.append({"id": LW, "value": 100})
            commands.append({"id": "wait", "value": 300})
            commands.append({"id": LW, "value": 0})
            commands.append({"id": "wait", "value": 300})

        for command in commands:
            self.add_command(command)

    def sowa_rw_sign(self, count: int = 3) -> None:
        self.log.debug("DO SOWA RW SIGN")
        commands = []
        for i in range(count):
            commands.append({"id": RW, "value": 95})
            commands.append({"id": "wait", "value": 300})
            commands.append({"id": RW, "value": 0})
            commands.append({"id": "wait", "value": 300})

        for command in commands:
            self.add_command(command)

    def stop(self):
        self.is_running_process = False
        if self._client is not None:
            self._client.close()
        pass