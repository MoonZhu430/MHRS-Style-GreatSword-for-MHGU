"""Build the Rise Great Sword Forge plugin."""
from pathlib import Path
import os, shutil, subprocess, sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SRC = HERE / "src"
SUPPORT = HERE / "support"
TOOLS = HERE / "tools"
BUILD = ROOT / "build"
sys.path[:0] = [str(TOOLS)]
from nro import convert
from check_relocations import write_checked_nro


def plugin():
    BUILD.mkdir(parents=True, exist_ok=True)
    ld = BUILD / "exports.map"
    ld.write_text(
        "{ global: init; fini; forge_onLoad; forge_onInit; forge_onUpdate; "
        "forge_onImGuiRender; forge_onImGuiFreeRender; local: *; };",
        encoding="ascii",
    )
    elf = BUILD / "greatsword.elf"
    cc = os.environ.get("ARM_CC") or shutil.which("arm-none-eabi-gcc")
    if not cc:
        fallback = Path(r"H:\tools\arm-gnu-toolchain\bin\arm-none-eabi-gcc.exe")
        if fallback.exists():
            cc = str(fallback)
    if not cc:
        raise SystemExit("arm-none-eabi-gcc not found")
    flags = (
        "-std=c11 -mcpu=cortex-a57 -marm -mfpu=neon -mfloat-abi=softfp -O2 "
        "-fPIC -ffreestanding -fno-builtin -fno-stack-protector "
        "-fno-unwind-tables -fno-asynchronous-unwind-tables -fvisibility=hidden "
        "-nostdlib -shared -Wall -Wextra -Werror"
    ).split()
    subprocess.run(
        [
            cc,
            *flags,
            "-I",
            str(SRC),
            str(SRC / "greatsword.c"),
            str(SUPPORT / "nro_start.S"),
            "-Wl,-T," + str(SUPPORT / "nro.ld"),
            "-Wl,--hash-style=both",
            "-Wl,--version-script=" + str(ld),
            "-Wl,--build-id=none",
            "-Wl,-z,noexecstack",
            "-Wl,-init,init,-fini,fini",
            "-o",
            str(elf),
        ],
        check=True,
    )
    nro = convert(elf.read_bytes())
    staged = BUILD / "RiseGreatSword" / "romfs" / "nativeNX" / "plugins" / "rise_greatsword.nro"
    write_checked_nro(nro, staged, mirror=BUILD / "rise_greatsword.nro")
    print("built", staged)


if __name__ == "__main__":
    plugin()
