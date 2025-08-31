from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import User

router = APIRouter(prefix="/api/users", tags=["users"])

@router.get("/{user_id}")
def get_user(user_id: str, db: Session = Depends(get_db)):
    u = db.get(User, user_id)
    if not u: raise HTTPException(404, "user not found")
    return {"id": str(u.id), "email": u.email, "name": u.name, "phone": u.phone, "status": u.status}
