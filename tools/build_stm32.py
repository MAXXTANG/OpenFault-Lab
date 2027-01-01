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
    parser.add_argument("--audio-model", type=Path, help="Locally generated weights.h for optional shadow scoring")
    parser.add_argument("--shadow-report", action="store_true", help="Periodically send diagnostic scores and timing over VCP")
    parser.add_argument("--shadow-fast", action="store_true", help="Use 230400 instead of 115200 for diagnostic features")
    parser.add_argument("--band-fit", action="store_true", help="Add optional B1-conditioned score to fast diagnostics")
    parser.add_argument("--model-led", action="store_true", help="Auto-fit on boot and drive LEDs from adjusted model error")
    parser.add_argument("--ae-v2", action="store_true", help="Use bounded band normalization and check the reference before monitoring")
    parser.add_argument("--ae-v3", type=Path, metavar="PROFILES_H",
                        help="Use acoustic phase gating with a trusted local phase_profiles.py export")
    parser.add_argument("--ram", action="store_true")
    parser.add_argument("--raw-capture", action="store_true")
    parser.add_argument("--raw-spike", action="store_true")
    parser.add_argument("--raw-bits", type=int, choices=(16, 24), default=24)
    parser.add_argument("--raw-baud", type=int, default=921600)
    parser.add_argument("--fresh", action="store_true")
    parser.add_argument("--proteus-iv", action="store_true", help="Mirror ae_v3 summaries over BLE on USART3")
    revisions = parser.add_mutually_exclusive_group()
    revisions.add_argument("--revision-c", action="store_true", help="Experimental ae_v3 C in SRAM only")
    revisions.add_argument("--revision-d", action="store_true", help="Experimental ae_v3 D in SRAM only")
    revisions.add_argument("--v4", action="store_true", help="ae_v4 A, SRAM only")
    args = parser.parse_args()
    if args.v4 and not (args.ram and args.ae_v3 and args.microphone and not args.raw_capture):
        parser.error("--v4 requires --ram --microphone --ae-v3 without raw capture")
    if (args.revision_c or args.revision_d) and not (args.ram and args.ae_v3):
        parser.error("Revision C/D requires --ram and --ae-v3")
    if args.proteus_iv and not (args.ram and args.ae_v3):
        parser.error("--proteus-iv requires --ram and --ae-v3")
    if args.ae_v3 and (args.ae_v2 or not args.model_led or not args.ae_v3.is_file()):
        parser.error("--ae-v3 requires --model-led and a local profiles header. Omit --ae-v2")
    if args.ae_v2 and not args.model_led:
        parser.error("--ae-v2 requires --model-led")
    if args.model_led and not args.band_fit:
        parser.error("--model-led requires --band-fit")
    if args.band_fit and not args.shadow_fast:
        parser.error("--band-fit requires --shadow-fast")
    if args.shadow_fast and not args.shadow_report:
        parser.error("--shadow-fast requires --shadow-report")
    if args.shadow_report and not args.audio_model:
        parser.error("--shadow-report requires --audio-model")
    if args.audio_model and (not args.microphone or args.raw_capture or not args.audio_model.is_file()):
        parser.error("--audio-model requires --microphone, normal mode and a local weights header")
    if args.band_fit and "of_training_median[" not in args.audio_model.read_text():
        parser.error("--band-fit requires a weights header exported with --band-reference")
    env = os.environ.copy()
    env["PATH"] = str(ROOT/".venv/bin")+os.pathsep+env.get("PATH", "")
    if args.toolchain_bin.is_dir():
        env["PATH"] = str(args.toolchain_bin.resolve())+os.pathsep+env.get("PATH", "")
    command = ["cmake", "-S", str(ROOT/"firmware/stm32c5"), "-B", str(args.build), "-G", "Ninja", "-DCMAKE_TOOLCHAIN_FILE="+str(ROOT/"firmware/stm32c5/arm-gcc.cmake"), "-DST_CUBE_ROOT="+str(args.sdk.resolve()),
               "-DOF_MICROPHONE="+("ON" if args.microphone else "OFF"),
               "-DOF_SHADOW_REPORT="+("ON" if args.shadow_report else "OFF"),
               "-DOF_SHADOW_FAST="+("ON" if args.shadow_fast else "OFF"),
               "-DOF_BAND_FIT="+("ON" if args.band_fit else "OFF"),
               "-DOF_MODEL_LED="+("ON" if args.model_led else "OFF"),
               "-DOF_PROTEUS_IV="+("ON" if args.proteus_iv else "OFF"),
               "-DOF_AE_V4="+("ON" if args.v4 else "OFF"),
               "-DOF_AE_V3_D="+("ON" if args.revision_d else "OFF"),
               "-DOF_AE_V3_C="+("ON" if args.revision_c else "OFF"),
               "-DOF_AE_V2="+("ON" if args.ae_v2 else "OFF"),
               "-DOF_PHASE_PROFILES:FILEPATH="+(str(args.ae_v3.resolve()) if args.ae_v3 else ""),
               "-DOF_AUDIO_MODEL:FILEPATH="+(str(args.audio_model.resolve()) if args.audio_model else ""),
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
