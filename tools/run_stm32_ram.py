#!/usr/bin/env python3
"""Back up STM32C5 flash, verify and execute an SRAM-linked ELF. Never program flash (MIT)."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys


def ram_image(path):
    from elftools.elf.elffile import ELFFile
    with Path(path).open("rb") as stream:
        elf = ELFFile(stream)
        if elf["e_machine"] != "EM_ARM" or elf.elfclass != 32 or not elf.little_endian:
            raise ValueError("Expected a little-endian ARM32 ELF")
        segments = [(s["p_paddr"], s.data()) for s in elf.iter_segments()
                    if s["p_type"] == "PT_LOAD" and s["p_filesz"]]
    if not segments or any(not (0x20000000 <= a < a + len(b) <= 0x20040000) for a, b in segments):
        raise ValueError("Every load segment must be entirely in STM32C5 SRAM; flash images are refused")
    vectors = next((data for addr, data in segments if addr == 0x20000000), b"")
    if len(vectors) < 8:
        raise ValueError("Missing SRAM vector table")
    sp, pc = struct.unpack("<II", vectors[:8])
    if not (0x20010000 <= sp <= 0x20040000 and sp % 8 == 0 and pc & 1 and
            any(a <= (pc & ~1) < a + len(data) for a, data in segments)):
        raise ValueError("Invalid SRAM stack/reset vectors")
    return segments, sp, pc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--elf", type=Path, required=True)
    parser.add_argument("--probe", required=True, help="Exact ST-LINK serial number")
    parser.add_argument("--out", type=Path, required=True, help="New private directory for full flash backup and receipt")
    args = parser.parse_args()
    segments, sp, pc = ram_image(args.elf)
    from pyocd.core.helpers import ConnectHelper
    args.out.mkdir(parents=True, exist_ok=False)
    session = ConnectHelper.session_with_chosen_probe(unique_id=args.probe,
        target_override="cortex_m", blocking=False, frequency=1000000,
        options={"connect_mode": "attach", "resume_on_disconnect": True})
    if session is None:
        raise ValueError("Selected probe not found")
    with session:
        target = session.target
        # The factory OEMiRoT closes HDP after boot. Halt immediately after reset
        # so the original image is readable; hot-plug backups can contain zeros.
        # This resets execution only: no Flash or option-byte writes are used.
        target.reset_and_halt()
        chip_id = target.read32(0x44024000)
        flash_kib = target.read16(0x08FFF80C)
        if chip_id & 0xFFF != 0x45A or flash_kib != 1024:
            raise ValueError(f"Expected STM32C59x/5A3, 1024 KiB flash; got ID={chip_id:#x}, size={flash_kib}")
        # Read-only backup before any SRAM write. No option-byte access.
        backup = bytearray()
        for offset in range(0, 1024*1024, 4096):
            backup.extend(target.read_memory_block8(0x08000000 + offset, 4096))
        (args.out/"factory_flash.bin").write_bytes(backup)
        original_sp, original_pc = struct.unpack_from("<II", backup)
        vectors_plausible = (0x20000000 < original_sp <= 0x20040000 and
                             original_pc & 1 and 0x08000000 <= original_pc < 0x08100000)
        erased = all(value == 0xFF for value in backup)
        receipt = {"probe": args.probe, "chip_id": hex(chip_id), "flash_kib": flash_kib,
                   "flash_backup_sha256": hashlib.sha256(backup).hexdigest(),
                   "elf_sha256": hashlib.sha256(args.elf.read_bytes()).hexdigest(),
                   "backup_read_mode": "reset_and_halt_before_read",
                   "factory_vectors_plausible": bool(vectors_plausible),
                   "factory_flash_erased": erased,
                   "restore_tested": False,
                   "execution": "volatile_sram", "flash_written": False, "ram_verified": False}
        receipt_path = args.out/"receipt.json"
        receipt_path.write_text(json.dumps(receipt, indent=2)+"\n")
        if not vectors_plausible and not erased:
            raise ValueError("Original Flash vectors are not plausible after reset; backup retained, SRAM execution refused")
        try:
            for address, data in segments:
                target.write_memory_block8(address, data)
                target.flush()
                if bytes(target.read_memory_block8(address, len(data))) != data:
                    raise ValueError(f"SRAM read-back differs at {address:#x}")
            target.write32(0xE000ED08, 0x20000000)  # VTOR
            for name, value in (("msp", sp), ("pc", pc), ("xpsr", 0x01000000),
                                ("control", 0), ("primask", 0), ("basepri", 0), ("faultmask", 0)):
                target.write_core_register(name, value)
            receipt["ram_verified"] = True
            receipt_path.write_text(json.dumps(receipt, indent=2)+"\n")
            target.resume()
        except Exception:
            target.reset()  # Return to original flash firmware if staging failed.
            raise
        print(f"SRAM image verified and started; original flash backed up in {args.out}")
        print("Reset or power cycling returns to the original flash firmware.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"RAM bring-up failed: {error}", file=sys.stderr)
        sys.exit(2)
