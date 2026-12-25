# PyInstaller: one folder with Echo.exe (window) and EchoConsole.exe (text mode, checks)
import re
from importlib.metadata import distributions
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files
from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo,
                                                 VarStruct, VSVersionInfo)

ROOT = Path(SPECPATH).parent
VERSION = re.search(r'__version__ = "([\d.]+)"', (ROOT / "agent" / "__init__.py").read_text())[1]

datas = [(str(ROOT / "apps.json"), ".")]
# pywin32 loads win32timezone by itself when it reads a saved sign-in, which PyInstaller can't see
binaries, hiddenimports = [], ["agent.ui.app", "agent.voice.start", "win32timezone"]
for package in ("piper", "piper_tts"):  # the name changed in 1.9
    try:
        found = collect_all(package)
    except Exception:
        continue
    datas += found[0]
    binaries += found[1]
    hiddenimports += [name for name in found[2] if ".train" not in name]
datas += collect_data_files("faster_whisper")

# Licence texts of everything that is bundled
licences = Path(workpath) / "THIRD-PARTY-LICENSES.txt"
parts = []
for package in sorted(distributions(), key=lambda d: d.metadata["Name"].lower()):
    meta = package.metadata
    parts.append(f"{'=' * 80}\n{meta['Name']} {package.version}\n{meta.get('Home-page') or meta.get('Project-URL') or ''}\n"
                 f"{meta.get('License-Expression') or (meta.get('License') or '')[:200]}\n")
    for file in package.files or []:
        if ".dist-info" in str(file) and re.search(r"licen[cs]e|copying|notice", file.name, re.IGNORECASE):
            try:
                parts.append(Path(package.locate_file(file)).read_text(encoding="utf-8", errors="replace"))
            except OSError:
                pass
licences.parent.mkdir(parents=True, exist_ok=True)
licences.write_text("\n".join(parts), encoding="utf-8")
datas.append((str(licences), "."))


def version_info(name):
    numbers = tuple(int(n) for n in (VERSION + ".0").split("."))
    strings = {"ProductName": "Echo Desktop Agent", "FileDescription": "Echo", "OriginalFilename": name,
               "FileVersion": VERSION, "ProductVersion": VERSION}
    return VSVersionInfo(FixedFileInfo(filevers=numbers, prodvers=numbers), [
        StringFileInfo([StringTable("040904B0", [StringStruct(k, v) for k, v in strings.items()])]),
        VarFileInfo([VarStruct("Translation", [1033, 1200])])])


a = Analysis([str(ROOT / "main.py")], pathex=[str(ROOT)], binaries=binaries, datas=datas, hiddenimports=hiddenimports,
             excludes=["pytest", "tkinter", "matplotlib", "IPython", "torch", "tensorflow"])
pyz = PYZ(a.pure)


def exe(name, console):
    return EXE(pyz, a.scripts, [], exclude_binaries=True, name=name, console=console, upx=False,
               icon=str(ROOT / "installer" / "echo.ico"), version=version_info(f"{name}.exe"))


COLLECT(exe("Echo", False), exe("EchoConsole", True), a.binaries, a.datas, name="Echo", upx=False)
