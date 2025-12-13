"""
Script to generate RSA256 private and public keys for JWT authentication.
Run this once to generate your keys, then delete this script for security.
"""

from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.backends import default_backend
import os


def generate_rsa_keys():
    """Generate RSA private and public key pair for JWT"""

    # Generate private key
    private_key = rsa.generate_private_key(
        public_exponent=65537, key_size=2048, backend=default_backend()
    )

    # Get private key in PEM format
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )

    # Get public key
    public_key = private_key.public_key()

    # Get public key in PEM format
    public_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    # Save private key
    with open("private_key.pem", "wb") as f:
        f.write(private_pem)
    print("✅ Private key saved to: private_key.pem")

    # Save public key
    with open("public_key.pem", "wb") as f:
        f.write(public_pem)
    print("✅ Public key saved to: public_key.pem")

    # Create .gitignore entry if it doesn't exist
    gitignore_path = ".gitignore"
    gitignore_entries = ["private_key.pem", "public_key.pem", "*.pem"]

    existing_entries = set()
    if os.path.exists(gitignore_path):
        with open(gitignore_path, "r") as f:
            existing_entries = set(line.strip() for line in f if line.strip())

    new_entries = [
        entry for entry in gitignore_entries if entry not in existing_entries
    ]

    if new_entries:
        with open(gitignore_path, "a") as f:
            f.write("\n# JWT RSA Keys\n")
            for entry in new_entries:
                f.write(f"{entry}\n")
        print(f"✅ Added {', '.join(new_entries)} to .gitignore")

    print("\n" + "=" * 60)
    print("🔐 RSA Key Pair Generated Successfully!")
    print("=" * 60)
    print("\n📝 Next Steps:")
    print("1. Keep private_key.pem SECRET - never commit to git")
    print("2. Update config.py to load these keys")
    print("3. Update routes/auth.py to use RS256 algorithm")
    print("4. Delete this script (generate_keys.py) after use")
    print("\n⚠️  IMPORTANT: Backup your private key securely!")
    print("   If you lose it, all existing tokens will be invalid.")
    print("=" * 60)


if __name__ == "__main__":
    generate_rsa_keys()
