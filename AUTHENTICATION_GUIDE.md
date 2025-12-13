# JWT Authentication Guide

## Overview

This application uses JWT (JSON Web Tokens) stored in HTTP-only cookies for authentication. The authentication is applied at the **router level** in `main.py`, making all endpoints in protected routers automatically require authentication.

## Architecture

### Router-Level Authentication (main.py)

Authentication is enforced at the router level, which means:

-   ✅ All endpoints in `pdf_router`, `user_router`, and `chat_router` require JWT authentication
-   ✅ Endpoints in `auth_router` are public (login, signup, logout)
-   ✅ Cleaner code - no need to add auth to every single endpoint
-   ✅ Centralized authentication management

```python
# Protected routes - require JWT authentication
api_v1_router.include_router(pdf_router, dependencies=[Depends(get_current_user)])
api_v1_router.include_router(user_router, dependencies=[Depends(get_current_user)])
api_v1_router.include_router(chat_router, dependencies=[Depends(get_current_user)])

# Public routes - no authentication required
api_v1_router.include_router(auth_router)
```

### Accessing Current User in Endpoints

Endpoints that need the authenticated user information can add the `current_user` parameter:

```python
@router.get("/some-endpoint")
async def some_endpoint(
    current_user: models.Users = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Use current_user.id, current_user.email, etc.
    pass
```

FastAPI caches dependencies, so even though `get_current_user` is called at both router and endpoint level, it only runs once per request.

## Configuration

### Environment Variables

Create a `.env` file (or set environment variables):

```env
JWT_SECRET_KEY=your-very-secret-key-change-this-in-production
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30
```

### Security Settings

The JWT cookie is configured with security best practices:

```python
response.set_cookie(
    key="access_token",
    value=access_token,
    httponly=True,      # Prevents JavaScript access (XSS protection)
    secure=False,       # Set to True in production with HTTPS
    samesite="lax",     # CSRF protection
    max_age=1800,       # 30 minutes
)
```

## API Endpoints

### Public Endpoints (No Authentication Required)

| Method | Endpoint              | Description            |
| ------ | --------------------- | ---------------------- |
| POST   | `/api/v1/auth/login`  | Login with email       |
| POST   | `/api/v1/auth/signup` | Create new account     |
| POST   | `/api/v1/auth/logout` | Logout (clears cookie) |
| GET    | `/api/v1/auth/me`     | Get current user info  |

### Protected Endpoints (JWT Required)

| Method | Endpoint                | Description                               |
| ------ | ----------------------- | ----------------------------------------- |
| POST   | `/api/v1/pdf/upload`    | Upload PDF (uses authenticated user's ID) |
| POST   | `/api/v1/chat/pdf/{id}` | Chat with PDF (verifies ownership)        |
| GET    | `/api/v1/user/profile`  | Get user profile                          |

## Testing the Authentication

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Start the Server

```bash
uvicorn main:app --reload
```

### 3. Test with cURL

**Login:**

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com"}' \
  -c cookies.txt
```

**Upload PDF (Authenticated):**

```bash
curl -X POST http://localhost:8000/api/v1/pdf/upload \
  -H "Content-Type: multipart/form-data" \
  -F "file=@document.pdf" \
  -F "meta={}" \
  -b cookies.txt
```

**Get Profile (Authenticated):**

```bash
curl -X GET http://localhost:8000/api/v1/user/profile \
  -b cookies.txt
```

**Logout:**

```bash
curl -X POST http://localhost:8000/api/v1/auth/logout \
  -b cookies.txt
```

### 4. Test with Frontend

For frontend applications (React, Vue, etc.), ensure you:

1. Enable credentials in requests:

    ```javascript
    fetch("http://localhost:8000/api/v1/pdf/upload", {
    	method: "POST",
    	credentials: "include", // Important: includes cookies
    	body: formData,
    });
    ```

2. CORS is configured to allow credentials (already set in `main.py`):
    ```python
    allow_credentials=True
    ```

## Security Benefits

1. **XSS Protection**: `httponly=True` prevents JavaScript from accessing the token
2. **CSRF Protection**: `samesite="lax"` prevents cross-site request forgery
3. **Automatic Token Management**: Browser handles cookie storage and transmission
4. **Centralized Auth**: Router-level dependencies ensure no endpoint is accidentally left unprotected
5. **User Ownership**: Endpoints verify that users can only access their own data

## Production Checklist

Before deploying to production:

-   [ ] Change `JWT_SECRET_KEY` to a strong random string (32+ characters)
-   [ ] Set `secure=True` in cookie configuration (requires HTTPS)
-   [ ] Use environment variables for all secrets (never commit to git)
-   [ ] Consider implementing refresh tokens for longer sessions
-   [ ] Add password hashing for user authentication
-   [ ] Implement rate limiting on auth endpoints
-   [ ] Set up proper logging and monitoring
-   [ ] Configure CORS to only allow your production domain

## How It Works

1. **User logs in** → Server generates JWT token → Token stored in HTTP-only cookie
2. **User makes request** → Browser automatically sends cookie → Router-level dependency validates token
3. **Endpoint needs user info** → Adds `current_user` parameter → Gets authenticated user object
4. **User logs out** → Server deletes the cookie → Future requests fail authentication

## Benefits of Router-Level Authentication

✅ **Cleaner Code**: No need to add `Depends(get_current_user)` to every endpoint
✅ **Secure by Default**: All new endpoints in protected routers are automatically secured
✅ **Centralized Management**: One place to control which routers require auth
✅ **Flexible**: Endpoints can still access user info when needed
✅ **DRY Principle**: Don't Repeat Yourself - auth logic in one place

## Troubleshooting

**401 Unauthorized Error:**

-   Check if cookie is being sent with requests
-   Verify JWT_SECRET_KEY is the same across restarts
-   Check if token has expired (default: 30 minutes)

**Cookie Not Being Set:**

-   Ensure `allow_credentials=True` in CORS
-   Use `credentials: 'include'` in frontend requests
-   Check if domain/path matches

**Import Errors:**

-   Make sure `python-jose[cryptography]` is installed
-   Run `pip install -r requirements.txt`
