from __future__ import annotations

import numpy as np
from scipy import signal


def normalize_window(
    window: np.ndarray,
    channel_mean: np.ndarray | None = None,
    channel_std: np.ndarray | None = None,
    detrend_dc: bool = True,
) -> np.ndarray:
    """Clean, optionally DC-detrend, and standardize a (W, 3) vibration window."""
    arr = np.asarray(window, dtype=np.float32)
    if not np.all(np.isfinite(arr)):
        arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)

    if detrend_dc:
        # Remove per-axis gravity/sensor DC offset cleanly via SciPy
        arr = signal.detrend(arr, axis=0, type="constant").astype(np.float32)

    if channel_mean is not None and channel_std is not None:
        safe_std = np.where(channel_std > 1e-6, channel_std, 1.0).astype(np.float32)
        arr = (arr - channel_mean.astype(np.float32)) / safe_std

    return arr

