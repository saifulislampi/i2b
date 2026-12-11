import json, os
from i2b_check.cli import main

BP = os.path.join(os.path.dirname(__file__), "example-backpack")


def make_instance(tmp_path, values=(4.9, 5.1), drop=False, plot=True):
    inst = tmp_path / "inst"
    wf = inst / "workflow"
    for g in ("g1", "g2"):
        d = wf / "data" / "input" / g
        d.mkdir(parents=True)
        for i in range(3):
            (d / f"item{i}.csv").write_text("x\n1\n")
    (wf / "table.csv").write_text("group,value\n" + "".join(f"g{i+1},{v}\n" for i, v in enumerate(values)))
    rows = 6 - (1 if drop else 0)
    (wf / "detail.csv").write_text("item,value\n" + "".join(f"i{i},5\n" for i in range(rows)))
    if plot:
        (wf / "plot.png").write_bytes(b"0" * 20000)
    (inst / "metadata").mkdir(parents=True)
    (inst / "metadata" / "run.json").write_text(json.dumps({"data": {"profile": "small"}}))
    return inst


def test_pass(tmp_path):
    assert main(["--backpack", BP, "--instance", str(make_instance(tmp_path)), "--no-copy"]) == 0


def test_planted_bugs(tmp_path):
    inst = make_instance(tmp_path, values=(49.0, 51.0), drop=True, plot=False)
    assert main(["--backpack", BP, "--instance", str(inst), "--no-copy"]) == 1
    report = json.loads((inst / "metadata" / "results.json").read_text())
    failed = {a["assert"] for c in report["cases"] for a in c["assertions"] if not a["passed"]}
    assert "detail.rows == n_items" in failed
    assert "table.value in [0, 10]" in failed
    assert "plot.size >= 10KB" in failed
