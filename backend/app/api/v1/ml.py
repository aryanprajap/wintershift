from fastapi import APIRouter, Depends
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.engines.risk.ml_pipeline import load_or_train_model, train_and_persist_model
from app.models.domain import MLModelRun, User
from app.schemas.domain import MLModelRunOut
from app.services.audit_service import record_audit_log

router = APIRouter(prefix="/ml", tags=["ML Risk Pipeline"])


@router.get("/model-info")
def get_ml_model_info(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    latest_db = db.query(MLModelRun).order_by(desc(MLModelRun.trained_at)).first()
    if latest_db:
        return {
            "model": MLModelRunOut.model_validate(latest_db),
            "synthetic_data_notice": (
                "Experimental Random Forest classifier trained exclusively on labeled SYNTHETIC winter occupational data. "
                "Not clinically or occupationally certified. Deterministic safety rules take precedence."
            ),
        }

    bundle = load_or_train_model()
    run = MLModelRun(
        model_version=bundle["model_version"],
        dataset_source=bundle["dataset_source"],
        sample_count=bundle["sample_count"],
        precision_score=bundle["precision_score"],
        recall_score=bundle["recall_score"],
        f1_score=bundle["f1_score"],
        accuracy_score=bundle["accuracy_score"],
        confusion_matrix_json=bundle["confusion_matrix"],
        feature_importances_json=bundle["feature_importances"],
        artifact_path="backend/ml_models/latest_rf_model.joblib",
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return {
        "model": MLModelRunOut.model_validate(run),
        "synthetic_data_notice": (
            "Experimental Random Forest classifier trained exclusively on labeled SYNTHETIC winter occupational data. "
            "Deterministic safety rules always take precedence."
        ),
    }


@router.post("/retrain")
def retrain_ml_model(
    current_user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    metrics = train_and_persist_model()
    run = MLModelRun(
        model_version=metrics["model_version"],
        dataset_source=metrics["dataset_source"],
        sample_count=metrics["sample_count"],
        precision_score=metrics["precision_score"],
        recall_score=metrics["recall_score"],
        f1_score=metrics["f1_score"],
        accuracy_score=metrics["accuracy_score"],
        confusion_matrix_json=metrics["confusion_matrix_json"],
        feature_importances_json=metrics["feature_importances_json"],
        artifact_path=metrics["artifact_path"],
    )
    db.add(run)
    record_audit_log(
        db=db,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.id,
        action="ML_MODEL_RETRAINED",
        resource_type="ml_model_run",
        resource_id=metrics["model_version"],
        details={"f1_score": metrics["f1_score"], "sample_count": metrics["sample_count"]},
    )
    db.commit()
    db.refresh(run)
    return {
        "model": MLModelRunOut.model_validate(run),
        "synthetic_data_notice": "Retrained on labeled SYNTHETIC winter dataset. Deterministic safety rules override ML.",
    }
