from i2b_check.expr import parse_assertion, tokenize


def test_sizes_and_refs():
    assert ("NUM", 10240.0) in tokenize("plot.size >= 10KB")
    node = parse_assertion("monthly.sst_c ~= expected/one_month.csv:sst_c within 0.05")
    assert node[0] == "approx" and node[2] == ("ref", "expected/one_month.csv", "sst_c")


def test_forms():
    assert parse_assertion("monthly.columns has [month, sst_c]")[0] == "has"
    assert parse_assertion("monthly.sst_c in [23, 31]")[0] == "in"
    assert parse_assertion('inputs("data/*/*.nc").count == 31')[1] == "=="
    assert parse_assertion("plot.exists")[0] == "truthy"
    assert parse_assertion("monthly.rows * 28 <= daily.rows")[0] == "cmp"
