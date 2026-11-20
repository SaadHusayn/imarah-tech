"""Shared device + lock for all models in this package."""

import threading

import torch

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
LOCK = threading.RLock()  # Ultralytics predictors are not thread-safe: one inference at a time
