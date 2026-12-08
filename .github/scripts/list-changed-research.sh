#!/usr/bin/env bash
# Lists changed research folders for the CI matrix. Checks all of them if the base
# commit is unavailable or the research check workflow or script changed.
set -euo pipefail

base="${1:-}"
workflow_paths=(.github/workflows/research-checks.yml .github/scripts/list-changed-research.sh)

base_is_a_commit() {
  git cat-file -e "$base^{commit}" 2>/dev/null
}

workflow_changed_since_base() {
  ! git diff --quiet "$base" HEAD -- "${workflow_paths[@]}"
}

list_all_folders() {
  find research -mindepth 1 -maxdepth 1 -type d -exec basename {} \;
}

list_folders_changed_since_base() {
  git diff --name-only "$base" HEAD -- research/ | awk -F/ 'NF > 2 { print $2 }'
}

if base_is_a_commit && ! workflow_changed_since_base; then
  names="$(list_folders_changed_since_base)"
else
  names="$(list_all_folders)"
fi

checked_names=""
while IFS= read -r name; do
  [[ -n "$name" ]] || continue
  [[ -d "research/$name" ]] || continue
  if [[ ! "$name" =~ ^[a-z0-9][a-z0-9-]*$ ]]; then
    echo "research/$name: start the folder name with a lowercase letter or digit and use only lowercase letters, digits, and hyphens." >&2
    exit 1
  fi
  if [[ ! -f "research/$name/Makefile" ]]; then
    echo "research/$name: add a Makefile with a check target. See research/README.md." >&2
    exit 1
  fi
  checked_names+="$name"$'\n'
done < <(sort -u <<<"$names")

folders_json="$(jq --raw-input --null-input --compact-output '[inputs | select(length > 0)]' <<<"$checked_names")"
echo "folders=$folders_json"
