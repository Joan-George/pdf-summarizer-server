# RSA256 JWT Authentication Guide

## Overview

This application now uses **RSA256 (asymmetric encryption)** for JWT authentication instead of HS256 (symmetric encryption). This provides enhanced security through public-key cryptography.

## RSA256 vs HS256

### HS256 (Symmetric - Old Approach)

-   ✅ Simple to implement
-   ✅ Fast
-   ❌ Same secret key for signing AND verifying
-   ❌ Anyone who can verify tokens can also create them
-   ❌ Secret must be shared across all services

### RS256 (Asymmetric - Current Approach)

-   ✅ **Private key** for signing (kept secret on auth server)
-   ✅ **Public key** for verification (can be shared)
-   ✅ Services can verify tokens without the ability to create them
-   ✅ Better for microservices and distributed systems
-   ✅ More secure - even if public key is compromised, tokens can't be forged
-   ⚠️ Slightly slower (negligible in practice)

## Key Files

```
private_key.pem  ← KEEP SECRET! Used to sign JWTs
public_key.pem   ← Can be shared. Used to verify JWTs
```

### Private Key (`private_key.pem`)

-   **2048-bit RSA key**
-   Used by the server to **sign** JWT tokens
-   Must be kept **SECRET** and **SECURE**
-   Never commit to git (added to .gitignore)
-   Backup securely - if lost, all existing tokens become invalid

### Public Key (`public_key.pem`)

-   Derived from the private key
-   Used to **verify** JWT tokens
-   Can be shared with other services
-   If you have microservices, they only need this key to verify tokens

## How It Works

```
┌─────────────────────────────────────────────────────────┐
│                    LOGIN FLOW                           │
└─────────────────────────────────────────────────────────┘

1. User sends credentials
2. Server validates credentials
3. Server creates JWT payload: {"sub": "user@example.com", "exp": 123456789}
4. Server SIGNS payload with PRIVATE KEY → JWT Token
5. Server sends JWT in HTTP-only cookie
6. Browser stores cookie automatically

┌─────────────────────────────────────────────────────────┐
│              AUTHENTICATED REQUEST FLOW                  │
└─────────────────────────────────────────────────────────┘

1. Browser sends request with JWT cookie
2. Server receives JWT token
3. Server VERIFIES signature using PUBLIC KEY
4. If valid, extracts user info from payload
5. Server processes request with user context

┌─────────────────────────────────────────────────────────┐
│                 KEY SECURITY MODEL                       │
└─────────────────────────────────────────────────────────┘

Private Key (SIGN)        Public Key (VERIFY)
      🔐                        🔓
       │                         │
       │                         │
       ▼                         ▼
  Auth Server  ────────────► Microservices
  (Creates JWTs)             (Verify JWTs)
```

## Setup Instructions

### 1. Generate RSA Keys (Already Done)

```bash
python3 generate_keys.py
```

This creates:

-   `private_key.pem` - Your private signing key
-   `public_key.pem` - Your public verification key
-   Adds both to `.gitignore` automatically

### 2. Configuration

The `config.py` automatically loads the keys:

```python
# Load RSA private key from file
with open(PRIVATE_KEY_PATH, "r") as f:
    JWT_PRIVATE_KEY = f.read()

# Load RSA public key from file
with open(PUBLIC_KEY_PATH, "r") as f:
    JWT_PUBLIC_KEY = f.read()

# Algorithm is RS256
JWT_ALGORITHM = "RS256"
```

### 3. Environment Variables (Optional)

You can override settings in `.env`:

```env
JWT_ALGORITHM=RS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30
```

### 4. Verify Setup

Check that keys are loaded correctly:

```bash
python3 -c "from config import JWT_PRIVATE_KEY, JWT_PUBLIC_KEY, JWT_ALGORITHM; print(f'Algorithm: {JWT_ALGORITHM}'); print(f'Private key length: {len(JWT_PRIVATE_KEY)} chars'); print(f'Public key length: {len(JWT_PUBLIC_KEY)} chars')"
```

Expected output:

```
Algorithm: RS256
Private key length: 1704 chars
Public key length: 451 chars
```

## Testing

### Start the Server

```bash
uvicorn main:app --reload
```

### Test Login

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com"}' \
  -c cookies.txt -v
```

You should see the JWT cookie being set with RS256 signed token.

### Test Protected Endpoint

```bash
curl -X GET http://localhost:8000/api/v1/auth/me \
  -b cookies.txt
```

## Security Benefits

### 1. **Key Separation**

-   Signing key (private) stays on auth server
-   Verification key (public) can be distributed
-   Compromised verification key ≠ compromised system

### 2. **Microservices Ready**

```
                    Internet
                       │
                       ▼
              ┌──────────────┐
              │   API Gateway │
              │ (has public key) │
              └───────┬──────┘
                      │
        ┌─────────────┼─────────────┐
        ▼             ▼             ▼
    Service A     Service B     Service C
  (public key)  (public key)  (public key)
        │             │             │
        └─────────────┴─────────────┘
                      │
                      ▼
              ┌──────────────┐
              │  Auth Service │
              │ (private key) │
              └──────────────┘
```

Each service can verify tokens independently without needing the signing key!

### 3. **Token Verification**

```python
# Even if someone steals the public key, they CANNOT:
# ❌ Create new valid tokens
# ❌ Modify existing tokens
# ❌ Forge signatures

# They CAN:
# ✅ Verify if a token is valid
# ✅ Read token contents (tokens are not encrypted, just signed)
```

### 4. **Non-Repudiation**

-   Only the holder of the private key can create tokens
-   Tokens can be proven to come from your server
-   Useful for audit trails and compliance

## Key Rotation

To rotate keys (recommended periodically):

```bash
# 1. Backup old keys
cp private_key.pem private_key.pem.old
cp public_key.pem public_key.pem.old

# 2. Generate new keys
python3 generate_keys.py

# 3. Restart server
# All new tokens will use new keys
# Old tokens become invalid immediately

# For graceful rotation, implement dual-key verification:
# - Sign with new key
# - Verify with both old and new keys for transition period
```

## Key Management Best Practices

### Development

-   ✅ Keys in files (as implemented)
-   ✅ Added to .gitignore
-   ✅ Easy to regenerate

### Staging/Production

-   ✅ Store in environment variables
-   ✅ Use secrets management (AWS Secrets Manager, HashiCorp Vault, etc.)
-   ✅ Restrict file permissions: `chmod 600 private_key.pem`
-   ✅ Never log or expose private key
-   ✅ Regular key rotation (every 90 days)
-   ✅ Backup keys securely

### For Production Deployment

```bash
# Set proper file permissions
chmod 600 private_key.pem
chmod 644 public_key.pem

# Or use environment variables
export JWT_PRIVATE_KEY="$(cat private_key.pem)"
export JWT_PUBLIC_KEY="$(cat public_key.pem)"
```

Update `config.py` for production:

```python
# Try environment variable first, then file
JWT_PRIVATE_KEY = os.getenv("JWT_PRIVATE_KEY")
if not JWT_PRIVATE_KEY:
    with open(PRIVATE_KEY_PATH, "r") as f:
        JWT_PRIVATE_KEY = f.read()
```

## Sharing Public Key with Other Services

If you have other services that need to verify tokens:

### Option 1: File Distribution

```bash
# Copy public key to other services
scp public_key.pem service2:/path/to/keys/
```

### Option 2: Environment Variable

```bash
# On other services
export JWT_PUBLIC_KEY="$(cat public_key.pem)"
```

### Option 3: JWKS Endpoint (Most Professional)

Create an endpoint that serves the public key in JWKS format:

```python
@app.get("/.well-known/jwks.json")
async def get_jwks():
    # Return public key in JWKS format
    # Other services can fetch and cache this
    pass
```

## Troubleshooting

### Error: "Private key not found"

```bash
# Regenerate keys
python3 generate_keys.py
```

### Error: "Invalid signature"

-   Ensure private and public keys match
-   Check that JWT_ALGORITHM is "RS256"
-   Verify token wasn't modified in transit

### Error: "Unable to decode token"

-   Token might be expired
-   Wrong algorithm specified
-   Public key doesn't match private key used to sign

### Testing Keys Work

```python
python3 -c "
from jose import jwt
from config import JWT_PRIVATE_KEY, JWT_PUBLIC_KEY, JWT_ALGORITHM

# Create token
token = jwt.encode({'test': 'data'}, JWT_PRIVATE_KEY, algorithm=JWT_ALGORITHM)
print(f'Token: {token}')

# Verify token
payload = jwt.decode(token, JWT_PUBLIC_KEY, algorithms=[JWT_ALGORITHM])
print(f'Payload: {payload}')
print('✅ Keys work correctly!')
"
```

## Security Checklist

-   [x] Private key is 2048 bits or larger
-   [x] Private key added to .gitignore
-   [x] Using RS256 algorithm
-   [x] Token expiration implemented (30 minutes)
-   [x] HTTP-only cookies (XSS protection)
-   [ ] Set `secure=True` for production (HTTPS)
-   [ ] Implement key rotation strategy
-   [ ] Set up proper file permissions (600 for private key)
-   [ ] Use secrets manager in production
-   [ ] Implement token refresh mechanism
-   [ ] Add rate limiting on auth endpoints
-   [ ] Set up monitoring for failed auth attempts

## Performance Considerations

RSA256 signing is slower than HS256, but:

-   Token creation: ~1-2ms vs ~0.1ms (negligible)
-   Token verification: ~0.5-1ms vs ~0.05ms (negligible)
-   You only sign once per login
-   Verification is still very fast
-   Benefits far outweigh minimal performance cost

## Further Reading

-   [RFC 7519 - JWT Standard](https://tools.ietf.org/html/rfc7519)
-   [RFC 7518 - JSON Web Algorithms (JWA)](https://tools.ietf.org/html/rfc7518)
-   [OWASP JWT Security Best Practices](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html)
