"""Sequence model used by the signal stage to forecast next-day returns."""
import torch
import torch.nn as nn


class DeepAlphaLSTM(nn.Module):
    """LSTM that outputs one return score in [-1, +1] per asset."""

    def __init__(self, input_dim: int, hidden_dim: int, num_layers: int, output_dim: int):
        super().__init__()
        self.lstm = nn.LSTM(
            input_size=input_dim,
            hidden_size=hidden_dim,
            num_layers=num_layers,
            batch_first=True,
            dropout=0.2 if num_layers > 1 else 0.0,  # dropout only applies between layers
        )
        self.fc = nn.Linear(hidden_dim, output_dim)
        self.tanh = nn.Tanh()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: (batch, seq_len, input_dim); initial hidden states default to zeros
        out, _ = self.lstm(x)
        return self.tanh(self.fc(out[:, -1, :]))  # use the last time step only


if __name__ == "__main__":
    batch, seq, feats, assets = 32, 60, 5, 16
    model = DeepAlphaLSTM(input_dim=feats, hidden_dim=64, num_layers=2, output_dim=assets)
    print("Output shape:", model(torch.randn(batch, seq, feats)).shape)
