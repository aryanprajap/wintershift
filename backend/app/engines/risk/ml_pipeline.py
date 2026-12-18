from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.core.config import settings

RISK_CLASSES = ["low", "moderate", "high", "critical"]

FEATURE_COLUMNS = [
    "wind_chill_c",
    "wind_speed_kmh",
    "visibility_m",
    "humidity_pct",
    "ice_risk_index",
    "exposure_ratio",
    "ppe_verified",
    "machinery_involved",
    "outdoor_level_num",
]


def generate_synthetic_winter_dataset(n_samples: int = 1600, seed: int = 42) -> pd.DataFrame:
    """
    Generate an explicitly labeled SYNTHETIC winter occupational safety dataset for training & evaluating
    the experimental Random Forest prototype. Never presented as clinical/real incident data.
    """
    rng = np.random.default_rng(seed)

    temp_c = rng.uniform(-22.0, 10.0, size=n_samples)
    wind_kmh = rng.uniform(2.0, 62.0, size=n_samples)
    wind_chill_c = np.where(
        (temp_c <= 10.0) & (wind_kmh > 4.8),
        13.12 + 0.6215 * temp_c - 11.37 * (wind_kmh ** 0.16) + 0.3965 * temp_c * (wind_kmh ** 0.16),
        temp_c,
    )
    visibility_m = rng.choice(
        [80, 150, 300, 550, 1200, 3500, 8000],
        size=n_samples,
        p=[0.08, 0.10, 0.14, 0.18, 0.20, 0.15, 0.15],
    ) + rng.normal(0, 20, size=n_samples)
    visibility_m = np.clip(visibility_m, 40.0, 10000.0)
    humidity_pct = rng.uniform(45.0, 99.0, size=n_samples)
    ice_risk = np.clip(
        0.35 * (temp_c <= 0.0) + 0.25 * (humidity_pct >= 80) + rng.uniform(0.0, 0.4, size=n_samples),
        0.0,
        1.0,
    )
    exposure_ratio = rng.uniform(0.05, 1.35, size=n_samples)
    ppe_verified = rng.choice([0, 1], size=n_samples, p=[0.18, 0.82])
    machinery_involved = rng.choice([0, 1], size=n_samples, p=[0.55, 0.45])
    outdoor_level_num = rng.choice([0, 1, 2, 3, 4], size=n_samples, p=[0.12, 0.15, 0.28, 0.30, 0.15])

    # Underlying deterministic risk signal + small synthetic label noise for realistic ML evaluation
    score = (
        np.where(wind_chill_c <= -12, 30, np.where(wind_chill_c <= -5, 22, np.where(wind_chill_c <= 2, 13, 5)))
        + np.where(visibility_m < 200, 20, np.where(visibility_m < 500, 13, 4))
        + np.where(wind_kmh >= 42, 16, np.where(wind_kmh >= 32, 10, 3))
        + ice_risk * 16.0
        + np.clip(exposure_ratio * 14.0, 0, 18)
        + np.where(ppe_verified == 0, 18.0, 0.0)
        + machinery_involved * 8.0
        + (outdoor_level_num - 1) * 5.0
        + rng.normal(0, 3.0, size=n_samples)
    )
    score = np.where(outdoor_level_num == 0, np.clip(score * 0.25, 0, 35), np.clip(score, 0, 100))

    labels = np.where(
        score >= 75,
        "critical",
        np.where(score >= 50, "high", np.where(score >= 25, "moderate", "low")),
    )

    df = pd.DataFrame(
        {
            "wind_chill_c": np.round(wind_chill_c, 2),
            "wind_speed_kmh": np.round(wind_kmh, 2),
            "visibility_m": np.round(visibility_m, 1),
            "humidity_pct": np.round(humidity_pct, 1),
            "ice_risk_index": np.round(ice_risk, 3),
            "exposure_ratio": np.round(exposure_ratio, 3),
            "ppe_verified": ppe_verified,
            "machinery_involved": machinery_involved,
            "outdoor_level_num": outdoor_level_num,
            "risk_band": labels,
            "synthetic_flag": True,
        }
    )
    return df


def train_and_persist_model(
    dataset_dir: Path | None = None,
    models_dir: Path | None = None,
    n_samples: int = 1600,
) -> Dict[str, Any]:
    """Train, evaluate, version, and save the experimental Random Forest risk classifier."""
    d_dir = dataset_dir or settings.DATASETS_DIR
    m_dir = models_dir or settings.ML_MODELS_DIR
    d_dir.mkdir(parents=True, exist_ok=True)
    m_dir.mkdir(parents=True, exist_ok=True)

    df = generate_synthetic_winter_dataset(n_samples=n_samples)
    dataset_path = d_dir / "synthetic_winter_risk_dataset.csv"
    df.to_csv(dataset_path, index=False)

    X = df[FEATURE_COLUMNS]
    y = df["risk_band"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    pipeline = Pipeline(
        steps=[
            ("scaler", StandardScaler()),
            (
                "rf",
                RandomForestClassifier(
                    n_estimators=140,
                    max_depth=12,
                    min_samples_leaf=3,
                    random_state=42,
                    class_weight="balanced",
                ),
            ),
        ]
    )
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    precision = float(precision_score(y_test, y_pred, average="weighted", zero_division=0))
    recall = float(recall_score(y_test, y_pred, average="weighted", zero_division=0))
    f1 = float(f1_score(y_test, y_pred, average="weighted", zero_division=0))
    acc = float(accuracy_score(y_test, y_pred))
    cm = confusion_matrix(y_test, y_pred, labels=RISK_CLASSES).tolist()

    rf_clf = pipeline.named_steps["rf"]
    importances = {
        col: round(float(imp), 4)
        for col, imp in sorted(
            zip(FEATURE_COLUMNS, rf_clf.feature_importances_),
            key=lambda x: x[1],
            reverse=True,
        )
    }

    version = f"rf-synthetic-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    artifact_path = m_dir / f"{version}.joblib"
    latest_path = m_dir / "latest_rf_model.joblib"

    bundle = {
        "model_version": version,
        "pipeline": pipeline,
        "classes": RISK_CLASSES,
        "feature_columns": FEATURE_COLUMNS,
        "dataset_source": "synthetic_winter_occupational_v1",
        "sample_count": n_samples,
        "precision_score": round(precision, 4),
        "recall_score": round(recall, 4),
        "f1_score": round(f1, 4),
        "accuracy_score": round(acc, 4),
        "confusion_matrix": cm,
        "feature_importances": importances,
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    joblib.dump(bundle, artifact_path)
    joblib.dump(bundle, latest_path)

    return {
        "model_version": version,
        "dataset_source": bundle["dataset_source"],
        "dataset_path": str(dataset_path),
        "sample_count": n_samples,
        "precision_score": bundle["precision_score"],
        "recall_score": bundle["recall_score"],
        "f1_score": bundle["f1_score"],
        "accuracy_score": bundle["accuracy_score"],
        "confusion_matrix_json": cm,
        "feature_importances_json": importances,
        "artifact_path": str(artifact_path),
    }


def load_or_train_model() -> Dict[str, Any]:
    latest_path = settings.ML_MODELS_DIR / "latest_rf_model.joblib"
    if latest_path.exists():
        return joblib.load(latest_path)
    train_and_persist_model()
    return joblib.load(latest_path)


def predict_experimental_risk(features: Dict[str, float]) -> Dict[str, Any]:
    """Run experimental Random Forest risk band prediction with feature contribution metadata."""
    bundle = load_or_train_model()
    row = pd.DataFrame([{col: float(features.get(col, 0.0)) for col in FEATURE_COLUMNS}])
    pipeline: Pipeline = bundle["pipeline"]
    pred_band = str(pipeline.predict(row)[0])
    probs = pipeline.predict_proba(row)[0]
    classes = list(pipeline.classes_)
    confidence = float(probs[classes.index(pred_band)]) if pred_band in classes else float(max(probs))

    return {
        "ml_predicted_band": pred_band,
        "ml_confidence": round(confidence, 4),
        "ml_model_version": bundle["model_version"],
        "class_probabilities": {cls: round(float(p), 4) for cls, p in zip(classes, probs)},
        "top_features": list(bundle["feature_importances"].items())[:4],
        "experimental_notice": (
            "Experimental Random Forest prediction trained on synthetic data. "
            "Deterministic safety rules always take precedence."
        ),
    }
