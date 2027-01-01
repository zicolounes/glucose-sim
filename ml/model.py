import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import Ridge
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor

class GlucoseModel:

    def __init__(self, target="change_60"):
        self.target = target
        self.features = ["carbs_g", "protein_g", "fat_g", "trend_30", "workout_after", "mins_since_workout", "glucose_at_meal", "hour","mins_since_last_meal" ]
        self.model = make_pipeline(StandardScaler(), Ridge(alpha=10))

    def fit(self,table):
        self.model.fit(table[self.features], table[self.target])

    def predict(self,table):
        return self.model.predict(table[self.features])


class DriftGlucoseModel:
    # prediction = drift (where glucose usually goes from here) + meal correction (what drift missed)

    def __init__(self, target="change_60"):
        self.target = target
        self.features = GlucoseModel().features
        self.drift_features = ["glucose_at_meal", "trend_30", "hour"]
        self.ridge = make_pipeline(StandardScaler(), Ridge(alpha=30))
        self.trees = ExtraTreesRegressor(300, min_samples_leaf=5, max_features=0.5, random_state=0)

    def fit_drift(self, drift):
        model = HistGradientBoostingRegressor(max_iter=120, learning_rate=0.06, max_leaf_nodes=15, min_samples_leaf=200, random_state=0)
        return model.fit(drift[self.drift_features], drift[self.target])

    def fit(self, table, drift):
        table = table.sort_values("eaten_utc")
        drift = drift.dropna(subset=["trend_30", self.target]).iloc[::3]      # every 15 min is enough
        # each block of meals gets its drift guess from a model that never saw that block's days
        guess = np.zeros(len(table))
        for block in np.array_split(np.arange(len(table)), 4):
            start = table["eaten_utc"].iloc[block[0]] - pd.Timedelta(hours=4)
            end = table["eaten_utc"].iloc[block[-1]] + pd.Timedelta(hours=4)
            other_days = drift[(drift["time_utc"] < start) | (drift["time_utc"] > end)]
            guess[block] = self.fit_drift(other_days).predict(table[self.drift_features].iloc[block])

        missed = table[self.target] - guess
        self.ridge.fit(table[self.features], missed)
        self.trees.fit(table[self.features], missed)
        self.drift_model = self.fit_drift(drift)

    def predict(self, table):
        correction = (self.ridge.predict(table[self.features]) + self.trees.predict(table[self.features])) / 2
        return self.drift_model.predict(table[self.drift_features]) + correction
