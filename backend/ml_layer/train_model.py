import os
import tempfile
from pathlib import Path

import joblib
import lightgbm
from sklearn.model_selection import StratifiedKFold, cross_val_score
from ml_layer.augment import augment_with_dropout
from ml_layer.config import MODEL_PATH, SEED
from ml_layer.data import load_dataset
from ml_layer.model import make_lgbm


def train_and_save(path: Path = MODEL_PATH) -> lightgbm.LGBMClassifier:
    """Fit the production model and save it to `path`. Takes a few seconds.

    Also used by the API to train on first use when no model file exists
    (app/prediction/ml_model.py). The file is written to a temp name and then
    renamed, so a crash mid-write never leaves a half-written model behind.
    """
    x, y = load_dataset()
    x_aug, y_aug = augment_with_dropout(x, y)
    model = make_lgbm().fit(x_aug, y_aug)

    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".pkl.tmp")
    os.close(fd)
    try:
        # A plain LGBMClassifier, so model.py loads it with nothing but joblib
        joblib.dump(model, tmp)
        os.replace(tmp, path)  # atomic on the same filesystem
    except BaseException:
        os.unlink(tmp)
        raise
    return model


def main() -> None:
    x, y = load_dataset()
    counts = y.value_counts()
    print(
        f"Dataset: {len(x)} unique rows, {x.shape[1]} symptoms, {y.nunique()} diseases, "
        f"{counts.min()}-{counts.max()} rows per disease"
    )

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    scores = cross_val_score(make_lgbm(), x, y, cv=cv)
    print(f"CV accuracy (full profiles): mean={scores.mean():.3f} std={scores.std():.3f}")

    train_and_save()
    print(f"Saved model to {MODEL_PATH}")

# Only runs when executed directly, not when imported (e.g. by tests)
if __name__ == "__main__":
    main()
