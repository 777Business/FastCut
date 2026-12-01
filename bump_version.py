"""
bump_version.py — FastCut Version Synchronization Utility
Updates the version number across all backend, desktop, installer, and website files.

Usage:
    python bump_version.py 1.1.0
    python bump_version.py --patch    (1.1.0 -> 1.1.1)
    python bump_version.py --minor    (1.1.0 -> 1.2.0)
    python bump_version.py --major    (1.1.0 -> 2.0.0)
"""

import sys
import re
import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
WEBSITE_DIR = ROOT_DIR / "website"
FASTCUT_WEBSITE_DIR = Path(os.environ.get("FASTCUT_WEBSITE_DIR", "./FastCut-Website"))

def get_current_version() -> str:
    server_file = ROOT_DIR / "server.py"
    content = server_file.read_text(encoding="utf-8")
    m = re.search(r'APP_VERSION\s*=\s*["\']([^"\']+)["\']', content)
    if m:
        return m.group(1)
    return "1.0.1"

def calculate_next_version(current: str, bump_type: str) -> str:
    parts = [int(p) for p in current.split(".")]
    while len(parts) < 3:
        parts.append(0)
    major, minor, patch = parts[0], parts[1], parts[2]
    if bump_type == "--major":
        return f"{major + 1}.0.0"
    elif bump_type == "--minor":
        return f"{major}.{minor + 1}.0"
    elif bump_type == "--patch":
        return f"{major}.{minor}.{patch + 1}"
    return current

def update_file(path: Path, pattern: str, replacement: str) -> bool:
    if not path.exists():
        print(f"  [SKIP] File not found: {path}")
        return False
    content = path.read_text(encoding="utf-8")
    new_content, count = re.subn(pattern, replacement, content)
    if count > 0:
        path.write_text(new_content, encoding="utf-8")
        print(f"  [OK] Updated {path.name} ({count} occurrence{'s' if count > 1 else ''})")
        return True
    else:
        print(f"  [WARN] Pattern not found in {path.name}")
        return False

def apply_version(new_ver: str):
    curr_ver = get_current_version()
    print(f"========================================================")
    print(f" Bumping FastCut Pro Version: v{curr_ver} -> v{new_ver}")
    print(f"========================================================")

    # 1. server.py
    update_file(
        ROOT_DIR / "server.py",
        r'APP_VERSION\s*=\s*["\'][^"\']+["\']',
        f'APP_VERSION = "{new_ver}"'
    )

    # 2. installer.iss
    update_file(
        ROOT_DIR / "installer.iss",
        r'#define MyAppVersion\s*["\'][^"\']+["\']',
        f'#define MyAppVersion "{new_ver}"'
    )
    update_file(
        ROOT_DIR / "installer.iss",
        r'OutputBaseFilename\s*=\s*FastCut_Setup_v[0-9.]+',
        f'OutputBaseFilename=FastCut_Setup_v{new_ver}'
    )
    update_file(
        ROOT_DIR / "installer.iss",
        r'; Inno Setup Script for FastCut v[0-9.]+',
        f'; Inno Setup Script for FastCut v{new_ver}'
    )
    update_file(
        ROOT_DIR / "installer.iss",
        r'FastCut_Setup_v[0-9.]+\.exe',
        f'FastCut_Setup_v{new_ver}.exe'
    )

    # 3. build.bat
    update_file(
        ROOT_DIR / "build.bat",
        r'FastCut_Setup_v[0-9.]+\.exe',
        f'FastCut_Setup_v{new_ver}.exe'
    )

    # 4. package.json in ROOT_DIR
    update_file(
        ROOT_DIR / "package.json",
        r'"version":\s*"[^"]+"',
        f'"version": "{new_ver}"'
    )

    # 5. static/index.html (Desktop App UI)
    update_file(
        ROOT_DIR / "static" / "index.html",
        r'<span class="app-version-tag"[^>]*>v[0-9.]+</span>',
        f'<span class="app-version-tag" id="appVersionTag">v{new_ver}</span>'
    )

    # 6. website/index.html
    update_file(
        WEBSITE_DIR / "index.html",
        r'<span class="brand-badge">v[0-9.]+</span>',
        f'<span class="brand-badge">v{new_ver}</span>'
    )
    update_file(
        WEBSITE_DIR / "index.html",
        r'FastCut_Setup_v[0-9.]+\.exe',
        f'FastCut_Setup_v{new_ver}.exe'
    )

    # 7. FastCut-Website remains unchanged per user instructions (no updates to external repo)
    print(f"\n[DONE] Successfully updated FastCut Pro repository to v{new_ver}!")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        curr = get_current_version()
        print(f"Current version is: {curr}")
        print("Usage: python bump_version.py <version> | --patch | --minor | --major")
        sys.exit(0)

    arg = sys.argv[1].strip()
    if arg in ["--major", "--minor", "--patch"]:
        target = calculate_next_version(get_current_version(), arg)
    else:
        target = arg.lstrip("v")

    apply_version(target)
