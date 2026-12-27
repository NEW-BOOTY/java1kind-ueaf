# Capability Matrix — UEAF v0.2.0

Copyright © 2026 Devin B. Royal. All Rights Reserved.

| Capability | Provider(s) | Status |
|---|---|---|
| project:generate | jaxnexus, hackpulse, lambdaloom, oracleforge | Implemented + tested (oracleforge: generate + source validation only) |
| factory:build / factory:test | jaxnexus, hackpulse, lambdaloom | Implemented + tested, executed in the namespace sandbox |
| factory:build / factory:test | oracleforge | Implemented, **BLOCKED_DEPENDENCY** (no JDK in this environment) |
| inference:serve | jaxnexus (generated service: /health, /infer) | Implemented + tested |
| telemetry:serve | hackpulse (generated service: /health, /telemetry) | Implemented + tested |
| lambda:invoke | lambdaloom (generated handler: health/sum/echo, API Gateway proxy contract) | Implemented + tested |
| records:serve | oracleforge (generated Java service: /health, /records) | Generated + validated; runtime untested (JDK blocked) |
| execution:isolated | platform sandbox (Linux namespaces) | Implemented + tested (`ueaf sandbox check`) |
| supervisor:service | platform supervisor service (HTTP API, durable state) | Implemented + tested |
| integration:duke | DUKE v0.2.0 via contract `ueaf-duke-rest-v1` | VERIFIED_LOCAL + tested |
| workflow:orchestrate | platform workflow engine | Implemented + tested |
| security:scan | platform security engine | Implemented + tested |
| artifact:provenance | platform artifacts module | Implemented + tested |
| policy:enforce | platform policy engine | Implemented + tested |
| supervisor:recover | platform supervisor (class + service) | Implemented + tested |
| audit:evidence | platform logging + evidence pack | Implemented + tested |
| go/rust/csharp/swift generation | gobazelforge, azureweave, watsonweft, swiftsculpt | Discovered only — BLOCKED_DEPENDENCY (toolchain absent) |

Capability discovery is dynamic: `ueaf capabilities` reads the live registry.

Copyright © 2026 Devin B. Royal. All Rights Reserved.
