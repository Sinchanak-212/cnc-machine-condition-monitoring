"""Compare one HistGradientBoosting classifier per UCI hydraulic target."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import csv
import hashlib
import json
import os
from pathlib import Path
from typing import Any

import numpy as np
import joblib
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.preprocessing import StandardScaler

from ml.evaluate_hydraulic_chronological import (
    _create_chronological_split,
    _load_saved_inputs,
)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
TRANSFER_ROOT = Path(
    os.environ.get(
        "UCI_HYDRAULIC_TRANSFER_DIR",
        r"\\wsl.localhost\Ubuntu-24.04\home\dell\hydraulic-transfer",
    )
)
PROFILE_TARGET_COLUMNS = (
    "cooler_condition",
    "valve_condition",
    "internal_pump_leakage",
    "accumulator_pressure",
)
HYDRAULIC_CLASS_VALUES = {
    "cooler_condition": (3, 20, 100),
    "valve_condition": (73, 80, 90, 100),
    "internal_pump_leakage": (0, 1, 2),
    "accumulator_pressure": (90, 100, 115, 130),
}
HYDRAULIC_CLASS_LABELS = {
    "cooler_condition": {
        "3": "Near total failure (3% efficiency)",
        "20": "Reduced efficiency (20%)",
        "100": "Full efficiency (100%)",
    },
    "valve_condition": {
        "73": "Near total failure (73%)",
        "80": "Severe lag (80%)",
        "90": "Small lag (90%)",
        "100": "Optimal switching (100%)",
    },
    "internal_pump_leakage": {
        "0": "No leakage",
        "1": "Weak leakage",
        "2": "Severe leakage",
    },
    "accumulator_pressure": {
        "90": "Near total failure (90 bar)",
        "100": "Severely reduced pressure (100 bar)",
        "115": "Slightly reduced pressure (115 bar)",
        "130": "Optimal pressure (130 bar)",
    },
}
STAT_FEATURE_NAMES = (
    "mean",
    "std",
    "min",
    "max",
    "median",
    "rms",
    "ptp",
    "skew",
)
UCI_SENSOR_NAMES = (
    "PS1", "PS2", "PS3", "PS4", "PS5", "PS6", "EPS1",
    "FS1", "FS2",
    "TS1", "TS2", "TS3", "TS4", "VS1", "CE", "CP", "SE",
)
DEFAULT_PROCESSED_PATH = Path(
    os.environ.get(
        "UCI_HYDRAULIC_PROCESSED_PATH",
        str(TRANSFER_ROOT / "uci_hydraulic_features.npz"),
    )
)
DEFAULT_PROFILE_PATH = Path(
    os.environ.get(
        "UCI_HYDRAULIC_PROFILE_PATH",
        str(TRANSFER_ROOT / "profile.txt"),
    )
)
DEFAULT_EXPERIMENT_ROOT = Path(
    os.environ.get(
        "UCI_HYDRAULIC_EXPERIMENT_ROOT",
        str(PROJECT_ROOT / "experiments" / "gradient_boosting"),
    )
)
DEFAULT_BASELINE_REPORT = Path(
    os.environ.get(
        "UCI_HYDRAULIC_BASELINE_REPORT",
        str(TRANSFER_ROOT / "chronological_report.json"),
    )
)
SEED = 42


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _expected_feature_names() -> tuple[str, ...]:
    return tuple(
        f"{sensor_name}_{statistic}"
        for sensor_name in UCI_SENSOR_NAMES
        for statistic in STAT_FEATURE_NAMES
    )


def _read_json(path: Path, label: str) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"{label} not found: {path}")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{label} must contain a JSON object.")
    return value


def _metrics(
    y_true: np.ndarray,
    y_predicted: np.ndarray,
    class_values: tuple[int, ...],
    target_name: str,
) -> dict[str, Any]:
    index_by_value = {value: index for index, value in enumerate(class_values)}
    matrix = np.zeros((len(class_values), len(class_values)), dtype=np.int64)
    for actual, predicted in zip(y_true.tolist(), y_predicted.tolist()):
        matrix[index_by_value[int(actual)], index_by_value[int(predicted)]] += 1

    row_support = matrix.sum(axis=1)
    predicted_support = matrix.sum(axis=0)
    per_class: list[dict[str, Any]] = []
    supported_recall: list[float] = []
    supported_f1: list[float] = []
    fixed_f1: list[float] = []

    for index, value in enumerate(class_values):
        true_positive = int(matrix[index, index])
        support = int(row_support[index])
        predicted = int(predicted_support[index])
        precision = true_positive / predicted if predicted else None
        recall = true_positive / support if support else None
        denominator = 2 * true_positive + (predicted - true_positive) + (support - true_positive)
        f1 = 2 * true_positive / denominator if denominator else None
        if support:
            supported_recall.append(recall if recall is not None else 0.0)
            supported_f1.append(f1 if f1 is not None else 0.0)
        fixed_f1.append(f1 if f1 is not None else 0.0)
        per_class.append(
            {
                "value": int(value),
                "label": HYDRAULIC_CLASS_LABELS[target_name][str(value)],
                "precision": None if precision is None else round(precision, 6),
                "recall": None if recall is None else round(recall, 6),
                "f1": None if f1 is None else round(f1, 6),
                "support": support,
                "predicted_support": predicted,
                "recall_status": "unsupported_no_true_examples" if support == 0 else "defined",
                "precision_status": "undefined_no_predictions" if predicted == 0 else "defined",
            }
        )

    absent = [
        int(value)
        for value, support in zip(class_values, row_support.tolist())
        if support == 0
    ]
    never_predicted = [
        int(value)
        for value, support in zip(class_values, predicted_support.tolist())
        if support == 0
    ]
    total = int(matrix.sum())
    return {
        "n_test_samples": total,
        "accuracy": round(float(np.trace(matrix) / total), 6),
        "macro_f1_supported_test_classes": round(float(np.mean(supported_f1)), 6),
        "balanced_accuracy": round(float(np.mean(supported_recall)), 6),
        "macro_f1_fixed_taxonomy_zero_division_0": round(float(np.mean(fixed_f1)), 6),
        "macro_f1": None if absent else round(float(np.mean(fixed_f1)), 6),
        "full_taxonomy_macro_f1_status": (
            "unavailable_test_classes_absent" if absent else "defined"
        ),
        "absent_test_classes": absent,
        "never_predicted_classes": never_predicted,
        "per_class": per_class,
        "true_class_distribution": {
            str(int(value)): int(row_support[index])
            for index, value in enumerate(class_values)
        },
        "predicted_class_distribution": {
            str(int(value)): int(predicted_support[index])
            for index, value in enumerate(class_values)
        },
        "confusion_matrix": {
            "numeric_labels": [int(value) for value in class_values],
            "labels": [
                HYDRAULIC_CLASS_LABELS[target_name][str(value)]
                for value in class_values
            ],
            "matrix": matrix.tolist(),
        },
    }


def _create_run_directory(output_root: Path) -> Path:
    resolved_root = output_root.resolve()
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


def _validate_baseline(
    baseline_report_path: Path,
    split: dict[str, np.ndarray],
    profile_sha256: str,
) -> dict[str, Any]:
    report = _read_json(baseline_report_path, "Chronological baseline report")
    if report.get("experiment") != "uci_hydraulic_chronological_evaluation":
        raise ValueError("Baseline report is not the expected chronological evaluation.")
    split_metadata = report.get("split")
    if not isinstance(split_metadata, dict):
        raise ValueError("Baseline report is missing split metadata.")
    if split_metadata.get("source_profile_sha256") != profile_sha256:
        raise ValueError("Baseline profile SHA-256 does not match the current profile.")
    included = split_metadata.get("included_cycle_ranges")
    if not isinstance(included, dict):
        raise ValueError("Baseline report is missing included cycle ranges.")
    expected_ranges = {
        "train": (0, 1541),
        "validation": (1546, 1871),
        "test": (1876, 2204),
    }
    for partition, (start, end) in expected_ranges.items():
        metadata = included.get(partition)
        if not isinstance(metadata, dict):
            raise ValueError(f"Baseline report is missing the {partition} cycle range.")
        if (
            int(metadata.get("start_cycle_index_zero_based", -1)) != start
            or int(metadata.get("end_cycle_index_zero_based_inclusive", -2)) != end
        ):
            raise ValueError(
                f"Baseline {partition} range does not match the exact chronological split."
            )
        if not np.array_equal(
            split[partition],
            np.arange(start, end + 1, dtype=np.int64),
        ):
            raise ValueError(
                f"Reconstructed {partition} indices do not match the baseline report."
            )
    evaluation = report.get("evaluation")
    if not isinstance(evaluation, dict):
        raise ValueError("Baseline report is missing evaluation.")
    return report


def _baseline_target_metrics(
    report: dict[str, Any],
    target_name: str,
) -> dict[str, Any]:
    evaluation = report.get("evaluation")
    if not isinstance(evaluation, dict):
        raise ValueError("Baseline report is missing evaluation.")
    targets = evaluation.get("targets")
    if not isinstance(targets, dict) or target_name not in targets:
        raise ValueError(f"Baseline report is missing target '{target_name}'.")
    saved = targets[target_name]
    confusion = saved.get("confusion_matrix")
    if not isinstance(confusion, dict):
        raise ValueError(f"Baseline confusion matrix is missing for '{target_name}'.")
    matrix = np.asarray(confusion.get("matrix"), dtype=np.int64)
    class_values = HYDRAULIC_CLASS_VALUES[target_name]
    if tuple(confusion.get("numeric_labels", ()) ) != class_values:
        raise ValueError(f"Baseline class order is inconsistent for '{target_name}'.")
    if matrix.shape != (len(class_values), len(class_values)):
        raise ValueError(f"Baseline confusion matrix shape is invalid for '{target_name}'.")

    y_true_distribution = matrix.sum(axis=1)
    supported_recall: list[float] = []
    supported_f1: list[float] = []
    for index, support in enumerate(y_true_distribution.tolist()):
        if support == 0:
            continue
        tp = int(matrix[index, index])
        predicted = int(matrix[:, index].sum())
        recall = tp / support
        denominator = 2 * tp + (predicted - tp) + (support - tp)
        f1 = 2 * tp / denominator if denominator else 0.0
        supported_recall.append(recall)
        supported_f1.append(f1)
    absent = [
        int(value)
        for value, support in zip(class_values, y_true_distribution.tolist())
        if support == 0
    ]
    saved_metrics = saved.get("metrics", {})
    return {
        "accuracy": saved_metrics.get("accuracy"),
        "macro_f1_supported_test_classes": round(float(np.mean(supported_f1)), 6),
        "balanced_accuracy": round(float(np.mean(supported_recall)), 6),
        "macro_f1_fixed_taxonomy_zero_division_0": saved_metrics.get("f1_macro"),
        "absent_test_classes": absent,
        "confusion_matrix": confusion,
        "per_class": saved.get("per_class", []),
    }


def _train_target(
    target_name: str,
    features: np.ndarray,
    targets: dict[str, np.ndarray],
    split: dict[str, np.ndarray],
    output_directory: Path,
) -> dict[str, Any]:
    class_values = HYDRAULIC_CLASS_VALUES[target_name]
    y_train = targets[target_name][split["train"]]
    y_validation = targets[target_name][split["validation"]]
    y_test = targets[target_name][split["test"]]

    train_counts = np.bincount(
        [class_values.index(int(value)) for value in y_train],
        minlength=len(class_values),
    )
    absent_train = [
        int(class_values[index])
        for index, count in enumerate(train_counts)
        if count == 0
    ]
    if absent_train:
        raise ValueError(
            f"Training partition is missing classes for '{target_name}': {absent_train}"
        )

    scaler = StandardScaler()
    scaler.fit(features[split["train"]])
    train_features = scaler.transform(features[split["train"]]).astype(np.float32)
    validation_features = scaler.transform(features[split["validation"]]).astype(np.float32)
    test_features = scaler.transform(features[split["test"]]).astype(np.float32)

    parameter_grid = (
        ("lr0.03_leaves31_l21", 0.03, 31, 1.0),
        ("lr0.05_leaves15_l21", 0.05, 15, 1.0),
        ("lr0.05_leaves31_l21", 0.05, 31, 1.0),
        ("lr0.10_leaves31_l21", 0.10, 31, 1.0),
    )
    best: dict[str, Any] | None = None

    for grid_name, learning_rate, max_leaf_nodes, l2 in parameter_grid:
        model = HistGradientBoostingClassifier(
            learning_rate=learning_rate,
            max_leaf_nodes=max_leaf_nodes,
            max_iter=300,
            max_depth=None,
            l2_regularization=l2,
            class_weight="balanced",
            early_stopping=False,
            random_state=SEED,
        )
        model.fit(train_features, y_train)
        validation_predicted = model.predict(validation_features)
        macro_f1 = 0.0
        for value in class_values:
            true = y_validation == value
            predicted = validation_predicted == value
            tp = int(np.count_nonzero(true & predicted))
            fp = int(np.count_nonzero(~true & predicted))
            fn = int(np.count_nonzero(true & ~predicted))
            denominator = 2 * tp + fp + fn
            macro_f1 += (2 * tp / denominator if denominator else 0.0)
        macro_f1 /= len(class_values)

        candidate = {
            "grid_name": grid_name,
            "learning_rate": learning_rate,
            "max_leaf_nodes": max_leaf_nodes,
            "l2_regularization": l2,
            "validation_macro_f1_fixed_taxonomy": round(macro_f1, 6),
            "model": model,
        }
        if (
            best is None
            or candidate["validation_macro_f1_fixed_taxonomy"]
            > best["validation_macro_f1_fixed_taxonomy"]
        ):
            best = candidate

    if best is None:
        raise RuntimeError("No validation-selected model was produced.")
    test_predicted = best["model"].predict(test_features).astype(np.int64)
    test_metrics = _metrics(
        y_test,
        test_predicted,
        class_values,
        target_name,
    )
    output_directory.mkdir(exist_ok=True)
    joblib.dump(
        {
            "model": best["model"],
            "scaler": scaler,
            "selected_parameters": best,
        },
        output_directory / "candidate.joblib",
    )

    with (
        output_directory / "confusion_matrix.csv"
    ).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        confusion = test_metrics["confusion_matrix"]
        labels = confusion["numeric_labels"]
        writer.writerow(["true_value", *[f"predicted_{value}" for value in labels]])
        for value, row in zip(labels, confusion["matrix"]):
            writer.writerow([value, *row])

    with (
        output_directory / "test_predictions.csv"
    ).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["cycle_index", "target", "true_value", "predicted_value"])
        writer.writerows(
            (
                int(index),
                target_name,
                int(actual),
                int(predicted),
            )
            for index, actual, predicted in zip(
                split["test"].tolist(),
                y_test.tolist(),
                test_predicted.tolist(),
            )
        )

    return {
        "selected_parameters": {
            key: best[key]
            for key in (
                "grid_name",
                "learning_rate",
                "max_leaf_nodes",
                "l2_regularization",
                "validation_macro_f1_fixed_taxonomy",
            )
        },
        "training": {
            "seed": SEED,
            "device": "cpu",
            "scaler_fit_on": "training features only",
            "class_weight": "balanced",
            "class_weight_source": "training labels only",
            "selection_partition": "validation",
            "test_set_used_for_selection": False,
            "train_class_support": {
                str(int(value)): int(np.count_nonzero(y_train == value))
                for value in class_values
            },
        },
        "metrics": test_metrics,
    }


def run_gradient_experiment(
    *,
    processed_path: Path = DEFAULT_PROCESSED_PATH,
    profile_path: Path = DEFAULT_PROFILE_PATH,
    baseline_report_path: Path = DEFAULT_BASELINE_REPORT,
    output_root: Path = DEFAULT_EXPERIMENT_ROOT,
    preflight_only: bool = False,
) -> dict[str, Any]:
    processed_path = Path(processed_path)
    profile_path = Path(profile_path)
    baseline_report_path = Path(baseline_report_path)
    output_root = Path(output_root)

    features, feature_names, targets, profile_sha256 = _load_saved_inputs(
        processed_path,
        profile_path,
    )
    expected_names = _expected_feature_names()
    if feature_names != expected_names:
        raise ValueError("Processed feature order does not match the 17-sensor/8-statistic order.")

    split, split_metadata = _create_chronological_split(features.shape[0], targets)
    baseline = _validate_baseline(baseline_report_path, split, profile_sha256)
    if preflight_only:
        return {
            "preflight": "passed",
            "processed_features": str(processed_path),
            "profile": str(profile_path),
            "baseline_report": str(baseline_report_path),
            "output_root": str(output_root),
            "feature_count": int(features.shape[1]),
            "feature_names_verified": list(feature_names),
            "split": split_metadata,
            "profile_sha256": profile_sha256,
            "baseline_checkpoint_available": False,
            "baseline_metadata_available": False,
        }
    run_directory = _create_run_directory(output_root)

    split_metadata.update(
        {
            "source_profile_path": str(profile_path),
            "source_profile_sha256": profile_sha256,
            "processed_features_path": str(processed_path),
            "processed_archive_sha256": _sha256_file(processed_path),
            "feature_count": int(features.shape[1]),
            "feature_names": list(feature_names),
        }
    )
    split_path = run_directory / "chronological_split.json"
    _save_json(split_path, {
        **split_metadata,
        "train_indices": split["train"].tolist(),
        "validation_indices": split["validation"].tolist(),
        "test_indices": split["test"].tolist(),
        "excluded_indices": split["excluded"].tolist(),
    })

    results: dict[str, Any] = {}
    for target_name in PROFILE_TARGET_COLUMNS:
        target_directory = run_directory / target_name
        results[target_name] = _train_target(
            target_name,
            features,
            targets,
            split,
            target_directory,
        )

    comparison: dict[str, Any] = {}
    for target_name in PROFILE_TARGET_COLUMNS:
        baseline_metrics = _baseline_target_metrics(baseline, target_name)
        candidate_metrics = results[target_name]["metrics"]
        comparison[target_name] = {
            "candidate_accuracy": candidate_metrics["accuracy"],
            "baseline_accuracy": baseline_metrics["accuracy"],
            "accuracy_delta_candidate_minus_baseline": round(
                candidate_metrics["accuracy"] - float(baseline_metrics["accuracy"]),
                6,
            ),
            "candidate_supported_macro_f1": (
                candidate_metrics["macro_f1_supported_test_classes"]
            ),
            "baseline_supported_macro_f1": (
                baseline_metrics["macro_f1_supported_test_classes"]
            ),
            "supported_macro_f1_delta_candidate_minus_baseline": round(
                candidate_metrics["macro_f1_supported_test_classes"]
                - baseline_metrics["macro_f1_supported_test_classes"],
                6,
            ),
            "candidate_balanced_accuracy": candidate_metrics["balanced_accuracy"],
            "baseline_balanced_accuracy": baseline_metrics["balanced_accuracy"],
            "balanced_accuracy_delta_candidate_minus_baseline": round(
                candidate_metrics["balanced_accuracy"]
                - baseline_metrics["balanced_accuracy"],
                6,
            ),
            "candidate_absent_test_classes": candidate_metrics["absent_test_classes"],
            "baseline_absent_test_classes": baseline_metrics["absent_test_classes"],
        }

    payload = {
        "experiment": "uci_hydraulic_gradient_boosting_comparison",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "run_directory": str(run_directory),
        "baseline_report_path": str(baseline_report_path),
        "inputs": split_metadata,
        "candidate": {
            "implementation": "sklearn.ensemble.HistGradientBoostingClassifier",
            "model_scope": "one independent classifier per hydraulic target",
            "selection": "fixed validation grid; test evaluated once",
            "preprocessing": "StandardScaler fit on train only",
        },
        "results": results,
        "comparison": comparison,
        "shared_model_baseline_metrics": {
            name: _baseline_target_metrics(baseline, name)
            for name in PROFILE_TARGET_COLUMNS
        },
        "shared_model_baseline": baseline,
    }
    consolidated_path = run_directory / "consolidated_results.json"
    _save_json(consolidated_path, payload)
    return {
        "run_directory": str(run_directory),
        "split_path": str(split_path),
        "consolidated_results_path": str(consolidated_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the independent gradient-boosting hydraulic candidate."
    )
    parser.add_argument("--processed-path", type=Path, default=DEFAULT_PROCESSED_PATH)
    parser.add_argument("--profile-path", type=Path, default=DEFAULT_PROFILE_PATH)
    parser.add_argument("--baseline-report", type=Path, default=DEFAULT_BASELINE_REPORT)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_EXPERIMENT_ROOT)
    parser.add_argument(
        "--preflight-only",
        action="store_true",
        help="Validate paths, features, targets, and split only; do not train or evaluate test.",
    )
    args = parser.parse_args()
    print(json.dumps(run_gradient_experiment(
        processed_path=args.processed_path,
        profile_path=args.profile_path,
        baseline_report_path=args.baseline_report,
        output_root=args.output_root,
        preflight_only=args.preflight_only,
    ), indent=2))


if __name__ == "__main__":
    main()
