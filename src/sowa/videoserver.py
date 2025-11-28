import json
import threading
from datetime import datetime

import cv2
from flask import Flask, request, render_template, Response

ERROR = 'error'
SET_ENABLE_MOTORS_CODE = 'setEnableMotors'
GET_ENABLE_MOTORS_CODE = 'getEnableMotors'
SET_MOTORS_STATE = 'setMotorsState'
GET_MOTORS_STATE = 'getMotorsState'

response = None

counter = 0
hostname = None
port = 5000
lock = threading.Lock()
cap = cv2.VideoCapture(0)
# model = YOLO("yolov8n.pt")
app = Flask(__name__)


def getFrame():
    global cap
    global counter
    with lock:
        while True:
            try:
                ret, img = cap.read()
                # results = model.predict(img)
                #
                # for r in results:
                #     annotator = Annotator(img)
                #     boxes = r.boxes
                #     for box in boxes:
                #         b = box.xyxy[0]  # get box coordinates in (left, top, right, bottom) format
                #         c = box.cls
                #         annotator.box_label(b, model.names[int(c)])
                #
                # img = annotator.result()

                font = cv2.FONT_HERSHEY_SIMPLEX
                cv2.putText(img, str(datetime.now().time()), (10, 50), font, 2, (255, 255, 255), 2, cv2.LINE_AA)
                ret, jpg = cv2.imencode('.jpg', img)
                return bytes(jpg)
            except:
                print("Frame exception")
                cap.release()
                cap = cv2.VideoCapture(0)


def gen():
    while True:
        frame = getFrame()
        try:
            yield (b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
        except Exception:
            print("Yield Exception " + str(Exception))
            return


@app.route("/", methods=['GET'])
def index_page():
    ip = request.remote_addr
    return render_template('index.html', ip=ip, port=port)


@app.route("/mjpg")
def mjpg():
    return Response(gen(), mimetype='multipart/x-mixed-replace; boundary=frame')


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=port)
