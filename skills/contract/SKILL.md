---
name: contract
description: Write and use a backpack contract (contract/contract.yml) that declares the expected outputs of a Floability backpack and assertions that must hold for each input. Use before writing workflow code, and to check a run.
---

# Backpack contract

A contract says what a backpack must produce, as `y = f(x)`.
Write it and get it approved **before** writing workflow code.
After approval, never edit it. If it seems wrong, ask the user.

## Steps
1. Look at one input file (variables, units, size).
2. Draft `contract/contract.yml` from the user's request.
3. Show it to the user as plain sentences, one per assertion. Ask for approval.
4. Write the workflow code only after approval.
5. Run the backpack, then the checker. Fix the code, not the contract, until it passes.

## Format
```yaml
schema_version: 0.1
common:                          # applies to every case
  outputs:
    table: {path: result.csv, format: csv}
    maps:  {path: "maps/*.nc", format: collection}
    plot:  {path: plot.png, format: file}
  vars:
    n_inputs: inputs("data/raw/*.nc").count
cases:
  - name: every run
    input: default               # matches every run
    assert:
      - table.rows == n_inputs
      - maps.count == n_inputs
  - name: small test matches reference
    input:
      data_profile: one_month    # matches only runs with this data profile
    outputs:                     # optional: extra outputs for this case
      log: {path: summary.txt, format: file}
    assert:
      - table.value ~= expected/one_month.csv:value within 0.05
      - table.value.mean ~= 1.0 within 0.2
unsupported: []                  # checks you could not express (see Rules)
```
- Output paths are relative to the run's `workflow/` directory.
- `expected/` files live in `contract/expected/` and are provided by the user.
- `input` supports `data_profile`. Fields not listed match anything.
- Case `outputs` and `assert` add to `common`. They never replace it.

## Vocabulary (closed: use only these)
Output formats: `csv`, `file`, `collection` (a glob of files).

Properties:
- `file`: `exists`, `size`
- `collection`: `count`, `size` (total)
- `csv`: `rows`, `columns`, and per column `<col>.min`, `<col>.max`, `<col>.mean`, `<col>.sum`, `<col>.nan_count`, `<col>.unique` (number of distinct values)
- inputs: `inputs("glob").count`

Operators:
- compare: `==  !=  <  <=  >  >=`
- range: `x in [a, b]` (inclusive)
- membership: `columns has [a, b]`
- approximate: `x ~= <number> within <tol>`, or `x ~= expected/<file>.csv:<col> within <tol>` (compares row by row)
- arithmetic between numbers and properties: `+  -  *  /`

Sizes: `10KB`, `5MB`.

A missing output fails every assertion that uses it.

## What good assertions cover
- Structure: required columns exist, expected files exist.
- Counts tied to inputs: one row or file per input, nothing dropped.
- Content: no missing values, values in a physically sensible range.
- Conservation: totals that must match across outputs, for example `table.rows * 28 <= daily.rows`.
- Reference: small inputs match a trusted result within a tolerance.

## Show the user plain sentences, not YAML
- "The table has one row per input file."
- "Every value is between 23 and 31 °C."
- "No input day is skipped."
- "On the one-month test, the result matches the trusted value within 0.05 °C."

## Check a run
```bash
i2b-check --backpack . --instance latest
```
Prints PASS or FAIL per case and writes `results.json` to the run's `metadata/`.
A copy goes to `results/<profile>.json` in the backpack.
On FAIL, read which assertion failed and fix the workflow.

## Rules
- Never edit `contract/` after approval without asking the user.
- Never weaken an assertion to make a run pass.
- Never write files into `contract/expected/` yourself.
- Use only the vocabulary above. Do not invent syntax.
- If a check you need cannot be expressed, add it as a sentence under `unsupported:` and tell the user.
- Not supported yet: other input fields (resources, entry point), comparing two cases, exact or hash match, NetCDF or image properties, deliberately bad inputs.
