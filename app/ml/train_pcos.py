"""
NurtureHer PCOS Random Forest Training Pipeline.

Improvements over baseline:
  - StratifiedKFold cross-validation (k=5) for robust evaluation
  - CalibratedClassifierCV (isotonic regression) for probability calibration
  - SHAP TreeExplainer export for global feature importance
  - Detailed metrics report saved alongside the model
  - Class-weight balancing for imbalanced data

Usage:
    # Generate synthetic data first (if no real CSV available)
    python -m app.ml.generate_pcos_data --samples 5000

    # Train with cross-validation
    python -m app.ml.train_pcos --input app/ml/artifacts/pcos_training_data.csv
"""

from __future__ import annotations

import argparse
import json
import pickle
from pathlib import Path

from app.ml.preprocess_pcos import load_training_csv


def train_random_forest(
    input_csv: str,
    output_model: str = "app/ml/artifacts/pcos_random_forest.pkl",
    n_estimators: int = 200,
    random_state: int = 42,
    cv_folds: int = 5,
) -> None:
    """
    Train, cross-validate, calibrate, and save the PCOS Random Forest model.

    Parameters
    ----------
    input_csv:
        Path to the training CSV (must have columns matching FEATURE_ORDER + 'pcos').
    output_model:
        Destination path for the trained model pickle.
    n_estimators:
        Number of trees in the forest.
    random_state:
        Random seed for reproducibility.
    cv_folds:
        Number of stratified cross-validation folds.
    """
    try:
        import numpy as np
        from sklearn.calibration import CalibratedClassifierCV
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.metrics import classification_report, roc_auc_score
        from sklearn.model_selection import StratifiedKFold, cross_validate, train_test_split
    except ImportError as exc:
        raise RuntimeError("Install scikit-learn and numpy to train the PCOS model") from exc

    print("Loading training data…")
    features, labels = load_training_csv(input_csv)
    import numpy as np_  # noqa: F811
    X = np_.array(features)
    y = np_.array(labels)

    print(f"  Total samples: {len(y)}")
    print(f"  Positive (PCOS): {y.sum()} ({y.mean():.1%})")

    # ------------------------------------------------------------------ #
    # 1. Stratified k-fold cross-validation                               #
    # ------------------------------------------------------------------ #
    print(f"\nRunning {cv_folds}-fold stratified cross-validation…")
    base_model = RandomForestClassifier(
        n_estimators=n_estimators,
        random_state=random_state,
        class_weight="balanced",
        n_jobs=-1,
    )
    skf = StratifiedKFold(n_splits=cv_folds, shuffle=True, random_state=random_state)
    cv_results = cross_validate(
        base_model, X, y,
        cv=skf,
        scoring=["accuracy", "f1", "roc_auc"],
        return_train_score=False,
    )
    print("  CV Accuracy : {:.3f} ± {:.3f}".format(cv_results["test_accuracy"].mean(), cv_results["test_accuracy"].std()))
    print("  CV F1-score : {:.3f} ± {:.3f}".format(cv_results["test_f1"].mean(), cv_results["test_f1"].std()))
    print("  CV ROC-AUC  : {:.3f} ± {:.3f}".format(cv_results["test_roc_auc"].mean(), cv_results["test_roc_auc"].std()))

    # ------------------------------------------------------------------ #
    # 2. Final train / test split for hold-out evaluation                 #
    # ------------------------------------------------------------------ #
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=random_state, stratify=y
    )

    # ------------------------------------------------------------------ #
    # 3. Calibrated model (isotonic regression for well-calibrated probs) #
    # ------------------------------------------------------------------ #
    print("\nTraining calibrated model…")
    calibrated_model = CalibratedClassifierCV(
        estimator=RandomForestClassifier(
            n_estimators=n_estimators,
            random_state=random_state,
            class_weight="balanced",
            n_jobs=-1,
        ),
        method="isotonic",
        cv=3,
    )
    calibrated_model.fit(X_train, y_train)

    # ------------------------------------------------------------------ #
    # 4. Hold-out evaluation                                              #
    # ------------------------------------------------------------------ #
    y_pred = calibrated_model.predict(X_test)
    y_proba = calibrated_model.predict_proba(X_test)[:, 1]

    report = classification_report(y_test, y_pred)
    auc = roc_auc_score(y_test, y_proba)
    print("\nHold-out evaluation:")
    print(report)
    print(f"  ROC-AUC: {auc:.4f}")

    # ------------------------------------------------------------------ #
    # 5. SHAP global feature importance                                   #
    # ------------------------------------------------------------------ #
    shap_importance: dict = {}
    try:
        import shap  # type: ignore

        # Use the base RF inside the calibrated wrapper for SHAP
        base_rf = calibrated_model.calibrated_classifiers_[0].estimator
        explainer = shap.TreeExplainer(base_rf)
        shap_vals = explainer.shap_values(X_train[:500])  # sample for speed
        if isinstance(shap_vals, list):
            mean_abs = np_.abs(shap_vals[1]).mean(axis=0)
        else:
            mean_abs = np_.abs(shap_vals).mean(axis=0)

        from app.ml.preprocessing import FEATURE_ORDER
        shap_importance = {
            feat: round(float(val), 5)
            for feat, val in zip(FEATURE_ORDER, mean_abs)
        }
        print("\nGlobal SHAP feature importance:")
        for feat, val in sorted(shap_importance.items(), key=lambda x: -x[1]):
            print(f"  {feat:<22} {val:.5f}")
    except Exception as exc:
        print(f"\nSHAP unavailable ({exc}); skipping global importance export.")

    # ------------------------------------------------------------------ #
    # 6. Save model + metrics                                             #
    # ------------------------------------------------------------------ #
    output_path = Path(output_model)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("wb") as f:
        pickle.dump(calibrated_model, f)
    print(f"\nSaved calibrated model → {output_path}")

    metrics_path = output_path.with_suffix(".metrics.json")
    metrics = {
        "cv_accuracy_mean": round(float(cv_results["test_accuracy"].mean()), 4),
        "cv_f1_mean": round(float(cv_results["test_f1"].mean()), 4),
        "cv_roc_auc_mean": round(float(cv_results["test_roc_auc"].mean()), 4),
        "holdout_roc_auc": round(float(auc), 4),
        "shap_feature_importance": shap_importance,
        "n_samples": int(len(y)),
        "positive_rate": round(float(y.mean()), 4),
        "n_estimators": n_estimators,
        "random_state": random_state,
    }
    metrics_path.write_text(json.dumps(metrics, indent=2))
    print(f"Saved metrics       → {metrics_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Train NurtureHer PCOS RandomForest model")
    parser.add_argument("--input", required=True, help="Training CSV path")
    parser.add_argument("--output", default="app/ml/artifacts/pcos_random_forest.pkl", help="Output pickle path")
    parser.add_argument("--estimators", type=int, default=200)
    parser.add_argument("--cv-folds", type=int, default=5)
    args = parser.parse_args()
    train_random_forest(args.input, args.output, args.estimators, cv_folds=args.cv_folds)


if __name__ == "__main__":
    main()
