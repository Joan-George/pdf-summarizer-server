import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

# Get the directory where this config file is located
BASE_DIR = Path(__file__).resolve().parent

# JWT Configuration with RSA256
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM") or "RS256"
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES") or "30"
)

# Load RSA private key from file
PRIVATE_KEY_PATH = BASE_DIR / "private_key.pem"
PUBLIC_KEY_PATH = BASE_DIR / "public_key.pem"

try:
    with open(PRIVATE_KEY_PATH, "r") as f:
        JWT_PRIVATE_KEY = f.read()
except FileNotFoundError:
    raise RuntimeError(
        f"Private key not found at {PRIVATE_KEY_PATH}. "
        "Run 'python3 generate_keys.py' to generate RSA keys."
    )

try:
    with open(PUBLIC_KEY_PATH, "r") as f:
        JWT_PUBLIC_KEY = f.read()
except FileNotFoundError:
    raise RuntimeError(
        f"Public key not found at {PUBLIC_KEY_PATH}. "
        "Run 'python3 generate_keys.py' to generate RSA keys."
    )
