import io
import json
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from app.config import ML_MODELS_DIR

REQUIRED_FEATURES = [
    "algorithm",
    "key_size",
    "cryptographic_function",
    "use_case",
    "data_sensitivity",
    "confidentiality_lifetime_years",
    "system_criticality",
    "pqc_compatibility",
    "migration_complexity",
    "days_until_expiry",
]
TARGET_COLUMN = "migration_priority"
VALID_LABELS = ["Immediate", "High Priority", "Planned", "Monitor"]

CATEGORICAL_COLS = [
    "algorithm",
    "cryptographic_function",
    "use_case",
    "data_sensitivity",
    "system_criticality",
    "pqc_compatibility",
    "migration_complexity",
]
NUMERIC_COLS = ["key_size", "confidentiality_lifetime_years", "days_until_expiry"]

ML_DISCLAIMER = (
    "Decision-support only: Machine learning predictions estimate migration priority based on "
    "organizational and cryptographic attributes. They are NOT proof of cryptographic security "
    "and do NOT replace the authoritative standards-based security assessment engine."
)


def get_dataset_schema() -> Dict[str, Any]:
    return {
        "required_columns": REQUIRED_FEATURES + [TARGET_COLUMN],
        "categorical_features": CATEGORICAL_COLS,
        "numeric_features": NUMERIC_COLS,
        "target_column": TARGET_COLUMN,
        "valid_labels": VALID_LABELS,
        "minimum_rows": 24,
        "supported_formats": [".csv", ".xlsx"],
    }


def load_and_validate_dataset(content: bytes, filename: str) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    ext = Path(filename).suffix.lower()
    if ext == ".csv":
        df = pd.read_csv(io.BytesIO(content))
    elif ext in {".xlsx", ".xls"}:
        df = pd.read_excel(io.BytesIO(content))
    else:
        raise ValueError("Unsupported dataset format. Please upload a .csv or .xlsx file.")

    expected_cols = REQUIRED_FEATURES + [TARGET_COLUMN]
    missing_cols = [c for c in expected_cols if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing required columns: {', '.join(missing_cols)}")

    initial_rows = len(df)
    missing_values_count = int(df[expected_cols].isna().sum().sum())
    df_clean = df[expected_cols].dropna().copy()

    # Check duplicates
    duplicate_count = int(df_clean.duplicated().sum())
    df_clean = df_clean.drop_duplicates().copy()

    # Validate labels
    invalid_label_mask = ~df_clean[TARGET_COLUMN].isin(VALID_LABELS)
    invalid_labels_count = int(invalid_label_mask.sum())
    df_clean = df_clean[~invalid_label_mask].copy()

    # Validate numeric fields
    inconsistent_count = 0
    for col in NUMERIC_COLS:
        df_clean[col] = pd.to_numeric(df_clean[col], errors="coerce")
    bad_num = df_clean[NUMERIC_COLS].isna().any(axis=1) | (df_clean["key_size"] <= 0) | (df_clean["confidentiality_lifetime_years"] < 0)
    inconsistent_count += int(bad_num.sum())
    df_clean = df_clean[~bad_num].copy()

    validation_report = {
        "initial_rows": initial_rows,
        "valid_rows": len(df_clean),
        "missing_values_dropped": missing_values_count,
        "duplicates_removed": duplicate_count,
        "invalid_labels_removed": invalid_labels_count,
        "inconsistent_rows_removed": inconsistent_count,
        "class_distribution": df_clean[TARGET_COLUMN].value_counts().to_dict(),
    }

    if len(df_clean) < 24:
        raise ValueError(
            f"Insufficient verified training rows after validation ({len(df_clean)} < 24 minimum required)."
        )
    if df_clean[TARGET_COLUMN].nunique() < 2:
        raise ValueError("Dataset must contain at least 2 distinct migration priority classes.")

    return df_clean, validation_report


def train_priority_model(content: bytes, filename: str, model_name: str = "QuantumShield RF Priority Predictor") -> Dict[str, Any]:
    df, validation_report = load_and_validate_dataset(content, filename)

    X = df[REQUIRED_FEATURES]
    y = df[TARGET_COLUMN]

    # Split: 60% train, 20% validation, 20% test (preventing data leakage)
    stratify_y = y if y.value_counts().min() >= 5 else None
    X_train_val, X_test, y_train_val, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=stratify_y
    )
    stratify_tv = y_train_val if y_train_val.value_counts().min() >= 4 else None
    X_train, X_val, y_train, y_val = train_test_split(
        X_train_val, y_train_val, test_size=0.25, random_state=42, stratify=stratify_tv
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_COLS),
            ("num", StandardScaler(), NUMERIC_COLS),
        ]
    )

    pipeline = Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("classifier", RandomForestClassifier(n_estimators=150, max_depth=12, random_state=42, class_weight="balanced")),
        ]
    )

    # Cross-validation on training set only
    min_class_count = int(y_train.value_counts().min())
    cv_splits = min(5, min_class_count)
    cv_f1_mean = None
    if cv_splits >= 2:
        skf = StratifiedKFold(n_splits=cv_splits, shuffle=True, random_state=42)
        cv_scores = cross_val_score(pipeline, X_train, y_train, cv=skf, scoring="f1_macro")
        cv_f1_mean = round(float(np.mean(cv_scores)), 4)

    pipeline.fit(X_train, y_train)

    val_preds = pipeline.predict(X_val)
    test_preds = pipeline.predict(X_test)

    labels_present = [lbl for lbl in VALID_LABELS if lbl in set(y_test) or lbl in set(test_preds)]
    cm = confusion_matrix(y_test, test_preds, labels=labels_present).tolist()
    cls_report = classification_report(y_test, test_preds, labels=labels_present, output_dict=True, zero_division=0)

    accuracy = round(float(accuracy_score(y_test, test_preds)), 4)
    precision_macro = round(float(precision_score(y_test, test_preds, average="macro", zero_division=0)), 4)
    recall_macro = round(float(recall_score(y_test, test_preds, average="macro", zero_division=0)), 4)
    f1_macro = round(float(f1_score(y_test, test_preds, average="macro", zero_division=0)), 4)
    val_accuracy = round(float(accuracy_score(y_val, val_preds)), 4)

    # Extract feature importances aggregated by original feature name
    ohe = pipeline.named_steps["preprocessor"].named_transformers_["cat"]
    cat_feature_names = list(ohe.get_feature_names_out(CATEGORICAL_COLS))
    all_transformed_names = cat_feature_names + NUMERIC_COLS
    raw_importances = pipeline.named_steps["classifier"].feature_importances_

    grouped_importance: Dict[str, float] = {col: 0.0 for col in REQUIRED_FEATURES}
    for feat_name, imp in zip(all_transformed_names, raw_importances):
        matched = False
        for col in CATEGORICAL_COLS:
            if feat_name.startswith(f"{col}_"):
                grouped_importance[col] += float(imp)
                matched = True
                break
        if not matched and feat_name in grouped_importance:
            grouped_importance[feat_name] += float(imp)

    sorted_importance = [
        {"feature": k, "importance": round(v, 4)}
        for k, v in sorted(grouped_importance.items(), key=lambda x: x[1], reverse=True)
    ]

    model_filename = f"rf_priority_{uuid.uuid4().hex[:10]}.joblib"
    model_path = str(ML_MODELS_DIR / model_filename)
    joblib.dump(
        {
            "pipeline": pipeline,
            "feature_importance": sorted_importance,
            "labels": list(pipeline.classes_),
        },
        model_path,
    )

    metrics = {
        "validation_report": validation_report,
        "split_sizes": {"train": len(X_train), "validation": len(X_val), "test": len(X_test)},
        "val_accuracy": val_accuracy,
        "test_accuracy": accuracy,
        "precision_macro": precision_macro,
        "recall_macro": recall_macro,
        "f1_macro": f1_macro,
        "cv_f1_mean": cv_f1_mean,
        "confusion_matrix_labels": labels_present,
        "confusion_matrix": cm,
        "per_class_metrics": {k: v for k, v in cls_report.items() if k in labels_present},
    }

    return {
        "model_name": model_name,
        "algorithm_type": "RandomForestClassifier",
        "dataset_filename": filename,
        "dataset_rows": len(df),
        "accuracy": accuracy,
        "precision_macro": precision_macro,
        "recall_macro": recall_macro,
        "f1_macro": f1_macro,
        "cv_f1_mean": cv_f1_mean,
        "metrics": metrics,
        "feature_importance": sorted_importance,
        "model_file_path": model_path,
    }


def predict_migration_priority(
    model_file_path: Optional[str],
    features: Dict[str, Any],
    rule_based_priority: Optional[str] = None,
) -> Dict[str, Any]:
    if not model_file_path or not Path(model_file_path).exists():
        return {
            "available": False,
            "message": "No trained ML model is active. Train the Random Forest model with verified dataset rows before requesting predictions.",
            "predicted_priority": None,
            "class_probabilities": {},
            "top_contributing_features": [],
            "rule_based_priority": rule_based_priority,
            "agrees_with_rule_based": None,
            "disclaimer": ML_DISCLAIMER,
        }

    bundle = joblib.load(model_file_path)
    pipeline: Pipeline = bundle["pipeline"]
    row_df = pd.DataFrame([{col: features.get(col) for col in REQUIRED_FEATURES}])

    pred = str(pipeline.predict(row_df)[0])
    probs_arr = pipeline.predict_proba(row_df)[0]
    classes = [str(c) for c in pipeline.classes_]
    probs = {cls: round(float(p), 4) for cls, p in zip(classes, probs_arr)}

    return {
        "available": True,
        "message": "Prediction generated by trained RandomForestClassifier.",
        "predicted_priority": pred,
        "class_probabilities": probs,
        "top_contributing_features": bundle.get("feature_importance", [])[:5],
        "rule_based_priority": rule_based_priority,
        "agrees_with_rule_based": (pred == rule_based_priority) if rule_based_priority else None,
        "disclaimer": ML_DISCLAIMER,
    }
