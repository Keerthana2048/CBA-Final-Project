import hmac
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pymongo.errors import DuplicateKeyError

from .. import config
from ..db import clean, get_db, new_id
from ..schemas import LoginIn, RegisterIn
from ..security import create_token, current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=201)
def register(body: RegisterIn):
    if body.role == "organizer":
        if not config.ORGANIZER_INVITE_CODE:
            raise HTTPException(403, "Organizer sign-up is disabled (no invite code configured).")
        if not hmac.compare_digest(body.invite_code or "", config.ORGANIZER_INVITE_CODE):
            raise HTTPException(403, "Invalid organizer invite code.")
    doc = {
        "_id": new_id(), "name": body.name, "email": body.email.lower(),
        "password_hash": hash_password(body.password), "role": body.role,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        get_db().users.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(409, "Email already registered.")
    return {"user": clean(doc), "access_token": create_token(doc["_id"], doc["role"]), "token_type": "bearer"}


@router.post("/login")
def login(body: LoginIn):
    user = get_db().users.find_one({"email": body.email.lower()})
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(401, "Incorrect email or password.")
    return {"user": clean(user), "access_token": create_token(user["_id"], user["role"]), "token_type": "bearer"}


@router.get("/me")
def me(user=Depends(current_user)):
    return user
