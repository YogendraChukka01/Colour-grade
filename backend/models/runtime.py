"""Optional ONNX Runtime adapter for OpenCV Zoo YuNet (2023 March)."""

import cv2
import numpy as np


def boxes_from_heads(heads):
    boxes = []
    scores = []
    for stride in (8, 16, 32):
        cls = heads[f"cls_{stride}"].reshape(-1).clip(0, 1)
        obj = heads[f"obj_{stride}"].reshape(-1).clip(0, 1)
        score = np.sqrt(cls * obj)
        selected = np.flatnonzero(score >= 0.75)
        if not selected.size:
            continue
        rows, cols = np.divmod(selected, 320 // stride)
        reg = heads[f"bbox_{stride}"].reshape(-1, 4)[selected]
        center = (np.stack((cols, rows), axis=1) + reg[:, :2]) * stride
        size = np.exp(reg[:, 2:]) * stride
        boxes.extend(np.column_stack((center - size / 2, size)).tolist())
        scores.extend(score[selected].tolist())
    if not boxes:
        return None
    keep = cv2.dnn.NMSBoxes(boxes, scores, 0.749, 0.3)
    return np.asarray(boxes)[np.asarray(keep, dtype=int).flatten()]


class Runtime:
    def __init__(self, path, ort):
        providers = [
            p
            for p in ("CUDAExecutionProvider", "CPUExecutionProvider")
            if p in ort.get_available_providers()
        ]
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(
            str(path), sess_options=options, providers=providers
        )
        self.device = self.session.get_providers()[0]

    def detect(self, bgr):
        batch = cv2.dnn.blobFromImage(bgr)
        values = self.session.run(None, {self.session.get_inputs()[0].name: batch})
        heads = {out.name: val for out, val in zip(self.session.get_outputs(), values)}
        return None, boxes_from_heads(heads)
