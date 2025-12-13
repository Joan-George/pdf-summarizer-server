from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, status, HTTPException, Response, Cookie, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from jose import JWTError, jwt
import logging
import models
from schemas import Login, User, JWTUser
from database import get_db
from config import (
    JWT_PRIVATE_KEY,
    JWT_PUBLIC_KEY,
    JWT_ALGORITHM,
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
)
import os
from dotenv import load_dotenv

load_dotenv()

ENV = os.getenv("ENV") or "development"
if ENV == "production":
    JWT_HTTP_ONLY = True
    JWT_SECURE = True  # HTTPS only in production
    JWT_SAMESITE = "lax"
else:
    JWT_HTTP_ONLY = False
    JWT_SECURE = False  # Allow HTTP in development
    JWT_SAMESITE = "lax"
print(f"JWT_HTTP_ONLY: {JWT_HTTP_ONLY}, JWT_SECURE: {JWT_SECURE}")
auth_router = APIRouter(prefix="/auth")
logger = logging.getLogger("uvicorn.error")


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """
    Create a JWT access token with the provided data and expiration time.
    Uses RSA256 asymmetric encryption with private key for signing.
    """
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(
            minutes=JWT_ACCESS_TOKEN_EXPIRE_MINUTES
        )
    # JWT expects Unix timestamp (integer), not ISO format
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, JWT_PRIVATE_KEY, algorithm=JWT_ALGORITHM)
    return encoded_jwt


async def get_current_user(
    request: Request,
    access_token: Optional[str] = Cookie(None),
    db: Session = Depends(get_db),
) -> Optional[JWTUser]:
    """
    Dependency to get the current user from JWT token stored in cookie.
    Uses RSA256 asymmetric encryption with public key for verification.
    """
    logger.info(f"Getting current user with access token: {access_token}")
    logger.info(f"Request URL: {request.url}")
    logger.info(f"Request method: {request.method}")
    logger.info(f"Request headers: {dict(request.headers)}")
    logger.info(f"Cookies: {request.cookies}")
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
    try:
        # Decode and verify JWT using public key
        payload = jwt.decode(access_token, JWT_PUBLIC_KEY, algorithms=[JWT_ALGORITHM])
        return JWTUser(id=payload["id"], email=payload["email"])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
        )


@auth_router.post("/login")
async def login(login_data: Login, response: Response, db: Session = Depends(get_db)):
    """
    Login endpoint that authenticates user and sets JWT token in HTTP-only cookie.
    """
    logger.info(f"Login request: {login_data}")

    # Find user by email
    user = db.query(models.Users).filter(models.Users.email == login_data.email).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
        )

    # Create JWT token
    access_token_expires = timedelta(minutes=JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.email, "id": str(user.id), "email": user.email},
        expires_delta=access_token_expires,
    )

    # Set JWT in HTTP-only cookie
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=JWT_HTTP_ONLY,  # Prevents JavaScript access (XSS protection)
        secure=JWT_SECURE,  # True in production (HTTPS), False in development (HTTP)
        samesite=JWT_SAMESITE,  # CSRF protection
        max_age=JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,  # Cookie expiry in seconds
    )

    logger.info(f"Login successful: {user.email}")

    return {
        "message": "Login successful",
        "user": {"id": str(user.id), "name": user.name, "email": user.email},
    }


@auth_router.post("/signup")
async def signup(user: User, db: Session = Depends(get_db)):
    """
    Signup endpoint to create a new user account.
    """
    logger.info(user)
    existing_user = (
        db.query(models.Users).filter(models.Users.email == user.email).first()
    )
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="User already exists"
        )
    new_user = models.Users(**user.model_dump())
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return JSONResponse(
        content={"message": "Signup successful"},
        status_code=status.HTTP_200_OK,
    )


@auth_router.post("/logout")
async def logout(response: Response):
    """
    Logout endpoint that clears the JWT token cookie.
    """
    response.delete_cookie(key="access_token", samesite=JWT_SAMESITE, secure=JWT_SECURE)
    return {"message": "Logout successful"}


@auth_router.get("/me")
async def get_me(current_user: models.Users = Depends(get_current_user)):
    """
    Protected endpoint to get current authenticated user information.
    Requires valid JWT token in cookie.
    """
    created_at_str = None
    if hasattr(current_user, "created_at") and current_user.created_at is not None:
        created_at_str = current_user.created_at.isoformat()

    return {
        "id": str(current_user.id),
        "name": current_user.name,
        "email": current_user.email,
        "created_at": created_at_str,
    }
