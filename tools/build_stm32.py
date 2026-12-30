#!/usr/bin/env python3
"""Build an explicit STM32 target; never flash a device."""
import argparse
import os
from pathlib import Path
import subprocess
ROOT = Path(__file__).resolve().parents[1]
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sdk", type=Path, default=ROOT/".deps/STM32CubeC5")
    parser.add_argument("--toolchain-bin", type=Path, default=ROOT/".tools/arm-gnu-toolchain-14.3.rel1-darwin-arm64-arm-none-eabi/bin")
    parser.add_argument("--build", type=Path, default=ROOT/"build/stm32c5")
    parser.add_argument("--microphone", action="store_true")
    parser.add_argument("--ram", action="store_true")
    parser.add_argument("--raw-capture", action="store_true")
    parser.add_argument("--raw-spike", action="store_true")
    parser.add_argument("--raw-bits", type=int, choices=(16, 24), default=24)
    parser.add_argument("--raw-baud", type=int, default=921600)
    parser.add_argument("--fresh", action="store_true")
    args = parser.parse_args()
    env = os.environ.copy()
    env["PATH"] = str(ROOT/".venv/bin")+os.pathsep+env.get("PATH", "")
    if args.toolchain_bin.is_dir():
        env["PATH"] = str(args.toolchain_bin.resolve())+os.pathsep+env.get("PATH", "")
    command = ["cmake", "-S", str(ROOT/"firmware/stm32c5"), "-B", str(args.build), "-G", "Ninja", "-DCMAKE_TOOLCHAIN_FILE="+str(ROOT/"firmware/stm32c5/arm-gcc.cmake"), "-DST_CUBE_ROOT="+str(args.sdk.resolve()),
               "-DOF_MICROPHONE="+("ON" if args.microphone else "OFF"),
               "-DOF_RUN_FROM_RAM="+("ON" if args.ram else "OFF"),
               "-DOF_RAW_CAPTURE="+("ON" if args.raw_capture else "OFF"),
               "-DOF_RAW_SPIKE="+("ON" if args.raw_spike else "OFF"),
               f"-DOF_RAW_BITS={args.raw_bits}", f"-DOF_RAW_BAUD={args.raw_baud}"]
    if args.fresh:
        command.append("--fresh")
    subprocess.run(command, env=env, check=True)
    subprocess.run(["cmake", "--build", str(args.build)], env=env, check=True)
if __name__ == "__main__":
    main()
