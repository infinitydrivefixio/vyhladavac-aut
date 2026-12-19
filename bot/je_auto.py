"""Rozpozná, či je na fotke auto (malý model MobileNetV2, ImageNet). Slúži na výber titulnej fotky –
aby sa v zozname neukazovala nálepka, logo predajcu či interiér namiesto auta."""
import os

import numpy as np
from PIL import Image

MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "model", "mobilenetv2-12.onnx")

# ImageNet triedy, ktoré znamenajú „auto zvonku“
AUTO_TRIEDY = {
    407,  # ambulance
    436,  # beach wagon / kombi
    468,  # cab / taxi
    511,  # convertible
    609,  # jeep
    627,  # limousine
    656,  # minivan
    661,  # Model T
    717,  # pickup
    751,  # racer
    817,  # sports car
    864,  # tow truck
    867,  # trailer truck
    479,  # car wheel
    581,  # grille
    675,  # moving van
    734,  # police van
    757,  # recreational vehicle
}

_sess = None


def _session():
    global _sess
    if _sess is None:
        import onnxruntime as ort
        _sess = ort.InferenceSession(MODEL, providers=["CPUExecutionProvider"])
    return _sess


def skore_auta(img):
    """Pravdepodobnosť (0–1), že je na obrázku auto. Pri chybe vráti None."""
    try:
        s = _session()
    except Exception:
        return None
    im = img.convert("RGB").resize((224, 224), Image.BILINEAR)
    x = np.asarray(im, dtype=np.float32) / 255.0
    x = (x - np.array([0.485, 0.456, 0.406], dtype=np.float32)) / np.array([0.229, 0.224, 0.225], dtype=np.float32)
    x = x.transpose(2, 0, 1)[None, ...]
    vstup = s.get_inputs()[0].name
    logity = s.run(None, {vstup: x})[0][0].astype(np.float64)
    p = np.exp(logity - logity.max())
    p /= p.sum()
    return float(sum(p[i] for i in AUTO_TRIEDY))
