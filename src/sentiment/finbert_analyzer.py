"""
PSXpert - FinBERT Financial Transformer Sentiment Analyzer (Issue #10).
Supports loading either pretrained `ProsusAI/finbert` or a locally fine-tuned
PSXpert checkpoint (`models/finbert_psx_best/`), with Target-Specific (Aspect-Based)
sentiment formatting `[TARGET: SYMBOL (Company Name)] <entity context>`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

MODEL_NAME = "ProsusAI/finbert"
LOCAL_FINETUNED_DIR = Path(__file__).resolve().parent.parent.parent / "models" / "finbert_psx_best"
LABELS = ["positive", "negative", "neutral"]


def resolve_default_finbert_model() -> str:
    """Prefers the locally fine-tuned PSX FinBERT checkpoint when available."""
    if (LOCAL_FINETUNED_DIR / "config.json").exists():
        return str(LOCAL_FINETUNED_DIR)
    return MODEL_NAME


def _load_saved_temperature(model_path: str) -> float:
    cal_file = Path(model_path) / "calibration_report.json"
    if cal_file.exists():
        try:
            data = json.loads(cal_file.read_text(encoding="utf-8"))
            temp = float(data.get("selected_temperature", 1.0))
            if 0.05 <= temp <= 20.0:
                return temp
        except Exception:
            pass
    return 1.0


def format_target_sentiment_input(
    symbol: str,
    context_text: str,
    company_name: Optional[str] = None,
) -> str:
    """Formats entity-conditioned text for Target-Specific Financial Sentiment (Issue #10)."""
    sym = (symbol or "").strip().upper()
    ctx = (context_text or "").strip()
    if company_name and company_name.upper() != sym:
        return f"[TARGET: {sym} ({company_name.strip()})] {ctx}"
    return f"[TARGET: {sym}] {ctx}"


class FinBERTAnalyzer:
    """
    Financial BERT Sentiment Classifier.
    Computes both overall article sentiment and target-conditioned sentiment
    for individual company symbols.
    """

    def __init__(
        self,
        model_name_or_path: Optional[str] = None,
        device: Optional[str] = None,
        temperature: Optional[float] = None,
    ) -> None:
        resolved_path = model_name_or_path or resolve_default_finbert_model()
        self.model_name = resolved_path
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        resolved_temp = _load_saved_temperature(resolved_path) if temperature is None else float(temperature)
        self.temperature = max(0.05, resolved_temp)
        self.tokenizer = AutoTokenizer.from_pretrained(resolved_path)
        self.model = AutoModelForSequenceClassification.from_pretrained(resolved_path).to(self.device)
        self.model.eval()
        self._id2label = self._resolve_label_order()

    def _resolve_label_order(self) -> Dict[int, str]:
        cfg_map = getattr(self.model.config, "id2label", None) or {}
        resolved: Dict[int, str] = {}
        for idx in range(3):
            raw = str(cfg_map.get(idx, LABELS[idx])).upper()
            if "POS" in raw:
                resolved[idx] = "POSITIVE"
            elif "NEG" in raw:
                resolved[idx] = "NEGATIVE"
            elif "NEU" in raw:
                resolved[idx] = "NEUTRAL"
            else:
                resolved[idx] = LABELS[idx].upper()
        return resolved

    def _probs_to_record(self, probs: List[float]) -> Dict[str, Any]:
        scores = {"POSITIVE": 0.0, "NEGATIVE": 0.0, "NEUTRAL": 0.0}
        for idx, p in enumerate(probs):
            scores[self._id2label.get(idx, "NEUTRAL")] = float(p)

        compound = scores["POSITIVE"] - scores["NEGATIVE"]
        best_label = max(scores.items(), key=lambda kv: kv[1])[0]
        return {
            "sentiment_label": best_label,
            "sentiment_score": round(compound, 4),
            "confidence": round(scores[best_label], 4),
            "positive_score": round(scores["POSITIVE"], 4),
            "negative_score": round(scores["NEGATIVE"], 4),
            "neutral_score": round(scores["NEUTRAL"], 4),
            "model_name": self.model_name,
        }

    def analyze_text(self, text: str) -> Dict[str, Any]:
        """Classifies a single text string with FinBERT."""
        if not text or not text.strip():
            return {
                "sentiment_label": "NEUTRAL",
                "sentiment_score": 0.0,
                "confidence": 0.5,
                "positive_score": 0.0,
                "negative_score": 0.0,
                "neutral_score": 1.0,
                "model_name": self.model_name,
            }

        inputs = self.tokenizer(
            text,
            truncation=True,
            max_length=512,
            padding=True,
            return_tensors="pt",
        ).to(self.device)

        with torch.no_grad():
            outputs = self.model(**inputs)
            probs = torch.nn.functional.softmax(outputs.logits / self.temperature, dim=-1)[0].cpu().tolist()

        return self._probs_to_record(probs)

    def analyze_batch(self, texts: List[str], batch_size: int = 16) -> List[Dict[str, Any]]:
        """Fast batch inference for multiple texts."""
        results: List[Dict[str, Any]] = []
        for i in range(0, len(texts), batch_size):
            chunk = [t if (t and t.strip()) else "neutral" for t in texts[i : i + batch_size]]
            inputs = self.tokenizer(
                chunk,
                truncation=True,
                max_length=512,
                padding=True,
                return_tensors="pt",
            ).to(self.device)

            with torch.no_grad():
                outputs = self.model(**inputs)
                probs_batch = torch.nn.functional.softmax(outputs.logits / self.temperature, dim=-1).cpu().tolist()

            for probs in probs_batch:
                results.append(self._probs_to_record(probs))
        return results

    def analyze_article_with_targets(
        self,
        full_text: str,
        entity_contexts: Dict[str, str],
        company_names: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Computes overall article sentiment AND target-conditioned aspect sentiment
        per mentioned company symbol (Issue #10).
        """
        overall = self.analyze_text(full_text)
        target_sentiments: Dict[str, Dict[str, Any]] = {}

        if entity_contexts:
            syms = list(entity_contexts.keys())
            formatted = [
                format_target_sentiment_input(
                    sym,
                    entity_contexts[sym],
                    (company_names or {}).get(sym),
                )
                for sym in syms
            ]
            preds = self.analyze_batch(formatted)
            for sym, pred in zip(syms, preds):
                target_sentiments[sym] = {
                    **pred,
                    "context_used": entity_contexts[sym][:240],
                }

        return {
            "overall": overall,
            "targets": target_sentiments,
        }
