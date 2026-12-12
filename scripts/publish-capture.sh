#!/usr/bin/env bash
# Called after committing only web/data, with the original checkout still its parent.
set -euo pipefail
if git push origin HEAD:main; then exit 0; fi

capture=$(git rev-parse HEAD)
base=$(git rev-parse HEAD^)
git fetch --no-tags --depth=32 origin main
tip=$(git rev-parse FETCH_HEAD)
if [[ "$tip" == "$base" ]] || ! git merge-base --is-ancestor "$base" "$tip"; then
  echo 'Cannot verify a newer main branch. Keep the recovery artifact.' >&2
  exit 1
fi
# Hand-maintained API guides live beside the archive. They are never collection
# outputs. Keep refusing to reapply if any other file here moved upstream.
guides=(web/data/companion-apis.json web/data/source-guides.json web/data/tool-proposals.json)
if ! git diff --quiet "$base" "$capture" -- "${guides[@]}"; then
  echo 'Unexpected directory changes in a collection. Keep the recovery artifact.' >&2
  exit 1
fi
archive=(web/data)
for file in "${guides[@]}"; do archive+=(":(exclude,literal)$file"); done
if ! git diff --quiet "$base" "$tip" -- "${archive[@]}"; then
  echo 'The archive also changed. Keep both editions for review.' >&2
  exit 1
fi
echo 'Only code or documentation moved upstream. Recheck the capture on the new main.'
git switch --detach "$tip"
git cherry-pick "$capture"
# The Pages artifact must include the newer application too. A failed check or
# another race leaves the existing recovery step in charge. Never force a push.
python3 -m pip install -r requirements.txt -r tests/browser-requirements.txt
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 tests/browser_smoke.py
git push origin HEAD:main
