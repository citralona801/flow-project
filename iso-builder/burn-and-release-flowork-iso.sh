#!/usr/bin/env bash
# ==============================================================================
# 👑 FLOWORK OS — MASTER USB FLASH & GITHUB RELEASE PIPELINE (v7.3.0)
# Safely wipes target USB flashdisk (/dev/sda), builds Live ISO,
# burns bootable ISO to flashdisk, and publishes v7.3.0 release to GitHub.
# ==============================================================================
set -euo pipefail

# ANSI HUD Colors
BOLD="\033[1m"
GREEN="\033[38;2;0;255;102m"
CYAN="\033[38;2;0;242;254m"
AMBER="\033[38;2;255;184;0m"
RED="\033[38;2;255;51;102m"
RESET="\033[0m"

echo -e "${BOLD}${CYAN}================================================================${RESET}"
echo -e "${BOLD}${GREEN}  👑 FLOWORK OS — USB MASTERING & RELEASE PIPELINE (v7.3.0)     ${RESET}"
echo -e "${BOLD}${CYAN}================================================================${RESET}"

# Strict Root Check for Hardware Disk Operations
if [ "${EUID:-$(id -u)}" -ne 0 ]; then
    echo -e "${RED}[ERROR] This script must be run with sudo/root to wipe and flash /dev/sda!${RESET}" >&2
    echo -e "${AMBER}Usage: sudo $0${RESET}" >&2
    exit 1
fi

TARGET_DEV="/dev/sda"
REAL_USER="${SUDO_USER:-awenkaudico}"
REAL_HOME="$(getent passwd "$REAL_USER" | cut -d: -f6)"
OUTPUT_DIR="${REAL_HOME}/Downloads/flowork-iso-build"
ISO_NAME="FloworkOS-1.0-x86_64-Sovereign-Rust.iso"
FINAL_ISO="${OUTPUT_DIR}/${ISO_NAME}"
TAG="v7.3.0"

# 1. HARDWARE SAFETY CHECK
echo -e "\n${BOLD}${CYAN}[STAGE 1/4] Hardware & Block Device Safety Audit...${RESET}"
if [ ! -b "$TARGET_DEV" ]; then
    echo -e "${RED}[FATAL] Target block device ${TARGET_DEV} does not exist!${RESET}" >&2
    exit 1
fi

DEV_TRAN="$(lsblk -no TRAN "$TARGET_DEV" 2>/dev/null | head -n 1 || true)"
if [ "$DEV_TRAN" != "usb" ]; then
    echo -e "${RED}[FATAL SECURITY SHIELD] ${TARGET_DEV} is NOT a USB device (detected transport: '${DEV_TRAN}')!${RESET}" >&2
    echo -e "${RED}Refusing operation to protect internal system disks.${RESET}" >&2
    exit 1
fi

if grep -qE "(${TARGET_DEV}|${TARGET_DEV}[0-9])" /proc/mounts | grep -qE "\s(/|/boot|/home)\s"; then
    echo -e "${RED}[FATAL SECURITY SHIELD] ${TARGET_DEV} is mounted as system root/boot/home! Aborting.${RESET}" >&2
    exit 1
fi

DEV_SIZE="$(lsblk -no SIZE "$TARGET_DEV" 2>/dev/null | head -n 1 || true)"
DEV_MODEL="$(lsblk -no MODEL "$TARGET_DEV" 2>/dev/null | head -n 1 || true)"
echo -e "${GREEN}✓ Target USB Verified: ${TARGET_DEV} (${DEV_SIZE}, Model: ${DEV_MODEL})${RESET}"

# 2. UNMOUNT & WIPE FLASHDISK
echo -e "\n${BOLD}${CYAN}[STAGE 2/4] Unmounting and Wiping ${TARGET_DEV}...${RESET}"
for part in $(ls "${TARGET_DEV}"* 2>/dev/null || true); do
    if grep -q "^${part} " /proc/mounts 2>/dev/null; then
        echo -e "${AMBER}→ Unmounting ${part}...${RESET}"
        umount -f "$part" 2>/dev/null || true
    fi
done

echo -e "${CYAN}→ Wiping filesystem signatures and partition tables on ${TARGET_DEV}...${RESET}"
wipefs -a -f "$TARGET_DEV" 2>/dev/null || true
dd if=/dev/zero of="$TARGET_DEV" bs=1M count=100 conv=fsync status=none
partprobe "$TARGET_DEV" 2>/dev/null || true
echo -e "${GREEN}✓ Flashdisk ${TARGET_DEV} wiped clean successfully.${RESET}"

# 3. BUILD PRODUCTION LIVE ISO
echo -e "\n${BOLD}${CYAN}[STAGE 3/4] Building Flowork OS Production Live ISO...${RESET}"
/opt/floworkos/iso-builder/build-live-iso.sh build

if [ ! -f "$FINAL_ISO" ]; then
    echo -e "${RED}[FATAL] Expected ISO output not found at: ${FINAL_ISO}${RESET}" >&2
    exit 1
fi

ISO_SIZE="$(du -h "$FINAL_ISO" | cut -f1)"
echo -e "${GREEN}✓ Production Live ISO built successfully: ${FINAL_ISO} (${ISO_SIZE})${RESET}"

# 4. FLASH ISO DIRECTLY TO FLASHDISK
echo -e "\n${BOLD}${CYAN}[STAGE 4/5] Flashing ISO to ${TARGET_DEV} (Bootable Live USB)...${RESET}"
echo -e "${CYAN}→ Writing ${FINAL_ISO} to ${TARGET_DEV}...${RESET}"
dd if="$FINAL_ISO" of="$TARGET_DEV" bs=4M status=progress conv=fsync oflag=direct
sync
echo -e "${GREEN}✓ Flashdisk ${TARGET_DEV} flashed and synced successfully! Bootable Live USB is ready.${RESET}"

# 5. ATOMIC GITHUB RELEASE (v7.3.0)
echo -e "\n${BOLD}${CYAN}[STAGE 5/5] Publishing Release ${TAG} to GitHub...${RESET}"
NOTES_FILE="/var/tmp/${TAG}-release-notes.md"
cat << 'EOF_NOTES' > "$NOTES_FILE"
# 👑 Flowork OS v7.3.0 Sovereign Rust Edition (Hardened & Repaired)

## 🌟 What's New in v7.3.0

### 🚀 Universal Android Subsystem & GPU Auto-Detection
- **SwiftShader CPU Software Rasterizer**: Automatically detects systems without discrete GPUs or running older Intel integrated graphics (Core i3/i5 Ivy Bridge HD 2500/4000), eliminating gfxstream crashes.
- **Hardware Virtualization Guard**: Automatically audits Intel VT-x / AMD-V state in BIOS and provides clear instructions and notifications if disabled.
- **Dynamic OOM Memory Scaling**: Scales Android memory allocations safely (1536M on <=4GB RAM machines, 2048M on 8GB machines) preventing Linux kernel OOM kills.
- **Self-Healing Instant Fallback**: Automatically intercepts QEMU startup crashes and falls back to SwiftShader CPU rendering instantly.
- **New CLI Command (flowork-apk gpu)**: Easily inspect or manually toggle GPU modes (swiftshader, host, auto).

### 📦 Sovereign On-Demand Hydration Engine (flowork-hydrate)
- **Automated Decoupled Subsystem Hydrator**: Rapid multi-connection download and verification of heavy release packages (Android Subsystem, Wine-Staging & FL Studio, OpenScreen, Audacity OpenVINO, Social Auto Upload).
- **Cryptographic SHA-256 Validation**: Strictly enforces checksum verification before archive decompression.
- **Automated Update Integration**: Integrated directly into flowork-update --hydrate and flowork-on-demand.

### ⚡ Content-Addressable Delta OTA & URL Fragment Fix
- **URL-Safe Encoding**: Resolved raw fragment truncation on system files containing # (e.g. shellprocess_bug-LP#1829805.conf), ensuring 100% batch download success.
- **Multi-threaded Concurrency**: Concurrency elevated to 12 worker threads for 2x faster delta updates.

### 🌐 Official Website & Agentic SEO/GEO
- **Cloudflare Pages Production Deployment**: Official landing page live at https://floworkos.com with 100/100 Agentic SEO/GEO score.
- **Official Sovereign Vector Emblem**: Responsive pure optical crystal glass UI featuring official vector branding across all screen viewports.

### 🪟 Sovereign Desktop & Direct Hardware Windowing
- **Option B Solidified**: Direct QEMU hardware display reparenting for DRM / FLAG_SECURE video apps (Melolo), paired with Scrcpy v3 virtual displays for standard apps.
- **Window Controls & Free Resize**: Full native titlebar buttons ([-], [□], [X]), independent edge drag-resizing, and smooth window repositioning.
- **Total Silence on Close**: Immediate audio session pause and process force-stop preventing background audio leaks.
EOF_NOTES
chown "$REAL_USER:$REAL_USER" "$NOTES_FILE" 2>/dev/null || true

# Run release-iso.sh as the real non-root user with --update so existing v7.3.0 is cleanly refreshed
su - "$REAL_USER" -c "/opt/floworkos/iso-builder/release-iso.sh ${TAG} --update --iso '${FINAL_ISO}' --notes-file '${NOTES_FILE}' --title 'Flowork OS ${TAG} (Sovereign Rust Kernel Hardened Release)'"

echo -e "\n${BOLD}${GREEN}================================================================${RESET}"
echo -e "${BOLD}${GREEN}  👑 ALL OPERATIONS COMPLETED WITH EXIT CODE 0!                 ${RESET}"
echo -e "${BOLD}${GREEN}  1. Flashdisk /dev/sda wiped clean                             ${RESET}"
echo -e "${BOLD}${GREEN}  2. Live ISO built: ${FINAL_ISO}                               ${RESET}"
echo -e "${BOLD}${GREEN}  3. Bootable USB written to /dev/sda                           ${RESET}"
echo -e "${BOLD}${GREEN}  4. Official GitHub Release ${TAG} updated successfully!        ${RESET}"
echo -e "${BOLD}${GREEN}================================================================${RESET}"
