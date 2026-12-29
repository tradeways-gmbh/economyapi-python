"""Generate the local account package using the same credentials as the client."""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

from ._generate import HEADER, Json, render
from ._http import BASE_URL, headers, resolve_key

PACKAGE = "economyapi_account"
INIT = """from . import models as models
from ._async.resources import AsyncEconomyApi as AsyncEconomyApi
from ._sync.resources import EconomyApi as EconomyApi
"""


def fetch() -> Json:
    key = resolve_key(None)
    response = httpx.get(f"{BASE_URL}/openapi.json", headers=headers(key), timeout=60)
    if not response.is_success:
        raise ValueError(
            f"Could not read your account's API document (HTTP {response.status_code})"
        )
    document: Json = response.json()
    return document


def sources(document: Json) -> dict[str, str]:
    try:
        files = render(document)
        files.update(
            {
                "__init__.py": HEADER + INIT,
                "_async/__init__.py": "",
                "_sync/__init__.py": "",
                "py.typed": "",
                ".gitignore": "*\n",
            }
        )
        for name, source in files.items():
            if name.endswith(".py"):
                compile(source, name, "exec")
        return files
    except (AttributeError, KeyError, IndexError, SyntaxError, TypeError, ValueError) as error:
        raise ValueError("Unsupported API document. Check your economyapi version.") from error


def digest(files: dict[str, str]) -> str:
    check = hashlib.sha256()
    for name, source in sorted(files.items()):
        check.update(f"{name}\0{source}\0".encode())
    return check.hexdigest()


def check_destination(target: Path, files: dict[str, str]) -> None:
    """Only replace a previous, unedited generation. Refuse unrelated files and links."""
    marker = target / ".economyapi"
    error = ValueError(f"Move or rename the existing {target.name} before syncing.")
    if target.is_symlink() or not marker.is_file():
        raise error
    for path in target.rglob("*"):
        name = path.relative_to(target)
        if path.is_symlink():
            raise error
        if path.is_dir() or path == marker or name.as_posix() in files:
            continue
        if name.parent.name != "__pycache__" or path.suffix != ".pyc":
            raise error
    try:
        current = {name: (target / name).read_text(encoding="utf-8") for name in files}
    except FileNotFoundError:
        raise error from None
    if marker.read_text(encoding="utf-8") != digest(current):
        raise error


def sync(document: Json, project: Path) -> None:
    files = sources(document)
    target = project / PACKAGE
    with TemporaryDirectory(dir=project) as tmp:
        package = Path(tmp) / PACKAGE
        package.mkdir(mode=0o700)
        for name, source in files.items():
            path = package / name
            path.parent.mkdir(exist_ok=True)
            path.write_text(source, encoding="utf-8")
        (package / ".economyapi").write_text(digest(files), encoding="utf-8")
        previous = Path(tmp) / "previous"
        if target.exists() or target.is_symlink():
            check_destination(target, files)
            target.rename(previous)
        try:
            package.rename(target)
        except OSError:
            if previous.exists():
                previous.rename(target)
            raise


def main() -> int:
    parser = argparse.ArgumentParser(prog="economyapi")
    parser.add_argument("command", choices=["sync"], help="generate the client for your API key")
    parser.parse_args()
    try:
        sync(fetch(), Path.cwd())
    except httpx.HTTPError:
        print("Could not reach Economy API.", file=sys.stderr)
        return 1
    except (OSError, ValueError) as error:
        print(f"economyapi: {error}", file=sys.stderr)
        return 1
    print(f"Generated {PACKAGE}/. Use 'from {PACKAGE} import EconomyApi'.")
    return 0
