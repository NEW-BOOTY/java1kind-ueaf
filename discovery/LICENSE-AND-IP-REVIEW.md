# License and IP Review — Archive 2.0

Copyright © Devin B. Royal. All Rights Reserved.

- **Owner code:** Source files carry "Copyright © 2025 Devin B. Royal. All Rights Reserved." The Meta-Builder package additionally tags files `SPDX-License-Identifier: Apache-2.0` while its README states the owner remains sole copyright holder and may adjust the licensing model. **Conflict to resolve before any external distribution:** a file cannot be simultaneously "All Rights Reserved" and Apache-2.0 licensed without an explicit grant statement. UEAF treats all Archive 2.0 material as proprietary/all-rights-reserved until the owner rules otherwise; no Archive 2.0 code is published by this project.
- **Third-party code:** `tsschecker` (github.com/1Conan/tsschecker, GPL-family) is bundled inside `enterprise_automation.zip`. It is **not** owner IP, is excluded from the platform and the cleaned bundle, and must never be represented as JAVA1KIND™ work.
- **Bundled dependencies:** the Meta package's `.venv`/`node_modules` contain many third-party packages under their own licenses (metadata only was inspected; no license audit of the dependency tree was performed). They are build artifacts, not platform source, and are not redistributed.
- **Compiled binary:** `metaforge_telemetry` (Mach-O x86_64) has no corresponding source in the archive; provenance unverified. Not executed, not integrated.
- **Trademark caution:** Factory names reference third-party companies (Oracle, Microsoft/Azure, Google, Meta, IBM/Watson, Amazon/Lambda, Apple/Swift, OpenAI/JAX) as *target-ecosystem labels*. No endorsement, partnership, certification, or official compatibility is claimed or implied. External commercial use of these names requires trademark review.
- **Private key:** see SECURITY-FINDINGS.json SEC-01. A credential is not IP; it is excluded everywhere except the preserved original.
