from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    precision_recall_fscore_support,
    roc_auc_score,
)
from torch.utils.data import DataLoader

import sys

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings

settings = get_settings()


from ml.dataset import (
    BoschWindowDataset,
    discover_bosch_recordings,
)
from ml.model import load_checkpoint




DATA_DIR = settings.bosch_data_dir
CHECKPOINT = settings.bosch_checkpoint_path
ARTIFACTS_DIR = CHECKPOINT.parent
SPLITS = ARTIFACTS_DIR / "splits.json"
OUTPUT = ARTIFACTS_DIR / "recording_metrics_threshold020_diagnostic.json"
BATCH_SIZE = 64
THRESHOLD = 0.20


def main() -> None:
    device = "cuda" if torch.cuda.is_available() else "cpu"

    with SPLITS.open("r", encoding="utf-8") as f:
        split_data = json.load(f)

    if split_data.get("unit") != "recording":
        raise ValueError("Saved split is not recording-level.")

    all_records = discover_bosch_recordings(DATA_DIR)
    record_map = {
        str(record.file_path.relative_to(DATA_DIR)): record
        for record in all_records
    }

    test_paths = split_data["recordings"]["test"]
    missing = [path for path in test_paths if path not in record_map]
    if missing:
        raise FileNotFoundError(f"{len(missing)} test recordings are missing.")

    test_records = [record_map[path] for path in test_paths]

    model, checkpoint = load_checkpoint(CHECKPOINT, device=device)
    model.to(device)
    model.eval()

    spec = checkpoint["input_spec"]
    channel_mean = np.asarray(checkpoint["channel_mean"], dtype=np.float32)
    channel_std = np.asarray(checkpoint["channel_std"], dtype=np.float32)

    dataset = BoschWindowDataset(
        test_records,
        window_size=spec["window_size"],
        stride=spec["stride"],
        channel_mean=channel_mean,
        channel_std=channel_std,
        detrend_dc=spec["detrend_dc"],
    )

    loader = DataLoader(
        dataset,
        batch_size=BATCH_SIZE,
        shuffle=False,
        pin_memory=device == "cuda",
    )

    window_probabilities = []

    with torch.no_grad():
        for x_batch, _ in loader:
            x_batch = x_batch.to(device)
            probabilities = torch.softmax(model(x_batch), dim=1)[:, 1]
            window_probabilities.extend(
                probabilities.cpu().numpy().tolist()
            )

    results = []
    offset = 0

    for record, window_count in zip(
        dataset._records, dataset._window_counts
    ):
        probabilities = np.asarray(
            window_probabilities[offset:offset + window_count]
        )
        offset += window_count

        if len(probabilities) != window_count:
            raise RuntimeError("Window-to-recording alignment failed.")

        results.append({
            "file": str(record.file_path.relative_to(DATA_DIR)),
            "machine": record.machine,
            "operation": record.operation,
            "true_label": record.label_name,
            "true_idx": record.label_idx,
            "window_count": window_count,
            "mean_bad_probability": float(probabilities.mean()),
            "max_bad_probability": float(probabilities.max()),
            "windows_above_threshold_pct": float((probabilities >= THRESHOLD).mean() * 100),
            "predicted_label": (
                "bad" if probabilities.mean() >= THRESHOLD else "good"
            ),
        })

    dataset.close()

    y_true = np.array([item["true_idx"] for item in results])
    y_pred = np.array([
        1 if item["predicted_label"] == "bad" else 0
        for item in results
    ])
    y_prob = np.array([
        item["mean_bad_probability"] for item in results
    ])

    precision, recall, f1, support = precision_recall_fscore_support(
        y_true, y_pred, labels=[0, 1], zero_division=0
    )

    metrics = {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_macro": round(float(precision_recall_fscore_support(
            y_true, y_pred, average="macro", zero_division=0
        )[0]), 4),
        "recall_macro": round(float(precision_recall_fscore_support(
            y_true, y_pred, average="macro", zero_division=0
        )[1]), 4),
        "f1_macro": round(float(precision_recall_fscore_support(
            y_true, y_pred, average="macro", zero_division=0
        )[2]), 4),
        "bad_precision": round(float(precision[1]), 4),
        "bad_recall": round(float(recall[1]), 4),
        "bad_f1": round(float(f1[1]), 4),
    }

    if len(np.unique(y_true)) == 2:
        metrics["roc_auc"] = round(
            float(roc_auc_score(y_true, y_prob)), 4
        )

    output = {
        "evaluation_unit": "recording",
        "aggregation": "mean_bad_probability_across_windows",
        "threshold": THRESHOLD,
        "device": device,
        "recording_count": len(results),
        "confusion_matrix": {
            "labels": ["good", "bad"],
            "matrix": confusion_matrix(
                y_true, y_pred, labels=[0, 1]
            ).tolist(),
        },
        "per_class": [
            {
                "class_name": name,
                "precision": round(float(precision[i]), 4),
                "recall": round(float(recall[i]), 4),
                "f1": round(float(f1[i]), 4),
                "support": int(support[i]),
            }
            for i, name in enumerate(["good", "bad"])
        ],
        "metrics": metrics,
        "recordings": results,
    }

    OUTPUT.write_text(json.dumps(output, indent=2), encoding="utf-8")

    print("DEVICE:", device)
    print("RECORDINGS:", len(results))
    print("CONFUSION MATRIX:", output["confusion_matrix"]["matrix"])
    print("METRICS:", json.dumps(metrics, indent=2))
    print("SAVED:", OUTPUT)


if __name__ == "__main__":
    main()
