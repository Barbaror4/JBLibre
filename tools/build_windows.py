"""Build the standalone Windows desktop app with the current interpreter."""
from hashlib import sha256
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = ROOT / "tools" / "windows"


def icon(path):
    # Render the same five bars as the desktop header at Windows icon sizes.
    from PIL import Image, ImageDraw
    from jblibre.gui import BG, GREEN, LILAC

    tile = Image.new("RGBA", (512, 512))
    pen = ImageDraw.Draw(tile)
    pen.rounded_rectangle((8, 8, 503, 503), 108, fill=BG)
    for i, length in enumerate((52, 112, 178, 90, 43)):
        x = 96 + 80 * i
        pen.rounded_rectangle((x-25, 256-length, x+25, 256+length), 25,
                              fill=LILAC if i < 3 else GREEN)
    tile.save(path, sizes=[(n, n) for n in (16, 20, 24, 32, 40, 48, 64, 128, 256)])


def metadata(path, name, version):
    from PyInstaller.utils.win32.versioninfo import (
        FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo,
        VarStruct, VSVersionInfo,
    )

    numeric = (*map(int, version.split(".")), 0)
    fields = {
        "CompanyName": "Barbaror4",
        "ProductName": "JBLibre",
        "FileDescription": "JBLibre desktop controller for Flip 7 RS",
        "LegalCopyright": "Copyright (c) 2026 Barbaror4",
        "FileVersion": version,
        "ProductVersion": version,
        "OriginalFilename": name + ".exe",
        "InternalName": "JBLibre",
    }
    info = VSVersionInfo(
        ffi=FixedFileInfo(filevers=numeric, prodvers=numeric, fileType=1, OS=0x40004),
        kids=[StringFileInfo([StringTable("040904b0", [StringStruct(k, v) for k, v in fields.items()])]),
              VarFileInfo([VarStruct("Translation", [0x409, 1200])])],
    )
    path.write_text(str(info), encoding="utf-8")


def main():
    if sys.platform != "win32" or sys.maxsize <= 2**32 or platform.machine().lower() not in {"amd64", "x86_64"}:
        raise SystemExit("Use 64-bit x86 Python on Windows.")
    sys.path.insert(0, str(ROOT))
    from jblibre import __version__

    work = ROOT / "build" / "windows" / __version__
    out = ROOT / "dist" / ("v" + __version__)
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    name = f"JBLibre-{__version__}-Windows-x64"
    ico = work / "JBLibre.ico"
    resource = work / "version.txt"
    icon(ico)
    metadata(resource, name, __version__)
    args = [
        sys.executable, "-m", "PyInstaller", "--onefile", "--windowed", "--noupx",
        "--name", name, "--paths", str(ROOT), "--icon", str(ico),
        "--version-file", str(resource), "--add-data", f"{ico}:.",
        "--specpath", str(work), "--workpath", str(work), "--distpath", str(out),
    ]
    for notice in (ROOT / "LICENSE", WINDOWS / "pySerial-LICENSE.txt", Path(sys.base_prefix) / "LICENSE.txt"):
        args.extend(["--add-data", f"{notice}:licenses"])
    subprocess.run([*args, str(WINDOWS / "launcher.py")], cwd=ROOT, check=True)

    exe = out / (name + ".exe")
    record = sha256(exe.read_bytes()).hexdigest() + "  " + exe.name
    checksums = out / f"SHA256SUMS-{__version__}.txt"
    before = checksums.read_text(encoding="ascii").splitlines() if checksums.exists() else []
    entries = [line for line in before if not line.endswith("  " + exe.name)]
    checksums.write_text("\n".join([*entries, record]) + "\n", encoding="ascii", newline="\n")
    print(record)


if __name__ == "__main__":
    main()
