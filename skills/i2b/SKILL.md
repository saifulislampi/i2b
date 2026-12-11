---
name: i2b
description: Turn a scientist's request into a validated Floability backpack in 8 steps (intent, data probe, spec, contract, approve, build, run and repair, package). Use whenever the user asks for a scientific workflow, analysis pipeline, or backpack.
---

# I2B: intent to backpack

Work in small steps. Each step writes one file. Do not skip steps.
Create the backpack folder first: `<name>/` with `plan/`, `contract/`, `workflow/`, `software/`, `data/`, `compute/`.

## Step 1. Intent
Write `plan/intent.yml` with these slots. Fill what the user said. Mark the rest `empty`.
```yaml
goal:         {value: "", status: empty}   # status: given | assumed | asked | empty
data_source:  {value: "", status: empty}
subset:       {value: "", status: empty}   # space, time, or other selection
quantity:     {value: "", status: empty}   # what is computed, with units
method:       {value: "", status: empty}
outputs:      {value: "", status: empty}   # files and columns
test_sizes:   {value: "", status: empty}   # smallest first
run_where:    {value: "", status: empty}
compare_with: {value: "", status: empty}   # how the user will judge the result
```
Then ask about `empty` slots only. At most 5 questions per round. Offer choices when you can.
Always ask about `method` details, even if the request seems clear: weighting, aggregation, and how missing values are handled.
If the user says "your choice", fill it and mark `assumed`.
Done when no slot is `empty`.

## Step 2. Data probe
Download one sample file. Open it. Write `plan/data_probe.yml`:
```yaml
source: <url or s3 path pattern>
file_pattern: <how files are named and grouped>
sample_file: <name>
size_mb: <number>
variables:
  - {name: <var>, dims: [<dim>, ...], units: <units>}
coords:
  <coord>: {min: <number>, max: <number>}
notes: <anything surprising: unusual coordinate ranges, fill values, units>
```
Use code to read these facts. Do not guess them.
Done when every variable the intent needs is found in the sample.

## Step 3. Spec
Write `plan/spec.yml`. It must not mention any framework.
```yaml
spec_version: 0.1
goal: <one line>
data:
  source: <path pattern>
  unit: <one file per day, etc.>
  profiles:                 # one per test size, smallest first
    <name>: <selection>
steps:
  - name: <short_name>
    kind: map               # map | reduce | single | other
    over: <each input file | each parameter | a previous step>
    does: <plain language, with exact numbers and units>
    out: <what one result looks like> -> <file name>
outputs: [<file>, ...]
```
- `map`: same work on each item, in parallel.
- `reduce`: combine many results into fewer.
- `single`: one task.
- `other`: does not fit. Explain it in `does`.
Done when every output comes from a step and every step input exists.

## Step 4. Contract
Load the `contract` skill. Derive 5 to 15 assertions from the spec:
- each `map` step: one result per input
- each `reduce` step: the expected number of rows or groups
- each output: required columns, no missing values, a sensible range from the probe or intent
- smallest test size: a reference value if the user gave one

## Step 5. Approve
Show the real files, one part at a time. Wait for approval after each part:
1. `plan/spec.yml`: data and profiles
2. `plan/spec.yml`: steps
3. `contract/contract.yml`: outputs and vars
4. `contract/contract.yml`: each case. After each assertion line, add one plain sentence.
Apply edits after each part. Freeze `plan/spec.yml` and `contract/` only when every part is approved.

## Step 6. Build
Load `floability-backpack` and `taskvine-basics`. Build the backpack from the spec:
- `data/data.yml` with one profile per spec profile
- `software/environment.yml`
- `compute/compute.yml`
- `workflow/<name>.py`, with each step's logic in one plain function

## Step 7. Run and repair
Run the smallest profile:
```bash
floability execute --backpack . --data-profile <smallest> --batch-type local --environment-creator pixi
i2b-check --backpack . --instance latest
```
On failure, find which step caused it and fix that step's code. Repeat.
Stop after the user's try limit and report.
Run only the smallest profile. When it passes, stop. Give the user the commands for the larger
profiles and the matching `i2b-check` line. Do not run them yourself.

## Step 8. Package
Make sure the backpack has `plan/`, `contract/`, and the latest check results.
Tell the user what passed, on which profiles, and anything marked `assumed`.
