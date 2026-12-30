<div align="center">

# X1600 \`aa-proxy-rs\`

**Open-source Wireless Android Auto on generic Ingenic X1600 (MIPS32) + AIC8800D80 dongles**

![Arch](https://img.shields.io/badge/Arch-MIPS32LE%20(musl)-orange?style=flat-square)
![SoC](https://img.shields.io/badge/SoC-Ingenic%20X1600-blue?style=flat-square)
![RAM](https://img.shields.io/badge/RAM-64%20MB-informational?style=flat-square)
![Status](https://img.shields.io/badge/Status-Tested%20in%20Car-brightgreen?style=flat-square)

</div>

---

## Overview

A working port and repackaged firmware image of [\`aa-proxy-rs\`](https://github.com/aa-proxy/aa-proxy-rs) for generic **Ingenic X1600 / AIC8800D80** wireless dongles (including unbranded clones running Carlinkit's Linux/EROFS stack).

The proprietary \`catplay_c2a\` stack and \`g_iphone.ko\` module are replaced with a lean, cross-compiled \`mipsel-unknown-linux-musl\` build of \`aa-proxy-rs\`—giving you full SSH access, transparent logs, and customizable wireless Android Auto.

---

## Hardware & Firmware Specs

| Component | Details |
| :--- | :--- |
| **SoC / Architecture** | Ingenic X1600 (\`mipsel-unknown-linux-musl\`, MIPS32) |
| **Wi-Fi / Bluetooth** | AIC8800D80 (SDIO) |
| **Memory** | 64 MB RAM (~55 MB usable, ~19 MB free under load) |
| **USB Controller** | \`dwc2\` (\`13500000.usb\`) with USB FunctionFS (AOA 2.0) |
| **Root Filesystem** | EROFS (read-only, compressed with LZ4HC) |
| **Persistent Storage** | JFFS2 (\`mtd2\`) with UBIFS fallback |

---

## The Two Fixes That Made It Work

If you are porting \`aa-proxy-rs\` to an X1600 dongle from scratch, two things will block USB enumeration out of the box:

1. **Disable \`g_iphone.ko\`**  
   The stock firmware loads \`g_iphone.ko\` early in boot, which hogs \`13500000.usb\` and prevents FunctionFS (\`configfs\`) from binding the Android Open Accessory gadget (\`18d1:2d00\`).

2. **Force the USB Role Switch to \`device\`**  
   Without \`g_iphone.ko\` loaded, the \`dwc2\` port stays in \`role = none\`, causing the kernel to refuse D+ pull-up with:
   \`\`\`text
   dwc2 13500000.usb: dwc2_hsotg_core_connect: lack of BSESVLD
   \`\`\`
   Adding this line to \`/etc/init.d/catplay\` before launching \`aa-proxy-rs\` resolves it automatically on every cold boot:
   \`\`\`sh
   [ -e /sys/class/usb_role/13500000.usb-role-switch/role ] && echo device > /sys/class/usb_role/13500000.usb-role-switch/role
   \`\`\`

---

## Repository Structure

\`\`\`text
X1600-aa-proxy-rs/
├── binaries/
│   └── aa-proxy-rs-mipsel    # Cross-compiled MIPS32 binary
├── configs/
│   ├── catplay.init          # Patched /etc/init.d/catplay (usb_role fix)
│   ├── config.toml           # Working aa-proxy-rs config (dhu = false)
│   └── mtd1.its              # FIT image definition for mkimage
├── scripts/
│   └── build_ota.py          # Packs boot0 + FIT + persist.jffs2 into .c2aota
└── release/                  # Local only (gitignored) — attach to GitHub Releases
    ├── custom-aa-v4.c2aota
    └── rootfs-clean.erofs
\`\`\`

---

## Quick Start: Flashing the OTA Image

> **Note:** Grab \`custom-aa-v4.c2aota\` from the **Releases** page (excluded from Git history due to size).

1. **Boot the dongle into Ingenic USB BOOT recovery mode (\`a108:eaef\`)**  
   Over SSH on the running dongle:
   \`\`\`sh
   ssh root@192.168.50.2 'carlinkit_otalib usboot'
   \`\`\`
   *(Fallback if \`carlinkit_otalib\` is missing:)*
   \`\`\`sh
   ssh root@192.168.50.2 'devmem 0x100000cc 32 0x42575302; echo wdt > /proc/jz/reset/reset'
   \`\`\`

2. **Verify recovery mode on your host PC:**
   \`\`\`sh
   lsusb | grep -i a108
   # Expected: ID a108:eaef Ingenic Semiconductor Co.,Ltd Ingenic USB BOOT DEVICE
   \`\`\`

3. **Flash while preserving persistent storage:**
   \`\`\`sh
   python3 wizard.py --already-fel --ota custom-aa-v4.c2aota --keep-persist
   \`\`\`

4. **First boot & pairing:**
   * Wait ~30–35 seconds for Wi-Fi (\`C2A_AP\`) and Bluetooth (\`aa-proxy\`) to come up.
   * Pair your phone to **\`aa-proxy\`** over Bluetooth and accept the Android Auto prompt.
   * Check that the role switch persisted:
     \`\`\`sh
     ssh root@192.168.50.2 'cat /sys/class/usb_role/13500000.usb-role-switch/role'
     # Expected: device
     \`\`\`

---

## Rebuilding from Source

\`\`\`sh
# 1. Repack EROFS rootfs
mkfs.erofs -zlz4hc,12 -C65536 -E fragments,dedupe --all-root rootfs-clean.erofs /tmp/erofs_build

# 2. Wrap kernel + DTB + rootfs into FIT image
mkimage -f configs/mtd1.its -E -B 0x1000 mtd1-fit-v4.bin

# 3. Build flashable .c2aota package
python3 scripts/build_ota.py boot0.bin mtd1-fit-v4.bin persist.jffs2 release/custom-aa-v4.c2aota
\`\`\`

---

## Verification Status

- [x] \`dhu = false\` production config verified
- [x] Cold-boot USB role-switch (\`device\`) persists automatically
- [x] USB FunctionFS (\`18d1:2d00\` Google Accessory) enumerates on Linux after BT/Wi-Fi handshake
- [x] Desktop Head Unit (DHU) session verified
- [x] End-to-end wireless Android Auto tested in a real car

---

## Credits

* [\`aa-proxy-rs\`](https://github.com/aa-proxy/aa-proxy-rs) — the Rust wireless Android Auto proxy making this possible.
* [\`x1600-aic8800d80\`](https://github.com/catplay/x1600-aic8800d80) — recovery and flashing utilities (\`wizard.py\`).

---

## Disclaimer

This firmware is provided as-is for educational and interoperability purposes. Flashing custom images always carries a risk of bricking hardware—make sure you know how to enter \`a108:eaef\` recovery mode before modifying your device.
