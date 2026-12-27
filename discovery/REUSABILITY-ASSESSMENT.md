# Reusability Assessment

**REUSE** — Corporation package structure (setup + Dockerfile + Makefile + Ansible/Terraform/CI stubs per target) as the *template shape* for UEAF factory-generated projects; the per-corporation design document (`for-each-corporation-design.txt`, 15.5 KB) as the problem map behind the 8 Meta-Builder project definitions.

**REFACTOR** — OracleForge, AzureWeave, GoBazelForge, WatsonWeft, LambdaLoom: generator concepts retained in the registry as discovered components; implementations to be modernized one at a time behind the UEAF component contract when their toolchains are available. In UEAF v0.1 they are registered, contract-described, and toolchain-diagnosed — not executed.

**REBUILD** — JAXNexus (Python) and HackPulse (Node): rebuilt as UEAF factories with stdlib-only generated services, real builds, and real tests, because their ecosystems (Python 3.12, Node 24) are the ones actually available and verifiable in the build environment.

**ISOLATE** — Enterprise Meta-Builder (functional shell, simulated audits — kept as a standalone legacy tool, not a platform engine); SwiftSculpt (macOS-bound); Framework.pdf (unreadable).

**DEPRECATE** — Enterprise Automation bundle as a distribution (superseded; retained as evidence).

**REJECT** — tsschecker (third-party GPL, not owner IP); the bundled `.venv`/`node_modules` as source (build artifacts).
