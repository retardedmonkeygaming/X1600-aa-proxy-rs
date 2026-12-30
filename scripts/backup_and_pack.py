#!/usr/bin/env python3
import hashlib
import os
import subprocess
import sys
from pathlib import Path

HOST = sys.argv[1] if len(sys.argv) > 1 else "192.168.50.2"
OUT_DIR = Path.cwd() / "x1600-backup"
PARTITIONS = ["mtd0", "mtd1", "mtd2"]
HASH_ALGOS = ["md5", "sha1", "sha256", "sha512"]


def compute_hashes(path: Path) -> dict:
    h = {algo: hashlib.new(algo) for algo in HASH_ALGOS}
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            for obj in h.values():
                obj.update(chunk)
    return {algo: obj.hexdigest() for algo, obj in h.items()}


def remote_hash(host: str, dev: str, cmd: str) -> str | None:
    try:
        out = subprocess.check_output(
            ["ssh", f"root@{host}", f"{cmd} {dev}"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out.split()[0] if out else None
    except subprocess.CalledProcessError:
        return None


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest_lines = []

    print(f"[*] Backing up partitions from root@{HOST} into {OUT_DIR}")
    for part in PARTITIONS:
        dev = f"/dev/{part}ro"
        dest = OUT_DIR / f"{part}.bin"
        print(f"\n[*] Dumping {dev} -> {dest.name} ...")
        with dest.open("wb") as f:
            subprocess.check_call(["ssh", f"root@{HOST}", f"cat {dev}"], stdout=f)

        local = compute_hashes(dest)
        for algo, digest in local.items():
            print(f"    local  {algo.upper():6s}: {digest}")
            manifest_lines.append(f"{algo.upper()} ({dest.name}) = {digest}")

        # Verify against the dongle when busybox hash tools exist
        for algo, tool in [("md5", "md5sum"), ("sha1", "sha1sum"), ("sha256", "sha256sum")]:
            rem = remote_hash(HOST, dev, tool)
            if rem:
                if rem.lower() != local[algo].lower():
                    print(f"[!] MISMATCH on {part} ({algo.upper()}): remote={rem} local={local[algo]}")
                    sys.exit(1)
                print(f"    [OK] {algo.upper()} matches dongle")

    # Pack into backup-restore.c2aota using the repo's build_ota.py
    build_script = Path(__file__).resolve().parent / "build_ota.py"
    ota_out = OUT_DIR / "backup-restore.c2aota"
    if build_script.exists():
        print(f"\n[*] Packing {ota_out.name} ...")
        subprocess.check_call([
            sys.executable,
            str(build_script),
            str(OUT_DIR / "mtd0.bin"),
            str(OUT_DIR / "mtd1.bin"),
            str(OUT_DIR / "mtd2.bin"),
            str(ota_out),
        ])
        ota_hashes = compute_hashes(ota_out)
        for algo, digest in ota_hashes.items():
            print(f"    OTA    {algo.upper():6s}: {digest}")
            manifest_lines.append(f"{algo.upper()} ({ota_out.name}) = {digest}")
    else:
        print(f"[!] {build_script} not found; skipping .c2aota packing.")

    manifest = OUT_DIR / "CHECKSUMS.txt"
    manifest.write_text("\n".join(manifest_lines) + "\n")
    print(f"\n[+] Done! All checksums saved to {manifest}")


if __name__ == "__main__":
    main()