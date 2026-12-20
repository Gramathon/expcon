#!/usr/bin/env bash
# Local equivalent of the read-only release gates. No publication or provider jobs.
set -euo pipefail
umask 077
if [[ $# != 2 ]]; then
    echo "Usage: bash tools/release/validate_local.sh NEW_OUTPUT_DIR PINNED_SOL_PI_CHECKOUT" >&2
    exit 2
fi
root=$(git rev-parse --show-toplevel)
output=$(realpath -m "$1")
sol=$(realpath "$2")
cd "$root"
test ! -e "$output" || { echo "Choose a fresh output directory" >&2; exit 1; }
test -z "$(git status --porcelain)" || { echo "Use a clean source checkout" >&2; exit 1; }
test "$(git -C "$sol" rev-parse HEAD)" = 219568034fa54ed121ede80961655e33dfb9d0e3
test -z "$(git -C "$sol" status --porcelain)"
revision=$(git rev-parse HEAD)
unset EXPCON_LIVE_KAGGLE_KERNEL EXPCON_MCP_URL EXPCON_WORKSPACE CODEX_HOME
unset VIRTUAL_ENV PYTHONPATH UV_PROJECT_ENVIRONMENT SOL_PI_PACKAGE EXPCON_TEST_CONFIGURED_MCP
for variable in $(compgen -e); do
    case "$variable" in
        *TOKEN*|*PASSWORD*|*SECRET*|*API_KEY*|KAGGLE_*|GITHUB_*|EXPCON_COLAB_*) unset "$variable" ;;
    esac
done
export PYTHONDONTWRITEBYTECODE=1 UV_NO_PROGRESS=1
p310=${PYTHON310:-$(uv python find --no-project 3.10)}
p311=${PYTHON311:-$(uv python find --no-project 3.11)}
p312=${PYTHON312:-$(uv python find --no-project 3.12)}
evidence="$output/evidence"
mkdir -p "$output/home" "$evidence" "$output/release"
export HOME="$output/home"
export UV_CACHE_DIR=${UV_CACHE_DIR:-"$output/uv-cache"}
export npm_config_cache=${npm_config_cache:-"$output/npm-cache"}
echo "Validating $revision"
tag=$("$p312" -B tools/release/version.py | "$p312" -c 'import sys,json; print(json.load(sys.stdin)["tag"])')
"$p312" -B tools/release/build.py "$evidence/python-dist"
(
    cd integrations/pi-expcon
    npm ci --ignore-scripts --no-audit --no-fund
    npm run typecheck
    npm test
)
"$p312" -B tools/release/build_pi.py "$evidence/pi-package"
wheels=("$evidence"/python-dist/*.whl)
sdists=("$evidence"/python-dist/*.tar.gz)
packages=("$evidence"/pi-package/*.tgz)
export EXPCON_TEST_WHEEL="${wheels[0]}" EXPCON_TEST_PI_PACKAGE="${packages[0]}"
echo "Exercising scientific controls against the assembled wheel"
"$p312" -I -B tools/validation/scientific/run.py --profile release \
    --dist "$evidence/python-dist" --output "$output/scientific"
cp -a "$output/scientific/evidence" "$evidence/scientific-release-v1"
"$p312" -I -S -B tests/release/challenge_scientific.py "$evidence/scientific-release-v1" \
    --profile release --commit "$revision"
for label in 3.10 3.11 3.12; do
    case "$label" in
        3.10) interpreter=$p310 ;;
        3.11) interpreter=$p311 ;;
        3.12) interpreter=$p312 ;;
    esac
    echo "Validating Python $label"
    reports="$evidence/validation-$label"
    cpu="$evidence/cpu-study-$label"
    mkdir -p "$reports" "$cpu" "$evidence/package-$label"
    export UV_PROJECT_ENVIRONMENT="$output/venvs/$label"
    uv sync --locked --group dev --python "$interpreter"
    uv pip check --python "$UV_PROJECT_ENVIRONMENT/bin/python"
    uv run --no-sync python -B tools/check_quality.py
    COVERAGE_FILE="$reports/.coverage" uv run --no-sync python -B -m pytest -p no:cacheprovider \
        --basetemp="$output/pytest-$label" --junitxml="$reports/junit.xml" \
        --cov=src/expcon --cov=src/expcon_mcp --cov-branch \
        --cov-report=json:"$reports/coverage.json" --cov-report=term
    uv run --no-sync python -B tools/validation/run_study.py --output-root "$cpu/studies" > "$cpu/summary.json"
    uv run --no-sync python -B tools/validation/independent_check.py "$cpu"/studies/*/validation.json "$cpu/independent.json"
    "$interpreter" -B tools/validation/check_installation.py --wheel "$EXPCON_TEST_WHEEL" \
        --sdist "${sdists[0]}" --interpreter "$label=$interpreter" --report "$evidence/package-$label/package-report.json"
    "$interpreter" -B tools/validation/routes/replay.py docs/validation/confirmation --expect confirmation > "$reports/replay.json"
done
echo "Rerunning development only"
uv run --no-sync python -B tools/validation/routes/study.py --workspace "$output/development"
"$p312" -B tools/validation/routes/replay.py "$output/development/report" --expect development
unset UV_PROJECT_ENVIRONMENT
echo "Exercising the packaged clients"
uv venv --python "$p312" "$output/controller"
uv pip install --python "$output/controller/bin/python" "${EXPCON_TEST_WHEEL}[mcp]"
mkdir "$output/pi-extracted"
tar -xzf "$EXPCON_TEST_PI_PACKAGE" -C "$output/pi-extracted"
export EXPCON_MCP_EXECUTABLE="$output/controller/bin/expcon-mcp"
export EXPCON_EXECUTABLE="$output/controller/bin/expcon"
for client in pi sol-pi; do
    if [[ "$client" == sol-pi ]]; then
        export EXPCON_TEST_CONFIGURED_MCP=1 SOL_PI_PACKAGE="$sol"
    fi
    "$output/controller/bin/python" -I tools/validation/prepare_installed_cpu.py "$output/$client-research"
    node integrations/pi-expcon/tests/installed.mjs "$output/pi-extracted/package" \
        "$output/$client-research" "$evidence/pi-package/$client-integration.json"
done
test "$revision" = "$(git rev-parse HEAD)"
test -z "$(git status --porcelain --untracked-files=no)"
cp "$EXPCON_TEST_WHEEL" "${sdists[0]}" "$EXPCON_TEST_PI_PACKAGE" "$output/release/"
"$p312" -B tools/release/manifest.py "$output/release" "$evidence" --tag "$tag"
(cd "$output/release" && sha256sum --check SHA256SUMS)
echo "Local release gates passed for $revision. Artifacts retained in $output/release"
