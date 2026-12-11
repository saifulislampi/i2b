from i2b_check.expr import parse_assertion, tokenize


def test_sizes_and_refs():
    assert ("NUM", 10240.0) in tokenize("plot.size >= 10KB")
    node = parse_assertion("table.value ~= expected/small.csv:value within 0.05")
    assert node[0] == "approx" and node[2] == ("ref", "expected/small.csv", "value")


def test_forms():
    assert parse_assertion("table.columns has [item, value]")[0] == "has"
    assert parse_assertion("table.value in [0, 10]")[0] == "in"
    assert parse_assertion('inputs("data/*/*.nc").count == 31')[1] == "=="
    assert parse_assertion("plot.exists")[0] == "truthy"
    assert parse_assertion("table.rows * 2 <= detail.rows")[0] == "cmp"
