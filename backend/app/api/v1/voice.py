from fastapi import APIRouter, Depends
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models.domain import User, VoiceInteraction
from app.schemas.domain import VoiceQueryRequest, VoiceQueryResponse
from app.voice_assistant.copilot import handle_manager_query, handle_worker_query

router = APIRouter(prefix="/voice", tags=["Dual AI Voice Copilots"])


@router.post("/manager/query", response_model=VoiceQueryResponse)
def manager_voice_query(
    payload: VoiceQueryRequest,
    current_user: User = Depends(require_roles("admin", "manager", "supervisor")),
    db: Session = Depends(get_db),
):
    return handle_manager_query(
        db=db,
        user=current_user,
        text=payload.text,
        language=payload.language,
        site_id=payload.site_id,
    )


@router.post("/worker/query", response_model=VoiceQueryResponse)
def worker_voice_query(
    payload: VoiceQueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return handle_worker_query(
        db=db,
        user=current_user,
        text=payload.text,
        language=payload.language,
    )


@router.get("/history")
def get_voice_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(VoiceInteraction)
        .filter(VoiceInteraction.user_id == current_user.id)
        .order_by(desc(VoiceInteraction.created_at), desc(VoiceInteraction.id))
        .limit(20)
        .all()
    )
