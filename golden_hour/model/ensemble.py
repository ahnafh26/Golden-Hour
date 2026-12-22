"""Model averaging wrapper kept in its own module so saved models unpickle anywhere."""
import numpy as np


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
