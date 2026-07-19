from typing import Any, Dict, Optional, Tuple


def normalize_account_name(username: Optional[str]) -> str:
    if username is None:
        return ""
    return username.strip().lower()


def authenticate_account(
    username: Optional[str],
    password: Optional[str],
    accounts: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    account_map = accounts or {}
    normalized_username = normalize_account_name(username)

    if not normalized_username:
        return None, "Please select an account before signing in."

    account = account_map.get(normalized_username)
    if not account:
        return None, "Please select a valid account."

    if password is None or password == "":
        return None, "Please enter your password."

    if password != account.get("password"):
        return None, "Invalid password. Please try again."

    return account, None


def build_login_context(
    next_value: Optional[str] = None,
    message: Optional[str] = None,
    error: Optional[str] = None,
) -> Dict[str, Optional[str]]:
    return {"next": next_value, "message": message, "error": error}


def resolve_next_path(next_value: Optional[str], fallback_path: str = "/admin/dashboard") -> str:
    if not next_value:
        return fallback_path

    candidate = next_value.strip()
    if not candidate:
        return fallback_path

    if candidate.startswith("//") or "://" in candidate:
        return fallback_path

    if not candidate.startswith("/"):
        candidate = f"/{candidate}"

    return candidate
