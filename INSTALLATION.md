# Installation

Prerequisites: Python 3.12+ (stdlib only — no pip installs), Node 24 (HackPulse factory only). No other dependencies. No Docker required.

1. Unzip the package; `cd JAVA1KIND-UEAF`.
2. Verify: `python3 -m unittest discover -s tests` → expect `OK` (30 tests).
3. Run the demonstration: `./deployment/start.sh demo`.
4. Optional (never required): `deployment/Dockerfile` builds an equivalent container image.

Toolchains for the six discovered factories (JDK, Go, Rust, .NET, Swift, HHVM) are **not** installed by UEAF. `ueaf toolchain <language>` prints the exact structured diagnostic and remediation; installation is an owner-authorized action.
