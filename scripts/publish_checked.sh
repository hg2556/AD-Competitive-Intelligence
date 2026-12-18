#!/usr/bin/env bash
# A new input commit must be rebuilt by the run triggered for that commit.
set -euo pipefail
if [[ "${GITHUB_REF:-}" != refs/heads/main ]]; then echo 'Publish only from main'; exit 1; fi
git config user.name "AD Intelligence Bot"
git config user.email "actions@users.noreply.github.com"
git add -- data/ index.html
if ! git diff --cached --quiet; then
  git commit -m "Automated AD intelligence refresh"
fi
target=$(git rev-parse HEAD)
for delay in 0 3 9; do
  sleep "$delay"
  git fetch --no-tags origin refs/heads/main || continue
  tip=$(git rev-parse FETCH_HEAD)
  if [[ "$tip" == "$target" ]]; then exit 0; fi
  if [[ "$tip" != "$AD_BASE" ]]; then
    echo '::error::Main changed during collection. This snapshot was withheld. Use the newest main run.'
    exit 1
  fi
  if git push origin HEAD:refs/heads/main; then exit 0; fi
done
echo '::error::Publishing failed. Check repository write access and branch rules.'
exit 1
