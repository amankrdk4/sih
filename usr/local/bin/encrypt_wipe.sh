#!/bin/bash
set -e

if [ -z "$1" ]; then
  echo "Usage: $0 /dev/sdX"
  exit 1
fi

TARGET_DRIVE="$1"
KEY_FILE="/usr/local/bin/luks_key.bin"
mkdir -p "$HOME/Documents"
AUDIT_LOG="$HOME/Documents/audit_$(date +%Y%m%d_%H%M%S).log"
AUDIT_PDF="$HOME/Documents/audit_proof_$(date +%Y%m%d_%H%M%S).pdf"

# Close existing secure_drive mapping if present
if sudo cryptsetup status secure_drive >/dev/null 2>&1; then
    echo "[*] Closing previous mapping /dev/mapper/secure_drive..."
    sudo cryptsetup luksClose secure_drive
fi


if [ ! -f "$KEY_FILE" ]; then
  echo "[!] Key not found. Run generate_key.sh first."
  exit 1
fi

echo "[*] Unmounting all partitions on $TARGET_DRIVE..."
for part in $(lsblk -ln -o NAME "$TARGET_DRIVE" | tail -n +2); do
    mountpoint=$(lsblk -ln -o MOUNTPOINT "/dev/$part")
    if [ -n "$mountpoint" ]; then
        echo "  [-] Unmounting /dev/$part from $mountpoint"
        sudo umount "/dev/$part"
    fi
done


echo "[*] Encrypting $TARGET_DRIVE with LUKS..."
sudo cryptsetup luksFormat "$TARGET_DRIVE" --key-file "$KEY_FILE" -y --batch-mode
sudo cryptsetup luksOpen "$TARGET_DRIVE" secure_drive --key-file "$KEY_FILE"

echo "[*] Secure wiping $TARGET_DRIVE..."
sudo shred -v -n 3 "$TARGET_DRIVE" || sudo blkdiscard "$TARGET_DRIVE"

echo "=== Drive Encryption & Wipe Audit ===" > "$AUDIT_LOG"
echo "Date: $(date)" >> "$AUDIT_LOG"
echo "Target Drive: $TARGET_DRIVE" >> "$AUDIT_LOG"
echo "Encryption Done: $(date)" >> "$AUDIT_LOG"
echo "Secure Wipe Done: $(date)" >> "$AUDIT_LOG"

mkdir -p "$HOME/Documents"
pandoc "$AUDIT_LOG" -o "$AUDIT_PDF" --pdf-engine=wkhtmltopdf
echo "[+] PDF audit created at $AUDIT_PDF"


