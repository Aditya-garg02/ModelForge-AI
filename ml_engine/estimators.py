from sklearn.cluster import DBSCAN, AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import (
    AdaBoostClassifier, ExtraTreesClassifier, ExtraTreesRegressor, GradientBoostingClassifier,
    GradientBoostingRegressor, HistGradientBoostingClassifier, IsolationForest,
    RandomForestClassifier, RandomForestRegressor, VotingClassifier, VotingRegressor,
)
from sklearn.linear_model import ElasticNet, Lasso, LinearRegression, LogisticRegression, Ridge
from sklearn.manifold import TSNE
from sklearn.mixture import GaussianMixture
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor, LocalOutlierFactor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures
from sklearn.svm import SVC, SVR, OneClassSVM
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
from importlib.util import find_spec

from .boosting import optional_algorithms


def voting_classifier(n_jobs=1):
    return VotingClassifier(estimators=[("linear", LogisticRegression(max_iter=400)),
        ("forest", RandomForestClassifier(n_estimators=20, max_depth=6, random_state=42, n_jobs=1)),
        ("extra", ExtraTreesClassifier(n_estimators=20, max_depth=6, random_state=42, n_jobs=1))], voting="soft", n_jobs=1)


def voting_regressor(n_jobs=1):
    return VotingRegressor(estimators=[("linear", Ridge()),
        ("forest", RandomForestRegressor(n_estimators=20, max_depth=6, random_state=42, n_jobs=1)),
        ("extra", ExtraTreesRegressor(n_estimators=20, max_depth=6, random_state=42, n_jobs=1))], n_jobs=1)

# Numeric triplets are minimum, maximum, default. Lists are categorical choices.
ALGORITHMS = {
    "classification": {
        "voting": ("Soft Voting Ensemble", voting_classifier, {}),
        "logistic": ("Logistic Regression", LogisticRegression, {"C": (0.001, 100, 1.0)}),
        "knn": ("K-Nearest Neighbors", KNeighborsClassifier, {"n_neighbors": (1, 15, 5)}),
        "tree": ("Decision Tree", DecisionTreeClassifier, {"max_depth": (1, 18, 6)}),
        "random_forest": ("Random Forest", RandomForestClassifier,
                          {"n_estimators": (10, 100, 40), "max_depth": (1, 20, 8)}),
        "extra_trees": ("Extra Trees", ExtraTreesClassifier,
                        {"n_estimators": (10, 100, 40), "max_depth": (1, 20, 8)}),
        "hist_gradient_boosting": ("Histogram Gradient Boosting", HistGradientBoostingClassifier,
                                   {"max_iter": (10, 100, 40), "max_leaf_nodes": (5, 31, 15)}),
        "svm": ("Support Vector Machine", SVC, {"C": (0.001, 100, 1.0), "kernel": ["rbf", "linear"]}),
        "naive_bayes": ("Gaussian Naive Bayes", GaussianNB, {}),
        "gradient_boosting": ("Gradient Boosting", GradientBoostingClassifier, {"n_estimators": (10, 100, 40)}),
        "adaboost": ("AdaBoost", AdaBoostClassifier, {"n_estimators": (10, 100, 40)}),
    },
    "regression": {
        "voting": ("Voting Ensemble Regressor", voting_regressor, {}),
        "linear": ("Linear Regression", LinearRegression, {}),
        "polynomial": ("Polynomial Regression", LinearRegression, {"degree": (2, 3, 2)}),
        "ridge": ("Ridge Regression", Ridge, {"alpha": (0.001, 100, 1.0)}),
        "lasso": ("Lasso Regression", Lasso, {"alpha": (0.001, 100, 1.0)}),
        "elastic_net": ("Elastic Net", ElasticNet, {"alpha": (0.001, 100, 1.0), "l1_ratio": (0, 1, 0.5)}),
        "tree": ("Decision Tree Regressor", DecisionTreeRegressor, {"max_depth": (1, 18, 6)}),
        "random_forest": ("Random Forest Regressor", RandomForestRegressor,
                          {"n_estimators": (10, 100, 40), "max_depth": (1, 20, 8)}),
        "extra_trees": ("Extra Trees Regressor", ExtraTreesRegressor,
                        {"n_estimators": (10, 100, 40), "max_depth": (1, 20, 8)}),
        "knn": ("K-Neighbors Regressor", KNeighborsRegressor, {"n_neighbors": (1, 15, 5)}),
        "svr": ("Support Vector Regression", SVR, {"C": (0.001, 100, 1.0), "kernel": ["rbf", "linear"]}),
        "gradient_boosting": ("Gradient Boosting Regressor", GradientBoostingRegressor,
                              {"n_estimators": (10, 100, 40)}),
    },
    "clustering": {
        "kmeans": ("K-Means", KMeans, {"n_clusters": (2, 12, 3)}),
        "dbscan": ("DBSCAN", DBSCAN, {"eps": (0.05, 10, 0.5), "min_samples": (2, 30, 5)}),
        "agglomerative": ("Agglomerative Clustering", AgglomerativeClustering, {"n_clusters": (2, 12, 3)}),
        "gaussian_mixture": ("Gaussian Mixture", GaussianMixture, {"n_components": (2, 12, 3)}),
    },
    "anomaly": {
        "isolation_forest": ("Isolation Forest", IsolationForest,
                             {"n_estimators": (10, 100, 40), "contamination": (0.01, 0.5, 0.1)}),
        "lof": ("Local Outlier Factor", LocalOutlierFactor, {"n_neighbors": (2, 35, 15)}),
        "one_class_svm": ("One-Class SVM", OneClassSVM, {"nu": (0.01, 0.8, 0.1)}),
    },
    "reduction": {
        "pca": ("Principal Component Analysis", PCA, {"n_components": (2, 5, 2)}),
        "tsne": ("t-SNE", TSNE, {"perplexity": (2, 40, 15)}),
    },
}

CLASS_WEIGHTS = {"logistic", "tree", "random_forest", "extra_trees", "hist_gradient_boosting", "svm"}
TRANSDUCTIVE = {"dbscan", "agglomerative", "tsne"}


def umap_reducer(**params):
    # Keep the optional Numba import and compilation off API/worker startup.
    from umap import UMAP

    return UMAP(compatibility_layout=True, **params)


if find_spec("umap"):
    ALGORITHMS["reduction"]["umap"] = ("UMAP", umap_reducer, {"n_components": (2, 5, 2), "n_neighbors": (2, 50, 15)})
for task_name, estimators in optional_algorithms().items():
    ALGORITHMS[task_name].update(estimators)

METRICS = {
    "classification": ["f1_macro", "accuracy", "balanced_accuracy", "precision", "recall", "f1_weighted", "roc_auc"],
    "regression": ["r2", "rmse", "mae", "mse"],
    "clustering": ["silhouette"],
    "anomaly": [],
    "reduction": [],
}


def catalog():
    return {
        task: [{"id": code, "name": name, "params": spec,
                "class_weight": task == "classification" and code in CLASS_WEIGHTS}
               for code, (name, _, spec) in specs.items()]
        for task, specs in ALGORITHMS.items()
    }


def candidates(config):
    if config.algorithm:
        if config.algorithm not in ALGORITHMS[config.task]:
            raise ValueError("Select an algorithm available for this task.")
        return [config.algorithm]
    if config.mode == "manual":
        raise ValueError("Select a training algorithm.")
    pools = {
        "classification": ["logistic", "tree", "random_forest", "naive_bayes", "gradient_boosting"],
        "regression": ["ridge", "linear", "random_forest", "tree", "gradient_boosting"],
    }
    if config.task not in pools:
        raise ValueError("Automated model selection requires a labelled dataset.")
    if config.mode == "quick":
        return pools[config.task][:3]
    if config.mode == "advanced":
        return pools[config.task][:3] + [code for code in ("xgboost", "lightgbm") if code in ALGORITHMS[config.task]]
    return pools[config.task]


def checked_params(task, algorithm, overrides):
    _, _, spec = ALGORITHMS[task][algorithm]
    if not overrides.keys() <= spec.keys():
        raise ValueError("A parameter is unsupported by the selected estimator.")
    result = {}
    for key, rules in spec.items():
        default = rules[-1] if isinstance(rules, tuple) else rules[0]
        value = overrides.get(key, default)
        if isinstance(rules, tuple):
            low, high, _ = rules
            kind = (int,) if type(default) is int else (int, float)
            if type(value) not in kind or not low <= value <= high:
                raise ValueError(f"{key} must be a {kind[0].__name__} from {low} to {high}.")
        elif value not in rules:
            raise ValueError(f"{key} must be one of {', '.join(rules)}.")
        result[key] = value
    return result


def build(config, code, overrides):
    params = checked_params(config.task, code, overrides)
    _, factory, _ = ALGORITHMS[config.task][code]
    if code == "polynomial":
        return make_pipeline(PolynomialFeatures(degree=params["degree"], include_bias=False), LinearRegression())
    supported = factory().get_params()
    if "random_state" in supported:
        params["random_state"] = config.seed
    if "n_jobs" in supported and code not in {"logistic", "lightgbm"} and not (
        code == "xgboost" and config.task == "regression"
    ):
        params["n_jobs"] = 1
    if config.class_weight and config.task == "classification" and code in CLASS_WEIGHTS:
        params["class_weight"] = "balanced"
    if code == "logistic":
        params["max_iter"] = 500
    if code == "svm":
        params.update(probability=True, cache_size=32, max_iter=3000)
    if code == "lof":
        params["novelty"] = True
    if code == "tsne":
        params["max_iter"] = 500
    if code == "kmeans":
        params["n_init"] = 8
    return factory(**params)
