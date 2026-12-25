from collections.abc import Callable
from time import monotonic

import numpy as np
from sklearn import config_context
from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator
from sklearn.inspection import permutation_importance
from sklearn.metrics import get_scorer
from sklearn.model_selection import GridSearchCV, RandomizedSearchCV, StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

from .data import clean, numeric_columns
from .estimators import ALGORITHMS, METRICS, TRANSDUCTIVE, build, candidates, checked_params
from .evaluation import supervised, unsupervised
from .preprocessing import pipeline_for, standardize_frame

LOWER_IS_BETTER = {"rmse", "mae", "mse"}
SCORERS = {
    "precision": "precision_macro", "recall": "recall_macro", "roc_auc": "roc_auc_ovr",
    "rmse": "neg_root_mean_squared_error", "mse": "neg_mean_squared_error", "mae": "neg_mean_absolute_error",
}


class Cancelled(Exception):
    pass


class TrainingBudgetExceeded(RuntimeError):
    pass


def metric_value(metrics, metric):
    value = metrics.get(metric)
    if value is None:
        raise ValueError(f"{metric} is unavailable for this split. Select another metric or check the labels.")
    return -value if metric in LOWER_IS_BETTER else value


def sample_learning_curve(learner, features, labels, validation_x, validation_y, scorer, seed):
    from sklearn.base import clone

    stratify = labels if hasattr(learner[-1], "predict_proba") else None
    curve = []
    for ratio in (.4, .7, 1.0):
        try:
            if ratio < 1:
                subset_x, _, subset_y, _ = train_test_split(
                    features, labels, train_size=ratio, random_state=seed, stratify=stratify
                )
                fitted = clone(learner).fit(subset_x, subset_y)
            else:
                subset_x, subset_y, fitted = features, labels, learner
            curve.append({"rows": len(subset_x), "train": scorer(fitted, subset_x, subset_y),
                          "validation": scorer(fitted, validation_x, validation_y)})
        except ValueError:
            # A reduced subset can be too small for an estimator or a particular scoring metric.
            continue
    return curve


def get_search_space(config, code):
    if config.search_space:
        for key, options in config.search_space.items():
            for option in options:
                checked_params(config.task, code, {key: option})
        return config.search_space
    space = {}
    for key, rules in ALGORITHMS[config.task][code][2].items():
        if isinstance(rules, tuple):
            low, high, default = rules
            if isinstance(default, int):
                values = [max(low, default // 2), default, min(high, default * 2)]
            else:
                values = [max(low, default / 2), default, min(high, default * 2)]
            space[key] = list(dict.fromkeys(values))
        else:
            space[key] = rules
    return space


def optimize(config, code, base, frame, labels, cv, scorer, deadline, checkpoint):
    space = get_search_space(config, code)
    if not space:
        return {}, []
    nominal = {f"model__{key}": values for key, values in space.items()}
    grid_size = int(np.prod([len(values) for values in space.values()]))
    if config.search == "grid" and grid_size > config.trials:
        raise ValueError(f"The grid has {grid_size} combinations. Reduce it or increase trial limits.")
    if config.search in {"grid", "random"}:
        args = {"scoring": scorer, "cv": cv, "error_score": "raise", "n_jobs": 1, "refit": False}
        optimizer = (GridSearchCV(base, nominal, **args) if config.search == "grid" else RandomizedSearchCV(
            base, nominal, n_iter=min(config.trials, grid_size), random_state=config.seed, **args))
        if code == "polynomial":
            nominal["model__polynomialfeatures__degree"] = nominal.pop("model__degree")
        optimizer.fit(frame, labels)
        log = [{"params": {key.split("__")[-1]: value for key, value in params.items()}, "score": score}
               for params, score in zip(optimizer.cv_results_["params"], optimizer.cv_results_["mean_test_score"])]
        return {key.split("__")[-1]: value for key, value in optimizer.best_params_.items()}, clean(log)

    import optuna
    study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=config.seed))

    def objective(trial):
        checkpoint()
        params = {key: trial.suggest_categorical(key, options) for key, options in space.items()}
        candidate = pipeline_for(frame, config, build(config, code, config.params | params))
        return cross_val_score(candidate, frame, labels, scoring=scorer, cv=cv, error_score="raise").mean()

    study.optimize(objective, n_trials=config.trials, timeout=max(0.1, deadline - monotonic()))
    if not any(trial.value is not None for trial in study.trials):
        raise ValueError("The search completed without a valid trial.")
    importance = {}
    if sum(trial.value is not None for trial in study.trials) > 2:
        try:
            importance = optuna.importance.get_param_importances(study)
        except (ValueError, RuntimeError):
            pass
    return study.best_params, clean([
        {"params": trial.params, "score": trial.value, **({"importance": importance} if trial == study.best_trial else {})}
        for trial in study.trials if trial.value is not None
    ])


def train(frame, config, progress: Callable[[int, str], None] = lambda *_: None,
          cancel: Callable[[], bool] = lambda: False):
    started = monotonic()
    deadline = started + config.time_budget

    def checkpoint():
        if cancel():
            raise Cancelled()
        if monotonic() > deadline:
            raise TrainingBudgetExceeded("The job exceeded its time budget between estimator calls.")

    def report(percent, message):
        checkpoint()
        progress(percent, message)

    supervised_task = config.task in {"classification", "regression"}
    if supervised_task and config.target not in frame:
        raise ValueError("Select a target column for supervised training.")
    if config.target is not None and config.target not in frame:
        raise ValueError("The target is missing from this dataset version.")
    raw_rows = len(frame)
    if config.drop_duplicates:
        frame = frame.drop_duplicates()
    if supervised_task:
        frame = frame.dropna(subset=[config.target])
    if len(frame) < (24 if supervised_task else 12):
        raise ValueError("Too few eligible rows after removing duplicates or missing targets.")
    features = frame.drop(columns=[config.target]) if config.target else frame
    if features.shape[1] == 0:
        raise ValueError("Keep at least one feature besides the target.")
    numeric = numeric_columns(features)
    schema = {name: "number" if name in numeric else "category" for name in features}
    features = standardize_frame(features, schema)
    if config.impute == "knn" and len(features) > 5000:
        raise ValueError("KNN imputation is limited to 5,000 rows.")
    required_schema = {name: kind for name, kind in schema.items()
                       if name not in config.drop_columns or any(name in pair for pair in config.interaction_pairs)}
    codes = candidates(config)
    if config.ensemble and supervised_task and "voting" not in codes:
        codes.append("voting")
    if config.calibration != "none" and config.task != "classification":
        raise ValueError("Probability calibration requires classification.")

    with threadpool_limits(limits=1), config_context(working_memory=48):
        if not supervised_task:
            if len(frame) > 5000:
                raise ValueError("Unsupervised jobs are limited to 5,000 rows.")
            code = codes[0]
            report(35, f"Fitting {ALGORITHMS[config.task][code][0]}.")
            pipeline = pipeline_for(features, config, build(config, code, config.params))
            transformed = pipeline[:-1].fit_transform(features)
            pipeline[-1].fit(transformed)
            score, detail = unsupervised(config.task, code, pipeline, features, transformed, config.seed)
            report(95, "Saving the fitted estimator.")
            return pipeline, {"algorithm": code, "metrics": score, "detail": detail, "schema": required_schema,
                              "supports_prediction": code not in TRANSDUCTIVE,
                              "basis": "Fitted data", "splits": {"fit": len(features)}, "raw_rows": raw_rows}

        labels = frame[config.target]
        if config.task == "classification":
            labels = labels.astype(str)
            if not 2 <= labels.nunique() <= 30 or labels.value_counts().min() < 4:
                raise ValueError("Classification needs 2–30 classes with at least four examples per class.")
        elif config.target not in numeric_columns(frame) or labels.nunique() < 2:
            raise ValueError("Regression needs a variable numeric target.")

        stratify = config.task == "classification" and config.stratify
        train_val_x, test_x, train_val_y, test_y = train_test_split(
            features, labels, test_size=config.test_size, random_state=config.seed, stratify=labels if stratify else None
        )
        calibration_x = calibration_y = None
        calibration_fraction = 0
        if config.calibration == "sigmoid":
            calibration_fraction = (1 - config.test_size) * 0.2
            train_val_x, calibration_x, train_val_y, calibration_y = train_test_split(
                train_val_x, train_val_y, test_size=0.2, random_state=config.seed, stratify=train_val_y)
        relative_val = config.validation_size / (1 - config.test_size - calibration_fraction)
        fit_x, val_x, fit_y, val_y = train_test_split(
            train_val_x, train_val_y, test_size=relative_val, random_state=config.seed,
            stratify=train_val_y if stratify else None
        )
        if config.task == "classification" and set(fit_y) != set(labels):
            raise ValueError("Training split is missing a class. Enable stratification or use more data.")
        folds = min(config.folds, int(fit_y.value_counts().min())) if config.task == "classification" else config.folds
        if folds < 2:
            raise ValueError("The training split has too few examples per class for cross-validation.")
        cv = StratifiedKFold(folds, shuffle=True, random_state=config.seed) if config.task == "classification" else folds
        primary = config.primary_metric or METRICS[config.task][0]
        if primary not in METRICS[config.task]:
            raise ValueError("Select a metric available for this task.")
        score_metric = get_scorer(SCORERS.get(primary, primary))
        if config.task == "classification" and primary == "roc_auc" and set(val_y) != set(labels):
            raise ValueError("ROC AUC selection needs every class in the validation split. Use stratification or more data.")

        def scorer(estimator, x, y):
            checkpoint()
            return score_metric(estimator, x, y)

        report(10, f"Split {len(features)} rows into train, validation, and held-out test sets.")
        leaderboard = []
        options = {}
        optimization = []
        selectors = list(dict.fromkeys(config.compare_selectors)) or [config.selector]
        variants = [(code, selector) for code in codes for selector in selectors]
        if len(variants) > 12:
            raise ValueError("Compare at most twelve estimator and feature-selector combinations.")
        for index, (code, selector) in enumerate(variants):
            config = config.model_copy(update={"selector": selector})
            candidate_id = code + ":" + selector
            candidate_started = monotonic()
            report(15 + int(58 * index / len(variants)), f"Evaluating {ALGORITHMS[config.task][code][0]} · {selector}.")
            try:
                if code == "polynomial":
                    remaining = set(features.columns) - set(config.drop_columns)
                    width = len(remaining) + len(config.interaction_pairs)
                    if width > 12 or not remaining <= set(numeric):
                        raise ValueError("Polynomial regression supports up to 12 numeric features including interactions.")
                if code in {"svm", "svr", "knn"} and len(features) > 5000:
                    raise ValueError("This estimator supports up to 5,000 rows.")
                if config.search_space and len(codes) > 1:
                    raise ValueError("Select a single estimator to configure its search space.")
                base = pipeline_for(fit_x, config, build(config, code, config.params))
                tuned = {}
                baseline_score = None
                if config.search != "none" or config.mode == "advanced":
                    if config.search == "none":
                        config = config.model_copy(update={"search": "optuna"})
                    base.fit(fit_x, fit_y)
                    baseline, _ = supervised(config.task, base, val_x, val_y, include_curves=False)
                    baseline_score = metric_value(baseline, primary)
                    tuned, history = optimize(config, code, base, fit_x, fit_y, cv, scorer, deadline, checkpoint)
                    optimization.extend({"algorithm": code, **trial} for trial in history)
                params = config.params | tuned
                pipeline = pipeline_for(fit_x, config, build(config, code, params))
                scores = cross_val_score(pipeline, fit_x, fit_y, scoring=scorer, cv=cv, error_score="raise")
                pipeline.fit(fit_x, fit_y)
                validation, _ = supervised(config.task, pipeline, val_x, val_y, include_curves=False)
                training, _ = supervised(config.task, pipeline, fit_x, fit_y, include_curves=False)
                options[candidate_id] = (metric_value(validation, primary), params, pipeline, config)
                direction = -1 if primary in LOWER_IS_BETTER else 1
                leaderboard.append({
                    "algorithm": code, "selector": selector, "candidate_id": candidate_id,
                    "validation": options[candidate_id][0] * direction,
                    "cv": scores.mean() * direction, "cv_std": scores.std(),
                    "train": metric_value(training, primary) * direction,
                    "baseline": None if baseline_score is None else baseline_score * direction,
                    "duration": monotonic() - candidate_started,
                    "cv_scores": (scores * direction).tolist(),
                    "generalization_gap": metric_value(training, primary) - options[candidate_id][0],
                    "transformed_features": int(
                        pipeline[:(-2 if config.smote else -1)].transform(fit_x.iloc[:1]).shape[1]
                    ),
                })
            except ValueError as exc:
                if len(variants) == 1:
                    raise
                leaderboard.append({"algorithm": code, "selector": selector, "error": str(exc)})
        if not options:
            raise ValueError("All candidates failed. " + "; ".join(item["error"] for item in leaderboard))
        report(78, "Selecting the highest validation performer.")
        selected = max(options, key=lambda candidate: options[candidate][0])
        code = selected.split(":", 1)[0]
        _, params, baseline_model, config = options[selected]
        learning = sample_learning_curve(baseline_model, fit_x, fit_y, val_x, val_y, scorer, config.seed) if (
            len(fit_x) <= 1400 and fit_x.shape[1] <= 30
        ) else []
        if primary in LOWER_IS_BETTER:
            learning = [{**row, "train": -row["train"], "validation": -row["validation"]} for row in learning]
        importance = []
        if features.shape[1] <= 50 and len(val_x) <= 1800:
            shuffled = permutation_importance(baseline_model, val_x, val_y, scoring=scorer, random_state=config.seed,
                                              n_repeats=2, n_jobs=1)
            ranks = np.argsort(-shuffled.importances_mean)[:20]
            importance = [{"feature": features.columns[i], "importance": shuffled.importances_mean[i]} for i in ranks]
        pipeline = pipeline_for(train_val_x, config, build(config, code, params))
        pipeline.fit(train_val_x, train_val_y)
        if calibration_x is not None:
            calibrated = CalibratedClassifierCV(FrozenEstimator(pipeline), method="sigmoid")
            calibrated.fit(calibration_x, calibration_y)
            pipeline = Pipeline([("calibrated", calibrated)])
        report(90, "Evaluating the selected model once on the held-out test data.")
        evaluation, detail = supervised(config.task, pipeline, test_x, test_y)
        result = {
            "algorithm": code, "metrics": evaluation, "detail": detail, "leaderboard": leaderboard,
            "optimization": optimization, "schema": required_schema, "all_schema": schema, "supports_prediction": True,
            "basis": "Held-out test", "primary_metric": primary, "parameters": checked_params(config.task, code, params),
            "splits": {"train": len(fit_x), "validation": len(val_x), "test": len(test_x),
                       **({"calibration": len(calibration_x)} if calibration_x is not None else {})}, "raw_rows": raw_rows,
            "permutation": importance, "classes": list(getattr(pipeline, "classes_", [])),
            "learning_curve": learning, "selector": config.selector, "selected_candidate": selected,
            "calibration": config.calibration,
            "calibration_rows": len(calibration_x) if calibration_x is not None else 0,
        }
        report(97, "Serializing the fitted preprocessing and model pipeline.")
        return pipeline, clean(result)
