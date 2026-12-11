# Skill lessons

## From the reference build (Dec 10, 2026)
- Many files: prefer an S3 or Pelican mirror with one directory item per folder over per-file HTTP items.
- Directory items are symlinked folders. Glob one level down.
- Outputs stay in the instance unless `--sync-path` is given.
- Pin ndcctools to the host vine_worker version.

## From run01 (Dec 11, 2026, Claude Code, skills v0.1)
Went well:
- Plan before code. Data probed with code (coordinate range, cell count, no missing values, S3 mirror).
- 14 assertions in plain sentences. Used `unsupported:` for two real vocabulary gaps.
- Self-repaired library failure by switching to PythonTask.
- Smallest profile matched the published reference within 0.01. Full year within 0.08 of the reference.

Fixed in skills v0.2:
- Libraries need `add_env=False` under Floability. PythonTask is the default.
- `validate --strict` does not work on S3/Pelican directory items.
- Agent must run only the smallest profile. Larger profiles are the user's call.
- Workers must be sized to the machine.
- Outputs into the backpack: `--sync-path` per declared output.
- Contract review: show the real files, part by part.
- Skills must contain no dataset-specific examples. The agent copied example names verbatim.
- Always ask about method details. Agent used an unweighted mean without asking; the contract could not catch it because the difference was below tolerance.

Open (Floability):
- `validate --strict` should list S3/Pelican prefixes for directory items.
