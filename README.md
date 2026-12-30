<div align="center">

# X1600 `aa-proxy-rs`

**Open-source Wireless Android Auto on generic Ingenic X1600 (MIPS32) + AIC8800D80 dongles**

![Arch](https://img.shields.io/badge/Arch-MIPS32LE%20(musl)-orange?style=flat-square)
![SoC](https://img.shields.io/badge/SoC-Ingenic%20X1600-blue?style=flat-square)
![RAM](https://img.shields.io/badge/RAM-64%20MB-informational?style=flat-square)
![Status](https://img.shields.io/badge/Status-Tested%20in%20Car-brightgreen?style=flat-square)

</div>

---

## Overview

This repository packages a working port of [`aa-proxy-rs`](https://github.com/aa-proxy/aa-proxy-rs) for generic **Ingenic X1600 / AIC8800D80** wireless dongles (64 MB RAM, MIPS32).

> *(NOTE! This project is currently under development, please flash on your own risk. I will not be held responsible for bricked dongles. If any major issues are faced **POST** flashing, please do open an issue for assistance. Refer to me for guidance on how to flash if instructions seem unclear.)*

> **Important Note on Base Firmware:** This build was created on top of the **CatPlay** firmware (not the factory stock firmware), though it should generally work on compatible X1600 dongles once booted into Ingenic USB BOOT recovery mode (`a108:eaef`).

### Known Limitations
- **WebUI does not work** (`webserver = ""` in `config.toml`). Configuration must be done by editing `/etc/aa-proxy-rs/config.toml` over SSH or rebuilding the EROFS image.
- Not all dongles are Carlinkit-branded, and some units have different internal layouts or IP addresses.

---

## Hardware & Firmware Specs

| Component | Details |
| :--- | :--- |
| **SoC / Architecture** | Ingenic X1600 (`mipsel-unknown-linux-musl`, MIPS32) |
| **Wi-Fi / Bluetooth** | AIC8800D80 (SDIO) |
| **Memory** | 64 MB RAM (~55 MB usable, ~19 MB free under load) |
| **USB Controller** | `dwc2` (`13500000.usb`) with USB FunctionFS (AOA 2.0) |
| **Root Filesystem** | EROFS (read-only, LZ4HC compressed) |
| **Persistent Storage** | JFFS2 (`mtd2`) with UBIFS fallback |

> **IMPORTANT!** If you are unsure whether your dongle is supported, carefully remove the plastic casing and look for the two main chips on the PCB:
- SoC: Must say X1600E (64 MB RAM) or X1600HN (128 MB RAM). The plain X1600 only has 32 MB RAM and likely won't have enough memory for this build.
- Wi-Fi/BT chip: Look for AIC8800D80 (usually right next to the antenna trace). If it has a different wireless chip, Wi-Fi/Bluetooth probably won't work with this image.
---

## How It Was Made (The Two Critical Fixes)

Getting `aa-proxy-rs` to enumerate properly on an X1600 dongle required two fixes on top of the CatPlay base firmware:

1. **Disable `g_iphone.ko`**  
   The base firmware loads `g_iphone.ko` early in boot, which occupies `13500000.usb` and stops FunctionFS (`configfs`) from binding the Android Open Accessory gadget (`18d1:2d00`).

2. **Force the USB Role Switch to `device`**  
   Without `g_iphone.ko`, the `dwc2` port stays in `role = none`, causing the kernel to reject D+ pull-up with:
   ```text
   dwc2 13500000.usb: dwc2_hsotg_core_connect: lack of BSESVLD
   ```
   Adding this to `/etc/init.d/catplay` before starting `aa-proxy-rs` fixes it persistently across cold boots:
   ```sh
   [ -e /sys/class/usb_role/13500000.usb-role-switch/role ] && echo device > /sys/class/usb_role/13500000.usb-role-switch/role
   ```

---

## Flashing Guide

> Download `custom-aa-v4.c2aota` (and optionally `x1600-flash-tools.zip`) from the **Releases** page.

### Step 1: Check Your Dongle's IP Address
Before flashing, check which IP your dongle uses on USB (commonly `192.168.50.2` on CatPlay/Carlinkit firmware, though it can differ on other dongles). You can verify via your network settings or `ip addr` / `ipconfig` while connected to the dongle's Wi-Fi (`C2A_AP`/`WirelessDongle-XXXX`/`etc`) or USB network interface.

### Step 1.5: Back Up Your Original Flash (Highly Recommended)
Before flashing anything, dump your dongle's current MTD partitions over SSH to your computer. If a flash ever fails or you want to revert to stock/CatPlay, you can restore these backups via USB BOOT mode.

**Option A — Automated (recommended, works natively on Linux, macOS, and Windows with Python 3 + OpenSSH — no WSL required):**  
Dumps `mtd0`/`mtd1`/`mtd2` into `./x1600-backup/`, verifies MD5, SHA-1, SHA-256, and SHA-512 checksums against the dongle, packs `backup-restore.c2aota`, and saves `CHECKSUMS.txt`:
```sh
python3 scripts/backup_and_pack.py <your-ip>
```

**Option B — Manual:**
1. First, check your dongle's partition layout:
   ```sh
   ssh root@<your-ip> 'cat /proc/mtd'
   ```
2. Dump each partition (`mtd0`, `mtd1`, `mtd2`, etc.) directly to your computer:
   ```sh
   mkdir -p x1600-backup
   ssh root@<your-ip> 'cat /dev/mtd0ro' > x1600-backup/mtd0.bin
   ssh root@<your-ip> 'cat /dev/mtd1ro' > x1600-backup/mtd1.bin
   ssh root@<your-ip> 'cat /dev/mtd2ro' > x1600-backup/mtd2.bin
   ```

> (If cat /proc/mtd shows additional partitions like mtd3, back those up the same way.)

### Step 2: Enter Ingenic USB BOOT Recovery Mode (`a108:eaef`)
You have two options depending on your hardware:

- **Option A — Hardware button:** Some X1600 dongles have a physical recovery/boot button inside the casing. Open the shell to check if your board has one, hold it while plugging into USB, and it will drop directly into USB BOOT mode.
- **Option B — Over SSH:** If your board has no button and is running CatPlay/SSH, replace `192.168.50.2` with your dongle's IP:
  ```sh
  ssh root@<your-ip> 'carlinkit_otalib usboot'
  ```
  *(Fallback if `carlinkit_otalib` is not available:)*
  ```sh
  ssh root@<your-ip> 'devmem 0x100000cc 32 0x42575302; echo wdt > /proc/jz/reset/reset'
  ```

### Step 3: Verify USB BOOT Mode

- **Linux:**
  ```sh
  lsusb | grep -i a108
  # Expected: ID a108:eaef Ingenic Semiconductor Co.,Ltd Ingenic USB BOOT DEVICE
  ```
- **Windows (WSL2 + `usbipd-win` required for flashing):**
  ```powershell
  usbipd list
  ```
  Look for `a108:eaef` (Ingenic USB BOOT DEVICE), then bind and attach it to WSL2:
  ```powershell
  usbipd bind --busid <BUSID>
  usbipd attach --wsl --busid <BUSID>
  ```
  Once attached, run the flashing command below inside your WSL2 terminal.

### Step 4: Flash the Image
Using the flashing tools in `tools/`:
```sh
python3 tools/wizard.py --already-fel --ota custom-aa-v4.c2aota --keep-persist
```
*(If flashing from a fresh CatPlay setup, you can run `tools/wizard.py` directly once the dongle is in USB BOOT mode.)*

### Reflashing Your Backup (If a Flash Fails)
If a flash ever fails or you want to revert to your original firmware:
1. Put the dongle into Ingenic USB BOOT mode (`a108:eaef`) using Step 2 (and attach it to WSL2 via `usbipd` if on Windows, as shown in Step 3).
2. Flash your verified backup package:
   ```sh
   python3 tools/wizard.py --already-fel --ota x1600-backup/backup-restore.c2aota
   ```
   *(If you hit an `OTA error`, check `x1600-backup/CHECKSUMS.txt` to verify your backup hashes match before reflashing.)*

### Step 5: First Boot & Verification
1. Wait **~30–35 seconds** for Wi-Fi (`C2A_AP`) and Bluetooth (`aa-proxy`) to start.
2. Pair your phone to **`aa-proxy`** over Bluetooth and accept the Android Auto prompt.
3. *(Optional)* Verify the USB role-switch persisted over SSH (the IP address will most likely become `192.168.50.2`):
   ```sh
   ssh root@192.168.50.2 'cat /sys/class/usb_role/13500000.usb-role-switch/role'
   # Expected: device
   ```
4. *(Optional)* On Linux, after your phone finishes the Bluetooth/Wi-Fi handshake, `lsusb` should show:
   ```text
   ID 18d1:2d00 Google Inc. Android Open Accessory device (accessory)
   ```
5. *(Mandatory)* Please edit config.toml according to your desired WPA Passphrase and country_code.
   ```sh
   ssh root@192.168.50.2 "sed -i 's/^wpa_passphrase.*/wpa_passphrase = \"YOUR_PASSWORD\"/; s/^country_code.*/country_code = \"US\"/' /etc/aa-proxy-rs/config.toml && reboot"
   ```

---

## Rebuilding from Source

```sh
# 1. Repack the EROFS rootfs
mkfs.erofs -zlz4hc,12 -C65536 -E fragments,dedupe --all-root rootfs-clean.erofs /tmp/erofs_build

# 2. Wrap kernel + DTB + rootfs into a FIT image
mkimage -f configs/mtd1.its -E -B 0x1000 mtd1-fit-v4.bin

# 3. Build the flashable .c2aota package
python3 scripts/build_ota.py boot0.bin mtd1-fit-v4.bin persist.jffs2 release/custom-aa-v4.c2aota
```

---

## Repository Structure

```text
X1600-aa-proxy-rs/
├── binaries/
│   └── aa-proxy-rs-mipsel    # Cross-compiled MIPS32 binary
├── configs/
│   ├── catplay.init          # Patched /etc/init.d/catplay (usb_role fix)
│   ├── config.toml           # Working aa-proxy-rs config (dhu = false, webserver = "")
│   └── mtd1.its              # FIT image definition for mkimage
├── scripts/
│   ├── backup_and_pack.py    # Dumps mtd0-2, verifies MD5/SHA1/SHA256/SHA512, packs .c2aota
│   └── build_ota.py          # Packs boot0 + FIT + persist.jffs2 into .c2aota
├── tools/                    # Recovery & flashing utilities (CatPlay / Carlinkit X1600 tools)
└── release/                  # Local only (gitignored) — uploaded to GitHub Releases
    ├── custom-aa-v4.c2aota
    ├── rootfs-clean.erofs
    └── x1600-flash-tools.zip
```

---

## Credits

- [`aa-proxy-rs`](https://github.com/aa-proxy/aa-proxy-rs) — the Rust wireless Android Auto proxy.
- [`CatPlay Firmware`](https://github.com/catplay-labs/catplay/) — CatPlay firmware base and recovery/flashing tools (`tools/`).

---

## Disclaimer

This firmware is provided as-is for educational and interoperability purposes. Flashing custom firmware carries a risk of bricking hardware—make sure you know how to enter `a108:eaef` USB BOOT recovery mode before modifying your device.
If you face any issues, including those related to a read-only file-system when trying to edit config.toml, message me directly and I will assist you.
