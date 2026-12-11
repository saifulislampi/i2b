"""i2b-check command line: check one Floability run against contract/contract.yml."""

import argparse
import datetime as dt
import json
import os
import subprocess
import sys

import yaml

from . import __version__
from .evaluate import Context, check

SUPPORTED_INPUT_FIELDS = {"data_profile"}


def resolve_instance(arg):
    if arg != "latest":
        path = os.path.abspath(os.path.expanduser(arg))
        if not os.path.isdir(path):
            sys.exit(f"i2b-check: instance not found: {arg}")
        return path
    try:
        out = subprocess.run(
            ["floability", "instance", "latest"],
            capture_output=True, text=True, timeout=60,
        )
        line = out.stdout.strip().splitlines()[-1] if out.stdout.strip() else ""
        if out.returncode == 0 and os.path.isdir(line):
            return line
    except (OSError, subprocess.SubprocessError):
        pass
    link = os.path.expanduser("~/floability-base-dir/latest_floability_instance")
    if os.path.isdir(link):
        return os.path.realpath(link)
    sys.exit("i2b-check: could not find the latest instance; pass --instance PATH")


def _clean(v):
    return None if v in (None, "", "None") else v


def run_profile(instance, override=None):
    if override:
        return override
    meta_path = os.path.join(instance, "metadata", "run.json")
    meta = {}
    if os.path.isfile(meta_path):
        with open(meta_path) as f:
            meta = json.load(f)
    data = meta.get("data") or {}
    profile = _clean(data.get("profile")) or _clean((meta.get("cli_args") or {}).get("data_profile"))
    if profile:
        return profile
    spec = _clean(data.get("spec_path"))
    if spec and os.path.isfile(spec):
        with open(spec) as f:
            ds = yaml.safe_load(f) or {}
        if ds.get("default_profile"):
            return ds["default_profile"]
        profiles = ds.get("profiles") or ds.get("data_profiles") or {}
        if profiles:
            return next(iter(profiles))
    return None


def match_case(case, run):
    """Return (matched: bool, note: str)."""
    inp = case.get("input", "default")
    if inp in (None, "default"):
        return True, "matches every run"
    if not isinstance(inp, dict):
        return False, f"bad input selector: {inp!r}"
    for key, want in inp.items():
        if key not in SUPPORTED_INPUT_FIELDS:
            return False, f"input field {key!r} not supported yet"
        if run.get(key) != want:
            return False, f"{key} is {run.get(key)!r}, case wants {want!r}"
    return True, "input matches"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="i2b-check", description=__doc__)
    ap.add_argument("--backpack", default=".", help="backpack folder (default: .)")
    ap.add_argument("--instance", default="latest", help="instance path or 'latest'")
    ap.add_argument("--profile", help="override the data profile read from the instance")
    ap.add_argument("--no-copy", action="store_true", help="do not copy results into the backpack")
    ap.add_argument("--version", action="version", version=f"i2b-check {__version__}")
    args = ap.parse_args(argv)

    backpack = os.path.abspath(args.backpack)
    contract_dir = os.path.join(backpack, "contract")
    contract_path = os.path.join(contract_dir, "contract.yml")
    if not os.path.isfile(contract_path):
        sys.exit(f"i2b-check: no contract at {contract_path}")
    with open(contract_path) as f:
        contract = yaml.safe_load(f) or {}

    instance = resolve_instance(args.instance)
    workflow_dir = os.path.join(instance, "workflow")
    profile = run_profile(instance, args.profile)
    run = {"data_profile": profile}

    common = contract.get("common") or {}
    cases = contract.get("cases") or []

    print(f"i2b-check {__version__}")
    print(f"  backpack : {backpack}")
    print(f"  instance : {instance}")
    print(f"  profile  : {profile}")
    print()

    results, n_pass, n_fail, n_cases = [], 0, 0, 0
    for case in cases:
        name = case.get("name", "(unnamed case)")
        matched, note = match_case(case, run)
        entry = {"name": name, "matched": matched, "note": note, "assertions": []}
        if not matched:
            print(f"SKIP  {name}  ({note})")
            results.append(entry)
            continue
        n_cases += 1
        outputs = {**(common.get("outputs") or {}), **(case.get("outputs") or {})}
        var_specs = {**(common.get("vars") or {}), **(case.get("vars") or {})}
        ctx = Context(workflow_dir, contract_dir, outputs, var_specs)

        case_ok = True
        lines = []
        for text in case.get("assert") or []:
            ok, detail = check(str(text), ctx)
            entry["assertions"].append({"assert": text, "passed": ok, "detail": detail})
            lines.append(("  ok  " if ok else "  FAIL") + f"  {text}    [{detail}]")
            n_pass += ok
            n_fail += not ok
            case_ok &= ok
        entry["passed"] = case_ok
        total = len(entry["assertions"])
        good = sum(a["passed"] for a in entry["assertions"])
        print(f"{'PASS' if case_ok else 'FAIL'}  {name}  ({good}/{total} assertions)")
        for ln in lines:
            print(ln)
        results.append(entry)

    unsupported = contract.get("unsupported") or []
    if unsupported:
        print("\nNot checked (listed as unsupported in the contract):")
        for u in unsupported:
            print(f"  - {u}")

    print()
    if n_cases == 0:
        print("No case matched this run. Nothing was checked.")
    print(f"Summary: {n_pass} passed, {n_fail} failed, {n_cases} case(s) checked")

    report = {
        "tool": f"i2b-check {__version__}",
        "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "backpack": backpack,
        "instance": instance,
        "data_profile": profile,
        "passed": n_fail == 0 and n_cases > 0,
        "summary": {"passed": n_pass, "failed": n_fail, "cases_checked": n_cases},
        "cases": results,
        "unsupported": unsupported,
    }
    meta_dir = os.path.join(instance, "metadata")
    os.makedirs(meta_dir, exist_ok=True)
    with open(os.path.join(meta_dir, "results.json"), "w") as f:
        json.dump(report, f, indent=2)
    if not args.no_copy:
        out_dir = os.path.join(backpack, "results")
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, f"{profile or 'unknown'}.json"), "w") as f:
            json.dump(report, f, indent=2)

    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
