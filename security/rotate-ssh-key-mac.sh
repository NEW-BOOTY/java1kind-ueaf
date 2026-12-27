#!/usr/bin/env bash
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
# SEC-01 rotation helper for Devin's Mac — run LOCALLY on the Mac, never remotely.
#
# What it does:
#   1. Generates a NEW Ed25519 keypair at ~/.ssh/id_ed25519_java1kind_2026
#      (ssh-keygen prompts you for a passphrase; nothing is printed or logged here).
#   2. Prints the NEW fingerprint + public key so you can install it.
#   3. Scans ~/.ssh/authorized_keys on THIS Mac for the EXPOSED old key and
#      shows (does not run) the removal command.
# What it never does: delete keys, edit authorized_keys, or contact any server.
# The old key must also be removed on every remote host / GitHub / GitLab —
# see SEC-01-CREDENTIAL-ROTATION.md for the full checklist.
set -euo pipefail

OLD_FP="SHA256:3twstMKuy18xdoSprHDYUIhFc5nuWB+1bJlqgbWAXCM"
NEW_KEY="$HOME/.ssh/id_ed25519_java1kind_2026"

if [ -e "$NEW_KEY" ]; then
  echo "Refusing to overwrite existing $NEW_KEY" >&2
  echo "If you already generated the replacement, install its .pub and skip to revocation." >&2
  exit 1
fi

echo "Generating new Ed25519 keypair: $NEW_KEY"
ssh-keygen -t ed25519 -f "$NEW_KEY" -C "devin-royal@programmer.net (2026 rotation, replaces exposed SEC-01 key)"
chmod 600 "$NEW_KEY"; chmod 644 "$NEW_KEY.pub"

echo
echo "NEW fingerprint (record this):"
ssh-keygen -lf "$NEW_KEY.pub"
echo
echo "NEW public key (install this everywhere the old key was used):"
cat "$NEW_KEY.pub"

echo
echo "Checking this Mac's ~/.ssh/authorized_keys for the EXPOSED key ($OLD_FP)…"
if [ -f "$HOME/.ssh/authorized_keys" ]; then
  FOUND=0
  while IFS= read -r line; do
    [ -z "$line" ] && continue
    fp="$(printf '%s\n' "$line" | ssh-keygen -lf /dev/stdin 2>/dev/null | awk '{print $2}' || true)"
    if [ "$fp" = "$OLD_FP" ]; then
      FOUND=1
      echo "  FOUND exposed key line. Remove it with:"
      echo "    grep -v 'devin-royal@programmer.net' ~/.ssh/authorized_keys > ~/.ssh/ak.tmp \\"
      echo "      # FIRST eyeball ak.tmp, verify only the old key is removed, THEN:"
      echo "      # mv ~/.ssh/ak.tmp ~/.ssh/authorized_keys && chmod 600 ~/.ssh/authorized_keys"
    fi
  done < "$HOME/.ssh/authorized_keys"
  [ "$FOUND" -eq 0 ] && echo "  Not present in this Mac's authorized_keys."
else
  echo "  No ~/.ssh/authorized_keys on this Mac."
fi

echo
echo "Next (manual, per SEC-01-CREDENTIAL-ROTATION.md):"
echo "  1. Install the NEW public key on every host/service; test login with:"
echo "       ssh -i $NEW_KEY <host>"
echo "  2. Only after the new key works, remove the OLD key (fingerprint $OLD_FP)"
echo "     from every authorized_keys and from GitHub/GitLab SSH key settings."
echo "  3. Tell Muse 'SEC-01 rotation confirmed' with the systems covered."
# Copyright © 2026 Devin B. Royal. All Rights Reserved.
