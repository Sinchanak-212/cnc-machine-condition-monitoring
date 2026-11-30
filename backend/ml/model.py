from __future__ import annotations

from pathlib import Path
from typing import Any

import torch
from torch import nn


class ResidualBlock1D(nn.Module):
    def __init__(self, in_ch: int, out_ch: int, kernel_size: int = 5, stride: int = 1) -> None:
        super().__init__()
        padding = kernel_size // 2
        self.conv1 = nn.Conv1d(in_ch, out_ch, kernel_size=kernel_size, stride=stride, padding=padding, bias=False)
        self.bn1 = nn.BatchNorm1d(out_ch)
        self.act = nn.GELU()
        self.conv2 = nn.Conv1d(out_ch, out_ch, kernel_size=kernel_size, stride=1, padding=padding, bias=False)
        self.bn2 = nn.BatchNorm1d(out_ch)

        if stride != 1 or in_ch != out_ch:
            self.shortcut: nn.Module = nn.Sequential(
                nn.Conv1d(in_ch, out_ch, kernel_size=1, stride=stride, bias=False),
                nn.BatchNorm1d(out_ch),
            )
        else:
            self.shortcut = nn.Identity()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out = self.act(self.bn1(self.conv1(x)))
        out = self.bn2(self.conv2(out))
        out = self.act(out + self.shortcut(x))
        return out


class VibrationCNN1D(nn.Module):
    """1D ResNet-style CNN for 3-channel 2 kHz CNC vibration windows (good vs bad)."""

    def __init__(self, in_channels: int = 3, num_classes: int = 2, dropout: float = 0.25) -> None:
        super().__init__()
        self.stem = nn.Sequential(
            nn.Conv1d(in_channels, 32, kernel_size=11, stride=2, padding=5, bias=False),
            nn.BatchNorm1d(32),
            nn.GELU(),
        )
        self.stage1 = ResidualBlock1D(32, 64, kernel_size=7, stride=2)
        self.stage2 = ResidualBlock1D(64, 128, kernel_size=5, stride=2)
        self.stage3 = ResidualBlock1D(128, 128, kernel_size=3, stride=2)
        self.pool = nn.AdaptiveAvgPool1d(1)
        self.head = nn.Sequential(
            nn.Flatten(),
            nn.Dropout(dropout),
            nn.Linear(128, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self.stem(x)
        x = self.stage1(x)
        x = self.stage2(x)
        x = self.stage3(x)
        x = self.pool(x)
        return self.head(x)


def save_checkpoint(
    path: Path,
    model: VibrationCNN1D,
    classes: list[str],
    input_spec: dict[str, Any],
    channel_mean: list[float],
    channel_std: list[float],
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "state_dict": model.state_dict(),
            "classes": classes,
            "input_spec": input_spec,
            "channel_mean": channel_mean,
            "channel_std": channel_std,
        },
        path,
    )


def load_checkpoint(path: Path, device: str = "cpu") -> tuple[VibrationCNN1D, dict[str, Any]]:
    payload = torch.load(path, map_location=device, weights_only=True)
    classes: list[str] = payload["classes"]
    input_spec: dict[str, Any] = payload["input_spec"]
    in_channels = len(input_spec.get("channels", ["X", "Y", "Z"]))
    model = VibrationCNN1D(in_channels=in_channels, num_classes=len(classes))
    model.load_state_dict(payload["state_dict"])
    model.eval()
    return model, payload

