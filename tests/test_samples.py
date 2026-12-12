import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from verify_samples import verify  # noqa: E402


def test_every_sample_matches_hand_calculation(tmp_path):
    rows, ok = verify(tmp_path)
    failed = [r for r in rows if not r["pass"]]
    assert ok and not failed, failed
    assert len(rows) >= 20
