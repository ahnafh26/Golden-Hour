"""Model averaging wrapper kept in its own module so saved models unpickle anywhere."""
import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

EPS = 1e-4


class Ensemble:
    """Average of random forest and gradient boosting probabilities (sklearn-style predict_proba)."""

    def __init__(self, models):
        self.models = models

    def fit(self, X, y):
        for m in self.models:
            m.fit(X, y)
        return self

    def predict_proba(self, X):
        return np.mean([m.predict_proba(X) for m in self.models], axis=0)


class Calibrated:
    """A model plus a probability calibrator fitted on out-of-fold predictions (see model/evaluate.py).

    predict_proba returns calibrated probabilities, so code that loads a saved model doesn't need to know.
    """

    def __init__(self, model, calibrator):
        self.model, self.calibrator = model, calibrator

    def predict_proba(self, X):
        p = self.calibrator.predict(self.model.predict_proba(X)[:, 1])
        return np.column_stack([1 - p, p])

    def predict_raw(self, X):
        return self.model.predict_proba(X)[:, 1]


class Calibrator:
    def __init__(self, kind: str):
        self.kind = kind

    def fit(self, p, y):
        if self.kind == "isotonic":
            self.m = IsotonicRegression(out_of_bounds="clip", y_min=EPS, y_max=1 - EPS).fit(p, y)
        else:
            self.m = LogisticRegression(alpha=1e-6).fit(_logit(p)[:, None], y)   # ~unregularised Platt
        return self

    def predict(self, p):
        if self.kind == "isotonic":
            return self.m.predict(p)
        return self.m.predict_proba(_logit(p)[:, None])[:, 1]


def _logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))
