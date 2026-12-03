# How ModelForge trains and serves models

## Datasets and preprocessing

CSV, XLSX, and flat JSON records become a typed Pandas frame. Validation checks the dataset dimensions and duplicate CSV headers. Profiles summarize the original data. Each upload or revision receives a distinct immutable version ID. The editable dataset record can specify a suggested target, and the training run saves the explicit target it used.

An exploratory preprocessing preview fits a separate sample. Training fits its own pipeline. Numeric columns can use imputation, quantile clipping, and scaling. Categories use mode imputation and one-hot or ordinal encoding with a defined behavior for previously unseen categories. Feature recipes support selected column removal, signed log transforms, and products of named numeric features. Fitted selectors run after encoding.

Exact duplicate rows can be removed before the split. This option preserves one copy and prevents identical labelled records from appearing in multiple splits. Use a grouped or chronological evaluation outside this application if related observations or timestamps determine how the data will be used.

## Training and metrics

Training starts by isolating test data. Each cross-validation fit uses its own preprocessing pipeline to avoid learning imputation values, scaling factors, or encodings from validation or test rows. Tuning chooses parameters on training folds. Candidate ranking then uses a separate validation split. The selected pipeline is refitted on train and validation and evaluated on the held-out test split. [scikit-learn’s guidance on leakage](https://scikit-learn.org/stable/common_pitfalls.html)

Classification provides accuracy, balanced accuracy, macro precision and recall, macro and weighted F1, confusion counts, and probability metrics where valid. The ROC and precision–recall charts support binary classification and individual one-vs-rest multiclass curves. The `pr_auc` field reports average precision. Aggregate probability metrics require every fitted class to be present in the evaluation split. Regression reports absolute and squared errors and R² when target variance is nonzero. Adjusted R² uses the model’s transformed input width as a descriptive adjustment when the test set is large enough. Clustering scores exclude DBSCAN noise points. LOF displays fitted-set scores and uses novelty prediction for new observations.

For numeric classification, enable optional SMOTE when every training fold has enough minority-class observations. It runs after the fitted feature transformations and before the estimator. Validation, held-out evaluation, prediction and explanation use the original observations. The expansion budget rejects requests that would more than triple the fold or exceed 20,000 rows. [imbalanced-learn sampler guide](https://imbalanced-learn.org/stable/introduction.html)

Clustering and dimensionality reduction algorithms without an out-of-sample method can be evaluated and exported for analysis. Prediction Studio and the deployment API only offer estimators that support inference. Unsupervised visualization currently uses the first two transformed coordinates, or the estimator’s embedding for dimensionality reduction.

## Model explainability and monitoring

Permutation importance measures score change under feature shuffling on validation data. Per-prediction sensitivity measures the effect of replacing one input with a missing value. Results describe model behavior and depend on correlated features, missing-value strategy, and baseline. The Full MLOps profile offers sampled SHAP summary, dependence, contribution and partial dependence views for signed-in users with up to 12 numeric input features. [SHAP PermutationExplainer](https://shap.readthedocs.io/en/latest/generated/shap.PermutationExplainer.html)

For monitoring, numeric features use Population Stability Index with reference quantile bins and a two-sample Kolmogorov–Smirnov test. Categories use total variation distance. The reference is the saved dataset version. Drift is a distribution comparison and depends on sample size. Labelled accuracy and MAE use only observed labels from successful requests. Retraining creates a separate run, and a user must explicitly register and promote its version.

## Trust and storage

The backend generates Joblib artifacts from its own pipeline. It loads artifacts exclusively from the application database. Keep database access restricted and verify model dependencies when exporting or migrating stored artifacts. Datasets, experiment rows, models, deployments, and prediction records share the relational store, so the portfolio profile survives container filesystem resets when configured with external PostgreSQL. Storage growth is a real constraint on a small database.
