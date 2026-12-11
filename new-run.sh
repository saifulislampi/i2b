#!/usr/bin/env bash
# Usage: ./new-run.sh run01 [--no-skills]
set -euo pipefail
I2B="$(cd "$(dirname "$0")" && pwd)"
RUN="$HOME/floability-project/i2b-runs/$1"
mkdir -p "$RUN" && cd "$RUN"

if [[ "${2:-}" != "--no-skills" ]]; then
  cp "$I2B/AGENTS.md" "$I2B/CLAUDE.md" .
  mkdir -p .claude .agents
  ln -s "$I2B/skills" .claude/skills
  ln -s "$I2B/skills" .agents/skills
fi

git -C "$I2B" diff --quiet -- skills AGENTS.md || { echo "Commit skill changes first"; exit 1; }
printf 'skills_commit: %s\ncreated: %s\nmode: %s\n' \
  "$(git -C "$I2B" rev-parse --short HEAD)" "$(date -Iseconds)" "${2:-with-skills}" > run.yml
git init -q && git add -A && git commit -qm start
echo "Ready: cd $RUN && claude"
