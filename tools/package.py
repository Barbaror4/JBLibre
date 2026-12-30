"""Build only the allowlisted files. No device access or network requests."""
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from hashlib import sha256

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist"
SKETCH = ROOT / "dongle" / "JBLibre"
PYTHON = ("__init__.py", "__main__.py", "profiles.py", "protocol.py", "ports.py", "gui.py", "diagnostics.py", "telemetry.py")
LEAD = ("index.html", "TypeC.svg", "flip7-rs.png", "component-side.png", "pad-side.png")


def archive(name, files):
    path = OUT / (name + ".zip")
    with ZipFile(path, "w") as z:
        for item, data in sorted(files.items()):
            info = ZipInfo(item, (2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=ZIP_DEFLATED)
    with ZipFile(path) as z:
        if z.testzip() or {s: z.read(s) for s in z.namelist()} != files:
            raise ValueError(f"Packaging error in {name}")
    print(sha256(path.read_bytes()).hexdigest(), path.name)


def main():
    OUT.mkdir(exist_ok=True)
    notices = {name: (ROOT / name).read_bytes() for name in ("LICENSE", "MEDIA.md")}
    guide = {"docs/lead/" + n: (ROOT / "docs" / "lead" / n).read_bytes() for n in LEAD}
    archive("JBLibre-USB-C-Guide-0.5.3", {"JBLibre-Guide/" + Path(k).name: v for k, v in (guide | notices).items()})
    desktop = {"jblibre/" + n: (ROOT / "jblibre" / n).read_bytes() for n in PYTHON}
    desktop.update(guide | notices)
    for name in ("pyproject.toml", "docs/desktop.png", "docs/compatibility.md", "Start JBLibre.cmd"):
        desktop[name] = (ROOT / name).read_bytes()
    desktop["Start JBLibre.cmd"] = desktop["Start JBLibre.cmd"].replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    desktop["README.md"] = (ROOT / "README.md").read_bytes().split(b"## STM32 dongle v5")[0]
    desktop["docs/development.md"] = (ROOT / "docs/development.md").read_bytes()
    archive("JBLibre-Python-0.5.3", {"JBLibre/" + k: v for k, v in desktop.items()})
    names = ("JBLibre.ino", "Control.h", "BluePillLink.h", "ConsoleEntry.h", "Firmware.h", "README.md", "Wiring.svg")
    files = {"JBLibre/" + n: (SKETCH / n).read_bytes() for n in names}
    files.update({"JBLibre/" + k: v for k, v in (guide | notices).items()})
    files["JBLibre/README.md"] = files["JBLibre/README.md"].replace(b"../../docs/lead/", b"docs/lead/")
    key = "JBLibre/JBLibre.ino"
    if files[key].count(b"constexpr bool versionOnly = false;") != 1:
        raise ValueError("Expected the control edition as the source sketch")
    archive("JBLibre-Dongle-v5.3-Flip7RS-Control", files)
    files[key] = files[key].replace(b"constexpr bool versionOnly = false;", b"constexpr bool versionOnly = true;")
    archive("JBLibre-Dongle-v5.3-Flip7RS-Test", files)


if __name__ == "__main__":
    main()
