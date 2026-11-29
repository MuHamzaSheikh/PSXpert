"""
PSXpert / InvestOPak - Temporal Transformer Encoder Branch (Branch A).
Learns sequential temporal representations from historical PSX OHLCV, technical indicators,
and causal HMM market regime states across configurable lookback windows (e.g. 30, 60 sessions).
Provides both 3-class condition classification and exportable fixed-dimensional embeddings.
"""

from __future__ import annotations

import math
import random
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, Dataset


def set_seed(seed: int = 42) -> None:
    """Set random seed for Python, NumPy, and PyTorch for strict reproducibility."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


class PositionalEncoding(nn.Module):
    """Sinusoidal positional encoding for temporal sequences."""

    def __init__(self, d_model: int, max_len: int = 256, dropout: float = 0.1):
        super().__init__()
        self.dropout = nn.Dropout(p=dropout)

        pe = torch.zeros(max_len, d_model)
        position = torch.arange(0, max_len, dtype=torch.float).unsqueeze(1)
        div_term = torch.exp(torch.arange(0, d_model, 2).float() * (-math.log(10000.0) / d_model))

        pe[:, 0::2] = torch.sin(position * div_term)
        pe[:, 1::2] = torch.cos(position * div_term)
        pe = pe.unsqueeze(0)  # [1, max_len, d_model]
        self.register_buffer("pe", pe)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        x: [batch_size, seq_len, d_model]
        """
        seq_len = x.size(1)
        x = x + self.pe[:, :seq_len, :]
        return self.dropout(x)


class StockTemporalTransformer(nn.Module):
    """
    Temporal Transformer Encoder for Stock Time-Series.
    Architecture:
    1. Linear input projection from feature_dim to d_model.
    2. Positional Encoding.
    3. Multi-Head Self-Attention layers with feed-forward networks, residual connections, and LayerNorm.
    4. Sequence Pooling (Attention pooling or mean pooling).
    5. Latent Embedding projection (exportable fixed-dimensional representations).
    6. Classification Head (3-class: Bearish=0, Neutral=1, Bullish=2).
    """

    def __init__(
        self,
        input_dim: int,
        d_model: int = 64,
        nhead: int = 4,
        num_layers: int = 2,
        dim_feedforward: int = 128,
        dropout: float = 0.15,
        embedding_dim: int = 64,
        num_classes: int = 3,
        pooling: str = "mean",  # 'mean', 'last', or 'attention'
    ):
        super().__init__()
        self.input_dim = input_dim
        self.d_model = d_model
        self.embedding_dim = embedding_dim
        self.num_classes = num_classes
        self.pooling = pooling

        # 1. Feature projection
        self.input_proj = nn.Linear(input_dim, d_model)
        self.input_norm = nn.LayerNorm(d_model)

        # 2. Positional encoding
        self.pos_encoder = PositionalEncoding(d_model=d_model, max_len=256, dropout=dropout)

        # 3. Transformer Encoder Layers
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=d_model,
            nhead=nhead,
            dim_feedforward=dim_feedforward,
            dropout=dropout,
            batch_first=True,
            norm_first=True,  # Pre-LN for training stability
        )
        self.transformer_encoder = nn.TransformerEncoder(encoder_layer, num_layers=num_layers)

        # 4. Optional Attention Pooling query
        if pooling == "attention":
            self.pool_query = nn.Parameter(torch.randn(1, 1, d_model))

        # 5. Fixed-dimensional embedding projection
        self.embedding_proj = nn.Sequential(
            nn.Linear(d_model, embedding_dim),
            nn.LayerNorm(embedding_dim),
            nn.GELU(),
            nn.Dropout(dropout),
        )

        # 6. Classification Head
        self.classifier = nn.Linear(embedding_dim, num_classes)

    def extract_features(self, x: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Extract pooled representation and fixed-dimensional embedding.
        x: [batch_size, seq_len, input_dim]
        returns: (pooled_rep, embedding)
        """
        batch_size, seq_len, _ = x.size()

        # Projection & normalization
        h = self.input_proj(x)
        h = self.input_norm(h)
        h = self.pos_encoder(h)

        # Transformer blocks
        encoded = self.transformer_encoder(h)  # [batch_size, seq_len, d_model]

        # Pooling
        if self.pooling == "last":
            pooled = encoded[:, -1, :]
        elif self.pooling == "attention":
            # Cross-attention pooling using learnable query
            q = self.pool_query.expand(batch_size, -1, -1)
            scores = torch.bmm(q, encoded.transpose(1, 2)) / math.sqrt(self.d_model)
            attn_weights = F.softmax(scores, dim=-1)
            pooled = torch.bmm(attn_weights, encoded).squeeze(1)
        else:  # 'mean'
            pooled = encoded.mean(dim=1)

        embedding = self.embedding_proj(pooled)
        return pooled, embedding

    def forward(self, x: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Forward pass returning (logits, embedding).
        logits: [batch_size, num_classes]
        embedding: [batch_size, embedding_dim]
        """
        _, embedding = self.extract_features(x)
        logits = self.classifier(embedding)
        return logits, embedding

    def get_embedding(self, x: torch.Tensor) -> torch.Tensor:
        """Export fixed-dimensional temporal embedding vector."""
        self.eval()
        with torch.no_grad():
            _, embedding = self.extract_features(x)
        return embedding


class SimpleTemporalBaseline(nn.Module):
    """
    Simpler temporal baseline: 1D Convolutional Neural Network + Gated Recurrent Unit (GRU).
    Used as an architectural ablation comparator against the multi-head self-attention Transformer.
    """

    def __init__(
        self,
        input_dim: int,
        hidden_dim: int = 64,
        embedding_dim: int = 64,
        num_classes: int = 3,
        dropout: float = 0.15,
    ):
        super().__init__()
        self.conv1 = nn.Conv1d(input_dim, hidden_dim, kernel_size=3, padding=1)
        self.conv_norm = nn.BatchNorm1d(hidden_dim)
        self.gru = nn.GRU(hidden_dim, hidden_dim, batch_first=True, num_layers=1)
        self.dropout = nn.Dropout(dropout)
        self.embedding_proj = nn.Linear(hidden_dim, embedding_dim)
        self.classifier = nn.Linear(embedding_dim, num_classes)

    def forward(self, x: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        x: [batch_size, seq_len, input_dim]
        """
        # Conv1d expects [batch_size, channels, seq_len]
        h = x.transpose(1, 2)
        h = F.gelu(self.conv_norm(self.conv1(h)))
        h = h.transpose(1, 2)  # [batch_size, seq_len, hidden_dim]

        _, h_n = self.gru(h)
        pooled = h_n[-1]  # [batch_size, hidden_dim]
        pooled = self.dropout(pooled)

        embedding = F.gelu(self.embedding_proj(pooled))
        logits = self.classifier(embedding)
        return logits, embedding


class StockSequenceDataset(Dataset):
    """
    Chronological sliding-window dataset constructing (sequence, target) pairs
    strictly respecting causal lookback windows without lookahead bias.
    """

    def __init__(
        self,
        sequences: np.ndarray,  # [N, seq_len, num_features]
        labels: np.ndarray,     # [N] in {0, 1, 2}
        sample_weights: Optional[np.ndarray] = None,
    ):
        self.sequences = torch.tensor(sequences, dtype=torch.float32)
        self.labels = torch.tensor(labels, dtype=torch.long)
        if sample_weights is not None:
            self.sample_weights = torch.tensor(sample_weights, dtype=torch.float32)
        else:
            self.sample_weights = torch.ones(len(labels), dtype=torch.float32)

    def __len__(self) -> int:
        return len(self.labels)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        return self.sequences[idx], self.labels[idx], self.sample_weights[idx]


class TemporalTransformerTrainer:
    """
    Supervised trainer for StockTemporalTransformer with early stopping,
    learning rate decay, class weighting, and model evaluation.
    """

    def __init__(
        self,
        model: nn.Module,
        learning_rate: float = 1e-3,
        weight_decay: float = 1e-4,
        batch_size: int = 256,
        max_epochs: int = 15,
        early_stopping_patience: int = 4,
        device: Optional[str] = None,
        **kwargs: Any,
    ):
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.model = model.to(self.device)
        self.batch_size = batch_size
        self.max_epochs = max_epochs
        self.early_stopping_patience = early_stopping_patience
        self.optimizer = torch.optim.AdamW(
            self.model.parameters(), lr=learning_rate, weight_decay=weight_decay
        )
        self.criterion = nn.CrossEntropyLoss(reduction="none")
        self.best_val_loss = float("inf")
        self.best_val_macro_f1 = 0.0
        self.best_state_dict: Optional[Dict[str, Any]] = None
        self.train = self.train_dataset

    def fit(
        self,
        train_loader: DataLoader,
        val_loader: DataLoader,
        epochs: int = 25,
        patience: int = 5,
        verbose: bool = False,
    ) -> Dict[str, Any]:
        """Trains the model with early stopping on validation loss."""
        history: Dict[str, List[float]] = {
            "train_loss": [],
            "val_loss": [],
            "val_accuracy": [],
            "val_macro_f1": [],
        }
        no_improve = 0

        for epoch in range(1, epochs + 1):
            # Training
            self.model.train()
            train_loss_total = 0.0
            total_samples = 0

            for batch_x, batch_y, batch_w in train_loader:
                batch_x = batch_x.to(self.device)
                batch_y = batch_y.to(self.device)
                batch_w = batch_w.to(self.device)

                self.optimizer.zero_grad()
                logits, _ = self.model(batch_x)
                losses = self.criterion(logits, batch_y)
                weighted_loss = (losses * batch_w).mean()

                weighted_loss.backward()
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), max_norm=1.0)
                self.optimizer.step()

                train_loss_total += weighted_loss.item() * batch_x.size(0)
                total_samples += batch_x.size(0)

            avg_train_loss = train_loss_total / max(1, total_samples)

            # Validation
            val_metrics = self.evaluate(val_loader)
            avg_val_loss = val_metrics["loss"]

            history["train_loss"].append(avg_train_loss)
            history["val_loss"].append(avg_val_loss)
            history["val_accuracy"].append(val_metrics["accuracy"])
            history["val_macro_f1"].append(val_metrics["macro_f1"])

            if verbose:
                print(
                    f"Epoch {epoch:02d}/{epochs:02d} | "
                    f"Train Loss: {avg_train_loss:.4f} | "
                    f"Val Loss: {avg_val_loss:.4f} | "
                    f"Val Acc: {val_metrics['accuracy']:.4f} | "
                    f"Val F1: {val_metrics['macro_f1']:.4f}"
                )

            # Early stopping check based on validation loss
            if avg_val_loss < self.best_val_loss - 1e-4:
                self.best_val_loss = avg_val_loss
                self.best_val_macro_f1 = val_metrics["macro_f1"]
                self.best_state_dict = {
                    k: v.cpu().clone() for k, v in self.model.state_dict().items()
                }
                no_improve = 0
            else:
                no_improve += 1
                if no_improve >= patience:
                    if verbose:
                        print(f"Early stopping triggered at epoch {epoch}.")
                    break

        # Restore best model weights
        if self.best_state_dict is not None:
            self.model.load_state_dict(self.best_state_dict)

        return history

    def evaluate(self, data_loader: DataLoader) -> Dict[str, float]:
        """Evaluates model performance returning loss, accuracy, and macro-F1."""
        self.model.eval()
        total_loss = 0.0
        total_samples = 0
        all_preds: List[int] = []
        all_targets: List[int] = []

        with torch.no_grad():
            for batch_x, batch_y, batch_w in data_loader:
                batch_x = batch_x.to(self.device)
                batch_y = batch_y.to(self.device)
                batch_w = batch_w.to(self.device)

                logits, _ = self.model(batch_x)
                losses = self.criterion(logits, batch_y)
                weighted_loss = (losses * batch_w).mean()

                total_loss += weighted_loss.item() * batch_x.size(0)
                total_samples += batch_x.size(0)

                preds = torch.argmax(logits, dim=-1).cpu().numpy()
                all_preds.extend(preds.tolist())
                all_targets.extend(batch_y.cpu().numpy().tolist())

        avg_loss = total_loss / max(1, total_samples)
        y_true = np.array(all_targets)
        y_pred = np.array(all_preds)

        acc = float(np.mean(y_true == y_pred)) if len(y_true) > 0 else 0.0

        # Calculate Macro-F1 across 3 classes
        f1_scores = []
        for c in range(3):
            tp = np.sum((y_pred == c) & (y_true == c))
            fp = np.sum((y_pred == c) & (y_true != c))
            fn = np.sum((y_pred != c) & (y_true == c))
            prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            f1 = (2 * prec * rec) / (prec + rec) if (prec + rec) > 0 else 0.0
            f1_scores.append(f1)
        macro_f1 = float(np.mean(f1_scores))

        return {
            "loss": avg_loss,
            "accuracy": acc,
            "macro_f1": macro_f1,
        }

    def predict_proba(self, x: torch.Tensor) -> np.ndarray:
        """Returns softmax prediction probabilities for input sequences."""
        self.model.eval()
        with torch.no_grad():
            x = x.to(self.device)
            logits, _ = self.model(x)
            probs = F.softmax(logits, dim=-1).cpu().numpy()
        return probs

    def get_embeddings(self, x: torch.Tensor) -> np.ndarray:
        """Returns fixed-dimensional latent temporal embeddings."""
        self.model.eval()
        with torch.no_grad():
            x = x.to(self.device)
            _, embeddings = self.model(x)
        return embeddings.cpu().numpy()

    def train_dataset(
        self,
        train_dataset: StockSequenceDataset,
        val_dataset: StockSequenceDataset,
        batch_size: Optional[int] = None,
        epochs: Optional[int] = None,
        patience: Optional[int] = None,
        verbose: bool = False,
    ) -> Dict[str, Any]:
        """Convenience method accepting StockSequenceDataset objects."""
        bs = batch_size or self.batch_size
        ep = epochs or self.max_epochs
        pat = patience or self.early_stopping_patience
        train_loader = DataLoader(train_dataset, batch_size=bs, shuffle=True)
        val_loader = DataLoader(val_dataset, batch_size=bs, shuffle=False)
        return self.fit(train_loader, val_loader, epochs=ep, patience=pat, verbose=verbose)

    def predict_proba_and_embeddings(
        self,
        dataset: StockSequenceDataset,
        batch_size: int = 512,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Extracts class probabilities and fixed embeddings in mini-batches."""
        loader = DataLoader(dataset, batch_size=batch_size, shuffle=False)
        self.model.eval()
        all_probs: List[np.ndarray] = []
        all_embs: List[np.ndarray] = []

        with torch.no_grad():
            for batch_x, _, _ in loader:
                batch_x = batch_x.to(self.device)
                logits, embs = self.model(batch_x)
                probs = F.softmax(logits, dim=-1).cpu().numpy()
                all_probs.append(probs)
                all_embs.append(embs.cpu().numpy())

        return np.vstack(all_probs), np.vstack(all_embs)
