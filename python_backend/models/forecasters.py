"""Return forecasters used by the signal stage.

Both forecasters share the same interface so they can be validated out-of-sample in the same way:
    fit(z)        z: (T, N) standardized returns (training data)
    predict(win)  win: (L, N) last L days -> (N,) predicted next-day standardized returns
"""
import logging
from typing import Optional

import numpy as np

try:  # PyTorch is optional
    import torch
    import torch.nn as nn
    from python_backend.models.alpha_model import DeepAlphaLSTM
    HAS_TORCH = True
except Exception:  # pragma: no cover
    HAS_TORCH = False

logger = logging.getLogger("portfolio.forecast")


def make_windows(z: np.ndarray, seq_len: int):
    """Sliding windows: X[i] = z[i : i+L], y[i] = z[i+L] (the next day)."""
    T = len(z)
    X = np.stack([z[i:i + seq_len] for i in range(T - seq_len)])
    y = z[seq_len:]
    return X, y


class RidgeForecaster:
    """Ridge regression of next-day returns on the last L days of all assets (closed form, numpy only)."""

    name = "ridge"

    def __init__(self, seq_len: int = 20, alpha: float = 50.0):
        self.seq_len = seq_len
        self.alpha = alpha
        self.coef: Optional[np.ndarray] = None

    def fit(self, z: np.ndarray) -> "RidgeForecaster":
        X, y = make_windows(z, self.seq_len)
        X = X.reshape(len(X), -1)
        gram = X.T @ X + self.alpha * np.eye(X.shape[1])
        self.coef = np.linalg.solve(gram, X.T @ y)
        return self

    def predict(self, window: np.ndarray) -> np.ndarray:
        if self.coef is None:
            raise RuntimeError("model not fitted")
        return window.reshape(1, -1)[0] @ self.coef


class LSTMForecaster:
    """Small LSTM forecaster (requires PyTorch)."""

    name = "lstm"

    def __init__(self, n_assets: int, seq_len: int = 20, hidden_dim: int = 32, epochs: int = 40):
        self.n_assets = n_assets
        self.seq_len = seq_len
        self.hidden_dim = hidden_dim
        self.epochs = epochs
        self.model = None

    def fit(self, z: np.ndarray) -> "LSTMForecaster":
        torch.manual_seed(42)  # reproducible results
        X, y = make_windows(z, self.seq_len)
        y = np.clip(y / 3.0, -1.0, 1.0)  # the network output is bounded by tanh
        Xt = torch.tensor(X, dtype=torch.float32)
        yt = torch.tensor(y, dtype=torch.float32)
        self.model = DeepAlphaLSTM(self.n_assets, self.hidden_dim, 1, self.n_assets)
        opt = torch.optim.Adam(self.model.parameters(), lr=5e-3)
        loss_fn = nn.MSELoss()
        self.model.train()
        for _ in range(self.epochs):
            opt.zero_grad()
            loss_fn(self.model(Xt), yt).backward()
            opt.step()
        self.model.eval()
        return self

    def predict(self, window: np.ndarray) -> np.ndarray:
        if self.model is None:
            raise RuntimeError("model not fitted")
        with torch.no_grad():
            return self.model(torch.tensor(window[None], dtype=torch.float32))[0].numpy()


def make_forecaster(kind: str, n_assets: int, seq_len: int = 20):
    """Create a fresh forecaster. Returns None when forecasting is disabled."""
    kind = (kind or "none").lower()
    if kind == "none":
        return None
    if kind == "lstm" and HAS_TORCH:
        return LSTMForecaster(n_assets, seq_len)
    if kind == "lstm":
        logger.info("PyTorch not available: using the ridge forecaster instead")
    return RidgeForecaster(seq_len)
