from importlib.util import find_spec

from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.preprocessing import LabelEncoder


class XGBoostLabels(ClassifierMixin, BaseEstimator):
    def __init__(self, n_estimators=40, max_depth=4, random_state=42, n_jobs=1):
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.random_state = random_state
        self.n_jobs = n_jobs

    def fit(self, matrix, y):
        from xgboost import XGBClassifier

        self.encoder_ = LabelEncoder().fit(y)
        self.classes_ = self.encoder_.classes_
        self.estimator_ = XGBClassifier(tree_method="hist", **self.get_params())
        self.estimator_.fit(matrix, self.encoder_.transform(y))
        return self

    def predict(self, matrix):
        return self.encoder_.inverse_transform(self.estimator_.predict(matrix))

    def predict_proba(self, matrix):
        return self.estimator_.predict_proba(matrix)


def xgb_regressor(**params):
    from xgboost import XGBRegressor

    return XGBRegressor(tree_method="hist", random_state=params.pop("random_state", 42), n_jobs=1, **params)


def lightgbm_classifier(**params):
    from lightgbm import LGBMClassifier

    return LGBMClassifier(random_state=params.pop("random_state", 42), n_jobs=1, verbosity=-1, **params)


def lightgbm_regressor(**params):
    from lightgbm import LGBMRegressor

    return LGBMRegressor(random_state=params.pop("random_state", 42), n_jobs=1, verbosity=-1, **params)


def optional_algorithms():
    result = {"classification": {}, "regression": {}}
    if find_spec("xgboost"):
        search = {"n_estimators": (10, 100, 40), "max_depth": (1, 8, 4)}
        result["classification"]["xgboost"] = ("XGBoost", XGBoostLabels, search)
        result["regression"]["xgboost"] = ("XGBoost Regressor", xgb_regressor, search)
    if find_spec("lightgbm"):
        search = {"n_estimators": (10, 100, 40), "max_depth": (1, 8, 4)}
        result["classification"]["lightgbm"] = ("LightGBM", lightgbm_classifier, search)
        result["regression"]["lightgbm"] = ("LightGBM Regressor", lightgbm_regressor, search)
    return result
