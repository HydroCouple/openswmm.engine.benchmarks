"""The coupling suite must find the engine library on every platform layout.

Nightly 2026-11-22: Linux scored 3 coupling cells against Windows' 29, because
the suite looked for the engine shared library only in bin/Release. The Windows
build action copies openswmm.engine.dll there; Linux leaves
libopenswmm.engine.so in build/src/engine.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from suites.coupling.suite import find_engine_libraries, run_env  # noqa: E402


def _touch(p: Path) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"")
    return p


def test_linux_layout_library_in_src_engine_is_found(tmp_path):
    native = tmp_path / "bin" / "Release"
    native.mkdir(parents=True)
    lib = _touch(tmp_path / "src" / "engine" / "libopenswmm.engine.so")
    _touch(tmp_path / "src" / "legacy" / "engine" / "libopenswmm.legacy.engine.so")
    found = find_engine_libraries(native, extra_dirs=[native, tmp_path / "src" / "engine",
                                                      tmp_path / "src" / "legacy" / "engine"])
    assert found == [lib]


def test_windows_layout_library_beside_the_cli_wins(tmp_path):
    native = tmp_path / "bin" / "Release"
    dll = _touch(native / "openswmm.engine.dll")
    _touch(tmp_path / "src" / "engine" / "Release" / "openswmm.engine.dll")
    found = find_engine_libraries(native, extra_dirs=[tmp_path / "src" / "engine" / "Release"])
    assert found == [dll]


def test_legacy_library_alone_is_not_mistaken_for_the_engine(tmp_path):
    native = tmp_path / "bin" / "Release"
    _touch(native / "libopenswmm.legacy.engine.so")
    assert find_engine_libraries(native, extra_dirs=[]) == []


def test_worker_loader_path_includes_the_library_directory(tmp_path):
    native = tmp_path / "bin" / "Release"
    lib = tmp_path / "src" / "engine" / "libopenswmm.engine.so"
    # No split on ":": a Windows path carries one after its drive letter.
    for var in ("LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH"):
        assert run_env(native, lib)[var].startswith(f"{native}:{lib.parent}")
        beside = run_env(native, native / "openswmm.engine.dll")[var]
        assert beside.startswith(str(native)) and str(lib.parent) not in beside
        assert str(lib.parent) not in run_env(native)[var]

