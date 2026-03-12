"""
ML-based signal validator for Telegram Bot AutoTrade.

Trains a RandomForestClassifier on historical signal feature vectors
and returns a probability score (0–1) indicating signal quality.
"""

import logging
from typing import Any, Dict, List, Optional

import numpy as np

logger = logging.getLogger(__name__)

try:
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.preprocessing import LabelEncoder

    _SKLEARN_AVAILABLE = True
except ImportError:  # pragma: no cover
    _SKLEARN_AVAILABLE = False


_FEATURE_KEYS = [
    "entry_price",
    "stop_loss",
    "target",
    "confidence",
    "action_encoded",
    "option_type_encoded",
    "risk_reward",
]


class MLValidator:
    """
    Wraps a scikit-learn RandomForestClassifier to score trading signals.

    The classifier is trained with labelled feature vectors where the label
    is ``1`` (good trade) or ``0`` (bad trade).  Once trained, it outputs
    a probability that a new signal belongs to class ``1``.
    """

    def __init__(
        self,
        n_estimators: int = 100,
        max_depth: Optional[int] = 5,
        random_state: int = 42,
    ) -> None:
        if not _SKLEARN_AVAILABLE:
            raise ImportError("scikit-learn is required for MLValidator.")

        self._clf = RandomForestClassifier(
            n_estimators=n_estimators,
            max_depth=max_depth,
            random_state=random_state,
        )
        self._action_encoder = LabelEncoder()
        self._option_encoder = LabelEncoder()
        self._trained = False

        # Fit encoders with known categories so they work without training
        self._action_encoder.fit(["BUY", "SELL", "UNKNOWN"])
        self._option_encoder.fit(["CE", "PE", "CALL", "PUT", "EQ", "UNKNOWN"])

    # ------------------------------------------------------------------
    # Feature extraction
    # ------------------------------------------------------------------
    def _extract_features(self, signal: Dict[str, Any]) -> List[float]:
        """
        Convert a signal dictionary into a fixed-length numeric feature vector.

        Args:
            signal: Parsed signal dictionary.

        Returns:
            List of floats representing the feature vector.
        """
        entry = float(signal.get("entry_price", 0) or 0)
        sl = float(signal.get("stop_loss", 0) or 0)

        raw_targets = signal.get("targets") or []
        target = float(raw_targets[0]) if raw_targets else 0.0

        confidence = float(signal.get("confidence", 0) or 0)

        action_str = str(signal.get("action", "UNKNOWN")).upper()
        try:
            action_enc = float(self._action_encoder.transform([action_str])[0])
        except ValueError:
            action_enc = float(self._action_encoder.transform(["UNKNOWN"])[0])

        opt_str = str(signal.get("option_type", "UNKNOWN")).upper()
        try:
            opt_enc = float(self._option_encoder.transform([opt_str])[0])
        except ValueError:
            opt_enc = float(self._option_encoder.transform(["UNKNOWN"])[0])

        # Risk-reward ratio (0 if not calculable)
        if entry > 0 and sl > 0 and abs(entry - sl) > 0 and target > 0:
            risk_reward = abs(target - entry) / abs(entry - sl)
        else:
            risk_reward = 0.0

        return [entry, sl, target, confidence, action_enc, opt_enc, risk_reward]

    # ------------------------------------------------------------------
    # Training
    # ------------------------------------------------------------------
    def train(self, features: List[Dict[str, Any]], labels: List[int]) -> None:
        """
        Train the classifier on a set of labelled signal examples.

        Args:
            features: List of signal dictionaries used as training samples.
            labels: List of integer labels (``1`` = good, ``0`` = bad),
                same length as *features*.

        Raises:
            ValueError: If *features* and *labels* have different lengths,
                or if fewer than 2 samples are provided.
        """
        if len(features) != len(labels):
            raise ValueError("features and labels must have the same length.")
        if len(features) < 2:
            raise ValueError("At least 2 training samples are required.")

        X = np.array([self._extract_features(s) for s in features], dtype=float)
        y = np.array(labels, dtype=int)
        self._clf.fit(X, y)
        self._trained = True
        logger.info("MLValidator trained on %d samples.", len(features))

    # ------------------------------------------------------------------
    # Prediction
    # ------------------------------------------------------------------
    def predict(self, signal: Dict[str, Any]) -> float:
        """
        Predict the probability that *signal* is a good trade.

        If the model has not been trained, falls back to the raw
        ``confidence`` field of the signal (or 0.5 if absent).

        Args:
            signal: Parsed signal dictionary.

        Returns:
            Probability score in ``[0.0, 1.0]``.
        """
        if not self._trained:
            logger.warning("MLValidator not trained; falling back to signal confidence.")
            return float(signal.get("confidence", 0.5) or 0.5)

        features = np.array([self._extract_features(signal)], dtype=float)
        proba = self._clf.predict_proba(features)
        # Index of class 1 (good trade)
        classes = list(self._clf.classes_)
        if 1 not in classes:
            logger.warning(
                "MLValidator: class 1 (good trade) not in training data — "
                "model was trained without any positive examples."
            )
            return 0.0
        idx = classes.index(1)
        return float(proba[0][idx])

    @property
    def is_trained(self) -> bool:
        """Return ``True`` if the model has been fitted."""
        return self._trained
