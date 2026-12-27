# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""Identity and RBAC (Gate S7). Tokens are stored only as SHA-256 hashes."""
import hashlib, secrets
from .errors import AuthorizationError
ROLES = {
    "admin":    {"*"},
    "operator": {"workflow:run", "factory:generate", "factory:build", "factory:test", "artifact:verify", "security:scan"},
    "auditor":  {"artifact:verify", "security:scan", "registry:read"},
    "viewer":   {"registry:read"},
}
class IdentityService:
    def __init__(self):
        self._users = {}  # name -> {"role": role, "token_hash": str}
    def create_user(self, name, role):
        if role not in ROLES: raise ValueError(f"unknown role {role}")
        token = secrets.token_hex(16)
        self._users[name] = {"role": role, "token_hash": hashlib.sha256(token.encode()).hexdigest()}
        return token
    def authenticate(self, name, token):
        u = self._users.get(name)
        if not u or u["token_hash"] != hashlib.sha256(token.encode()).hexdigest():
            raise AuthorizationError(f"authentication failed for {name}")
        return u["role"]
    def authorize(self, name, token, permission):
        role = self.authenticate(name, token)
        perms = ROLES[role]
        if "*" not in perms and permission not in perms:
            raise AuthorizationError(f"role {role} lacks permission {permission}")
        return True
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
