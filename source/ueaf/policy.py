# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""Shared policy engine (Gate S2): one policy set, enforced for every component."""
from .errors import PolicyDenied
class PolicyEngine:
    def __init__(self):
        self.rules = [
            ("deny_secrets_in_artifacts", "Artifacts must not contain secret material"),
            ("deny_unlicensed_capability", "Capability must be covered by a valid entitlement"),
            ("deny_missing_toolchain", "Execution requires a present toolchain"),
            ("require_approval_for_deploy", "Deploy actions require an approval checkpoint"),
        ]
    def evaluate(self, check, context):
        """check: rule name; context: dict. Returns True or raises PolicyDenied."""
        if check == "deny_secrets_in_artifacts" and context.get("secret_findings"):
            raise PolicyDenied(f"policy deny_secrets_in_artifacts: {len(context['secret_findings'])} secret finding(s)")
        if check == "deny_unlicensed_capability" and not context.get("entitled", False):
            raise PolicyDenied(f"policy deny_unlicensed_capability: {context.get('capability')}")
        if check == "deny_missing_toolchain" and not context.get("toolchain_present", False):
            raise PolicyDenied(f"policy deny_missing_toolchain: {context.get('language')}")
        if check == "require_approval_for_deploy" and context.get("action") == "deploy" and not context.get("approved", False):
            raise PolicyDenied("policy require_approval_for_deploy: deploy without approval")
        return True
    def evaluate_all(self, contexts):
        for check, ctx in contexts: self.evaluate(check, ctx)
        return True
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
