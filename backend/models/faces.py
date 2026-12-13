import hashlib
from pathlib import Path

import cv2

path = Path(__file__).with_name("yunet.onnx")
digest = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"


def verified(data):
    return hashlib.sha256(data).hexdigest() == digest


def detector():
    if path.exists() and verified(path.read_bytes()):
        try:
            import onnxruntime as ort

            from .runtime import Runtime

            return Runtime(path, ort)
        except (ImportError, RuntimeError, ValueError):
            pass
        return cv2.FaceDetectorYN.create(str(path), "", (320, 320), 0.75)
    return None


if __name__ == "__main__":
    from urllib.request import urlopen

    url = "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
    data = urlopen(url, timeout=30).read()
    if not verified(data):
        raise ValueError("Unexpected model digest")
    path.write_bytes(data)
