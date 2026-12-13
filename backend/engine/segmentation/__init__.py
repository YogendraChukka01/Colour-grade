from functools import lru_cache

import cv2
import numpy as np

from backend.models.faces import detector


@lru_cache
def model():
    return detector()


def regions(rgb):
    h, w = rgb.shape[:2]
    mask = np.zeros((h, w), np.float32)
    net = model()
    if net is not None:
        faces = net.detect(cv2.resize(rgb[:, :, ::-1], (320, 320)))[1]
        boxes = (
            [] if faces is None else faces[:, :4] * [w / 320, h / 320, w / 320, h / 320]
        )
    else:
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        if gray.mean() < 70 or gray.mean() > 180:
            gray = cv2.equalizeHist(gray)
        boxes = cascade().detectMultiScale(gray, 1.12, 6, minSize=(24, 24))
    for x, y, a, b in boxes:
        cv2.ellipse(
            mask,
            (int(x + a / 2), int(y + b / 2)),
            (int(a * 0.56), int(b * 0.6)),
            0,
            0,
            360,
            1,
            -1,
        )
    return mask, len(boxes)


@lru_cache
def cascade():
    return cv2.CascadeClassifier(
        cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    )
