from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
import logging
import models
from schemas import User
from database import get_db
from routes.auth import get_current_user

user_router = APIRouter(prefix="/user")
logger = logging.getLogger("uvicorn.error")


@user_router.post("/create", status_code=status.HTTP_201_CREATED, response_model=User)
async def createUser(user: User, db: Session = Depends(get_db)):
    logging.info(user)
    create_user = models.Users(**user.model_dump())
    db.add(create_user)
    db.commit()
    db.refresh(create_user)
    return create_user
