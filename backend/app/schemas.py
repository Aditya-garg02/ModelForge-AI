from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, StrictStr, field_validator

Task = Literal["classification", "regression", "clustering", "anomaly", "reduction"]
Value = StrictStr | StrictInt | StrictFloat | StrictBool | None
Parameter = StrictInt | StrictFloat | StrictStr | StrictBool | None


class TrainingConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    dataset_version_id: str
    task: Task = "classification"
    target: str | None = None
    algorithm: str | None = None
    mode: Literal["manual", "quick", "balanced", "advanced"] = "manual"
    primary_metric: str | None = None
    seed: int = Field(42, ge=0, le=2**31 - 1)
    test_size: float = Field(0.2, ge=0.1, le=0.4)
    validation_size: float = Field(0.2, ge=0.1, le=0.4)
    stratify: bool = True
    folds: int = Field(3, ge=2, le=5)
    impute: Literal["mean", "median", "most_frequent", "knn"] = "median"
    encoding: Literal["onehot", "ordinal"] = "onehot"
    scaler: Literal["standard", "minmax", "robust", "none"] = "standard"
    outliers: Literal["keep", "clip"] = "keep"
    drop_duplicates: bool = True
    log_columns: list[str] = Field(default_factory=list, max_length=25)
    drop_columns: list[str] = Field(default_factory=list, max_length=100)
    interaction_pairs: list[tuple[str, str]] = Field(default_factory=list, max_length=12)
    selector: Literal["none", "kbest", "mutual_information", "rfe", "pca", "correlation"] = "none"
    select_k: int = Field(5, ge=1, le=50)
    class_weight: bool = False
    smote: bool = False
    calibration: Literal["none", "sigmoid"] = "none"
    ensemble: bool = False
    compare_selectors: list[Literal["none", "kbest", "mutual_information", "pca"]] = Field(default_factory=list, max_length=3)
    params: dict[str, Parameter] = Field(default_factory=dict, max_length=12)
    search: Literal["none", "grid", "random", "optuna"] = "none"
    search_space: dict[str, list[Parameter]] = Field(default_factory=dict, max_length=6)
    trials: int = Field(8, ge=2, le=20)
    time_budget: int = Field(60, ge=10, le=180)

    @field_validator("search_space")
    @classmethod
    def bounded_values(cls, value):
        if any(not 1 <= len(options) <= 12 for options in value.values()):
            raise ValueError("Use between 1 and 12 values per parameter.")
        return value


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=10, max_length=128)


class DatasetUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=160)
    target: str | None = Field(None, min_length=1, max_length=160)


class Features(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    features: dict[str, Value] = Field(max_length=300)
    explain: bool = False


class BatchFeatures(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    rows: list[dict[str, Value]] = Field(min_length=1, max_length=1000)


class RegisterModel(BaseModel):
    experiment_id: str
    name: str = Field(min_length=1, max_length=120)
    intended_use: str = Field(default="Educational model evaluation and inference.", min_length=1, max_length=2500)
    model_id: str | None = None


class AliasUpdate(BaseModel):
    alias: Literal["champion", "challenger"] | None


class DeploymentOptions(BaseModel):
    threshold: float | None = Field(None, ge=0.01, le=0.99)


class NameInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class ApiKeyInput(NameInput):
    expires_days: int = Field(30, ge=1, le=90)


class EraseWorkspace(BaseModel):
    confirmation: str = Field(max_length=100)
    password: str | None = Field(None, max_length=128)


class LabelInput(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    label: StrictStr | StrictFloat | StrictInt
