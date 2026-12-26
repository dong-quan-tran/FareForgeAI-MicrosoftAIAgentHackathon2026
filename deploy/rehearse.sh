#!/usr/bin/env bash
# Run from the repository root on a private Linux Docker runner.
set -euo pipefail
work=$(mktemp -d)
name="fareforge-demo-$$"
cleanup() {
  docker rm -f "$name" >/dev/null 2>&1 || true
  rm -rf "$work"
}
trap cleanup EXIT
python deploy/package_demo.py > "$work/a.tar"
python deploy/package_demo.py > "$work/b.tar"
cmp "$work/a.tar" "$work/b.tar"
docker build --iidfile "$work/id" - < "$work/a.tar"
image=$(cat "$work/id")
echo "Known good image $image"
flags=(--network none --read-only --cap-drop ALL --pids-limit 64 --memory 256m)
smoke() {
  docker run -d --name "$name" "${flags[@]}" "$image"
  docker exec -i "$name" python - < deploy/smoke.py
  docker stop --time 10 "$name"
  test "$(docker inspect --format '{{.State.ExitCode}}' "$name")" = 0
  docker rm "$name"
}
smoke
# A bad configuration must fail startup. Restore the exact image and good config.
if docker run --rm "${flags[@]}" -e DEMO_SEARCHES_PER_MINUTE=0 "$image" > "$work/bad" 2>&1; then
  echo "Invalid configuration started unexpectedly"
  exit 1
fi
grep -q "Search limit must be" "$work/bad"
smoke
echo "Rollback passed for $image"
