from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.user import User, UserRole
from app.models.group import BuyingGroup
from app.models.audit import AuditLog
from app.schemas.audit import AuditLogRead

router = APIRouter(prefix="/audit", tags=["Audit Logs"])


@router.get("/groups/{group_id}", response_model=List[AuditLogRead])
def get_group_audit_logs(
    group_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve event audit history for a buying group."""
    group = db.get(BuyingGroup, group_id)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Buying group not found")
    if current_user.role != UserRole.ADMIN.value and group.organizer_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the organizer or admin can view detailed audit records")
    logs = (
        db.execute(
            select(AuditLog)
            .where(AuditLog.entity_type == "BUYING_GROUP", AuditLog.entity_id == group_id)
            .order_by(AuditLog.created_at.desc())
        )
        .scalars()
        .all()
    )
    return logs
