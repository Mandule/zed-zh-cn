#!/usr/bin/env bash
# Run from the localization repository with a clean upstream checkout in upstream/.
set -euo pipefail
: "${TAG:?}" "${REV:?}"
[[ "$(git -C upstream rev-parse HEAD)" == "$REV" ]]
[[ "$(cat upstream/crates/zed/RELEASE_CHANNEL)" == "stable" ]]
grep -Fxq "version = \"${TAG#v}\"" upstream/crates/zed/Cargo.toml
test -z "$(git -C upstream status --porcelain)"
mkdir -p dist
python3 scripts/localize.py upstream --apply --report dist/translation-report.json
git -C upstream diff --check
git -C upstream diff --binary --full-index > dist/zh-CN.patch
test -s dist/zh-CN.patch
git -C upstream add --update -- crates/
git -C upstream diff --exit-code
python3 scripts/audit.py upstream dist/translation-report.json
tree=$(git -C upstream write-tree)
printf '%s\n' "$tree" > dist/source-tree.txt
git -C upstream archive --format=tar --prefix="zed-$TAG-zh-CN/" "$tree" | gzip -n > "dist/zed-$TAG-zh-CN-source.tar.gz"
printf 'Zed %s\nhttps://github.com/zed-industries/zed/commit/%s\nhttps://github.com/%s/commit/%s\n' \
  "$TAG" "$REV" "$GITHUB_REPOSITORY" "$GITHUB_SHA" > dist/SOURCE.txt
