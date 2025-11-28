#!/usr/bin/env python3
# ld06_reader.py
import datetime
import logging
import threading
from enum import Enum

import serial, struct, math, time, sys
from collections import deque

try:
    import numpy as np
    import matplotlib.pyplot as plt

    HAS_PLOT = True
except ImportError:
    HAS_PLOT = False
HAS_PLOT = False

# At the default rotation speed (~3600 deg/s) the system outputs about
# 480 measurements in a full rotation. We want to plot at least this
# many in order to get a 360 degree plot
MEASUREMENTS_PER_PLOT = 480
HEADER1 = b'\x54'
HEADER2 = b'\x2C'  # фиксирован у LD06
FRAME_LEN = 47
MEASUREMENT_LENGTH = 12
MESSAGE_FORMAT = "<xBHH" + "HB" * MEASUREMENT_LENGTH + "HHB"
State = Enum("State", ["SYNC0", "SYNC1", "SYNC2", "LOCKED", "UPDATE_PLOT"])


# ----------------------------------------------------------------------
# Main Packet Format
# ----------------------------------------------------------------------
# All fields are little endian
# Header (1 byte) = 0x54
# Length (1 byte) = 0x2C (assumed to be constant)
# Speed (2 bytes) Rotation speed in degrees per second
# Start angle (2 bytes) divide by 100.0 to get angle in degrees
# Data Measurements (MEASUREMENT_LENGTH * 3 bytes)
#                   See "Format of each data measurement" below
# Stop angle (2 bytes) divide by 100.0 to get angle in degrees
# Timestamp (2 bytes) In milliseconds
# CRC (1 bytes) Poly: 0x4D, Initial Value: 0x00, Final Xor Value: 0x00
#               Input reflected: False, Result Reflected: False
#               http://www.sunshine2k.de/coding/javascript/crc/crc_js.html
# Format of each data measurement
# Distance (2 bytes) # In millimeters
# Confidence (1 byte)
# ---------- CRC-8  Dallas/Maxim  (poly 0x31, init 0x00) ----------------------
def crc8_maxim(data: bytes) -> int:
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ (0x8C if (crc & 0x01) else 0)
    return crc & 0xFF


def parse_lidar_data(data):
    # Extract data
    length, speed, start_angle, *pos_data, stop_angle, timestamp, crc = \
        struct.unpack(MESSAGE_FORMAT, data)
    # Scale values
    start_angle = float(start_angle) / 100.0
    stop_angle = float(stop_angle) / 100.0
    # Unwrap angle if needed and calculate angle step size
    if stop_angle < start_angle:
        stop_angle += 360.0
    step_size = (stop_angle - start_angle) / (MEASUREMENT_LENGTH - 1)
    # Get the angle for each measurement in packet
    angle = [round(start_angle + step_size * i) for i in range(0, MEASUREMENT_LENGTH)]
    distance = pos_data[0::2]  # in millimeters
    confidence = pos_data[1::2]
    return list(zip(angle, distance, confidence))


def get_xyc_data(measurements):
    # Unpack the tuples
    angle = np.array([measurement[0] for measurement in measurements])
    distance = np.array([measurement[1] for measurement in measurements])
    confidence = np.array([measurement[2] for measurement in measurements])
    # Convert to cartesian coordinates in meters
    x = np.sin(np.radians(angle)) * (distance / 1000.0)
    y = np.cos(np.radians(angle)) * (distance / 1000.0)
    return x, y, confidence


# ---------- класс-ридер ------------------------------------------------------
class LD06(threading.Thread):
    log = logging.getLogger(__name__)

    running: bool = True

    def __init__(self, port: str = '/dev/ttyUSB0', baud: int = 230400, ):
        threading.Thread.__init__(self)
        try:
            self.ser = serial.Serial(port, baudrate=baud, timeout=0.1)
            self.ser.rtscts = True
            self.ser.dsrdtr = True
        except serial.SerialException as e:
            self.log.error("Lidar disabled. Serial Exception: {}".format(e))
            self.ser = None

        self.data_buf = deque(maxlen=100)
        self.data_mean_buf = deque(maxlen=10)

    def get_last(self):
        return self.data_buf.pop() if len(self.data_buf) > 0 else None

    def get_last_mean(self):
        return self.data_buf.pop()

    def run(self):

        # Set up initial state
        local_mean_buf = []
        measurements = []
        data = b''
        state = State.SYNC0

        # Main state machine
        while self.running and self.ser is not None:
            # Find 1st header byte
            # Find 1st header byte
            if state == State.SYNC0:
                data = b''
                measurements = []
                if self.ser.read() == b'\x54':
                    data = b'\x54'
                    state = State.SYNC1
            # Find 2nd header byte
            # Technically this is the length field but the packet length
            # is fixed, so it can be treated as a constant.
            elif state == State.SYNC1:
                if self.ser.read() == b'\x2C':
                    state = State.SYNC2
                    data += b'\x2C'
                else:
                    state = State.SYNC0
            # Read remainder of the packet (PACKET_LENGTH minus the 2 header
            # bytes we have already read).
            elif state == State.SYNC2:
                data += self.ser.read(FRAME_LEN - 2)
                if len(data) != FRAME_LEN:
                    state = State.SYNC0
                    continue
                measurements += parse_lidar_data(data)
                state = State.LOCKED
            elif state == State.LOCKED:
                data = self.ser.read(FRAME_LEN)
                if data[0] != 0x54 or len(data) != FRAME_LEN:
                    print("WARNING: Serial sync lost")
                    state = State.SYNC0
                    continue
                measurements += parse_lidar_data(data)
                if len(measurements) > MEASUREMENTS_PER_PLOT:
                    state = State.UPDATE_PLOT
            elif state == State.UPDATE_PLOT:
                # x, y, c = get_xyc_data(measurements)
                measurements.sort(key=lambda m: m[0])
                measure = {
                    "timestamp": time.time(),
                    # "angle": angle,
                    # "distance": distance,
                    # "confidence": confidence
                    "data": measurements
                }
                self.data_buf.append(measure)

                # Get the next packet
                state = State.LOCKED
                measurements = []

    def close(self):
        self.running = False
        self.ser.close()


# ---------- демонстрация CLI / полярный график ------------------------------
def main():
    port = sys.argv[1] if len(sys.argv) > 1 else 'COM4'
    lidar = LD06(port)

    print('Чтение LD06 на', port, '(Ctrl-C для выхода)')
    data = {}
    try:
        lidar.start()
        while True:
            try:
                time.sleep(0.5)
                data = lidar.get_last()
                if data:
                    print(f'data: {data}')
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
