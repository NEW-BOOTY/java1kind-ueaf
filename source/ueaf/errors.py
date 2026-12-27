# Copyright © 2025 Devin B. Royal. All Rights Reserved.
"""UEAF error types."""
class UEAFError(Exception): pass
class ValidationError(UEAFError): pass
class AuthorizationError(UEAFError): pass
class PolicyDenied(UEAFError): pass
class BlockedDependency(UEAFError): pass
class ExecutionFailed(UEAFError): pass
class EntitlementError(UEAFError): pass
# Copyright © 2025 Devin B. Royal. All Rights Reserved.
