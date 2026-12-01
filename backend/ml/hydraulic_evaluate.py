"""Evaluation helpers isolated from the Bosch vibration evaluation pipeline."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)

from ml.hydraulic_model import HYDRAULIC_CLASS_LABELS, HYDRAULIC_CLASS_VALUES
from ml.uci_dataset import PROFILE_TARGET_COLUMNS


def evaluate_hydraulic_predictions(
    true_values: dict[str, np.ndarray],
    predicted_values: dict[str, np.ndarray],
) -> dict[str, Any]:
    """Return per-target metrics plus exact-match and macro-average performance."""
    per_target: dict[str, Any] = {}
    accuracies: list[float] = []
    macro_f1_scores: list[float] = []

    for target_name in PROFILE_TARGET_COLUMNS:
        if target_name not in true_values or target_name not in predicted_values:
            raise ValueError(f"Missing true or predicted values for '{target_name}'.")
        y_true = np.asarray(true_values[target_name], dtype=np.int64)
        y_pred = np.asarray(predicted_values[target_name], dtype=np.int64)
        if y_true.ndim != 1 or y_pred.ndim != 1 or y_true.shape != y_pred.shape:
            raise ValueError(f"Target '{target_name}' predictions are not aligned.")

        class_values = HYDRAULIC_CLASS_VALUES[target_name]
        labels = list(class_values)
        precision, recall, f1, support = precision_recall_fscore_support(
            y_true,
            y_pred,
            labels=labels,
            zero_division=0,
        )
        accuracy = float(accuracy_score(y_true, y_pred))
        macro_f1 = float(
            f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)
        )
        accuracies.append(accuracy)
        macro_f1_scores.append(macro_f1)

        per_class = [
            {
                "value": int(class_value),
                "label": HYDRAULIC_CLASS_LABELS[target_name][str(class_value)],
                "precision": round(float(precision[index]), 6),
                "recall": round(float(recall[index]), 6),
                "f1": round(float(f1[index]), 6),
                "support": int(support[index]),
            }
            for index, class_value in enumerate(class_values)
        ]
        weak_classes = [
            item
            for item in per_class
            if item["support"] > 0 and item["f1"] < 0.5
        ]
        per_target[target_name] = {
            "metrics": {
                "accuracy": round(accuracy, 6),
                "precision_macro": round(
                    float(np.mean(precision)), 6
                ),
                "recall_macro": round(float(np.mean(recall)), 6),
                "f1_macro": round(macro_f1, 6),
            },
            "confusion_matrix": {
                "labels": [
                    HYDRAULIC_CLASS_LABELS[target_name][str(value)]
                    for value in class_values
                ],
                "numeric_labels": labels,
                "matrix": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
            },
            "per_class": per_class,
            "weak_classes": weak_classes,
        }

    target_names = list(PROFILE_TARGET_COLUMNS)
    if any(
        np.asarray(true_values[name]).shape != np.asarray(true_values[target_names[0]]).shape
        for name in target_names[1:]
    ):
        raise ValueError("All four target arrays must contain the same number of cycles.")
    exact_match = np.ones(len(true_values[target_names[0]]), dtype=bool)
    for target_name in target_names:
        exact_match &= np.asarray(true_values[target_name]) == np.asarray(
            predicted_values[target_name]
        )

    return {
        "overall": {
            "exact_match_accuracy": round(float(np.mean(exact_match)), 6),
            "mean_target_accuracy": round(float(np.mean(accuracies)), 6),
            "mean_target_f1_macro": round(float(np.mean(macro_f1_scores)), 6),
            "n_cycles": int(exact_match.size),
        },
        "targets": per_target,
    }


def decode_hydraulic_outputs(
    logits: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Convert model logits to numeric values, readable labels, and confidences."""
    import torch

    predictions: dict[str, dict[str, Any]] = {}
    for target_name in PROFILE_TARGET_COLUMNS:
        probabilities = torch.softmax(logits[target_name], dim=-1)[0].cpu().numpy()
        class_values = HYDRAULIC_CLASS_VALUES[target_name]
        class_index = int(np.argmax(probabilities))
        class_value = class_values[class_index]
        class_label = HYDRAULIC_CLASS_LABELS[target_name][str(class_value)]
        predictions[target_name] = {
            "value": class_value,
            "label": class_label,
            "confidence": round(float(probabilities[class_index]), 6),
            "probabilities": [
                {
                    "value": int(value),
                    "label": HYDRAULIC_CLASS_LABELS[target_name][str(value)],
                    "probability": round(float(probabilities[index]), 6),
                }
                for index, value in enumerate(class_values)
            ],
        }
    return predictions
