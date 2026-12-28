"""Offline unit tests for tools/lithpkg/lithpkg.py.

No real pacman, flatpak, or privileged commands are executed: all subprocess
and filesystem interactions are mocked or redirected to pytest temporary paths.
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
LITHPKG_PATH = REPO_ROOT / "tools" / "lithpkg" / "lithpkg.py"

spec = importlib.util.spec_from_file_location("lithpkg_under_test", LITHPKG_PATH)
assert spec is not None and spec.loader is not None
lithpkg = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = lithpkg
spec.loader.exec_module(lithpkg)


def completed(returncode: int = 0, stdout: str = "", stderr: str = ""):
    return subprocess.CompletedProcess(
        args=[],
        returncode=returncode,
        stdout=stdout,
        stderr=stderr,
    )


def patch_which(monkeypatch, mapping):
    monkeypatch.setattr(lithpkg.shutil, "which", lambda name: mapping.get(name))


def patch_run(monkeypatch, handler):
    monkeypatch.setattr(lithpkg, "_run", handler)


# ---------------------------------------------------------------------------
# Size parsing and formatting
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1024 B", 1024),
        ("12.50 MiB", int(12.5 * 1024**2)),
        ("1.5 GiB", int(1.5 * 1024**3)),
        ("2 MB", 2_000_000),
        ("512 KiB", 512 * 1024),
        ("no size here", 0),
        ("", 0),
    ],
)
def test_parse_size(text, expected):
    assert lithpkg.parse_size(text) == expected


def test_format_size():
    assert lithpkg.format_size(0) == "unknown"
    assert lithpkg.format_size(-1) == "unknown"
    assert lithpkg.format_size(1) == "1 B"
    assert lithpkg.format_size(1024) == "1.00 KiB"
    assert lithpkg.format_size(1024**3) == "1.00 GiB"


# ---------------------------------------------------------------------------
# Package name validation
# ---------------------------------------------------------------------------


def test_validate_names_filters_empty_values():
    assert lithpkg._validate_names(["bash", "", "neovim"]) == ["bash", "neovim"]


def test_validate_names_requires_at_least_one_name():
    with pytest.raises(lithpkg.LithpkgError, match="No package name given"):
        lithpkg._validate_names([])
    with pytest.raises(lithpkg.LithpkgError, match="No package name given"):
        lithpkg._validate_names(["", ""])


@pytest.mark.parametrize(
    "name",
    ["-Syu", "--force", "bad name", "tab\tname", "newline\nname"],
)
def test_validate_names_rejects_invalid_names(name):
    with pytest.raises(lithpkg.LithpkgError, match="Invalid package name"):
        lithpkg._validate_names([name])


# ---------------------------------------------------------------------------
# Unsupported package formats
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("target", "needle"),
    [
        ("google-chrome.deb", "Debian (.deb) packages are not supported"),
        ("example.rpm", "RPM (.rpm) packages are not supported"),
        ("example.lpk", "LPK package format is not implemented"),
        ("example.snap", "Snap is not supported"),
        ("pkg-1.0-1-x86_64.pkg.tar.zst", "sudo pacman -U"),
        ("pkg-1.0-1-x86_64.pkg.tar.xz", "sudo pacman -U"),
    ],
)
def test_unsupported_targets_are_rejected(target, needle):
    with pytest.raises(lithpkg.LithpkgError, match=re.escape(needle)):
        lithpkg._reject_unsupported_targets([target])


@pytest.mark.parametrize("target", ["neovim", "org.mozilla.firefox"])
def test_supported_targets_are_allowed(target):
    assert lithpkg._reject_unsupported_targets([target]) is None


@pytest.mark.parametrize("fmt", ["deb", ".deb", "DEB", "rpm", "lpk", "snap"])
def test_reject_format_uses_known_messages(fmt):
    key = fmt.lstrip(".").lower()
    with pytest.raises(
        lithpkg.LithpkgError, match=re.escape(lithpkg.UNSUPPORTED_FORMATS[key])
    ):
        lithpkg.reject_format(fmt)


def test_reject_format_unknown_format():
    with pytest.raises(lithpkg.LithpkgError, match="Unsupported package format: foo"):
        lithpkg.reject_format("foo")


def test_cli_unsupported_subcommand_reports_error(capsys):
    assert lithpkg.main(["deb"]) == 1
    captured = capsys.readouterr()
    assert "Debian (.deb) packages are not supported" in captured.err


def test_cli_without_command_prints_help(capsys):
    assert lithpkg.main([]) == 1
    assert "usage:" in capsys.readouterr().out.lower()


def test_pacman_install_rejects_unsupported_before_running(monkeypatch):
    patch_which(monkeypatch, {"pacman": "/usr/bin/pacman"})

    def unexpected_run(*args, **kwargs):
        raise AssertionError("pacman must not be invoked for unsupported formats")

    patch_run(monkeypatch, unexpected_run)
    with pytest.raises(lithpkg.LithpkgError, match="Debian"):
        lithpkg.Pacman().install(["google-chrome.deb"])


# ---------------------------------------------------------------------------
# Low-level subprocess and key/value parsing
# ---------------------------------------------------------------------------


def test_run_wraps_missing_command(monkeypatch):
    def fake_run(*args, **kwargs):
        raise FileNotFoundError("missing")

    monkeypatch.setattr(lithpkg.subprocess, "run", fake_run)
    with pytest.raises(
        lithpkg.LithpkgError, match="Required command not found: missing-tool"
    ):
        lithpkg._run(["missing-tool"])


def test_parse_key_values_handles_continuation_lines():
    text = (
        "Name            : bash\n"
        "Description     : The GNU Bourne Again shell\n"
        "                  with continuation text\n"
        "Version         : 5.2.1-1\n"
    )
    info = lithpkg._parse_key_values(text)
    assert info["Name"] == "bash"
    assert info["Description"] == "The GNU Bourne Again shell with continuation text"
    assert info["Version"] == "5.2.1-1"


# ---------------------------------------------------------------------------
# Pacman parsing
# ---------------------------------------------------------------------------


PACMAN_SEARCH_OUTPUT = (
    "\x1b[1mcore/bash 5.2.1-1 [installed]\x1b[0m\n"
    "    The GNU Bourne Again shell\n"
    "\n"
    "extra/neovim 0.10.0-1\x1b[0m\n"
    "    Vim-fork focused on extensibility\n"
    "    and usability\n"
)


def test_pacman_search_parses_ansi_and_descriptions(monkeypatch):
    patch_which(monkeypatch, {"pacman": "/usr/bin/pacman"})
    patch_run(monkeypatch, lambda cmd, **kwargs: completed(0, PACMAN_SEARCH_OUTPUT))

    packages = lithpkg.Pacman().search("sh")

    assert [
        (pkg.name, pkg.version, pkg.repository, pkg.installed) for pkg in packages
    ] == [
        ("bash", "5.2.1-1", "core", True),
        ("neovim", "0.10.0-1", "extra", False),
    ]
    assert packages[0].description == "The GNU Bourne Again shell"
    assert packages[1].description == "Vim-fork focused on extensibility and usability"


def test_pacman_search_raises_on_real_error(monkeypatch):
    patch_which(monkeypatch, {"pacman": "/usr/bin/pacman"})
    patch_run(
        monkeypatch,
        lambda cmd, **kwargs: completed(2, "", "\x1b[31minvalid db\x1b[0m\n"),
    )

    with pytest.raises(lithpkg.LithpkgError, match="pacman search failed: invalid db"):
        lithpkg.Pacman().search("sh")


def test_pacman_info_parses_repository_package(monkeypatch):
    patch_which(monkeypatch, {"pacman": "/usr/bin/pacman"})
    sync_info = (
        "Repository      : core\n"
        "Name            : bash\n"
        "Version         : 5.2.1-1\n"
        "Description     : The GNU Bourne Again shell\n"
        "Installed Size  : 3.50 MiB\n"
    )
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(list(cmd))
        if "-Si" in cmd:
            return completed(0, sync_info)
        if "-Q" in cmd:
            return completed(1, "", "error: package 'bash' was not found")
        raise AssertionError(f"unexpected command: {cmd}")

    patch_run(monkeypatch, fake_run)
    pkg = lithpkg.Pacman().info("bash")

    assert pkg is not None
    assert pkg.name == "bash"
    assert pkg.version == "5.2.1-1"
    assert pkg.repository == "core"
    assert pkg.description == "The GNU Bourne Again shell"
    assert pkg.size == int(3.5 * 1024**2)
    assert pkg.installed is False
    assert calls == [["pacman", "-Si", "bash"], ["pacman", "-Q", "bash"]]


def test_pacman_info_falls_back_to_local_package(monkeypatch):
    patch_which(monkeypatch, {"pacman": "/usr/bin/pacman"})
    local_info = (
        "Name            : neovim\n"
        "Version         : 0.10.0-1\n"
        "Description     : Vim-fork focused on extensibility\n"
        "Installed Size  : 20.00 MiB\n"
    )

    def fake_run(cmd, **kwargs):
        if "-Si" in cmd:
            return completed(1, "", "not found")
        if "-Qi" in cmd:
            return completed(0, local_info)
        raise AssertionError(f"unexpected command: {cmd}")

    patch_run(monkeypatch, fake_run)
    pkg = lithpkg.Pacman().info("neovim")

    assert pkg is not None
    assert pkg.installed is True
    assert pkg.repository == "local"
    assert pkg.size == 20 * 1024**2


def test_pacman_orphans_parses_lines(monkeypatch):
    patch_which(monkeypatch, {"pacman": "/usr/bin/pacman"})
    patch_run(monkeypatch, lambda cmd, **kwargs: completed(0, "libfoo\n\nlibbar\n"))

    assert lithpkg.Pacman().orphans() == ["libfoo", "libbar"]


def test_pacman_dependency_issues(monkeypatch):
    patch_which(monkeypatch, {"pacman": "/usr/bin/pacman"})
    patch_run(monkeypatch, lambda cmd, **kwargs: completed(0))
    assert lithpkg.Pacman().dependency_issues() == []

    patch_run(
        monkeypatch,
        lambda cmd, **kwargs: completed(1, "\x1b[31mmissing dep\x1b[0m\n", "warning"),
    )
    issues = lithpkg.Pacman().dependency_issues()
    assert "missing dep" in issues
    assert "warning" in issues


# ---------------------------------------------------------------------------
# Flatpak parsing
# ---------------------------------------------------------------------------


def test_flatpak_available(monkeypatch):
    patch_which(monkeypatch, {"flatpak": "/usr/bin/flatpak"})
    assert lithpkg.Flatpak().available() is True
    patch_which(monkeypatch, {})
    assert lithpkg.Flatpak().available() is False


def test_flatpak_search_parses_tab_columns(monkeypatch):
    patch_which(monkeypatch, {"flatpak": "/usr/bin/flatpak"})
    output = (
        "Name\tApplication\tVersion\tDescription\n"
        "Firefox\torg.mozilla.firefox\t128.0\tFast web browser\n"
        "GIMP\torg.gimp.GIMP\t2.10\tImage editor\n"
    )
    patch_run(monkeypatch, lambda cmd, **kwargs: completed(0, output))

    packages = lithpkg.Flatpak().search("browser")

    assert [pkg.name for pkg in packages] == ["org.mozilla.firefox", "org.gimp.GIMP"]
    assert packages[0].version == "128.0"
    assert packages[0].format == "flatpak"
    assert packages[0].description == "Firefox — Fast web browser"
    assert packages[1].description == "GIMP — Image editor"


def test_flatpak_search_whitespace_fallback(monkeypatch):
    patch_which(monkeypatch, {"flatpak": "/usr/bin/flatpak"})
    output = "Firefox   org.mozilla.firefox   128.0   Fast browser\n"
    patch_run(monkeypatch, lambda cmd, **kwargs: completed(0, output))

    packages = lithpkg.Flatpak().search("browser")

    assert len(packages) == 1
    assert packages[0].name == "org.mozilla.firefox"
    assert packages[0].version == "128.0"
    assert packages[0].description == "Firefox — Fast browser"


def test_flatpak_info_parses_key_values(monkeypatch):
    patch_which(monkeypatch, {"flatpak": "/usr/bin/flatpak"})
    output = (
        "Ref: app/org.mozilla.firefox/x86_64/stable\n"
        "ID: org.mozilla.firefox\n"
        "Name: Firefox\n"
        "Version: 128.0\n"
    )
    patch_run(monkeypatch, lambda cmd, **kwargs: completed(0, output))

    pkg = lithpkg.Flatpak().info("org.mozilla.firefox")

    assert pkg is not None
    assert pkg.name == "org.mozilla.firefox"
    assert pkg.version == "128.0"
    assert pkg.description == "Firefox"
    assert pkg.format == "flatpak"
    assert pkg.installed is True


# ---------------------------------------------------------------------------
# Doctor checks
# ---------------------------------------------------------------------------


@pytest.fixture
def doctor_env(tmp_path, monkeypatch):
    etc = tmp_path / "etc"
    mirror_dir = etc / "pacman.d"
    sync_dir = tmp_path / "var" / "lib" / "pacman" / "sync"
    cache_dir = tmp_path / "var" / "cache" / "pacman" / "pkg"
    mirror_dir.mkdir(parents=True)
    sync_dir.mkdir(parents=True)
    cache_dir.mkdir(parents=True)

    pacman_conf = etc / "pacman.conf"
    mirrorlist = mirror_dir / "mirrorlist"
    lock_file = tmp_path / "var" / "lib" / "pacman" / "db.lck"
    pacman_conf.write_text("[options]\n", encoding="utf-8")
    mirrorlist.write_text(
        "Server = https://mirror.example/archlinux/$repo/os/$arch\n",
        encoding="utf-8",
    )
    (sync_dir / "core.db").write_text("", encoding="utf-8")

    mapping = {
        "/etc/pacman.conf": pacman_conf,
        "/etc/pacman.d/mirrorlist": mirrorlist,
        "/var/lib/pacman/sync": sync_dir,
        "/var/lib/pacman/db.lck": lock_file,
        "/var/cache/pacman/pkg": cache_dir,
    }
    real_path = lithpkg.Path

    def mapped_path(value):
        return mapping.get(str(value), real_path(value))

    monkeypatch.setattr(lithpkg, "Path", mapped_path)
    monkeypatch.setattr(lithpkg.os, "geteuid", lambda: 0)
    patch_which(
        monkeypatch,
        {"pacman": "/usr/bin/pacman", "sudo": "/usr/bin/sudo"},
    )
    monkeypatch.setattr(
        lithpkg.shutil,
        "disk_usage",
        lambda _: SimpleNamespace(free=10 * 1024**3),
    )
    monkeypatch.setattr(lithpkg.Pacman, "dependency_issues", lambda self: [])
    monkeypatch.setattr(lithpkg.Pacman, "orphans", lambda self: [])

    return SimpleNamespace(mapping=mapping, tmp_path=tmp_path)


def test_doctor_reports_healthy_system(doctor_env):
    assert lithpkg.Lithpkg().doctor() == []


def test_doctor_stops_when_pacman_is_missing(monkeypatch):
    monkeypatch.setattr(lithpkg.os, "geteuid", lambda: 0)
    patch_which(monkeypatch, {})

    assert lithpkg.Lithpkg().doctor() == ["pacman is not installed or not in PATH."]


def test_doctor_reports_missing_sudo_for_non_root(doctor_env, monkeypatch):
    monkeypatch.setattr(lithpkg.os, "geteuid", lambda: 1000)
    patch_which(monkeypatch, {"pacman": "/usr/bin/pacman"})

    issues = lithpkg.Lithpkg().doctor()

    assert any("sudo is not installed" in issue for issue in issues)


def test_doctor_reports_common_system_issues(doctor_env, monkeypatch):
    env = doctor_env
    env.mapping["/etc/pacman.conf"].unlink()
    env.mapping["/etc/pacman.d/mirrorlist"].write_text(
        "# no servers\n", encoding="utf-8"
    )
    for db_file in env.mapping["/var/lib/pacman/sync"].glob("*.db"):
        db_file.unlink()
    env.mapping["/var/lib/pacman/db.lck"].write_text("", encoding="utf-8")
    monkeypatch.setattr(
        lithpkg.Pacman,
        "dependency_issues",
        lambda self: ["missing dependency: libfoo"],
    )
    monkeypatch.setattr(
        lithpkg.Pacman,
        "orphans",
        lambda self: [f"orphan{i}" for i in range(12)],
    )
    monkeypatch.setattr(
        lithpkg.shutil,
        "disk_usage",
        lambda _: SimpleNamespace(free=100 * 1024**2),
    )

    issues = lithpkg.Lithpkg().doctor()
    joined = "\n".join(issues)

    assert "/etc/pacman.conf is missing." in joined
    assert "mirrorlist has no active Server entries." in joined
    assert "Pacman sync databases are not initialized" in joined
    assert "Pacman database lock exists" in joined
    assert "missing dependency: libfoo" in joined
    assert "Orphaned packages: orphan0, orphan1" in joined
    assert "(+2 more)" in joined
    assert "Low disk space" in joined
