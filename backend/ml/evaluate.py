from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
    precision_score,
    recall_score,
    roc_auc_score,
)
import torch
from torch.utils.data import DataLoader


@torch.no_grad()
def evaluate_model(
    model: torch.nn.Module,
    loader: DataLoader,
    classes: list[str],
    device: str = "cpu",
) -> dict[str, Any]:
    """Run held-out evaluation and return genuine metrics, confusion matrix, and per-class scores."""
    model.eval()
    all_targets: list[int] = []
    all_preds: list[int] = []
    all_probs_pos: list[float] = []

    for x_batch, y_batch in loader:
        x_batch = x_batch.to(device)
        logits = model(x_batch)
        probs = torch.softmax(logits, dim=-1).cpu().numpy()
        preds = np.argmax(probs, axis=-1)

        all_targets.extend(y_batch.numpy().tolist())
        all_preds.extend(preds.tolist())
        if probs.shape[1] >= 2:
            all_probs_pos.extend(probs[:, 1].tolist())

    if not all_targets:
        raise ValueError("Evaluation dataset produced 0 windows.")

    y_true = np.array(all_targets)
    y_pred = np.array(all_preds)
    label_indices = list(range(len(classes)))

    cm = confusion_matrix(y_true, y_pred, labels=label_indices)
    p_cls, r_cls, f1_cls, sup_cls = precision_recall_fscore_support(
        y_true, y_pred, labels=label_indices, zero_division=0
    )

    metrics: dict[str, float] = {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_macro": round(
            float(precision_score(y_true, y_pred, average="macro", zero_division=0)), 4
        ),
        "recall_macro": round(
            float(recall_score(y_true, y_pred, average="macro", zero_division=0)), 4
        ),
        "f1_macro": round(
            float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4
        ),
    }

    if len(np.unique(y_true)) == 2 and all_probs_pos:
        metrics["roc_auc"] = round(float(roc_auc_score(y_true, np.array(all_probs_pos))), 4)

    per_class = [
        {
            "class_name": classes[i],
            "precision": round(float(p_cls[i]), 4),
            "recall": round(float(r_cls[i]), 4),
            "f1": round(float(f1_cls[i]), 4),
            "support": int(sup_cls[i]),
        }
        for i in range(len(classes))
    ]

    return {
        "metrics": metrics,
        "confusion_matrix": {
            "labels": classes,
            "matrix": cm.astype(int).tolist(),
        },
        "per_class": per_class,
    }

