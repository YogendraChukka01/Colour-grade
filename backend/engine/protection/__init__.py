import cv2
import numpy as np


def skin(x, faces):
    _, cr, cb = cv2.split(cv2.cvtColor(x, cv2.COLOR_RGB2YCrCb))
    _, a, b = cv2.split(cv2.cvtColor(x, cv2.COLOR_RGB2Lab))
    likelihood = np.exp(-(((cr - 0.575) / 0.085) ** 2) - ((cb - 0.445) / 0.09) ** 2)
    warm = np.clip((a + 0.6 * b) / 12, 0, 1)
    mask = (0.4 + 0.6 * faces) * likelihood * warm + 0.48 * faces
    return cv2.GaussianBlur(mask.clip(0, 1), (0, 0), max(1, max(mask.shape) / 180))
