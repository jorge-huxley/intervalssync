#!/usr/bin/env python3
"""Small dependency-free probe for the APK size study.

It records the APK's real contents and can fail a build when the expected
ABI, native-library compression mode, or Python app-package exclusions are not
present. Run it from the repository root ``python3 .github/scripts/apk_probe.py``.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import io
import json
import zipfile
from pathlib import Path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _entry_dict(info: zipfile.ZipInfo) -> dict:
    return {
        "name": info.filename,
        "size": info.file_size,
        "compressed": info.compress_size,
        "method": info.compress_type,
    }


def probe(path: Path) -> dict:
    with zipfile.ZipFile(path) as apk:
        infos = [info for info in apk.infolist() if not info.is_dir()]
        names = [info.filename for info in infos]
        abis = sorted(
            {
                name.split("/")[1]
                for name in names
                if name.startswith("lib/") and name.count("/") >= 2
            }
        )
        lib_infos = [info for info in infos if info.filename.startswith("lib/")]
        so_infos = [info for info in infos if info.filename.endswith(".so")]
        so_modes = collections.Counter(info.compress_type for info in so_infos)
        if so_modes and set(so_modes) == {0}:
            so_mode = "stored"
        elif so_modes and set(so_modes) == {8}:
            so_mode = "deflated"
        else:
            so_mode = "mixed"

        top_entries = [
            _entry_dict(info)
            for info in sorted(infos, key=lambda item: item.file_size, reverse=True)[:30]
        ]

        app_info = next(
            (info for info in infos if info.filename == "assets/app.zip"), None
        )
        if app_info is None:
            raise SystemExit("assets/app.zip not found")
        with zipfile.ZipFile(
            io.BytesIO(apk.read("assets/app.zip"))
        ) as app_zip:
            app_infos = [
                info for info in app_zip.infolist() if not info.is_dir()
            ]
        app_names = [info.filename for info in app_infos]
        app_top = [
            _entry_dict(info)
            for info in sorted(
                app_infos, key=lambda item: item.file_size, reverse=True
            )[:20]
        ]

        def app_bytes(prefix: str) -> int:
            return sum(
                info.file_size
                for info in app_infos
                if info.filename == prefix or info.filename.startswith(prefix + "/")
            )

        app_prefixes = {name.split("/")[0] for name in app_names}
        assets = {
            "stdlib_zip": next(
                (info.file_size for info in infos if info.filename == "assets/stdlib.zip"),
                0,
            ),
            "sitepackages_zip": next(
                (
                    info.file_size
                    for info in infos
                    if info.filename == "assets/sitepackages.zip"
                ),
                0,
            ),
            "app_zip": app_info.file_size,
        }
        lib_bytes = {
            abi: sum(
                info.file_size
                for info in lib_infos
                if info.filename.startswith(f"lib/{abi}/")
            )
            for abi in abis
        }

        return {
            "path": str(path),
            "size": path.stat().st_size,
            "sha256": _sha256(path),
            "entry_count": len(infos),
            "entries_uncompressed": sum(item.file_size for item in infos),
            "entries_compressed": sum(item.compress_size for item in infos),
            "abis": abis,
            "lib_bytes_by_abi": lib_bytes,
            "so_compression": {
                "mode": so_mode,
                "count": len(so_infos),
                "stored": so_modes.get(0, 0),
                "deflated": so_modes.get(8, 0),
                "other": sum(
                    count for method, count in so_modes.items() if method not in (0, 8)
                ),
            },
            "flutter_engine_bytes": sum(
                item.file_size
                for item in lib_infos
                if item.filename.endswith("/libflutter.so")
            ),
            "dart_app_bytes": sum(
                item.file_size
                for item in lib_infos
                if item.filename.endswith("/libapp.so")
            ),
            "libpython_bytes": sum(
                item.file_size
                for item in lib_infos
                if item.filename.endswith("/libpython3.13.so")
            ),
            "python_native_extension_bytes": sum(
                item.file_size
                for item in so_infos
                if not item.filename.endswith(
                    ("/libflutter.so", "/libapp.so", "/libpython3.13.so")
                )
            ),
            "python_archives": assets,
            "python_archives_bytes": sum(assets.values()),
            "app_zip": {
                "entry_count": len(app_infos),
                "uncompressed_bytes": sum(item.file_size for item in app_infos),
                "uncompressed_compressed_bytes": sum(
                    item.compress_size for item in app_infos
                ),
                "has_venv": ".venv" in app_prefixes,
                "has_git": ".git" in app_prefixes,
                "has_github": ".github" in app_prefixes,
                "has_tests": "tests" in app_prefixes,
                "has_docs": "docs" in app_prefixes,
                ".venv_bytes": app_bytes(".venv"),
                ".git_bytes": app_bytes(".git"),
                ".github_bytes": app_bytes(".github"),
                "tests_bytes": app_bytes("tests"),
                "docs_bytes": app_bytes("docs"),
                "src_bytes": app_bytes("src"),
                "assets_bytes": app_bytes("assets"),
                "top_entries": app_top,
            },
            "top_entries": top_entries,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--expect-abi", action="append", default=[])
    parser.add_argument("--expect-so-mode", choices=("stored", "deflated"))
    parser.add_argument("--expect-no-github", action="store_true")
    parser.add_argument("--expect-clean", action="store_true")
    args = parser.parse_args()

    data = probe(args.apk)

    if args.expect_abi and data["abis"] != sorted(args.expect_abi):
        raise SystemExit(
            f"ABI mismatch: expected {sorted(args.expect_abi)}, got {data['abis']}"
        )
    if args.expect_so_mode and data["so_compression"]["mode"] != args.expect_so_mode:
        raise SystemExit(
            f"Native library compression mismatch: expected "
            f"{args.expect_so_mode}, got {data['so_compression']}"
        )
    if args.expect_no_github and data["app_zip"]["has_github"]:
        raise SystemExit("assets/app.zip still contains .github")
    if args.expect_clean:
        for key in (".venv", ".git", ".github", "tests", "docs"):
            if data["app_zip"][f"has_{key.lstrip('.').replace('-', '_')}"]:
                raise SystemExit(f"assets/app.zip still contains {key}")

    rendered = json.dumps(data, ensure_ascii=False, indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered + "\n", encoding="utf-8")
    print(
        f"APK {data['size']} bytes, SHA256 {data['sha256']}, "
        f"ABIs {data['abis']}, .so mode {data['so_compression']['mode']}, "
        f"app.zip .venv={data['app_zip']['has_venv']}"
    )


if __name__ == "__main__":
    main()
