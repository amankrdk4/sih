#!/bin/bash
set -e
KEY_FILE="/usr/local/bin/luks_key.bin"

echo "[*] Generating 32-byte random software key..."
head -c 32 /dev/urandom > "$KEY_FILE"
chmod 600 "$KEY_FILE"
echo "[+] Software key ready at $KEY_FILE"

