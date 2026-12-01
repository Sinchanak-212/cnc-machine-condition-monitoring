"""Focused tests for the UCI hydraulic multi-output model and evaluator."""

from __future__ import annotations

import numpy as np
import torch

from ml.hydraulic_evaluate import evaluate_hydraulic_predictions
from ml.hydraulic_model import (
    HYDRAULIC_CLASS_VALUES,
    HydraulicMultiOutputNet,
    encode_hydraulic_targets,
)
from ml.uci_dataset import PROFILE_TARGET_COLUMNS


def test_target_encoding_preserves_each_original_class_mapping() -> None:
    targets = {
        name: np.resize(np.asarray(HYDRAULIC_CLASS_VALUES[name]), 24)
        for name in PROFILE_TARGET_COLUMNS
    }

    encoded = encode_hydraulic_targets(targets)

    for column, target_name in enumerate(PROFILE_TARGET_COLUMNS):
        assert np.unique(encoded[:, column]).tolist() == list(
            range(len(HYDRAULIC_CLASS_VALUES[target_name]))
        )


def test_shared_model_trains_all_heads_and_emits_correct_shapes() -> None:
    torch.manual_seed(4)
    model = HydraulicMultiOutputNet(input_dim=136)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-3)
    features = torch.randn(24, 136)
    labels = {
        name: torch.randint(0, len(HYDRAULIC_CLASS_VALUES[name]), (24,))
        for name in PROFILE_TARGET_COLUMNS
    }

    output = model(features)
    loss = torch.stack(
        [
            torch.nn.functional.cross_entropy(output[name], labels[name])
            for name in PROFILE_TARGET_COLUMNS
        ]
    ).mean()
    loss.backward()
    optimizer.step()

    assert set(output) == set(PROFILE_TARGET_COLUMNS)
    for target_name in PROFILE_TARGET_COLUMNS:
        assert output[target_name].shape == (
            24,
            len(HYDRAULIC_CLASS_VALUES[target_name]),
        )
    assert torch.isfinite(loss)


def test_evaluator_reports_all_targets_and_original_numeric_labels() -> None:
    true_values = {
        name: np.resize(np.asarray(HYDRAULIC_CLASS_VALUES[name]), 24)
        for name in PROFILE_TARGET_COLUMNS
    }
    predictions = {name: values.copy() for name, values in true_values.items()}

    report = evaluate_hydraulic_predictions(true_values, predictions)

    assert report["overall"]["exact_match_accuracy"] == 1.0
    assert report["overall"]["mean_target_f1_macro"] == 1.0
    assert set(report["targets"]) == set(PROFILE_TARGET_COLUMNS)
    for target_name in PROFILE_TARGET_COLUMNS:
        target_report = report["targets"][target_name]
        assert target_report["metrics"]["accuracy"] == 1.0
        assert target_report["confusion_matrix"]["numeric_labels"] == list(
            HYDRAULIC_CLASS_VALUES[target_name]
        )
        assert len(target_report["per_class"]) == len(
            HYDRAULIC_CLASS_VALUES[target_name]
        )
