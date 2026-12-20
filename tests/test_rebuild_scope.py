"""rebuild.py attests and --check verifies all code, packaged data and lock
files that determine the results (issue #14, audit item 4a)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))

import rebuild  # noqa: E402


def _fake_checkout(root: Path) -> None:
    for rel, text in {
        "analysis/run_all.py": "print('run')\n",
        "uk_ai_study/shocks.py": "X = 1\n",
        "statesim/evidence.py": "Y = 2\n",
        "uk_ai_study/data/uk_soc2020_ai_exposure.csv": "soc,exp\n1111,0.5\n",
        "uv.lock": "version = 1\n",
        "pyproject.toml": "[project]\nname = 'x'\n",
    }.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


def test_attestation_covers_statesim_data_and_lock(tmp_path):
    _fake_checkout(tmp_path)
    h = rebuild.source_hashes(tmp_path)
    assert "statesim/evidence.py" in h["script_sha256"]
    assert "uk_ai_study/data/uk_soc2020_ai_exposure.csv" in h["data_sha256"]
    assert set(h["lock_sha256"]) == {"uv.lock", "pyproject.toml"}
    assert rebuild.check_sources(h, tmp_path) == []


def test_changed_statesim_data_or_lock_is_flagged(tmp_path):
    _fake_checkout(tmp_path)
    att = rebuild.source_hashes(tmp_path)
    (tmp_path / "statesim/evidence.py").write_text("Y = 3\n")
    (tmp_path / "uk_ai_study/data/uk_soc2020_ai_exposure.csv").write_text("soc,exp\n1111,0.6\n")
    (tmp_path / "uv.lock").write_text("version = 2\n")
    (tmp_path / "statesim/new.py").write_text("")
    problems = rebuild.check_sources(att, tmp_path)
    assert any(p.startswith("SCRIPT-STALE statesim/evidence.py") for p in problems)
    assert any(p.startswith("DATA-STALE uk_ai_study/data/") for p in problems)
    assert any(p.startswith("LOCK-STALE uv.lock") for p in problems)
    assert any(p.startswith("SCRIPT-UNATTESTED statesim/new.py") for p in problems)


def test_old_attestation_without_new_sections_says_not_attested(tmp_path):
    _fake_checkout(tmp_path)
    old = {"script_sha256": rebuild.source_hashes(tmp_path)["script_sha256"]}
    problems = rebuild.check_sources(old, tmp_path)
    assert sorted(p.split()[0] for p in problems) == ["DATA-NOT-ATTESTED", "LOCK-NOT-ATTESTED"]
