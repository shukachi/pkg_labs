import numpy as np

_MODES = {"reflect": "reflect", "clamp": "edge"}


def pad(image: np.ndarray, amount, padding: str = "reflect") -> np.ndarray:
    if padding not in _MODES:
        raise ValueError(f"Unknown padding mode: {padding}")
    return np.pad(image, amount, mode=_MODES[padding])
