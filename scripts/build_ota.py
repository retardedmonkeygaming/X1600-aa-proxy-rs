#!/usr/bin/env python3
import hashlib, os, sys

def make_crc32_table():
    table = []
    for i in range(256):
        c = i << 24
        for _ in range(8):
            c = ((c << 1) ^ 0x04C11DB7) & 0xFFFFFFFF if (c & 0x80000000) else (c << 1) & 0xFFFFFFFF
        table.append(c)
    return table

TABLE = make_crc32_table()

def calc_img_crc(path, bs=131072):
    out = 0
    with open(path, "rb") as f:
        while True:
            chunk = f.read(bs)
            if not chunk:
                break
            crc = 0
            for b in chunk:
                crc = (TABLE[((crc >> 24) ^ b) & 0xFF] ^ ((crc << 8) & 0xFFFFFFFF)) & 0xFFFFFFFF
            n = len(chunk)
            while n:
                b = n & 0xFF
                crc = (TABLE[((crc >> 24) ^ b) & 0xFF] ^ ((crc << 8) & 0xFFFFFFFF)) & 0xFFFFFFFF
                n >>= 8
            out ^= crc
    return out

def md5_file(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(131072), b""):
            h.update(chunk)
    return h.hexdigest()

def build_ota(boot0, fit_path, persist, out_ota):
    pkt_md5 = hashlib.md5()
    for p in (boot0, fit_path, persist):
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(131072), b""):
                pkt_md5.update(chunk)

    header = (
        f"ota_version=0\n\n"
        f"img_type=boot0\n"
        f"img_name=x1600-aic8800d80-u-boot-flash.bin\n"
        f"img_size={os.path.getsize(boot0)}\n"
        f"img_md5={md5_file(boot0)}\n"
        f"img_crc={calc_img_crc(boot0)}\n\n"
        f"img_type=kernel\n"
        f"img_name=fitImage\n"
        f"img_size={os.path.getsize(fit_path)}\n"
        f"img_md5={md5_file(fit_path)}\n"
        f"img_crc={calc_img_crc(fit_path)}\n\n"
        f"img_type=persist\n"
        f"img_name=c2a-system-image-x1600-aic8800d80.rootfs.jffs2\n"
        f"img_size={os.path.getsize(persist)}\n"
        f"img_md5={md5_file(persist)}\n"
        f"img_crc={calc_img_crc(persist)}\n\n"
        f"check_img=1\n"
        f"bs_size=131072\n"
        f"ota_img_packet_md5={pkt_md5.hexdigest()}\n"
    ).encode("ascii")

    assert len(header) <= 131072, "Header exceeds 128KB"
    with open(out_ota, "wb") as out:
        out.write(header + b"\x00" * (131072 - len(header)))
        for p in (boot0, fit_path, persist):
            with open(p, "rb") as f:
                out.write(f.read())
    print(f"Wrote {out_ota} ({os.path.getsize(out_ota)} bytes)")

if __name__ == "__main__":
    if len(sys.argv) != 5:
        print("Usage: build_ota.py <boot0.bin> <mtd1.fit> <persist.jffs2> <out.c2aota>")
        sys.exit(1)
    build_ota(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4])
