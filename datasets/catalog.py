from functools import lru_cache

from sklearn.datasets import load_breast_cancer, load_diabetes, load_iris, load_wine

CATALOG = {
    "iris": ("Iris", "classification", load_iris, "https://archive.ics.uci.edu/dataset/53/iris"),
    "wine": ("Wine", "classification", load_wine, "https://archive.ics.uci.edu/dataset/109/wine"),
    "breast-cancer": (
        "Breast Cancer Wisconsin", "classification", load_breast_cancer,
        "https://archive.ics.uci.edu/dataset/17/breast+cancer+wisconsin+diagnostic",
    ),
    "diabetes": (
        "Diabetes", "regression", load_diabetes,
        "https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_diabetes.html",
    ),
}


@lru_cache
def sample(key):
    name, task, loader, attribution = CATALOG[key]
    dataset = loader(as_frame=True)
    frame = dataset.frame.rename(columns={dataset.target.name: "target"})
    if task == "classification":
        frame["target"] = frame["target"].map(dict(enumerate(dataset.target_names)))
    return name, task, attribution, frame.to_csv(index=False).encode()


def listing():
    return [{"key": key, "name": name, "task": task, "attribution": source}
            for key, (name, task, _, source) in CATALOG.items()]
