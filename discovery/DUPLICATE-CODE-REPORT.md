# Duplicate Code Report — Archive 2.0

Copyright © Devin B. Royal. All Rights Reserved.

Measured during the 2026-10-30 audit (SHA-256 content comparison, dependencies excluded where noted):

- **5,726 files / 83.3 MB** unpacked, of which only **721 files are own code** once `node_modules/`, `.venv/`, `.git/`, `target/`, and `__pycache__` are excluded.
- **549 duplicate-content groups** covering **1,445 files** (non-empty files).
- The `enterprise_automation/get_paid/` folder is a **byte-identical copy** of the outer Forge folder: 190 of 191 files hash-identical (the exception is a filename-encoding variant of the copyright notice).
- The same 8 corporation frameworks exist in **three generations**: (1) Forge generator folders, (2) `enterprise_automation/` per-corp folders, (3) individual `*_enterprise_framework.zip` packages. The Meta-Builder design (Chimera/Sentry/Aegis/Veritas/Synergy/Clarity/Orchard/Connect) is a fourth, parallel naming of the same 8 targets.
- `meta_enterprise_framework.zip` (16.3 MB) duplicates the whole bundle's weight in dependencies: a bundled Python 3.14 `.venv` (incl. a 5.0 MB `pydantic_core` macOS binary) and a full Apollo `node_modules` tree.
- Oracle's individual package contains each file **twice** (package root and nested folder, identical hashes).

**Disposition:** the platform keeps one canonical implementation per factory (modernized), one registry, and one set of engines. Duplicates are preserved only in the original archive as evidence.
