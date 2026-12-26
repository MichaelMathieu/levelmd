"""Make levelmd's two programs, or put them in place:

    pixi run build      build/levelmd.app and build/levelmd.vsix (the VS Code extension)
    pixi run install    the same, then moves the app to /Applications, and puts the extension in VS Code

The app is Electron as its makers publish it, with our few files in it: nothing else is downloaded. A new Electron: change its version and its two sums
(SHASUMS256.txt, beside the release), then `pixi run check`.
"""

import hashlib
import json
import pathlib
import platform
import plistlib
import shutil
import subprocess
import sys
import urllib.request
import zipfile

ELECTRON = "45.8.2"
SUMS = {"arm64": "4b70082b29acbb746d1a0d4f20290ca7f988f2c07a29a2082b2b3b88bac79b1e", "x64": "5f24b6b10fdc4c40ca1ff4927cc4f7f29a3743f63230a4970d10c282f5b8ab2f"}
ROOT = pathlib.Path(__file__).resolve().parent
BUILD = ROOT / "build"
VERSION = json.loads((ROOT / "package.json").read_text())["version"]
ID = "io.github.michaelmathieu.levelmd"
MARKDOWN = "net.daringfireball.markdown"
CODE = pathlib.Path("/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code")


def run(*command: object) -> None:
    subprocess.run([str(part) for part in command], check=True, stdout=subprocess.DEVNULL)


def electron() -> pathlib.Path:
    """The official Electron, checked, as a .app of its own."""
    chip = "arm64" if platform.machine() == "arm64" else "x64"
    name = f"electron-v{ELECTRON}-darwin-{chip}"
    archive, folder = BUILD / f"{name}.zip", BUILD / name
    if not archive.exists():
        print(f"downloading {name}.zip", flush=True)
        part = archive.with_suffix(".part")
        with urllib.request.urlopen(f"https://github.com/electron/electron/releases/download/v{ELECTRON}/{name}.zip") as got, part.open("wb") as out:
            shutil.copyfileobj(got, out)
        part.rename(archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SUMS[chip]:
        raise SystemExit(f"{archive} is not the Electron its makers published: delete it, and look before going on")
    if not folder.exists():
        run("ditto", "-xk", archive, folder)
    return folder


def app() -> pathlib.Path:
    source, made = electron(), BUILD / "levelmd.app"
    shutil.rmtree(made, ignore_errors=True)
    run("ditto", source / "Electron.app", made)
    contents, inside = made / "Contents", made / "Contents/Resources"
    (contents / "MacOS/Electron").rename(contents / "MacOS/levelmd")
    for old in ("default_app.asar", "electron.icns"):
        (inside / old).unlink()
    shutil.copy(ROOT / "app/icon.icns", inside / "levelmd.icns")
    for name in ("LICENSE", "LICENSES.chromium.html"):
        shutil.copy(source / name, inside / f"electron.{name}")
    ours = inside / "app"
    ours.mkdir()
    for name in ("package.json", "keep.js", "LICENSE"):
        shutil.copy(ROOT / name, ours / name)
    shutil.copytree(ROOT / "page", ours / "page")
    shutil.copytree(ROOT / "app", ours / "app", ignore=shutil.ignore_patterns("icon.*"))

    info = plistlib.loads((contents / "Info.plist").read_bytes())
    info = {key: value for key, value in info.items() if not key.endswith("UsageDescription") and key != "ElectronAsarIntegrity"}  # it asks for no camera, no microphone
    info |= {"CFBundleName": "levelmd", "CFBundleDisplayName": "levelmd", "CFBundleExecutable": "levelmd", "CFBundleIdentifier": ID, "CFBundleIconFile": "levelmd.icns",
             "CFBundleShortVersionString": VERSION, "CFBundleVersion": VERSION, "LSApplicationCategoryType": "public.app-category.productivity"}
    info["CFBundleDocumentTypes"] = [{"CFBundleTypeName": "Markdown", "CFBundleTypeRole": "Editor", "LSHandlerRank": "Default", "LSItemContentTypes": [MARKDOWN]}]
    info["UTImportedTypeDeclarations"] = [{"UTTypeIdentifier": MARKDOWN, "UTTypeDescription": "Markdown", "UTTypeConformsTo": ["public.plain-text"],
                                           "UTTypeTagSpecification": {"public.filename-extension": ["md", "markdown"], "public.mime-type": ["text/markdown"]}}]
    (contents / "Info.plist").write_bytes(plistlib.dumps(info))
    run("codesign", "--force", "--deep", "--sign", "-", made)
    run("codesign", "--verify", "--deep", made)
    return made


def extension() -> pathlib.Path:
    """A .vsix: a zip with the extension's folder and two small lists."""
    made, about = BUILD / "levelmd.vsix", json.loads((ROOT / "vscode/package.json").read_text()) | {"version": VERSION}
    files = [ROOT / name for name in ("keep.js", "LICENSE", "vscode/extension.js")] + sorted(path for path in (ROOT / "page").rglob("*") if path.is_file())
    with zipfile.ZipFile(made, "w", zipfile.ZIP_DEFLATED) as out:
        out.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="utf-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                     + "".join(f'<Default Extension="{end}" ContentType="{kind}"/>' for end, kind in ((".json", "application/json"), (".js", "application/javascript"), (".css", "text/css"), (".html", "text/html"), (".vsixmanifest", "text/xml"), (".LICENSE", "text/plain"))) + "</Types>")
        out.writestr("extension.vsixmanifest", '<?xml version="1.0" encoding="utf-8"?><PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011"><Metadata>'
                     f'<Identity Language="en-US" Id="{about["name"]}" Version="{VERSION}" Publisher="{about["publisher"]}"/><DisplayName>{about["displayName"]}</DisplayName><Description xml:space="preserve">{about["description"]}</Description></Metadata>'
                     '<Installation><InstallationTarget Id="Microsoft.VisualStudio.Code"/></Installation><Dependencies/><Assets><Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true"/></Assets></PackageManifest>')
        out.writestr("extension/package.json", json.dumps(about, indent=2))
        for path in files:
            out.write(path, pathlib.Path("extension") / path.relative_to(ROOT))
    return made


def install(made: pathlib.Path, vsix: pathlib.Path) -> None:
    there = pathlib.Path("/Applications/levelmd.app")
    if subprocess.run(["pgrep", "-f", f"^{there}/Contents/MacOS/levelmd"], capture_output=True).returncode == 0:
        raise SystemExit("levelmd is open: close its windows, then run this again")
    if there.exists():
        if plistlib.loads((there / "Contents/Info.plist").read_bytes()).get("CFBundleIdentifier") != ID:
            raise SystemExit(f"{there} is another program: it is left alone")
        shutil.rmtree(there)
    shutil.move(made, there)
    run("/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister", "-f", there)
    print(f"{there}: for every .md file, in the Finder: Get Info, Open with, levelmd, Change All")
    if CODE.exists():
        run(CODE, "--install-extension", vsix, "--force")
        print("VS Code: a .md file now opens in levelmd; for the plain text, right-click its tab, Reopen Editor With")


def main() -> None:
    if sys.platform != "darwin":
        raise SystemExit("only the Mac is done so far")
    BUILD.mkdir(exist_ok=True)
    made, vsix = app(), extension()
    print(f"{made}\n{vsix}")
    if "install" in sys.argv[1:]:
        install(made, vsix)


main()
