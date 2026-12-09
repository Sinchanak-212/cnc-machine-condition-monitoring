from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import get_settings
from app.db.database import create_session_factory, create_sqlite_engine, init_db
from app.db.models import ModelRegistryModel
from ml.dataset import (
    BoschWindowDataset,
    IDX_TO_LABEL,
    compute_channel_stats,
    discover_bosch_recordings,
    split_bosch_recordings,
)
from ml.evaluate import evaluate_model
from ml.model import VibrationCNN1D, load_checkpoint, save_checkpoint


def train_pipeline(
    data_dir: Path,
    artifacts_dir: Path,
    epochs: int = 12,
    batch_size: int = 32,
    window_size: int = 2048,
    stride: int = 1024,
    lr: float = 1e-3,
    seed: int = 42,
    register_in_db: bool = True,
    device: str = "auto",
) -> dict[str, Any]:
    """Train VibrationCNN1D on real Bosch CNC Machining recordings with leakage-free splits."""
    if epochs <= 0 or batch_size <= 0 or window_size <= 0 or stride <= 0 or lr <= 0:
        raise ValueError("epochs, batch_size, window_size, stride, and lr must be positive.")
    if device not in {"auto", "cpu", "cuda"}:
        raise ValueError("device must be one of: auto, cpu, cuda.")

    torch.manual_seed(seed)
    np.random.seed(seed)
    cuda_available = torch.cuda.is_available()
    if device == "cuda" and not cuda_available:
        raise RuntimeError("CUDA was requested but is not available in this PyTorch environment.")
    if cuda_available:
        torch.cuda.manual_seed_all(seed)
    selected_device = "cuda" if device == "cuda" or (device == "auto" and cuda_available) else "cpu"

    records = discover_bosch_recordings(data_dir)
    if not records:
        raise FileNotFoundError(
            f"No valid Bosch .h5 recordings found under '{data_dir}'. "
            "Download https://github.com/boschresearch/CNC_Machining first."
        )

    train_recs, val_recs, test_recs = split_bosch_recordings(records, seed=seed)
    channel_mean, channel_std = compute_channel_stats(train_recs, detrend_dc=True)

    train_ds = BoschWindowDataset(
        train_recs,
        window_size=window_size,
        stride=stride,
        channel_mean=channel_mean,
        channel_std=channel_std,
        detrend_dc=True,
    )
    val_ds = BoschWindowDataset(
        val_recs,
        window_size=window_size,
        stride=stride,
        channel_mean=channel_mean,
        channel_std=channel_std,
        detrend_dc=True,
    )
    test_ds = BoschWindowDataset(
        test_recs,
        window_size=window_size,
        stride=stride,
        channel_mean=channel_mean,
        channel_std=channel_std,
        detrend_dc=True,
    )

    if len(train_ds) == 0 or len(val_ds) == 0 or len(test_ds) == 0:
        raise ValueError("One or more splits produced 0 vibration windows.")

    generator = torch.Generator()
    generator.manual_seed(seed)
    train_loader = DataLoader(
        train_ds,
        batch_size=batch_size,
        shuffle=True,
        generator=generator,
        pin_memory=selected_device == "cuda",
    )
    val_loader = DataLoader(
        val_ds,
        batch_size=batch_size,
        shuffle=False,
        pin_memory=selected_device == "cuda",
    )
    test_loader = DataLoader(
        test_ds,
        batch_size=batch_size,
        shuffle=False,
        pin_memory=selected_device == "cuda",
    )

    # Inverse-frequency class weights from training windows only
    class_counts = train_ds.class_counts(len(IDX_TO_LABEL)).astype(np.float32)
    if np.any(class_counts == 0):
        raise ValueError("Training split must contain windows from every target class.")
    weights = (class_counts.sum() / (len(IDX_TO_LABEL) * class_counts))

    model = VibrationCNN1D(in_channels=3, num_classes=len(IDX_TO_LABEL)).to(selected_device)
    criterion = nn.CrossEntropyLoss(
        weight=torch.tensor(weights, device=selected_device)
    )
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)

    input_spec = {
        "channels": ["X", "Y", "Z"],
        "sampling_rate_hz": 2000,
        "window_size": window_size,
        "stride": stride,
        "detrend_dc": True,
    }

    ckpt_path = artifacts_dir / "vibration_cnn1d.pt"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    split_manifest = {
        "seed": seed,
        "validation_ratio": 0.15,
        "test_ratio": 0.15,
        "unit": "recording",
        "recordings": {
            "train": [str(record.file_path.relative_to(data_dir)) for record in train_recs],
            "validation": [str(record.file_path.relative_to(data_dir)) for record in val_recs],
            "test": [str(record.file_path.relative_to(data_dir)) for record in test_recs],
        },
    }
    split_manifest_path = artifacts_dir / "splits.json"
    split_manifest_path.write_text(
        json.dumps(split_manifest, indent=2, sort_keys=True), encoding="utf-8"
    )
    best_val_f1 = -1.0
    history: list[dict[str, Any]] = []

    for epoch in range(1, epochs + 1):
        model.train()
        total_loss = 0.0
        total_correct = 0
        total_seen = 0

        for x_batch, y_batch in train_loader:
            x_batch = x_batch.to(selected_device)
            y_batch = torch.as_tensor(y_batch, dtype=torch.long, device=selected_device)

            optimizer.zero_grad()
            logits = model(x_batch)
            loss = criterion(logits, y_batch)
            loss.backward()
            optimizer.step()

            total_loss += float(loss.item()) * len(y_batch)
            total_correct += int((logits.argmax(dim=-1) == y_batch).sum().item())
            total_seen += len(y_batch)

        train_loss = total_loss / max(1, total_seen)
        train_acc = total_correct / max(1, total_seen)

        # Validation evaluation
        model.eval()
        val_loss_sum = 0.0
        val_seen = 0
        with torch.no_grad():
            for vx, vy in val_loader:
                vx = vx.to(selected_device)
                vy = torch.as_tensor(vy, dtype=torch.long, device=selected_device)
                vlogits = model(vx)
                vloss = criterion(vlogits, vy)
                val_loss_sum += float(vloss.item()) * len(vy)
                val_seen += len(vy)

        val_eval = evaluate_model(
            model, val_loader, IDX_TO_LABEL, device=selected_device
        )
        val_loss = val_loss_sum / max(1, val_seen)
        val_acc = val_eval["metrics"]["accuracy"]
        val_f1 = val_eval["metrics"]["f1_macro"]

        history.append(
            {
                "epoch": epoch,
                "train_loss": round(train_loss, 4),
                "val_loss": round(val_loss, 4),
                "train_acc": round(train_acc, 4),
                "val_acc": round(val_acc, 4),
            }
        )

        if val_f1 > best_val_f1:
            best_val_f1 = val_f1
            save_checkpoint(
                path=ckpt_path,
                model=model.cpu(),
                classes=IDX_TO_LABEL,
                input_spec=input_spec,
                channel_mean=channel_mean.tolist(),
                channel_std=channel_std.tolist(),
            )
            model.to(selected_device)

    best_model, _ = load_checkpoint(ckpt_path, device=selected_device)
    best_model.to(selected_device)
    test_eval = evaluate_model(
        best_model, test_loader, IDX_TO_LABEL, device=selected_device
    )

    model_id = "bosch-vib-cnn1d"
    version = datetime.now(timezone.utc).strftime("1.0.%Y%m%d%H%M")
    trained_at = datetime.now(timezone.utc)

    metrics_payload = {
        "available": True,
        "model_id": model_id,
        "evaluated_on": f"Held-out Bosch test split ({len(test_recs)} recordings, {len(test_ds)} windows)",
        "metrics": test_eval["metrics"],
        "confusion_matrix": test_eval["confusion_matrix"],
        "per_class": test_eval["per_class"],
        "history": history,
    }
    (artifacts_dir / "metrics.json").write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")

    if register_in_db:
        settings = get_settings()
        engine = create_sqlite_engine(settings.db_path)
        init_db(engine)
        SessionLocal = create_session_factory(engine)
        with SessionLocal() as session:
            for existing in session.query(ModelRegistryModel).all():
                existing.is_active = False
            reg = session.get(ModelRegistryModel, model_id)
            if reg is None:
                reg = ModelRegistryModel(
                    model_id=model_id,
                    version=version,
                    task="Binary Vibration Anomaly Classification (good vs bad)",
                    dataset_name="Bosch CNC Machining Dataset",
                    classes_json=json.dumps(IDX_TO_LABEL),
                    input_spec_json=json.dumps(input_spec),
                    artifact_path=str(ckpt_path),
                    metrics_json=json.dumps(metrics_payload),
                    trained_at=trained_at,
                    is_active=True,
                )
                session.add(reg)
            else:
                reg.version = version
                reg.classes_json = json.dumps(IDX_TO_LABEL)
                reg.input_spec_json = json.dumps(input_spec)
                reg.artifact_path = str(ckpt_path)
                reg.metrics_json = json.dumps(metrics_payload)
                reg.trained_at = trained_at
                reg.is_active = True
            session.commit()
        engine.dispose()

    return {
        "model_id": model_id,
        "version": version,
        "checkpoint": str(ckpt_path),
        "split_manifest": str(split_manifest_path),
        "device": selected_device,
        "splits": {
            "train_files": len(train_recs),
            "val_files": len(val_recs),
            "test_files": len(test_recs),
            "train_windows": len(train_ds),
            "val_windows": len(val_ds),
            "test_windows": len(test_ds),
        },
        "test_evaluation": metrics_payload,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Train 1D CNN on Bosch CNC Machining Dataset (.h5)"
    )
    parser.add_argument("--data-dir", type=Path, required=True, help="Path to Bosch CNC_Machining/data")
    parser.add_argument("--artifacts-dir", type=Path, default=get_settings().artifacts_dir)
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--window-size", type=int, default=2048)
    parser.add_argument("--stride", type=int, default=1024)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    args = parser.parse_args()

    result = train_pipeline(
        data_dir=args.data_dir,
        artifacts_dir=args.artifacts_dir,
        epochs=args.epochs,
        batch_size=args.batch_size,
        window_size=args.window_size,
        stride=args.stride,
        lr=args.lr,
        device=args.device,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

