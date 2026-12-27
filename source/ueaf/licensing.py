# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""Commercial licensing and entitlement enforcement (Gate S10).

Licenses are JSON documents signed with HMAC-SHA256. The signing key lives in
a local key file (0600). This is entitlement enforcement for the platform's
own capabilities, not DRM; core safety functions never depend on it.
"""
import hashlib, hmac, json, pathlib, time
EDITIONS = {
    "developer":  {"project:generate", "factory:build", "factory:test"},
    "professional": {"project:generate", "factory:build", "factory:test", "workflow:orchestrate", "security:scan"},
    "enterprise": {"project:generate", "factory:build", "factory:test", "workflow:orchestrate", "security:scan",
                   "policy:enforce", "artifact:provenance", "supervisor:recover", "audit:evidence"},
    "oem": {"project:generate", "factory:build", "factory:test", "workflow:orchestrate"},
}
class LicenseManager:
    def __init__(self, key_path):
        self.key_path = pathlib.Path(key_path)
        if not self.key_path.exists():
            self.key_path.parent.mkdir(parents=True, exist_ok=True)
            self.key_path.write_bytes(hashlib.sha256(b"ueaf-dev-key" + str(time.time()).encode()).digest())
            self.key_path.chmod(0o600)
        self._key = self.key_path.read_bytes()
    def _sign(self, payload):
        body = json.dumps(payload, sort_keys=True).encode()
        return hmac.new(self._key, body, hashlib.sha256).hexdigest()
    def issue(self, edition, licensee, days=365):
        if edition not in EDITIONS: raise ValueError(f"unknown edition {edition}")
        payload = {"edition": edition, "licensee": licensee,
                   "capabilities": sorted(EDITIONS[edition]),
                   "expires": int(time.time()) + days * 86400}
        return {**payload, "signature": self._sign(payload)}
    def verify(self, license_doc):
        payload = {k: v for k, v in license_doc.items() if k != "signature"}
        if not hmac.compare_digest(self._sign(payload), license_doc.get("signature", "")):
            return False, "signature invalid"
        if payload["expires"] < int(time.time()): return False, "license expired"
        return True, "valid"
    def entitled(self, license_doc, capability):
        ok, _ = self.verify(license_doc)
        return ok and capability in license_doc.get("capabilities", [])
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
