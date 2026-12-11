import os
from i2b_check.evaluate import Context, check


def test_collection(tmp_path):
    (tmp_path / "maps").mkdir()
    for i in range(3):
        (tmp_path / "maps" / f"m{i}.nc").write_bytes(b"x" * 100)
    ctx = Context(str(tmp_path), str(tmp_path), {"maps": {"path": "maps/*.nc", "format": "collection"}}, {})
    assert check("maps.count == 3", ctx)[0]
    assert check("maps.size == 300", ctx)[0]
    assert not check("maps.count == 4", ctx)[0]
