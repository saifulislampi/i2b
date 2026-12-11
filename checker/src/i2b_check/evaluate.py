"""Evaluate parsed assertions against one run's outputs and inputs."""

import glob
import math
import os

import pandas as pd

from .expr import parse_assertion, parse_expr

FILE_PROPS = {"exists", "size"}
CSV_PROPS = {"exists", "size", "rows", "columns"}
COLLECTION_PROPS = {"exists", "size", "count"}
COLUMN_STATS = {"min", "max", "mean", "sum", "nan_count", "unique"}


class EvalError(Exception):
    """An assertion could not be evaluated (missing output, unknown name, bad type)."""


class Context:
    def __init__(self, workflow_dir, contract_dir, outputs, var_specs):
        self.workflow_dir = workflow_dir
        self.contract_dir = contract_dir
        self.outputs = outputs or {}
        self._tables = {}
        self.vars = {}
        for name, text in (var_specs or {}).items():
            try:
                self.vars[name] = self.value(parse_expr(str(text)))
            except Exception as e:  # keep going; assertions using it will fail
                self.vars[name] = EvalError(f"var {name!r}: {e}")

    # ---------- leaf lookups ----------
    def _out_path(self, name):
        return os.path.join(self.workflow_dir, self.outputs[name]["path"])

    def _table(self, name):
        if name not in self._tables:
            path = self._out_path(name)
            if not os.path.isfile(path):
                raise EvalError(f"output {name!r} is missing: {self.outputs[name]['path']}")
            self._tables[name] = pd.read_csv(path)
        return self._tables[name]

    def _output_prop(self, name, parts):
        spec = self.outputs[name]
        fmt = spec.get("format", "file")
        path = self._out_path(name)

        if fmt == "collection":
            files = sorted(p for p in glob.glob(path) if os.path.isfile(p))
            if not parts:
                raise EvalError(f"{name}: say which property (count, size)")
            prop = parts[0]
            if prop == "count":
                return float(len(files))
            if prop == "exists":
                return len(files) > 0
            if prop == "size":
                return float(sum(os.path.getsize(p) for p in files))
            raise EvalError(f"{name}: collection has no property {prop!r}")

        if not parts:
            if fmt == "csv":
                raise EvalError(f"{name}: say which property or column")
            raise EvalError(f"{name}: say which property (exists, size)")
        prop = parts[0]
        if prop == "exists":
            return os.path.isfile(path)
        if not os.path.isfile(path):
            raise EvalError(f"output {name!r} is missing: {spec['path']}")
        if prop == "size":
            return float(os.path.getsize(path))
        if fmt != "csv":
            raise EvalError(f"{name}: format {fmt!r} has no property {prop!r}")

        df = self._table(name)
        if prop == "rows":
            return float(len(df))
        if prop == "columns":
            return list(df.columns)
        if prop not in df.columns:
            raise EvalError(f"{name}: no column {prop!r} (columns: {list(df.columns)})")
        col = df[prop]
        if len(parts) == 1:
            return col
        stat = parts[1]
        if stat == "min":
            return float(col.min())
        if stat == "max":
            return float(col.max())
        if stat == "mean":
            return float(col.mean())
        if stat == "sum":
            return float(col.sum())
        if stat == "nan_count":
            return float(col.isna().sum())
        if stat == "unique":
            return float(col.nunique(dropna=True))
        raise EvalError(f"{name}.{prop}: unknown statistic {stat!r}")

    def _name(self, dotted):
        parts = dotted.split(".")
        head, rest = parts[0], parts[1:]
        if head in self.vars and not rest:
            v = self.vars[head]
            if isinstance(v, EvalError):
                raise v
            return v
        if head in self.outputs:
            return self._output_prop(head, rest)
        raise EvalError(f"unknown name {dotted!r}")

    def _ref(self, path, col):
        full = os.path.join(self.contract_dir, path)
        if not os.path.isfile(full):
            raise EvalError(f"reference file missing: {path}")
        df = pd.read_csv(full)
        if col not in df.columns:
            raise EvalError(f"reference {path} has no column {col!r}")
        return df[col]

    def _call(self, func, arg, attrs):
        if func != "inputs":
            raise EvalError(f"unknown function {func!r}")
        matches = sorted(glob.glob(os.path.join(self.workflow_dir, arg)))
        attr = attrs[0] if attrs else "count"
        if attr == "count":
            return float(len(matches))
        if attr == "size":
            return float(sum(os.path.getsize(p) for p in matches if os.path.isfile(p)))
        raise EvalError(f"inputs(): unknown property {attr!r}")

    # ---------- expressions ----------
    def value(self, node):
        kind = node[0]
        if kind == "num":
            return node[1]
        if kind == "str":
            return node[1]
        if kind == "name":
            return self._name(node[1])
        if kind == "ref":
            return self._ref(node[1], node[2])
        if kind == "call":
            return self._call(node[1], node[2], node[3])
        if kind == "arith":
            a, b = self.value(node[2]), self.value(node[3])
            op = node[1]
            if op == "+":
                return a + b
            if op == "-":
                return a - b
            if op == "*":
                return a * b
            if op == "/":
                return a / b
        raise EvalError(f"cannot evaluate {node!r}")


def _show(v):
    if isinstance(v, pd.Series):
        if len(v) <= 5:
            return "[" + ", ".join(_fmt(x) for x in v.tolist()) + "]"
        return f"<{len(v)} values, min {_fmt(v.min())}, max {_fmt(v.max())}>"
    if isinstance(v, list):
        return "[" + ", ".join(str(x) for x in v) + "]"
    return _fmt(v)


def _fmt(x):
    if isinstance(x, float):
        if math.isnan(x):
            return "nan"
        return f"{x:g}"
    return str(x)


def _all(result):
    if isinstance(result, pd.Series):
        return bool(result.all()) and len(result) > 0
    return bool(result)


CMP = {
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
    "<": lambda a, b: a < b,
    "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b,
    ">=": lambda a, b: a >= b,
}


def check(text, ctx):
    """Return (passed: bool, detail: str) for one assertion line."""
    try:
        node = parse_assertion(text)
    except Exception as e:
        return False, f"parse error: {e}"
    try:
        kind = node[0]
        if kind == "truthy":
            v = ctx.value(node[1])
            return _all(v), f"value {_show(v)}"
        if kind == "cmp":
            a, b = ctx.value(node[2]), ctx.value(node[3])
            return _all(CMP[node[1]](a, b)), f"{_show(a)} {node[1]} {_show(b)}"
        if kind == "in":
            v, lo, hi = ctx.value(node[1]), ctx.value(node[2]), ctx.value(node[3])
            ok = (v >= lo) & (v <= hi) if isinstance(v, pd.Series) else lo <= v <= hi
            return _all(ok), f"{_show(v)} in [{_fmt(lo)}, {_fmt(hi)}]"
        if kind == "has":
            v = ctx.value(node[1])
            if not isinstance(v, list):
                raise EvalError("'has' needs a list, e.g. table.columns")
            missing = [x for x in node[2] if x not in v]
            return not missing, (f"missing {missing}" if missing else f"has all of {node[2]}")
        if kind == "approx":
            a, b, tol = ctx.value(node[1]), ctx.value(node[2]), ctx.value(node[3])
            if isinstance(a, pd.Series) and isinstance(b, pd.Series):
                if len(a) != len(b):
                    return False, f"length {len(a)} vs reference {len(b)}"
                diff = (a.reset_index(drop=True) - b.reset_index(drop=True)).abs()
            else:
                diff = abs(a - b)
            worst = float(diff.max()) if isinstance(diff, pd.Series) else float(diff)
            ok = not math.isnan(worst) and worst <= tol
            return ok, f"max difference {_fmt(worst)} (tolerance {_fmt(tol)})"
    except EvalError as e:
        return False, str(e)
    except Exception as e:
        return False, f"error: {type(e).__name__}: {e}"
    return False, f"unknown assertion form {node[0]!r}"
