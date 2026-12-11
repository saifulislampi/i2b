---
name: floability-backpack
description: Create, validate, run, and debug a Floability backpack (workflow, software, data, compute). Use when building a backpack from a spec, writing data.yml or environment.yml, or running floability execute.
---

# Floability backpack

A backpack is a folder that describes a workflow so it runs the same way on a laptop or a cluster.
Floability reads it, builds the environment, stages the data, starts workers, and runs the entrypoint.

## Layout
```
<backpack>/
├── workflow/<backpack-name>.py   # entrypoint; name matches the folder
├── software/environment.yml
├── data/data.yml
├── compute/compute.yml
├── plan/                         # from the i2b skill
└── contract/                     # from the contract skill
```

## Validate
```bash
floability backpack validate .          # layout check
floability backpack validate . --strict # also parses the entrypoint and checks data sources live
```
Run it after creating or changing backpack files. It needs `compute/compute.yml` and a top-level workflow file.
- `--strict` cannot check S3 or Pelican **directory** items yet; it reports them missing. For those, use plain `validate`, then run the smallest profile.

## data/data.yml
One profile per test size, smallest first. The workflow reads files at `target_location`, relative to its working directory.

```yaml
schema_version: 1.0
default_profile: small
profiles:
  small:
    data:
      - name: part_001
        source: s3://BUCKET/PREFIX/part_001/
        source_type: s3
        source_object_type: directory
        target_location: data/input/part_001
  full:
    data:
      - name: part_001
        source: s3://BUCKET/PREFIX/part_001/
        source_type: s3
        source_object_type: directory
        target_location: data/input/part_001
      # ... more items
```

### Source types
| Type | Source example | Use for |
|---|---|---|
| backpack | `backpack://data/sample.csv` | small files shipped inside the backpack |
| fs | `/path/on/this/machine/file.nc` | data already on the cluster filesystem |
| http | `https://host/path/file.nc` | single files on a web server |
| s3 | `s3://bucket/prefix/` | object storage; trailing `/` or `source_object_type: directory` for folders |
| pelican | `pelican://host:443/path/` or `osdf://...` | OSDF and Pelican federations; folders supported |
| xrootd | `root://host//path/file.root` | HEP data |

### Many files
- Look for an S3 or Pelican mirror first. Use one **directory** item per folder.
- Check a public S3 mirror: `curl "https://BUCKET.s3.amazonaws.com/?prefix=PATH/&max-keys=3"`
- Plain HTTP cannot list folders. Without a mirror, use one HTTP item per file and generate `data.yml` with a script (`data/make_data_yml.py`). Never write long lists by hand.
- Directory items are staged as **symlinked folders**. Glob one level down, e.g. `data/input/*/*`. Avoid recursive `rglob`.

### Fallback mirrors
List `sources:` instead of `source:`. They are tried in order.
```yaml
- name: file_a
  sources:
    - source: pelican://server.example.org/path/file_a.nc
    - source: s3://bucket/file_a.nc
  target_location: data/file_a.nc
```

### Archives
Add `post_process: {operation: unzip}` or `{operation: untar}`. Floability extracts into `target_location`.

Full schema: `reference/data-spec.md`.

## software/environment.yml
```yaml
name: <backpack-name>
channels: [conda-forge]
dependencies:
  - python=3.12
  - ndcctools=7.17.8      # match the host vine_worker version
  - xarray
  - netcdf4
  - pandas
  - matplotlib
```
- List every package the workflow imports.
- Floability adds its own runtime packages (for example cloudpickle, jupyter). A warning about them is normal.

## compute/compute.yml
```yaml
vine_factory_config:
  min-workers: 2
  max-workers: 4
  cores: 1
  memory: 2048
  disk: 4000
```
For local runs, size workers to fit the machine: `max-workers × cores` must not exceed `nproc`,
and `max-workers × memory` (MB) must stay under free memory (`free -m`).

## Run or execute
| Command | Entrypoint | Behavior |
|---|---|---|
| `floability run` | `.ipynb` only | starts JupyterLab, interactive |
| `floability execute` | `.ipynb`, `.py`, or `.sh` | runs to completion, then exits |

For I2B, use `execute`:
```bash
floability execute --backpack . --data-profile <profile> --batch-type local --environment-creator pixi
```
- Entrypoint: the file whose name matches the backpack folder. Otherwise pass `--entrypoint <file>`.
- Each run creates an instance. Find it with `floability instance latest`.
- Outputs stay in `<instance>/workflow/`. They are not copied back to the backpack.
- Logs: `<instance>/logs/workflow.log`.
- To copy outputs into the backpack, add one `--sync-path` per output declared in the contract, e.g.
  `--sync-path result.csv --sync-path plot.png`. Paths are relative to `workflow/`.
  `i2b-check` does not need this: it reads outputs from the instance.

## Debug
| Symptom | Cause | Fix |
|---|---|---|
| `ModuleNotFoundError: floability` or `floability: command not found` | wrong conda env, or Floability not installed | activate the right env; else `conda install -c conda-forge floability` |
| `No files in data/...` | wrong glob for directory items | glob `data/<name>/*/*` |
| Data folder empty after a cache hit | an earlier failed fetch was cached | rerun with `--force-data-cache` |
| Workers never connect | ndcctools version mismatch | pin to the host version |
| "manager address not in interfaces" | harmless when tasks complete | ignore |

## Rules
- Fix files in the backpack, never in the instance. The instance is rebuilt each run.
- Validate, then run the smallest profile first.
