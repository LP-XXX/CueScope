"""Public release evidence, ZIP integrity and tag semantics."""

import hashlib
import importlib.util
import json
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f"tools/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


WSS_RESULT = {"backend": "schannel", "bound": True, "untrusted_rejected": True}
TLS_FILES = {"_internal/PySide6/plugins/tls/qschannelbackend.dll": b"schannel",
             "_internal/libcrypto-3.dll": b"cpython crypto", "_internal/libssl-3.dll": b"cpython ssl"}


def archive_at(tmp_path, *, readme="[Guide](QUICK_START.md)", omit=None, stale_identity=False,
               qq_wss_check=None, extra_files=None):
    version = load("build_release").VERSION
    folder = f"CueScope-{version}"
    archive = tmp_path / f"{folder}-win-x64.zip"
    files = {"README.md": readme.encode(), "QUICK_START.md": b"offline setup", "VALIDATION.md": b"short test",
             "THIRD_PARTY_NOTICES.md": b"third party", "CueScope.exe": b"stub exe",
             "capture-component/DealWatchCapture.exe": b"stub component", "validation/source-snapshot.json": b"{}"}
    files.update(extra_files or {})
    def digest(name):
        return hashlib.sha256(files[name]).hexdigest()
    files["validation/build-info.json"] = json.dumps({
        "version": version, "main_sha256": "stale" if stale_identity else digest("CueScope.exe"),
        "capture_sha256": digest("capture-component/DealWatchCapture.exe"),
        "source_snapshot_sha256": digest("validation/source-snapshot.json"),
    }).encode()
    evidence = {
        "automated-tests": {"passed": True, "test_counts": {"tests": 2, "failures": 0, "errors": 0, "skipped": 0},
                            "checks": [{"name": "pytest", "passed": True}, {"name": "ruff", "passed": True}],
                            "private_error": "synthetic-private-path"},
        f"package-smoke-{version}": {"passed": True, "frozen": True, "qq_pairing_module": True},
        f"capture-component-self-test-{version}": {"payload": {"ok": True}},
        f"capture-pool-self-test-{version}": {"passed": True, "captured_frames": 0, "remaining_processes": 0,
                                               "ready_workers": 2},
    }
    if qq_wss_check is not None:
        evidence[f"package-smoke-{version}"]["qq_wss_check"] = qq_wss_check
    for name, report in evidence.items():
        files[f"validation/{name}.json"] = json.dumps(report).encode()
    files["SHA256SUMS.txt"] = "".join(f"{digest(name)}  {name}\n" for name in files if name != omit).encode()
    with zipfile.ZipFile(archive, "w") as bundle:
        for name, data in files.items():
            bundle.writestr(folder + "/" + name, data)
    checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_bytes(f"{checksum}  {archive.name}\n".encode())
    return archive


def test_verify_zip_without_executing(tmp_path):
    archive = archive_at(tmp_path)
    summary = load("check_release").verify_archive(archive)
    assert summary["archive_sha256"] == hashlib.sha256(archive.read_bytes()).hexdigest()
    assert summary["offline_test_counts"]["tests"] == 2
    assert "synthetic-private-path" not in json.dumps(summary)


def test_legacy_archive_requires_wss_evidence_for_encrypted_gate(tmp_path):
    with pytest.raises(ValueError, match="Missing verified QQ WSS pairing and certificate rejection"):
        load("check_release").verify_archive(archive_at(tmp_path), require_qq_wss=True)


def test_encrypted_archive_reports_verified_binding(tmp_path):
    archive = archive_at(tmp_path, qq_wss_check=WSS_RESULT, extra_files=TLS_FILES)
    assert load("check_release").verify_archive(archive, require_qq_wss=True)["qq_wss_check"] == WSS_RESULT


@pytest.mark.parametrize("invalid", [{"backend": "openssl"}, {"bound": False}, {"untrusted_rejected": False}])
def test_invalid_wss_evidence_is_rejected_even_without_explicit_gate(tmp_path, invalid):
    archive = archive_at(tmp_path, qq_wss_check={**WSS_RESULT, **invalid}, extra_files=TLS_FILES)
    with pytest.raises(ValueError, match="Missing verified QQ WSS"):
        load("check_release").verify_archive(archive)


@pytest.mark.parametrize("missing", TLS_FILES)
def test_missing_required_tls_dll_is_rejected(tmp_path, missing):
    files = {path: data for path, data in TLS_FILES.items() if path != missing}
    archive = archive_at(tmp_path, qq_wss_check=WSS_RESULT, extra_files=files)
    with pytest.raises(ValueError, match="Unexpected Qt TLS payload"):
        load("check_release").verify_archive(archive, require_qq_wss=True)


@pytest.mark.parametrize("dll", ["QOpenSSLBackend.dll", "libssl-3-x64.dll", "libcrypto-3-x64.dll"])
def test_external_qt_tls_dll_is_rejected(tmp_path, dll):
    archive = archive_at(tmp_path, qq_wss_check=WSS_RESULT,
                         extra_files={**TLS_FILES, f"_internal/nested/{dll}": b"unexpected"})
    with pytest.raises(ValueError, match="Unexpected Qt TLS payload"):
        load("check_release").verify_archive(archive, require_qq_wss=True)


def test_extracted_executable_must_reproduce_wss_evidence(tmp_path, monkeypatch):
    module = load("check_release")
    archive = archive_at(tmp_path, qq_wss_check=WSS_RESULT, extra_files=TLS_FILES)
    def smoke_without_wss(exe, report, *, cwd):
        assert exe.is_file() and cwd.is_dir()
        report.write_text(json.dumps({"passed": True, "frozen": True, "version": load("build_release").VERSION}),
                          encoding="utf-8")
    monkeypatch.setattr(module, "smoke_with_wss", smoke_without_wss)
    with pytest.raises(ValueError, match="Extracted program failed its QQ WSS regression"):
        module.verify_archive(archive, smoke=True, require_qq_wss=True)


@pytest.mark.parametrize("options,reason", [
    ({"readme": "[Broken](src/deal_watch/assets/brand/cuescope.png)"}, "document link"),
    ({"omit": "CueScope.exe"}, "does not list"),
    ({"stale_identity": True}, "Build identity"),
])
def test_inconsistent_zip_is_rejected(tmp_path, options, reason):
    with pytest.raises(ValueError, match=reason):
        load("check_release").verify_archive(archive_at(tmp_path, **options))


def test_tag_must_identify_numeric_application_version():
    module = load("build_release")
    for invalid in ("v99.0.0", f"v{module.VERSION}-rc.0", f"v{module.VERSION}-rc.1.extra"):
        with pytest.raises(ValueError, match="Tag must match"):
            module.check_tag(invalid)


def test_runtime_payload_rejects_undeclared_file_inside_allowed_directory(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "tools"))
    module = load("finalize_package")
    module.DIST = tmp_path / "app"
    module.EVIDENCE_DIR = tmp_path / "reports"
    module.EVIDENCE_DIR.mkdir()
    directory = module.DIST / "_internal"
    directory.mkdir(parents=True)
    (module.DIST / "CueScope.exe").write_bytes(b"app")
    digest = hashlib.sha256(b"app").hexdigest()
    (module.EVIDENCE_DIR / f"frozen-payload-{module.VERSION}.sha256").write_text(
        f"{digest}  CueScope.exe\n", encoding="utf-8")
    module.verify_frozen_payload()
    (directory / "arbitrary-note.txt").write_text("synthetic private note", encoding="utf-8")
    with pytest.raises(ValueError, match="contents changed"):
        module.verify_frozen_payload()
