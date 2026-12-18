"""Window-local feature engineering for the UCI HAR inertial signals."""
from pathlib import Path

import numpy as np


CHANNELS = [f"{sensor}_{axis}" for sensor in ("total_acc", "body_gyro") for axis in "xyz"]
SERIES = CHANNELS + ["total_acc_norm", "body_gyro_norm"]
STATISTICS = ["mean", "std", "rms", "range", "iqr", "mean_abs_diff",
              "peak_hz", "band_fraction"]
NAMES = [f"{series}.{stat}" for series in SERIES for stat in STATISTICS]


def load_split(root: Path, split: str):
    folder = root / split
    labels = np.loadtxt(folder / f"y_{split}.txt", dtype=int)
    subjects = np.loadtxt(folder / f"subject_{split}.txt", dtype=int)
    channels = [np.loadtxt(folder / "Inertial Signals" / f"{name}_{split}.txt")
                for name in CHANNELS]
    data = np.stack(channels, axis=1)
    if data.shape != (len(labels), 6, 128) or labels.shape != subjects.shape:
        raise ValueError(f"Unexpected dimensions in {folder}")
    if set(labels) != set(range(1, 7)) or (subjects <= 0).any():
        raise ValueError(f"Invalid subject IDs or activity labels in {folder}")
    return data, labels, subjects


def repair_windows(data):
    """Interpolate along time within one window/channel. An empty series stays NaN."""
    finite = np.isfinite(data)
    n_bad = int((~finite).sum())
    for row, channel in np.argwhere(~finite.all(axis=2)):
        valid = finite[row, channel]
        sample = data[row, channel]
        if valid.any():
            sample[~valid] = np.interp(np.flatnonzero(~valid), np.flatnonzero(valid), sample[valid])
        else:
            sample[:] = np.nan
    return n_bad


def make_features(data):
    # Both norms retain amplitudes while removing dependence on axis orientation.
    norms = [np.linalg.norm(data[:, start:start + 3, :], axis=1) for start in (0, 3)]
    traces = np.concatenate([data, np.stack(norms, axis=1)], axis=1)
    mean = traces.mean(axis=2)
    centered = traces - mean[:, :, None]
    power = np.abs(np.fft.rfft(centered, axis=2)) ** 2
    hz = np.fft.rfftfreq(traces.shape[2], 1 / 50)
    ac_power = power[:, :, 1:].sum(axis=2)
    peak = hz[1:][power[:, :, 1:].argmax(axis=2)]
    peak = np.where(np.isfinite(ac_power), np.where(ac_power > 0, peak, 0), np.nan)
    # FFT bins used are 0.78125 ... 3.125 Hz for this 128-frame, 50-Hz window.
    band_power = power[:, :, (hz >= 0.75) & (hz <= 3.25)].sum(axis=2)
    ratio = np.divide(band_power, ac_power, out=np.zeros_like(ac_power), where=ac_power != 0)
    q25, q75 = np.percentile(traces, [25, 75], axis=2)
    features = np.stack([mean, traces.std(axis=2), np.sqrt((traces ** 2).mean(axis=2)),
                         np.ptp(traces, axis=2), q75 - q25,
                         np.abs(np.diff(traces, axis=2)).mean(axis=2), peak, ratio], axis=2)
    return features.reshape(len(data), -1)


def audit_peaks(train_peaks, test_peaks):
    """Flag extreme per-window peaks on each axis, calibrated to official train only."""
    q25, q75 = np.nanpercentile(train_peaks, [25, 75], axis=0)
    limit = q75 + 3 * (q75 - q25)
    train_flags, test_flags = train_peaks > limit, test_peaks > limit
    return {
        "rule": "max(abs(axis)) per window > train Q3 + 3 * train IQR",
        "thresholds": dict(zip(CHANNELS, limit.tolist())),
        "train_counts": dict(zip(CHANNELS, train_flags.sum(axis=0).tolist())),
        "test_counts": dict(zip(CHANNELS, test_flags.sum(axis=0).tolist())),
        "train_flagged_windows": int(train_flags.any(axis=1).sum()),
        "test_flagged_windows": int(test_flags.any(axis=1).sum()),
    }
