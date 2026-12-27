# SEC-01 — Exposed SSH Credential: Resolution & Rotation Record

Copyright © 2026 Devin B. Royal. All Rights Reserved.

## The exposed credential (public identifiers only — no key material)

- Type: OpenSSH Ed25519 **private** key, file name `ssh.key`
- Public fingerprint: `SHA256:3twstMKuy18xdoSprHDYUIhFc5nuWB+1bJlqgbWAXCM`
- Key comment: `devin-royal@programmer.net`
- Origin: `enterprise_automation.zip` inside Archive 2.0 (October 2025
  per-corporation automation bundle), found during the 2026-10-30 audit.
- Exposure assessment: the key must be treated as **compromised**. Anyone who
  ever received Archive 2.0 (or the nested `enterprise_automation.zip`) could
  have extracted and kept it. Deleting local copies does **not** undo that;
  only rotation (revoking trust in the old public key everywhere) resolves it.

## Resolution executed in this environment (2026-10-30, verified)

1. **Loose copies destroyed.** The only extracted copy,
   `archive-2-0-audit/unpacked/…/_unzipped_enterprise_automation/ssh.key`
   (fingerprint re-verified before destruction) and its `ssh.key.pub`, were
   removed with `shred -u` (3-pass overwrite + rename-obfuscation + unlink).
2. **Working archive cleaned.** `ssh.key`, `ssh.key.pub`, and the
   `__MACOSX/._ssh.key.pub` stub were deleted from the working copy of
   `enterprise_automation.zip`; `unzip -l` now shows zero ssh entries and a
   tree-wide grep for `BEGIN OPENSSH PRIVATE KEY` outside `.venv` finds none.
3. **Deliverables verified clean.** `Archive-2.0-CLEANED.zip` and
   `JAVA1KIND-UEAF-TECHNICAL-ALPHA-v0.1.0.zip` contain no key entries
   (checked 2026-10-30); the UEAF v0.2 tree is covered by an automated
   no-private-key test in the test suite.
4. **This VM does not trust the key.** `~/.ssh/authorized_keys` does not exist
   on this VM and no entry anywhere under `~/.ssh/` references the key
   comment — verified 2026-10-30.
5. **Original evidence retained, restricted.** The untouched original
   `archive-2-0-audit/raw/ORIGINAL.zip` (SHA-256 `e0176eb0…`, unchanged) still
   contains the key deep inside its nested zips. Its permissions were tightened
   to `600`. It is preserved solely as audit evidence. **Owner decision
   requested:** once rotation is confirmed complete (step below), authorize
   shredding this original too — after rotation the key is cryptographically
   worthless, and the file becomes pure liability.

## Rotation — owner steps on systems Muse cannot reach (REQUIRED)

Rotation is complete only when the **old public key is removed from every
system that trusts it**. Muse has no access to those systems (Devin's Mac,
any servers/GitHub/GitLab accounts where the key may be installed), so this
half is documented, scripted, and **pending owner execution**:

1. Run `security/rotate-ssh-key-mac.sh` on the Mac. It generates a NEW
   Ed25519 keypair (`~/.ssh/id_ed25519_java1kind_2026`, passphrase prompted,
   never printed or stored by the script beyond ssh-keygen itself) and prints
   the NEW fingerprint + public key for installation.
2. Install the NEW public key everywhere the old one was used
   (`~/.ssh/authorized_keys` on each host; GitHub/GitLab/Bitbucket SSH key
   settings; any cloud console key registries). Test login with the new key
   **before** removing the old one, host by host.
3. Remove the OLD public key everywhere: the script includes a finder that
   lists any `authorized_keys` line whose fingerprint equals
   `SHA256:3twstMKuy18xdoSprHDYUIhFc5nuWB+1bJlqgbWAXCM`, and the exact
   `ssh-keygen -R` / line-removal commands. On GitHub: Settings → SSH and GPG
   keys → delete the entry with that fingerprint.
4. Reply confirming completion (and on which systems) so this record can be
   closed and the ORIGINAL.zip destruction decision can be taken.

## Status

| Item | Status |
|---|---|
| Local loose copies | ✅ DESTROYED (verified 2026-10-30) |
| Working archives / deliverables | ✅ CLEAN (verified 2026-10-30) |
| This VM trust | ✅ NEVER TRUSTED (verified) |
| Replacement keypair | ⏳ Script prepared; generation is owner-side |
| Old-key revocation on owner systems | ⏳ PENDING OWNER — rotation not complete until confirmed |
| ORIGINAL.zip destruction | ⏳ Owner decision after revocation |

Until revocation is confirmed, SEC-01 remains **OPEN — locally contained,
externally unrevoked**. No document may claim the credential is "rotated"
before that confirmation.

Copyright © 2026 Devin B. Royal. All Rights Reserved.
