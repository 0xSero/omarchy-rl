#!/usr/bin/env bash
# Build omarchy-sandbox:4.6: ./build.sh [--local-cache|--online|--no-cache] [--tag NAME]
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CACHE_DIR="${OMARCHY_PKG_CACHE:-/var/cache/pacman/pkg}"
TAG="omarchy-sandbox:4.6"
MODE="auto"; NO_CACHE=0
while (($#)); do
  case "$1" in
    --local-cache) MODE="local" ;;
    --online) MODE="online" ;;
    --no-cache) NO_CACHE=1 ;;
    --tag|-t) shift; TAG="${1:?missing tag}" ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  shift
done
PACKAGES=(
  "omarchy-keyring-20261203-1-any.pkg.tar.zst:ff593d83b09465e7424e7d1f7be8a4892e9ddd677d95ffb849d2f4c9a896ad95"
  "omarchy-4.6.0-1-x86_64.pkg.tar.zst:1ff1aff29d8b2ea33c1267c6998f3192f44cddb3a04924469c4964942bae5091"
  "omarchy-settings-4.6.0-1-x86_64.pkg.tar.zst:f9626d25a57adfa1934e0dc5a296a29458be1ff62eee066f33ff27015344bc36"
  "omarchy-themes-backgrounds-2026.12.01-1-any.pkg.tar.zst:3e13538737a8f27b29a99a5c2c9144b24dced74118f5954d99c256115844ef21"
  "omarchy-themes-intros-2026.12.03-1-any.pkg.tar.zst:1a439995aada1fe2095ae29a23453e70819d927eac630dc6b430b88620eec7f7"
)
mkdir -p "$SCRIPT_DIR/packages"
staged=()
trap 'for f in "${staged[@]}"; do rm -f "$SCRIPT_DIR/packages/$f"; done' EXIT
have_all_local=1
for entry in "${PACKAGES[@]}"; do
  [[ -f "$CACHE_DIR/${entry%%:*}" ]] || { have_all_local=0; break; }
done
if [[ "$MODE" == "local" && "$have_all_local" -ne 1 ]]; then
  echo "ERROR: --local-cache requested but exact packages are missing from $CACHE_DIR" >&2
  exit 1
fi
if [[ "$MODE" == "online" || "$have_all_local" -ne 1 ]]; then
  rm -f "$SCRIPT_DIR"/packages/*.pkg.tar.zst
else
  for entry in "${PACKAGES[@]}"; do
    f="${entry%%:*}"
    cp "$CACHE_DIR/$f" "$SCRIPT_DIR/packages/$f"
    printf '%s  %s\n' "${entry##*:}" "$SCRIPT_DIR/packages/$f" | sha256sum -c -
    staged+=("$f")
  done
fi
build_args=(build -f "$SCRIPT_DIR/Dockerfile" -t "$TAG")
[[ "$NO_CACHE" -eq 1 ]] && build_args+=(--no-cache)
build_args+=("$SCRIPT_DIR")
DOCKER_BUILDKIT=1 docker "${build_args[@]}"
docker image inspect --format '[build] $TAG {{.Id}}' "$TAG"
