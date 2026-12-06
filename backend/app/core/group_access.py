"""Reusable object-level access checks for group purchases.

Checking a role is not enough: every scoped read must check that the account
belongs to the requested buying group or owns its related supplier quote.
"""
import json

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.group import BuyingGroup, GroupMember
from app.models.order import GroupOrder
from app.models.user import User, UserRole


def require_group_member(db: Session, group_id: str, user: User) -> BuyingGroup:
    group = db.get(BuyingGroup, group_id)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Buying group not found")
    if user.role == UserRole.ADMIN.value or group.organizer_id == user.id:
        return group
    member = db.execute(select(GroupMember.id).where(
        GroupMember.group_id == group_id, GroupMember.user_id == user.id
    )).first()
    if member is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You cannot access this group's private records")
    return group


def require_order_member(db: Session, order_id: str, user: User) -> GroupOrder:
    """Authorize access through the immutable frozen order allocation.

    This remains valid even if an old member has since changed neighborhoods or
    their current group membership no longer exists.
    """
    order = db.get(GroupOrder, order_id)
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group order not found")
    group = db.get(BuyingGroup, order.group_id)
    if group is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Buying group not found")
    if user.role == UserRole.ADMIN.value or group.organizer_id == user.id:
        return order
    try:
        allocation = json.loads(order.order_allocations_data)
    except (ValueError, TypeError):
        allocation = {}
    if any(entry.get("user_id") == user.id for entry in allocation.get("members", [])):
        return order
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not entitled to this household order")
