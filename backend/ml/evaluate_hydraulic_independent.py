"""Compare independent hydraulic classifiers with the saved shared-model baseline.

Run from ``backend`` with ``python -m ml.evaluate_hydraulic_independent``.
This script writes a new timestamped experiment under the external hydraulic
experiment directory and never updates production or prior experiment files.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import csv
import hashlib
import json
import os
from pathlib import Path
import random
from typing import Any

import numpy as np
from sklearn.metrics import f1_score
from sklearn.preprocessing import StandardScaler
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from ml.evaluate_hydraulic_chronological import (
    _create_chronological_split,
    _load_saved_inputs,
)
from ml.hydraulic_model import (
    HYDRAULIC_CLASS_LABELS,
    HYDRAULIC_CLASS_VALUES,
    encode_hydraulic_targets,
)
from ml.uci_dataset import (
    DEFAULT_UCI_DATA_DIR,
    PROFILE_TARGET_COLUMNS,
    STAT_FEATURE_NAMES,
    UCI_SENSOR_SPECS,
)

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
HYDRAULIC_ROOT = BACKEND_DIR / "data" / "hydraulic"
DEFAULT_PROCESSED_PATH = Path(
    os.getenv(
        "UCI_HYDRAULIC_PROCESSED_DIR",
        str(HYDRAULIC_ROOT / "processed"),
    )
) / "uci_hydraulic_features.npz"
DEFAULT_PROFILE_PATH = DEFAULT_UCI_DATA_DIR / "profile.txt"
DEFAULT_EXPERIMENT_ROOT = Path(
    os.getenv(
        "UCI_HYDRAULIC_EXPERIMENT_ROOT",
        str(PROJECT_ROOT / "experiments" / "independent_models"),
    )
)
DEFAULT_BASELINE_REPORT = Path(
    os.getenv(
        "UCI_HYDRAULIC_BASELINE_REPORT",
        str(
            PROJECT_ROOT
            / "experiments"
            / "chronological_evaluation"
            / "chronological_report.json"
        ),
    )
)

SEED = 42
EPOCHS = 100
BATCH_SIZE = 128
LEARNING_RATE = 1e-3
PATIENCE = 15
WEIGHT_DECAY = 1e-4
INPUT_FEATURE_COUNT = 136


class HydraulicSingleTargetNet(nn.Module):
    """The hydraulic shared trunk with only one component-specific output head."""

    def __init__(self, input_dim: int, n_classes: int) -> None:
        super().__init__()
        self.shared = nn.Sequential(
            nn.Linear(input_dim, 128),
            nn.GELU(),
            nn.Dropout(0.15),
            nn.Linear(128, 64),
            nn.GELU(),
        )
        self.head = nn.Linear(64, n_classes)

    def forward(self, features: torch.Tensor) -> torch.Tensor:
        return self.head(self.shared(features))


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _expected_feature_names() -> tuple[str, ...]:
    return tuple(
        f"{sensor.name}_{statistic}"
        for sensor in UCI_SENSOR_SPECS
        for statistic in STAT_FEATURE_NAMES
    )


def _load_and_validate_inputs(
    processed_path: Path,
    profile_path: Path,
) -> tuple[np.ndarray, tuple[str, ...], dict[str, np.ndarray], str, str]:
    features, feature_names, targets, profile_sha256 = _load_saved_inputs(
        processed_path,
        profile_path,
    )
    expected_names = _expected_feature_names()
    if features.shape != (2205, INPUT_FEATURE_COUNT):
        raise ValueError(
            "Expected the saved UCI feature matrix to have shape (2205, 136); "
            f"got {features.shape}."
        )
    if feature_names != expected_names:
        raise ValueError(
            "Processed feature ordering does not match the sensor/statistic "
            "ordering defined by the UCI dataset loader."
        )
    if set(targets) != set(PROFILE_TARGET_COLUMNS):
        raise ValueError("Processed target keys do not match the four hydraulic targets.")
    for target_name in PROFILE_TARGET_COLUMNS:
        values = targets[target_name]
        expected_classes = set(HYDRAULIC_CLASS_VALUES[target_name])
        if values.shape != (features.shape[0],):
            raise ValueError(f"Target '{target_name}' is not aligned with feature rows.")
        if not set(np.unique(values).tolist()).issubset(expected_classes):
            raise ValueError(f"Target '{target_name}' contains an unexpected class value.")

    return (
        features,
        feature_names,
        targets,
        profile_sha256,
        _sha256_file(processed_path),
    )


def _set_reproducible_cpu_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.use_deterministic_algorithms(True, warn_only=True)


def _validate_chronological_split(
    split: dict[str, np.ndarray],
    n_cycles: int,
) -> None:
    first_boundary = int(round(n_cycles * 0.70))
    second_boundary = int(round(n_cycles * 0.85))
    expected = {
        "train": np.arange(0, first_boundary - 2, dtype=np.int64),
        "validation": np.arange(first_boundary + 2, second_boundary - 2, dtype=np.int64),
        "test": np.arange(second_boundary + 2, n_cycles, dtype=np.int64),
        "excluded": np.concatenate(
            (
                np.arange(first_boundary - 2, first_boundary + 2, dtype=np.int64),
                np.arange(second_boundary - 2, second_boundary + 2, dtype=np.int64),
            )
        ),
    }
    if any(not np.array_equal(split[name], indices) for name, indices in expected.items()):
        raise ValueError("The chronological partition does not match the required 70/15/15 split.")

    partitions = [split[name] for name in ("train", "validation", "test", "excluded")]
    combined = np.concatenate(partitions)
    if (
        combined.size != n_cycles
        or np.unique(combined).size != n_cycles
        or not np.array_equal(np.sort(combined), np.arange(n_cycles, dtype=np.int64))
    ):
        raise ValueError("Chronological partitions overlap or fail to cover every cycle.")

    if split["train"][-1] + 1 + 4 != split["validation"][0]:
        raise ValueError("Train/validation boundary does not contain the exact four-cycle purge.")
    if split["validation"][-1] + 1 + 4 != split["test"][0]:
        raise ValueError("Validation/test boundary does not contain the exact four-cycle purge.")


def _metrics_from_confusion(
    matrix: np.ndarray,
    class_values: tuple[int, ...],
    target_name: str,
) -> dict[str, Any]:
    matrix = np.asarray(matrix, dtype=np.int64)
    if matrix.shape != (len(class_values), len(class_values)) or np.any(matrix < 0):
        raise ValueError(f"Invalid confusion matrix for target '{target_name}'.")

    row_support = matrix.sum(axis=1)
    predicted_support = matrix.sum(axis=0)
    total = int(matrix.sum())
    if total == 0:
        raise ValueError(f"Cannot score an empty test partition for '{target_name}'.")

    class_metrics: list[dict[str, Any]] = []
    supported_f1: list[float] = []
    supported_recall: list[float] = []
    all_f1_zero_division = []
    for index, value in enumerate(class_values):
        true_positive = int(matrix[index, index])
        support = int(row_support[index])
        predicted = int(predicted_support[index])
        false_positive = predicted - true_positive
        false_negative = support - true_positive
        precision = (
            true_positive / predicted
            if predicted > 0
            else None
        )
        recall = true_positive / support if support > 0 else None
        f1_denominator = 2 * true_positive + false_positive + false_negative
        class_f1 = (
            (2 * true_positive / f1_denominator)
            if f1_denominator > 0
            else None
        )
        if support > 0:
            if recall is None or class_f1 is None:
                raise RuntimeError("Supported class metrics unexpectedly became undefined.")
            supported_recall.append(recall)
            supported_f1.append(class_f1)
        all_f1_zero_division.append(class_f1 if class_f1 is not None else 0.0)
        class_metrics.append(
            {
                "value": int(value),
                "label": HYDRAULIC_CLASS_LABELS[target_name][str(value)],
                "precision": None if precision is None else round(precision, 6),
                "recall": None if recall is None else round(recall, 6),
                "f1": None if class_f1 is None else round(class_f1, 6),
                "support": support,
                "predicted_support": predicted,
                "recall_status": (
                    "unsupported_no_true_examples" if support == 0 else "defined"
                ),
                "precision_status": (
                    "undefined_no_predictions" if predicted == 0 else "defined"
                ),
            }
        )

    absent_classes = [
        int(value)
        for value, support in zip(class_values, row_support.tolist())
        if support == 0
    ]
    never_predicted_classes = [
        int(value)
        for value, support in zip(class_values, predicted_support.tolist())
        if support == 0
    ]
    accuracy = float(np.trace(matrix) / total)
    supported_macro_f1 = float(np.mean(supported_f1))
    supported_balanced_accuracy = float(np.mean(supported_recall))
    full_macro_f1 = (
        float(np.mean(all_f1_zero_division))
        if not absent_classes
        else None
    )
    confusion_rows = [
        {
            "true_value": int(value),
            "true_label": HYDRAULIC_CLASS_LABELS[target_name][str(value)],
            "counts_by_predicted_value": {
                str(int(predicted_value)): int(matrix[row, column])
                for column, predicted_value in enumerate(class_values)
            },
        }
        for row, value in enumerate(class_values)
    ]
    return {
        "n_test_samples": total,
        "accuracy": round(accuracy, 6),
        "macro_f1": None if full_macro_f1 is None else round(full_macro_f1, 6),
        "macro_f1_supported_test_classes": round(supported_macro_f1, 6),
        "balanced_accuracy": round(supported_balanced_accuracy, 6),
        "fixed_taxonomy_macro_f1_zero_division_0": round(
            float(np.mean(all_f1_zero_division)),
            6,
        ),
        "full_taxonomy_macro_f1_status": (
            "unavailable_test_classes_absent" if absent_classes else "defined"
        ),
        "per_class": class_metrics,
        "true_class_distribution": {
            str(int(value)): int(row_support[index])
            for index, value in enumerate(class_values)
        },
        "predicted_class_distribution": {
            str(int(value)): int(predicted_support[index])
            for index, value in enumerate(class_values)
        },
        "absent_test_classes": absent_classes,
        "never_predicted_classes": never_predicted_classes,
        "confusion_matrix": {
            "numeric_labels": [int(value) for value in class_values],
            "labels": [
                HYDRAULIC_CLASS_LABELS[target_name][str(value)]
                for value in class_values
            ],
            "matrix": matrix.tolist(),
            "rows": confusion_rows,
        },
        "metric_interpretation": (
            "macro_f1 is N/A when any fixed class has zero true support; "
            "macro_f1_supported_test_classes and balanced_accuracy average "
            "only classes present in this test partition."
        ),
    }


def _metrics_from_predictions(
    y_true: np.ndarray,
    y_predicted: np.ndarray,
    class_values: tuple[int, ...],
    target_name: str,
) -> dict[str, Any]:
    index_by_value = {value: index for index, value in enumerate(class_values)}
    matrix = np.zeros((len(class_values), len(class_values)), dtype=np.int64)
    for true_value, predicted_value in zip(y_true.tolist(), y_predicted.tolist()):
        matrix[index_by_value[int(true_value)], index_by_value[int(predicted_value)]] += 1
    return _metrics_from_confusion(matrix, class_values, target_name)


def _read_json_object(path: Path, label: str) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"{label} not found: {path}")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Could not read {label} as JSON: {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError(f"{label} must contain a JSON object: {path}")
    return value


def _validate_and_summarize_baseline(
    baseline_report_path: Path,
    split: dict[str, np.ndarray],
    targets: dict[str, np.ndarray],
    profile_sha256: str,
) -> dict[str, Any]:
    report = _read_json_object(baseline_report_path, "Saved shared-model chronological report")
    if report.get("experiment") != "uci_hydraulic_chronological_evaluation":
        raise ValueError("Baseline report is not the expected shared-model chronological evaluation.")
    if report.get("chronological_test_evaluation_count") != 1:
        raise ValueError("Baseline report does not record exactly one chronological test evaluation.")

    baseline_split_path = Path(str(report.get("split_path", "")))
    baseline_split = _read_json_object(
        baseline_split_path,
        "Baseline chronological split manifest",
    )
    index_fields = {
        "train": "train_indices",
        "validation": "validation_indices",
        "test": "test_indices",
        "excluded": "excluded_indices",
    }
    for partition, field in index_fields.items():
        values = np.asarray(baseline_split.get(field), dtype=np.int64)
        if values.ndim != 1 or not np.array_equal(values, split[partition]):
            raise ValueError(
                f"Saved shared-model baseline {partition} indices do not match this experiment."
            )

    baseline_split_metadata = report.get("split")
    if not isinstance(baseline_split_metadata, dict):
        raise ValueError("Baseline report is missing split metadata.")
    if baseline_split_metadata.get("source_profile_sha256") != profile_sha256:
        raise ValueError("Baseline and current source profile SHA-256 hashes differ.")
    if baseline_split_metadata.get("feature_count") != INPUT_FEATURE_COUNT:
        raise ValueError("Baseline feature count does not match the 136-feature experiment.")

    evaluation = report.get("evaluation")
    if not isinstance(evaluation, dict) or not isinstance(evaluation.get("targets"), dict):
        raise ValueError("Baseline report is missing saved per-target evaluation metrics.")
    if evaluation.get("overall", {}).get("n_cycles") != int(split["test"].size):
        raise ValueError("Baseline test sample count does not match the chronological split.")

    target_results: dict[str, Any] = {}
    for target_name in PROFILE_TARGET_COLUMNS:
        saved = evaluation["targets"].get(target_name)
        if not isinstance(saved, dict):
            raise ValueError(f"Baseline evaluation is missing target '{target_name}'.")
        confusion = saved.get("confusion_matrix")
        if not isinstance(confusion, dict):
            raise ValueError(f"Baseline confusion matrix is missing for '{target_name}'.")
        classes = HYDRAULIC_CLASS_VALUES[target_name]
        if tuple(confusion.get("numeric_labels", ())) != classes:
            raise ValueError(f"Baseline class order is inconsistent for '{target_name}'.")
        computed = _metrics_from_confusion(
            np.asarray(confusion.get("matrix"), dtype=np.int64),
            classes,
            target_name,
        )
        expected_support = {
            str(int(value)): int(np.count_nonzero(targets[target_name][split["test"]] == value))
            for value in classes
        }
        if computed["true_class_distribution"] != expected_support:
            raise ValueError(
                f"Baseline confusion support does not match source labels for '{target_name}'."
            )
        saved_metrics = saved.get("metrics", {})
        saved_accuracy = saved_metrics.get("accuracy")
        saved_macro = saved_metrics.get("f1_macro")
        if (
            saved_accuracy is None
            or abs(float(saved_accuracy) - computed["accuracy"]) > 2e-6
            or saved_macro is None
            or abs(
                float(saved_macro)
                - computed["fixed_taxonomy_macro_f1_zero_division_0"]
            )
            > 2e-6
        ):
            raise ValueError(
                f"Saved baseline metrics do not agree with its confusion matrix for '{target_name}'."
            )
        computed["saved_reported_metrics"] = saved_metrics
        target_results[target_name] = computed

    return {
        "source_report_path": str(baseline_report_path),
        "source_split_path": str(baseline_split_path),
        "split_match_validated": True,
        "profile_sha256_match_validated": True,
        "training": report.get("training", {}),
        "overall": evaluation.get("overall", {}),
        "targets": target_results,
    }


def _create_run_directory(output_root: Path) -> Path:
    allowed_root = DEFAULT_EXPERIMENT_ROOT.resolve()
    resolved_root = output_root.resolve()
    try:
        resolved_root.relative_to(allowed_root)
    except ValueError as exc:
        raise ValueError(
            f"Output root must be within '{allowed_root}', not '{resolved_root}'."
        ) from exc

    resolved_root.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    run_directory = resolved_root / f"run_{timestamp}"
    run_directory.mkdir(exist_ok=False)
    return run_directory


def _save_json(path: Path, payload: Any) -> None:
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite experiment output: {path}")
    path.write_text(
        json.dumps(payload, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def _write_confusion_csv(
    path: Path,
    metrics: dict[str, Any],
) -> None:
    confusion = metrics["confusion_matrix"]
    labels = confusion["numeric_labels"]
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["true_value"] + [f"predicted_{value}" for value in labels])
        for value, row in zip(labels, confusion["matrix"]):
            writer.writerow([value, *row])


def _write_predictions_csv(
    path: Path,
    target_name: str,
    test_indices: np.ndarray,
    y_true: np.ndarray,
    y_predicted: np.ndarray,
) -> None:
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["cycle_index_zero_based", "target", "true_value", "predicted_value"])
        writer.writerows(
            (int(index), target_name, int(actual), int(predicted))
            for index, actual, predicted in zip(
                test_indices.tolist(),
                y_true.tolist(),
                y_predicted.tolist(),
            )
        )


def _train_independent_target(
    target_name: str,
    target_column: int,
    features: np.ndarray,
    encoded_targets: np.ndarray,
    split: dict[str, np.ndarray],
    output_directory: Path,
) -> dict[str, Any]:
    _set_reproducible_cpu_seed(SEED)
    class_values = HYDRAULIC_CLASS_VALUES[target_name]
    n_classes = len(class_values)
    target_indices = encoded_targets[:, target_column]

    scaler = StandardScaler()
    scaler.fit(features[split["train"]])
    train_features = scaler.transform(features[split["train"]]).astype(
        np.float32,
        copy=False,
    )
    train_labels_np = target_indices[split["train"]]
    train_labels = torch.from_numpy(train_labels_np.astype(np.int64, copy=False))
    generator = torch.Generator().manual_seed(SEED)
    train_loader = DataLoader(
        TensorDataset(torch.from_numpy(train_features), train_labels),
        batch_size=BATCH_SIZE,
        shuffle=True,
        generator=generator,
    )

    class_counts = np.bincount(train_labels_np, minlength=n_classes).astype(np.float64)
    if np.any(class_counts == 0):
        absent = [
            int(class_values[index])
            for index, count in enumerate(class_counts)
            if count == 0
        ]
        raise ValueError(
            f"Training partition is missing {target_name} classes {absent}; "
            "inverse-frequency weights cannot be calculated."
        )
    class_weights_np = class_counts.sum() / (n_classes * class_counts)
    class_weights = torch.tensor(class_weights_np, dtype=torch.float32)
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    model = HydraulicSingleTargetNet(INPUT_FEATURE_COUNT, n_classes)
    optimizer = torch.optim.AdamW(
        model.parameters(),
        lr=LEARNING_RATE,
        weight_decay=WEIGHT_DECAY,
    )

    validation_features = scaler.transform(features[split["validation"]]).astype(
        np.float32,
        copy=False,
    )
    validation_tensor = torch.from_numpy(validation_features)
    validation_labels = target_indices[split["validation"]]
    fixed_class_indices = np.arange(n_classes, dtype=np.int64)
    checkpoint_path = output_directory / "model.pt"
    best_state: dict[str, torch.Tensor] | None = None
    best_validation_f1 = -1.0
    best_epoch = 0
    stale_epochs = 0
    history: list[dict[str, Any]] = []

    for epoch in range(1, EPOCHS + 1):
        model.train()
        loss_sum = 0.0
        n_seen = 0
        for feature_batch, label_batch in train_loader:
            optimizer.zero_grad(set_to_none=True)
            logits = model(feature_batch)
            loss = criterion(logits, label_batch)
            loss.backward()
            optimizer.step()
            batch_size = int(label_batch.size(0))
            loss_sum += float(loss.item()) * batch_size
            n_seen += batch_size

        model.eval()
        with torch.no_grad():
            validation_predictions = (
                model(validation_tensor).argmax(dim=-1).cpu().numpy()
            )
        validation_f1 = float(
            f1_score(
                validation_labels,
                validation_predictions,
                labels=fixed_class_indices,
                average="macro",
                zero_division=0,
            )
        )
        history.append(
            {
                "epoch": epoch,
                "train_loss": round(loss_sum / max(n_seen, 1), 6),
                "validation_macro_f1_fixed_class_order": round(validation_f1, 6),
                "validation_sample_count": int(validation_labels.size),
                "validation_class_support": {
                    str(int(value)): int(
                        np.count_nonzero(
                            validation_labels == class_index
                        )
                    )
                    for class_index, value in enumerate(class_values)
                },
            }
        )
        if validation_f1 > best_validation_f1:
            best_validation_f1 = validation_f1
            best_epoch = epoch
            stale_epochs = 0
            best_state = {
                key: value.detach().clone()
                for key, value in model.state_dict().items()
            }
            temporary_checkpoint = checkpoint_path.with_suffix(".pt.tmp")
            torch.save({"state_dict": best_state}, temporary_checkpoint)
            temporary_checkpoint.replace(checkpoint_path)
        else:
            stale_epochs += 1
            if stale_epochs >= PATIENCE:
                break

    if best_state is None or best_epoch == 0 or not checkpoint_path.is_file():
        raise RuntimeError(
            f"Training did not produce a validation-selected model for '{target_name}'."
        )
    model.load_state_dict(best_state, strict=True)
    model.eval()

    test_features = scaler.transform(features[split["test"]]).astype(
        np.float32,
        copy=False,
    )
    with torch.no_grad():
        test_predictions = (
            model(torch.from_numpy(test_features)).argmax(dim=-1).cpu().numpy()
        )
    y_true_values = np.asarray(class_values, dtype=np.int64)[
        target_indices[split["test"]]
    ]
    y_predicted_values = np.asarray(class_values, dtype=np.int64)[test_predictions]
    metrics = _metrics_from_predictions(
        y_true_values,
        y_predicted_values,
        class_values,
        target_name,
    )

    training = {
        "seed": SEED,
        "device": "cpu",
        "maximum_epochs": EPOCHS,
        "epochs_trained": len(history),
        "best_epoch": best_epoch,
        "best_validation_macro_f1_fixed_class_order": round(best_validation_f1, 6),
        "batch_size": BATCH_SIZE,
        "optimizer": "AdamW",
        "learning_rate": LEARNING_RATE,
        "weight_decay": WEIGHT_DECAY,
        "patience": PATIENCE,
        "class_weights_fit_from": "training labels only",
        "class_weights_by_numeric_class": {
            str(int(value)): round(float(class_weights_np[index]), 10)
            for index, value in enumerate(class_values)
        },
        "checkpoint_selection": (
            "highest validation macro F1 over the fixed class order; "
            "undefined class terms use zero_division=0 to match the shared evaluator"
        ),
        "scaler_fit_on": "training features only",
    }
    metadata = {
        "experiment": "uci_hydraulic_independent_single_target",
        "target": target_name,
        "class_values": [int(value) for value in class_values],
        "class_labels": HYDRAULIC_CLASS_LABELS[target_name],
        "architecture": {
            "input_features": INPUT_FEATURE_COUNT,
            "shared_trunk": [
                "Linear(136, 128)",
                "GELU",
                "Dropout(0.15)",
                "Linear(128, 64)",
                "GELU",
            ],
            "target_head": f"Linear(64, {n_classes})",
        },
        "feature_names": list(_expected_feature_names()),
        "preprocessing": {
            "type": "StandardScaler",
            "fit_on": "training features only",
            "mean": scaler.mean_.tolist(),
            "scale": scaler.scale_.tolist(),
        },
        "training": training,
        "checkpoint_path": str(checkpoint_path),
    }
    _save_json(output_directory / "metadata.json", metadata)
    _save_json(output_directory / "validation_history.json", {"history": history})
    _write_confusion_csv(output_directory / "confusion_matrix.csv", metrics)
    _write_predictions_csv(
        output_directory / "test_predictions.csv",
        target_name,
        split["test"],
        y_true_values,
        y_predicted_values,
    )

    return {
        "target": target_name,
        "training": training,
        "metrics": metrics,
        "checkpoint_path": str(checkpoint_path),
        "metadata_path": str(output_directory / "metadata.json"),
        "validation_history_path": str(output_directory / "validation_history.json"),
        "confusion_matrix_csv": str(output_directory / "confusion_matrix.csv"),
        "test_predictions_csv": str(output_directory / "test_predictions.csv"),
    }


def _format_metric(value: Any) -> str:
    return "N/A" if value is None else f"{100 * float(value):.2f}%"


def _render_markdown_report(payload: dict[str, Any]) -> str:
    lines = [
        "# Independent hydraulic model experiment",
        "",
        f"- Run directory: `{payload['run_directory']}`",
        f"- Processed archive SHA-256: `{payload['inputs']['processed_archive_sha256']}`",
        f"- Source profile SHA-256: `{payload['inputs']['source_profile_sha256']}`",
        f"- Test cycles: {payload['split']['cycle_ranges_and_counts']['test']['sample_count']}",
        "- Test evaluation count: one pass per independent target model",
        "- Device: CPU",
        "",
        "## Protocol",
        "",
        "Four separate single-target networks use the same 136-feature input and "
        "shared-trunk architecture as the hydraulic model, each with only its "
        "target-specific output layer. The chronological partition and two-cycle "
        "purges are identical to the saved shared-model chronological evaluation. "
        "A separate StandardScaler is fit on each model's training rows. "
        "Training-only inverse-frequency class weights are used, and each "
        "checkpoint is selected by that target's validation macro F1. The test "
        "partition is not used for selection.",
        "",
        "## Comparison",
        "",
        "| Target | Model | Accuracy | Macro F1 (test-supported classes) | Full-taxonomy macro F1 | Balanced accuracy | Absent test classes | Best epoch |",
        "|---|---|---:|---:|---:|---:|---|---:|",
    ]
    for target_name in PROFILE_TARGET_COLUMNS:
        independent = payload["independent_models"][target_name]
        independent_metrics = independent["metrics"]
        baseline_metrics = payload["shared_model_baseline"]["targets"][target_name]
        best_epoch = independent["training"]["best_epoch"]
        lines.append(
            "| {target} | Independent | {accuracy} | {supported_f1} | {full_f1} | "
            "{balanced} | {absent} | {epoch} |".format(
                target=target_name,
                accuracy=_format_metric(independent_metrics["accuracy"]),
                supported_f1=_format_metric(
                    independent_metrics["macro_f1_supported_test_classes"]
                ),
                full_f1=_format_metric(independent_metrics["macro_f1"]),
                balanced=_format_metric(independent_metrics["balanced_accuracy"]),
                absent=(
                    ", ".join(map(str, independent_metrics["absent_test_classes"]))
                    or "None"
                ),
                epoch=best_epoch,
            )
        )
        lines.append(
            "| {target} | Saved shared baseline | {accuracy} | {supported_f1} | "
            "{full_f1} | {balanced} | {absent} | N/A (saved) |".format(
                target=target_name,
                accuracy=_format_metric(baseline_metrics["accuracy"]),
                supported_f1=_format_metric(
                    baseline_metrics["macro_f1_supported_test_classes"]
                ),
                full_f1=_format_metric(baseline_metrics["macro_f1"]),
                balanced=_format_metric(baseline_metrics["balanced_accuracy"]),
                absent=(
                    ", ".join(map(str, baseline_metrics["absent_test_classes"]))
                    or "None"
                ),
            )
        )

    lines.extend(
        [
            "",
            "The supported-class macro F1 and balanced accuracy average only "
            "classes with true test examples. Full-taxonomy macro F1 is N/A when "
            "any fixed class is absent from test. Zero-support classes are not "
            "evidence of multiclass generalization. The saved shared baseline "
            "was compared from its existing report and confusion matrices; no "
            "baseline model was loaded or rerun.",
            "",
            "## Per-class results",
            "",
            "| Target | Model | Class | True support | Predicted support | Precision | Recall | F1 |",
            "|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for target_name in PROFILE_TARGET_COLUMNS:
        models = (
            ("Independent", payload["independent_models"][target_name]["metrics"]),
            ("Saved shared baseline", payload["shared_model_baseline"]["targets"][target_name]),
        )
        for model_label, metrics in models:
            for item in metrics["per_class"]:
                lines.append(
                    "| {target} | {model} | {class_value} ({label}) | {support} | "
                    "{predicted} | {precision} | {recall} | {f1} |".format(
                        target=target_name,
                        model=model_label,
                        class_value=item["value"],
                        label=item["label"],
                        support=item["support"],
                        predicted=item["predicted_support"],
                        precision=_format_metric(item["precision"]),
                        recall=_format_metric(item["recall"]),
                        f1=_format_metric(item["f1"]),
                    )
                )

    lines.extend(
        [
            "",
            "## Interpretation limits",
            "",
            "- The source has sequential cycle order but no wall-clock timestamps "
            "or independent machine-run identifiers.",
            "- The comparison is specific to this one chronological split and "
            "does not establish performance on independent machines.",
            "- Absent test classes have unsupported recall; no multiclass "
            "generalization claim is made for them.",
            "- This experiment is diagnostic. Its checkpoints are not production "
            "artifacts and are not registered with the API.",
            "",
            "See `consolidated_results.json` for full metrics, confusion matrices, "
            "class distributions, split indices, and validation metadata.",
            "",
        ]
    )
    return "\n".join(lines)


def run_independent_evaluation(
    *,
    processed_path: Path = DEFAULT_PROCESSED_PATH,
    profile_path: Path = DEFAULT_PROFILE_PATH,
    baseline_report_path: Path = DEFAULT_BASELINE_REPORT,
    output_root: Path = DEFAULT_EXPERIMENT_ROOT,
) -> dict[str, Any]:
    processed_path = Path(processed_path)
    profile_path = Path(profile_path)
    baseline_report_path = Path(baseline_report_path)

    features, feature_names, targets, profile_sha256, archive_sha256 = (
        _load_and_validate_inputs(processed_path, profile_path)
    )
    split, split_metadata = _create_chronological_split(features.shape[0], targets)
    _validate_chronological_split(split, features.shape[0])
    baseline = _validate_and_summarize_baseline(
        baseline_report_path,
        split,
        targets,
        profile_sha256,
    )
    encoded_targets = encode_hydraulic_targets(targets)

    run_directory = _create_run_directory(Path(output_root))
    split_metadata.update(
        {
            "source_profile_path": str(profile_path),
            "source_profile_sha256": profile_sha256,
            "processed_features_path": str(processed_path),
            "processed_archive_sha256": archive_sha256,
            "feature_count": int(features.shape[1]),
            "feature_names": list(feature_names),
            "target_class_values": {
                name: list(HYDRAULIC_CLASS_VALUES[name])
                for name in PROFILE_TARGET_COLUMNS
            },
            "baseline_split_match_validated": True,
        }
    )
    split_path = run_directory / "chronological_split.json"
    _save_json(
        split_path,
        {
            **split_metadata,
            "train_indices": split["train"].tolist(),
            "validation_indices": split["validation"].tolist(),
            "test_indices": split["test"].tolist(),
            "excluded_indices": split["excluded"].tolist(),
        },
    )

    independent_models: dict[str, Any] = {}
    for target_column, target_name in enumerate(PROFILE_TARGET_COLUMNS):
        target_directory = run_directory / target_name
        target_directory.mkdir(exist_ok=False)
        independent_models[target_name] = _train_independent_target(
            target_name,
            target_column,
            features,
            encoded_targets,
            split,
            target_directory,
        )

    comparisons: dict[str, Any] = {}
    for target_name in PROFILE_TARGET_COLUMNS:
        independent_metrics = independent_models[target_name]["metrics"]
        baseline_metrics = baseline["targets"][target_name]
        comparisons[target_name] = {
            "accuracy_delta_independent_minus_shared": round(
                independent_metrics["accuracy"] - baseline_metrics["accuracy"],
                6,
            ),
            "supported_macro_f1_delta_independent_minus_shared": round(
                independent_metrics["macro_f1_supported_test_classes"]
                - baseline_metrics["macro_f1_supported_test_classes"],
                6,
            ),
            "balanced_accuracy_delta_independent_minus_shared": round(
                independent_metrics["balanced_accuracy"]
                - baseline_metrics["balanced_accuracy"],
                6,
            ),
            "comparison_test_support": independent_metrics["true_class_distribution"],
            "same_split_validated": baseline["split_match_validated"],
        }

    payload: dict[str, Any] = {
        "experiment": "uci_hydraulic_independent_single_target_comparison",
        "run_directory": str(run_directory),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "inputs": {
            "processed_features_path": str(processed_path),
            "processed_archive_sha256": archive_sha256,
            "source_profile_path": str(profile_path),
            "source_profile_sha256": profile_sha256,
            "feature_count": int(features.shape[1]),
            "feature_names": list(feature_names),
        },
        "protocol": {
            "strategy": split_metadata["strategy"],
            "purge_cycles_each_side_of_each_boundary": 2,
            "training_device": "cpu",
            "training_settings": {
                "seed_reset_separately_for_each_model": SEED,
                "maximum_epochs": EPOCHS,
                "batch_size": BATCH_SIZE,
                "optimizer": "AdamW",
                "learning_rate": LEARNING_RATE,
                "weight_decay": WEIGHT_DECAY,
                "patience": PATIENCE,
                "class_weights": "inverse frequency from training labels only",
                "scaler": "separate StandardScaler fit on each model's training rows",
                "checkpoint_selection": "that target's validation macro F1",
            },
            "test_evaluations_per_independent_model": 1,
        },
        "split": split_metadata,
        "split_path": str(split_path),
        "shared_model_baseline": baseline,
        "independent_models": independent_models,
        "comparison": comparisons,
        "limitations": [
            "The source sequence has no wall-clock timestamps or independent machine-run identifiers.",
            "Target classes absent from chronological test have unsupported recall; no generalization claim is made for those classes.",
            "The shared-model baseline is taken from its saved report and confusion matrices; its checkpoint was not loaded or rerun.",
        ],
    }
    consolidated_path = run_directory / "consolidated_results.json"
    _save_json(consolidated_path, payload)
    report_path = run_directory / "research_report.md"
    if report_path.exists():
        raise FileExistsError(f"Refusing to overwrite experiment output: {report_path}")
    report_path.write_text(_render_markdown_report(payload), encoding="utf-8")
    return {
        "run_directory": str(run_directory),
        "split_path": str(split_path),
        "consolidated_results_path": str(consolidated_path),
        "research_report_path": str(report_path),
        "model_checkpoints": {
            name: result["checkpoint_path"]
            for name, result in independent_models.items()
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Compare four independent UCI hydraulic component classifiers "
            "against the saved shared-model chronological baseline."
        )
    )
    parser.add_argument("--processed-path", type=Path, default=DEFAULT_PROCESSED_PATH)
    parser.add_argument("--profile-path", type=Path, default=DEFAULT_PROFILE_PATH)
    parser.add_argument(
        "--baseline-report",
        type=Path,
        default=DEFAULT_BASELINE_REPORT,
    )
    parser.add_argument("--output-root", type=Path, default=DEFAULT_EXPERIMENT_ROOT)
    args = parser.parse_args()
    result = run_independent_evaluation(
        processed_path=args.processed_path,
        profile_path=args.profile_path,
        baseline_report_path=args.baseline_report,
        output_root=args.output_root,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
