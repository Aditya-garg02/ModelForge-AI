import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.feature_selection import RFE, SelectKBest, f_classif, f_regression, mutual_info_classif, mutual_info_regression
from sklearn.impute import KNNImputer, SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MinMaxScaler, OneHotEncoder, OrdinalEncoder, RobustScaler, StandardScaler

from .data import numeric_columns


class TrainingSMOTE(BaseEstimator):
    """Resample only the current fit partition, using neighbors that exist in that partition."""

    def __init__(self, seed):
        self.seed = seed

    def fit_resample(self, matrix, y):
        from imblearn.over_sampling import SMOTE

        _, counts = np.unique(y, return_counts=True)
        if len(counts) < 2 or counts.min() < 2:
            raise ValueError("SMOTE needs at least two observations per class in every training fold.")
        if len(counts) * counts.max() > min(20_000, len(y) * 3):
            raise ValueError("SMOTE would exceed the resampling budget. Use class weights or reduce class imbalance.")
        sampler = SMOTE(k_neighbors=min(5, int(counts.min()) - 1), random_state=self.seed)
        return sampler.fit_resample(matrix, y)


class FeatureRecipes(BaseEstimator, TransformerMixin):
    def __init__(self, drop=(), logged=(), pairs=()):
        self.drop = drop
        self.logged = logged
        self.pairs = pairs

    def fit(self, frame, y=None):
        return self

    def transform(self, frame):
        output = frame.copy()
        for left, right in self.pairs:
            output[f"{left} × {right}"] = output[left] * output[right]
        for name in self.logged:
            values = output[name]
            output[name] = np.sign(values) * np.log1p(np.abs(values))
        return output.drop(columns=list(self.drop))


class QuantileClipper(BaseEstimator, TransformerMixin):
    def fit(self, matrix, y=None):
        self.bounds_ = np.quantile(matrix, [0.01, 0.99], axis=0)
        return self

    def transform(self, matrix):
        return np.clip(matrix, *self.bounds_)


class AdaptiveSelector(BaseEstimator, TransformerMixin):
    def __init__(self, selection, k, task, seed):
        self.selection = selection
        self.k = k
        self.task = task
        self.seed = seed

    def fit(self, matrix, y=None):
        count = min(self.k, matrix.shape[1])
        classification = self.task == "classification"
        if self.selection == "pca":
            self.selector_ = PCA(n_components=min(count, len(matrix)), random_state=self.seed)
        elif self.selection == "rfe":
            model = LogisticRegression(max_iter=400) if classification else Ridge()
            self.selector_ = RFE(model, n_features_to_select=count, step=0.2)
        elif self.selection == "kbest":
            self.selector_ = SelectKBest(f_classif if classification else f_regression, k=count)
        elif self.selection == "mutual_information":
            score = mutual_info_classif if classification else mutual_info_regression
            scores = score(matrix, y, random_state=self.seed, n_neighbors=2)
            self.columns_ = np.sort(np.argsort(-scores, kind="stable")[:count])
        else:
            with np.errstate(invalid="ignore", divide="ignore"):
                correlations = np.atleast_2d(np.corrcoef(matrix, rowvar=False))
            kept = []
            for column in range(matrix.shape[1]):
                if all(abs(correlations[column, other]) < 0.95 or np.isnan(correlations[column, other])
                       for other in kept):
                    kept.append(column)
            self.columns_ = kept
        if hasattr(self, "selector_"):
            self.selector_.fit(matrix, y)
        return self

    def transform(self, matrix):
        return self.selector_.transform(matrix) if hasattr(self, "selector_") else matrix[:, self.columns_]


def pipeline_for(frame, config, model=None):
    numbers = set(numeric_columns(frame))
    used = set(frame.columns)
    if not set(config.drop_columns) < used:
        if config.drop_columns:
            raise ValueError("Drop only input columns and keep at least one feature.")
    if not set(config.log_columns) <= numbers - set(config.drop_columns):
        raise ValueError("Log transformations require retained numeric features.")
    if any(left not in numbers or right not in numbers or left == right for left, right in config.interaction_pairs):
        raise ValueError("Interactions require two distinct numeric input features.")
    names = [f"{left} × {right}" for left, right in config.interaction_pairs]
    if len(set(names)) != len(names) or set(names) & used:
        raise ValueError("Feature interactions must have distinct output names.")
    recipes = FeatureRecipes(config.drop_columns, config.log_columns, config.interaction_pairs)
    engineered = recipes.transform(frame.iloc[:0])
    numeric = numeric_columns(engineered)
    nominal = [name for name in engineered if name not in numeric]
    if config.smote and (config.task != "classification" or nominal):
        raise ValueError("SMOTE requires classification with numeric features. Drop categorical features or disable SMOTE.")
    nominal_count = sum(min(32, frame[name].nunique()) for name in nominal)
    if len(numeric) + nominal_count > 640 and config.encoding == "onehot":
        raise ValueError("Use ordinal encoding or remove high-cardinality columns before training.")
    imputer = (KNNImputer(n_neighbors=3, keep_empty_features=True) if config.impute == "knn"
               else SimpleImputer(strategy=config.impute, keep_empty_features=True))
    num_steps = [("impute", imputer)]
    if config.outliers == "clip":
        num_steps.append(("clip", QuantileClipper()))
    scalers = {"standard": StandardScaler, "minmax": MinMaxScaler, "robust": RobustScaler}
    if config.scaler in scalers:
        num_steps.append(("scale", scalers[config.scaler]()))
    encoder = (OneHotEncoder(handle_unknown="infrequent_if_exist", max_categories=32, sparse_output=False)
               if config.encoding == "onehot" else OrdinalEncoder(
                   handle_unknown="use_encoded_value", unknown_value=-1, max_categories=32))
    category_steps = Pipeline([("impute", SimpleImputer(strategy="most_frequent", keep_empty_features=True)),
                               ("encode", encoder)])
    columns = ColumnTransformer([("numeric", Pipeline(num_steps), numeric), ("category", category_steps, nominal)])
    steps = [("features", recipes), ("columns", columns)]
    if config.selector != "none":
        if config.selector in {"rfe", "kbest", "mutual_information"} and config.task not in {"classification", "regression"}:
            raise ValueError("This feature selector requires a supervised task.")
        steps.append(("select", AdaptiveSelector(config.selector, config.select_k, config.task, config.seed)))
    if model is not None:
        if config.smote:
            from imblearn.pipeline import Pipeline as ResamplingPipeline

            return ResamplingPipeline([*steps, ("smote", TrainingSMOTE(config.seed)), ("model", model)])
        steps.append(("model", model))
    return Pipeline(steps)


def standardize_frame(frame, schema):
    frame = frame.copy()
    for name, kind in schema.items():
        if kind == "number":
            frame[name] = frame[name].astype(float)
        else:
            frame[name] = frame[name].map(lambda value: str(value) if pd.notna(value) else np.nan)
    return frame
