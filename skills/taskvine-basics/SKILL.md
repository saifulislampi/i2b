---
name: taskvine-basics
description: Write TaskVine workflow code for a Floability backpack (manager setup, files, Unix command tasks, PythonTask map then reduce, library tasks with FunctionCall). Use when turning spec steps of kind map or reduce into parallel code.
---

# TaskVine basics (inside a Floability backpack)

Floability starts the workers for you. Your workflow only creates a manager and submits tasks.
Never start a factory or workers in workflow code.

## Manager setup (always this)
```python
import os
import ndcctools.taskvine as vine

name = os.environ["VINE_MANAGER_NAME"]
ports_text = os.environ.get("VINE_MANAGER_PORTS", "9123,9150")
ports = [int(p) for p in ports_text.replace(":", ",").split(",")]
m = vine.Manager(ports, name=name)
print(f"[manager] {name} on port {m.port}")
```
Floability sets these two variables. Workers find the manager by name.

## Files
Tasks run on workers in their own sandbox. They cannot see the manager's folder.
Every file a task reads must be declared and attached.
- Declare each file once and reuse the handle:
  ```python
  declared = {p: m.declare_file(str(p)) for p in files}
  ```
- Attach it with the same relative path, so code sees the same path on the worker:
  ```python
  t.add_input(declared[p], str(p))
  ```
- Output files: `out = m.declare_file("results/x.csv")`, then `t.add_output(out, "x.csv")`.
- `cache="workflow"` keeps a file on the worker for the whole run (good for shared inputs).

## Collect results: as_completed
Always use `as_completed`, not a `while not m.empty()` loop.
```python
for t in m.as_completed(pbar=True):
    if not t.successful() or isinstance(t.output, Exception):
        raise RuntimeError(f"Task {t.id} failed: {t.result}")
    ...
```

## Pattern 1: Unix command tasks
Use when a step runs an existing command-line tool or script.
```python
script = m.declare_file("workflow/convert.sh")
for p in files:
    stem = p.stem
    out = m.declare_file(f"results/{stem}.csv")
    t = vine.Task(f"bash convert.sh {p} > {stem}.csv")
    t.add_input(script, "convert.sh")
    t.add_input(declared[p], str(p))
    t.add_output(out, f"{stem}.csv")
    t.set_cores(1)
    m.submit(t)

successful = 0
for t in m.as_completed(pbar=True):
    output = (t.output or "").rstrip("\n")
    if t.successful():
        successful += 1
    elif t.completed():
        print(f"Task {t.id} failed exit_code: {t.exit_code} output: {output}")
    else:
        print(f"Task {t.id} incomplete: {t.result}")

if successful != len(files):
    raise RuntimeError(f"{len(files) - successful} of {len(files)} tasks failed")
```
- `successful()`: ran and exited 0.
- `completed()` but not successful: the command ran and returned a non-zero exit code.
- Neither: TaskVine could not run it (missing input, worker lost). See `t.result`.
- Attach every script or input file the command uses.
- Tools from `environment.yml` are available on workers. Floability ships the environment.
- Results come back as output files, not return values.

## Pattern 2: map with PythonTask, reduce on the manager
Use for spec steps `kind: map` followed by `kind: reduce`.
```python
from pathlib import Path

def box_mean(path):
    # imports inside the function: it runs on a worker
    import xarray as xr, numpy as np
    ds = xr.open_dataset(path)
    box = ds["sst"].sel(lat=slice(-5, 5), lon=slice(190, 240))
    w = np.cos(np.deg2rad(box["lat"]))
    value = float(box.weighted(w).mean(skipna=True))
    return {"date": str(ds["time"].values[0])[:10], "sst_c": value}

files = sorted(Path("data/oisst").glob("*/*.nc"))
declared = {p: m.declare_file(str(p), cache="workflow") for p in files}

for p in files:
    t = vine.PythonTask(box_mean, str(p))
    t.add_input(declared[p], str(p))
    t.set_cores(1)
    t.set_memory(1000)
    m.submit(t)

rows = []
for t in m.as_completed(pbar=True):
    if not t.successful() or isinstance(t.output, Exception):
        raise RuntimeError(f"Task {t.id} failed: {t.result}")
    rows.append(t.output)

# reduce on the manager (small data)
import pandas as pd
daily = pd.DataFrame(rows).sort_values("date")
```

## Pattern 3: library tasks (serverless)
Use when there are many short calls, or the function has slow imports or setup.
The library is installed once per worker. Calls reuse it.
```python
lib = m.create_library_from_functions("oisst_lib", box_mean)
lib.set_cores(1)
lib.set_function_slots(1)          # concurrent calls per library instance
m.install_library(lib)

for p in files:
    t = vine.FunctionCall("oisst_lib", "box_mean", str(p))
    t.add_input(declared[p], str(p))
    t.set_cores(1)
    m.submit(t)
# collect with as_completed, as above
```

## Which pattern
| Step does | Use |
|---|---|
| runs an existing tool or script | Unix task |
| tens to hundreds of Python calls | PythonTask |
| thousands of short Python calls, or heavy imports | library + FunctionCall |

## Rules
- Top-level functions only (no lambdas or nested functions). Put imports inside the function.
- Return small values (numbers, dicts, short lists). Write large results to declared output files.
- Always check `t.successful()` and `t.output`. Never drop a failed task silently.
- Set cores and memory on every task. Keep them within `compute/compute.yml` worker sizes.
- Do the reduce on the manager only when results are small. Otherwise make it a task too.
- Sort results by a key (date, file name). Tasks finish in any order.
