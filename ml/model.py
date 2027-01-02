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


class FoodGlucoseModel(DriftGlucoseModel):
    # prediction = drift + food effect. No food = exactly no food effect, and more food never lowers the prediction

    def __init__(self, target="change_60"):
        super().__init__(target)
        # the strength model sees the situation, not the amount of food (that is food_size's job)
        self.context = [f for f in self.features if f not in ["carbs_g", "protein_g", "fat_g"]]

    def food_size(self, table):
        # 0 for no food, 1 for about 50 g of carbs. The square root makes each extra gram count a bit less
        return np.sqrt((table["carbs_g"] + 0.25 * table["protein_g"]) / 50)

    def fit(self, table, drift):
        table = table.sort_values("eaten_utc")
        drift = drift.dropna(subset=["trend_30", self.target]).iloc[::3]      # every 15 min is enough
        # same as above: each block of meals gets its drift guess from a model that never saw that block's days
        guess = np.zeros(len(table))
        for block in np.array_split(np.arange(len(table)), 4):
            start = table["eaten_utc"].iloc[block[0]] - pd.Timedelta(hours=4)
            end = table["eaten_utc"].iloc[block[-1]] + pd.Timedelta(hours=4)
            other_days = drift[(drift["time_utc"] < start) | (drift["time_utc"] > end)]
            guess[block] = self.fit_drift(other_days).predict(table[self.drift_features].iloc[block])

        # learn the strength: how much glucose rose per unit of food. Bigger meals count more (weight)
        size = self.food_size(table).to_numpy()
        ate = size > 0
        strength = (table[self.target].to_numpy() - guess)[ate] / size[ate]
        weight = size[ate] ** 2
        self.ridge.set_params(ridge__alpha=30 * weight.mean())
        self.ridge.fit(table[self.context][ate], strength, ridge__sample_weight=weight)
        self.trees.fit(table[self.context][ate], strength, sample_weight=weight)
        self.drift_model = self.fit_drift(drift)

    def predict(self, table):
        strength = (self.ridge.predict(table[self.context]) + self.trees.predict(table[self.context])) / 2
        strength = np.maximum(strength, 0)      # food never lowers glucose
        return self.drift_model.predict(table[self.drift_features]) + self.food_size(table).to_numpy() * strength


class LiveDriftModel:
    # where glucose goes next, judging only by its recent curve (no meal info). Used while tracking a meal

    def __init__(self):
        self.features = ["now", "d5", "d10", "d20", "d30", "hour"]
        self.horizons = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120]
        self.models = {}

    def curve(self, readings, moments):
        # glucose at each moment and its change over the last 5, 10, 20 and 30 min. Never looks past the moment
        readings = readings[["time_utc", "glucose_at_meal"]].sort_values("time_utc")
        def glucose(minutes_ago):
            times = pd.DataFrame({"time_utc": moments - pd.Timedelta(minutes=minutes_ago)})
            found = pd.merge_asof(times, readings, on="time_utc", direction="backward", tolerance=pd.Timedelta(minutes=10))
            return found["glucose_at_meal"].to_numpy(dtype=float)
        now = glucose(0)
        table = pd.DataFrame({"now": now, "d5": now - glucose(5), "d10": now - glucose(10), "d20": now - glucose(20), "d30": now - glucose(30)})
        table["hour"] = moments.tz_convert("America/New_York").hour
        return table

    def fit(self, drift):
        drift = drift.sort_values("time_utc")
        curve = self.curve(drift, pd.DatetimeIndex(drift["time_utc"]))
        readings = drift[["time_utc", "glucose_at_meal"]]
        for minutes in self.horizons:
            later = pd.DataFrame({"time_utc": drift["time_utc"] + pd.Timedelta(minutes=minutes)})
            later = pd.merge_asof(later, readings, on="time_utc", direction="nearest", tolerance=pd.Timedelta(minutes=10))
            change = later["glucose_at_meal"].to_numpy(dtype=float) - curve["now"]
            rows = (change.notna() & curve["d30"].notna()).to_numpy().nonzero()[0][::3]      # every 15 min is enough
            model = HistGradientBoostingRegressor(max_iter=120, learning_rate=0.06, max_leaf_nodes=15, min_samples_leaf=200, random_state=0)
            self.models[minutes] = model.fit(curve[self.features].iloc[rows], change.iloc[rows])

    def predict(self, curve, minutes):
        # change over the next `minutes`, filling in between the 10-minute steps with a straight line
        steps = [0] + self.horizons
        changes = [0] + [self.models[m].predict(curve[self.features])[0] for m in self.horizons]
        return float(np.interp(minutes, steps, changes))
