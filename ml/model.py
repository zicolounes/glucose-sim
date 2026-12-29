from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import Ridge

class GlucoseModel:

    def __init__(self, target="change_60"):
        self.target = target
        self.features = ["carbs_g", "protein_g", "fat_g", "trend_30", "workout_after", "mins_since_workout", "glucose_at_meal", "hour","mins_since_last_meal" ]
        self.model = make_pipeline(StandardScaler(), Ridge(alpha=10))

    def fit(self,table):
        self.model.fit(table[self.features], table[self.target])

    def predict(self,table):
        return self.model.predict(table[self.features])
