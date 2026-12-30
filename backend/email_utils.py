"""
Email verification and password-reset link delivery.

Email sending is DISABLED. In dev/demo mode, all links are returned directly
in the API response (as 'dev_verification_link') so the full auth flow works
without any SMTP server.  The link is also logged to the server console.

If you want to enable real email in the future, re-add SMTP configuration here.
"""

import os
from dotenv import load_dotenv

load_dotenv()

APP_BASE_URL = os.getenv("APP_BASE_URL", "http://127.0.0.1:8000").strip().rstrip("/")

# Email is permanently in dev-mode (no SMTP configured).
EMAIL_CONFIGURED = False


def send_verification_email(to_email: str, name: str, token: str) -> bool:
    """Logs the verification link to console and returns False (not sent via email)."""
    link = f"{APP_BASE_URL}/?verify={token}"
    print("\n" + "=" * 70)
    print(f"[DEV MODE] Email verification for: {to_email}")
    print(f"Verification link: {link}")
    print("=" * 70 + "\n")
    return False


def send_reset_email(to_email: str, name: str, token: str) -> bool:
    """Logs the password-reset link to console and returns False (not sent via email)."""
    link = f"{APP_BASE_URL}/?reset={token}"
    print("\n" + "=" * 70)
    print(f"[DEV MODE] Password reset for: {to_email}")
    print(f"Reset link: {link}")
    print("=" * 70 + "\n")
    return False
