"""Train and evaluate the UCI hydraulic multi-output model."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import random
from typing import Any

import numpy as np
import torch
from sklearn.preprocessing import StandardScaler
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

from ml.hydraulic_evaluate import evaluate_hydraulic_predictions
from ml.hydraulic_model import (
    HYDRAULIC_CLASS_LABELS,
    HYDRAULIC_CLASS_VALUES,
    HydraulicMultiOutputNet,
    encode_hydraulic_targets,
    save_hydraulic_checkpoint,
)
from ml.uci_dataset import (
    DEFAULT_UCI_DATA_DIR,
    PROFILE_TARGET_COLUMNS,
    load_uci_hydraulic_dataset,
)
from ml.uci_split import create_uci_split

DEFAULT_PROCESSED_DIR = Path(
    os.getenv(
        "UCI_HYDRAULIC_PROCESSED_DIR",
        r"D:\hydraulic-condition-monitoring\data\processed",
    )
)
DEFAULT_ARTIFACTS_DIR = Path(
    os.getenv(
        "UCI_HYDRAULIC_ARTIFACTS_DIR",
        r"D:\hydraulic-condition-monitoring\artifacts",
    )
)
MODEL_ID = "uci-hydraulic-multitask-mlp"
DATASET_NAME = "UCI Condition Monitoring of Hydraulic Systems"


def _set_reproducible_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.use_deterministic_algorithms(True, warn_only=True)


def _evaluate_model(
    model: HydraulicMultiOutputNet,
    features: np.ndarray,
    encoded_targets: np.ndarray,
    indices: np.ndarray,
    scaler: StandardScaler,
    device: str,
) -> tuple[float, dict[str, Any]]:
    model.eval()
    scaled = scaler.transform(features[indices]).astype(np.float32, copy=False)
    x_tensor = torch.from_numpy(scaled).to(device)
    with torch.no_grad():
        output = model(x_tensor)
    predicted_indices = {
        target_name: output[target_name].argmax(dim=-1).cpu().numpy()
        for target_name in PROFILE_TARGET_COLUMNS
    }
    true_indices = {
        target_name: encoded_targets[indices, column]
        for column, target_name in enumerate(PROFILE_TARGET_COLUMNS)
    }
    true_values: dict[str, np.ndarray] = {}
    predicted_values: dict[str, np.ndarray] = {}
    for column, target_name in enumerate(PROFILE_TARGET_COLUMNS):
        class_values = HYDRAULIC_CLASS_VALUES[target_name]
        true_values[target_name] = np.asarray(class_values)[true_indices[target_name]]
        predicted_values[target_name] = np.asarray(class_values)[
            predicted_indices[target_name]
        ]
    evaluation = evaluate_hydraulic_predictions(true_values, predicted_values)
    return float(evaluation["overall"]["mean_target_f1_macro"]), evaluation


def train_hydraulic_pipeline(
    *,
    data_dir: Path = DEFAULT_UCI_DATA_DIR,
    processed_dir: Path = DEFAULT_PROCESSED_DIR,
    artifacts_dir: Path = DEFAULT_ARTIFACTS_DIR,
    epochs: int = 100,
    batch_size: int = 128,
    learning_rate: float = 1e-3,
    patience: int = 15,
    seed: int = 42,
) -> dict[str, Any]:
    """Train a shared-trunk, four-head model using train-only preprocessing."""
    if epochs < 1 or batch_size < 1 or patience < 1:
        raise ValueError("epochs, batch_size, and patience must be positive.")
    data_dir = Path(data_dir)
    processed_dir = Path(processed_dir)
    artifacts_dir = Path(artifacts_dir)
    if data_dir.drive.upper() != "D:":
        raise ValueError(
            "UCI hydraulic training data must be on D:; refusing to copy/process data elsewhere."
        )
    if processed_dir.drive.upper() != "D:" or artifacts_dir.drive.upper() != "D:":
        raise ValueError("Processed data and hydraulic model artifacts must be stored on D:.")
    for output_dir in (processed_dir, artifacts_dir):
        output_dir.mkdir(parents=True, exist_ok=True)

    _set_reproducible_seed(seed)
    dataset = load_uci_hydraulic_dataset(data_dir)
    split = create_uci_split(dataset.targets, seed=seed)
    encoded_targets = encode_hydraulic_targets(dataset.targets)

    # Fit scaling statistics only on training cycles. Validation and test rows
    # are transformed with these fixed statistics and never influence fitting.
    scaler = StandardScaler()
    scaler.fit(dataset.features[split.train])
    train_features = scaler.transform(dataset.features[split.train]).astype(np.float32)
    train_labels = torch.from_numpy(encoded_targets[split.train])
    train_dataset = TensorDataset(torch.from_numpy(train_features), train_labels)
    generator = torch.Generator().manual_seed(seed)
    train_loader = DataLoader(
        train_dataset,
        batch_size=batch_size,
        shuffle=True,
        generator=generator,
    )

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = HydraulicMultiOutputNet(input_dim=dataset.n_features).to(device)
    class_weights: dict[str, torch.Tensor] = {}
    for column, target_name in enumerate(PROFILE_TARGET_COLUMNS):
        counts = np.bincount(
            encoded_targets[split.train, column],
            minlength=len(HYDRAULIC_CLASS_VALUES[target_name]),
        ).astype(np.float32)
        if np.any(counts == 0):
            raise ValueError(f"Training split is missing classes for '{target_name}'.")
        weights = counts.sum() / (len(counts) * counts)
        class_weights[target_name] = torch.tensor(weights, dtype=torch.float32, device=device)

    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=1e-4)
    criteria = {
        name: nn.CrossEntropyLoss(weight=class_weights[name])
        for name in PROFILE_TARGET_COLUMNS
    }
    checkpoint_path = artifacts_dir / "hydraulic_multitask.pt"
    metadata_path = artifacts_dir / "hydraulic_metadata.json"
    metrics_path = artifacts_dir / "hydraulic_metrics.json"
    processed_path = processed_dir / "uci_hydraulic_features.npz"
    split_path = processed_dir / "uci_hydraulic_split.json"

    best_val_f1 = -1.0
    best_epoch = 0
    stale_epochs = 0
    history: list[dict[str, Any]] = []

    for epoch in range(1, epochs + 1):
        model.train()
        loss_sum = 0.0
        n_seen = 0
        for feature_batch, label_batch in train_loader:
            feature_batch = feature_batch.to(device)
            label_batch = label_batch.to(device)
            optimizer.zero_grad(set_to_none=True)
            outputs = model(feature_batch)
            loss = torch.stack(
                [
                    criteria[name](outputs[name], label_batch[:, column])
                    for column, name in enumerate(PROFILE_TARGET_COLUMNS)
                ]
            ).mean()
            loss.backward()
            optimizer.step()
            loss_sum += float(loss.item()) * len(label_batch)
            n_seen += len(label_batch)

        val_macro_f1, val_evaluation = _evaluate_model(
            model,
            dataset.features,
            encoded_targets,
            split.val,
            scaler,
            device,
        )
        history.append(
            {
                "epoch": epoch,
                "train_loss": round(loss_sum / max(n_seen, 1), 6),
                "val_mean_target_f1_macro": round(val_macro_f1, 6),
                "val_mean_target_accuracy": val_evaluation["overall"][
                    "mean_target_accuracy"
                ],
            }
        )
        if val_macro_f1 > best_val_f1:
            best_val_f1 = val_macro_f1
            best_epoch = epoch
            stale_epochs = 0
            save_hydraulic_checkpoint(checkpoint_path, model.cpu())
            model.to(device)
        else:
            stale_epochs += 1
            if stale_epochs >= patience:
                break

    if best_epoch == 0 or not checkpoint_path.is_file():
        raise RuntimeError("Training completed without saving a validation-selected model.")

    best_model = HydraulicMultiOutputNet(input_dim=dataset.n_features).to(device)
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=True)
    best_model.load_state_dict(checkpoint["state_dict"], strict=True)
    _, test_evaluation = _evaluate_model(
        best_model,
        dataset.features,
        encoded_targets,
        split.test,
        scaler,
        device,
    )

    trained_at = datetime.now(timezone.utc).isoformat()
    version = datetime.now(timezone.utc).strftime("1.0.%Y%m%d%H%M%S")
    training_info = {
        "seed": seed,
        "device": device,
        "epochs_requested": epochs,
        "epochs_trained": len(history),
        "best_epoch": best_epoch,
        "best_validation_mean_target_f1_macro": round(best_val_f1, 6),
        "batch_size": batch_size,
        "learning_rate": learning_rate,
        "class_weights": {
            name: class_weights[name].cpu().tolist() for name in PROFILE_TARGET_COLUMNS
        },
        "split": split.metadata,
        "feature_preprocessing_fit_on": "train split only",
    }
    metadata: dict[str, Any] = {
        "model_id": MODEL_ID,
        "version": version,
        "task": "Four-output hydraulic component condition classification",
        "dataset_name": DATASET_NAME,
        "dataset_source": "UCI Machine Learning Repository",
        "trained_at": trained_at,
        "input_spec": {
            "feature_count": dataset.n_features,
            "feature_names": list(dataset.feature_names),
            "cycle_feature_summary": "mean,std,min,max,median,rms,ptp,skew per native-rate sensor",
            "sensor_count": len(dataset.sensor_specs),
        },
        "targets": {
            name: {
                "class_values": list(HYDRAULIC_CLASS_VALUES[name]),
                "class_labels": HYDRAULIC_CLASS_LABELS[name],
            }
            for name in PROFILE_TARGET_COLUMNS
        },
        "preprocessing": {
            "type": "StandardScaler",
            "mean": scaler.mean_.tolist(),
            "scale": scaler.scale_.tolist(),
        },
        "training": training_info,
        "data": {
            "cycle_count": dataset.n_cycles,
            "feature_count": dataset.n_features,
            "data_dir": str(data_dir),
            "processed_features_path": str(processed_path),
            "split_path": str(split_path),
            "checkpoint_path": str(checkpoint_path),
            "metrics_path": str(metrics_path),
        },
    }
    metrics_payload = {
        "available": True,
        "model_id": MODEL_ID,
        "version": version,
        "evaluated_on": f"Held-out UCI test cycles ({len(split.test)} cycles)",
        **test_evaluation,
        "training": {
            "best_epoch": best_epoch,
            "epochs_trained": len(history),
            "seed": seed,
            "split": {
                "train_cycles": len(split.train),
                "validation_cycles": len(split.val),
                "test_cycles": len(split.test),
                "excluded_cycles": len(split.excluded),
            },
        },
        "history": history,
    }

    with processed_path.open("wb") as file:
        arrays_to_save: dict[str, np.ndarray] = {
            "features": dataset.features,
            "feature_names": np.asarray(dataset.feature_names, dtype=np.str_),
            "cycle_indices": dataset.cycle_indices,
            "stability_flag": dataset.stability_flag,
            "train_indices": split.train,
            "val_indices": split.val,
            "test_indices": split.test,
        }
        arrays_to_save.update(
            {
                f"target_{name}": dataset.targets[name]
                for name in PROFILE_TARGET_COLUMNS
            }
        )
        np.savez_compressed(file, **arrays_to_save)
    split_payload = {
        **split.metadata,
        "train_indices": split.train.tolist(),
        "validation_indices": split.val.tolist(),
        "test_indices": split.test.tolist(),
        "excluded_indices": split.excluded.tolist(),
    }
    split_path.write_text(json.dumps(split_payload, indent=2), encoding="utf-8")
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    metrics_path.write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")
    return {
        "model_id": MODEL_ID,
        "version": version,
        "checkpoint": str(checkpoint_path),
        "metadata": str(metadata_path),
        "metrics": str(metrics_path),
        "processed_features": str(processed_path),
        "split": str(split_path),
        "training": training_info,
        "test_evaluation": test_evaluation,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Train the multi-output UCI hydraulic condition model."
    )
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_UCI_DATA_DIR)
    parser.add_argument("--processed-dir", type=Path, default=DEFAULT_PROCESSED_DIR)
    parser.add_argument("--artifacts-dir", type=Path, default=DEFAULT_ARTIFACTS_DIR)
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument("--patience", type=int, default=15)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    result = train_hydraulic_pipeline(
        data_dir=args.data_dir,
        processed_dir=args.processed_dir,
        artifacts_dir=args.artifacts_dir,
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.learning_rate,
        patience=args.patience,
        seed=args.seed,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
