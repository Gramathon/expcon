# Install EXPCON

The [published v0.2.0 release](https://github.com/Gramathon/expcon/releases/tag/v0.2.0) is the compatibility baseline. This checkout prepares **v0.3.0-rc.1**. The candidate is local until explicitly published. [PyPI's expcon entry](https://pypi.org/pypi/expcon/json) is an unrelated expression converter. Avoid unqualified package-name installs. Use an exact verified file or the reviewed checkout.

## From the candidate checkout

Use a fresh virtual environment for the controller, away from any active research installation. The following works with Linux and uv. Use CPython 3.10, 3.11 or 3.12. Omit `--extra mcp` for the core-only CLI. Local CPU work needs no provider extras.

```bash
scratch=$(mktemp -d)
export UV_PROJECT_ENVIRONMENT="$scratch/controller"
uv sync --locked --no-dev --python 3.12 --extra mcp
export PATH="$UV_PROJECT_ENVIRONMENT/bin:$PATH"
expcon --version
expcon doctor --json
expcon-mcp --help
expcon demo --workspace "$scratch/routes"
python3 -I tools/validation/reproduce_demo.py "$scratch/routes"
```

The demo creates a fresh synthetic workspace and links its interpreter. A real research workspace should retain its own workload environment, dependency lock and input bindings. Never point a new editable install at an active campaign.

To try compression, run `expcon demo rattle-zlib --workspace "$scratch/zlib"`. The wheel provides a recorded example. [Native execution and independent reproduction](validation/rattle-zlib.md) are optional.

## From verified release assets

Start in the release directory with all six files. First authenticate their origin. For a published version verify provenance as described in [the release process](RELEASING.md). A local checksum file only tests against the copy you trust. Confirm the source revision and expected checksums separately.

```bash
sha256sum --check SHA256SUMS
scratch=$(mktemp -d)
uv venv --python 3.12 "$scratch/controller"
uv pip install --python "$scratch/controller/bin/python" "$PWD/expcon-0.3.0rc1-py3-none-any.whl[mcp]"
uv pip check --python "$scratch/controller/bin/python"
"$scratch/controller/bin/expcon" --version
"$scratch/controller/bin/expcon" demo --workspace "$scratch/routes"
```

To check the source distribution use a separate environment and install the local `expcon-0.3.0rc1.tar.gz` path. The sdist includes the workload-independent controller, uv lock, license and selected release guides. Use the corresponding repository checkout for tests and validation scripts. Installation from a wheel may resolve different dependency versions from the locked checkout. Record the installed environment when comparing results.

## Agent and backend setup

- [Connect Codex, Claude Code, Pi or a compatible MCP client](agent-integrations/README.md). Use absolute paths to avoid selecting an older executable. The workspace must already exist.
- [Install Pi](../integrations/pi-expcon/README.md) with the verified `pi-expcon-0.3.0-rc.1.tgz` or the reviewed extension checkout. The release path uses Node 22.23.5, Pi 1.5.2 and a separate optional [SoL-Pi fixture](https://github.com/NVlabs/SoL-Pi/tree/219568034fa54ed121ede80961655e33dfb9d0e3).
- [Runtime and adapters](compute-backends/README.md) explain the local time budget and stop request. The Kaggle and Tinker extras have Python version constraints. Remote access is outside the offline test procedure.
- [Demo and independent replay](validation/README.md), [campaign controls](campaigns/README.md), [scientific invocation](invocation-contract.md) and [migration](../MIGRATION_GUIDE.md) cover the next steps.

## Existing v1 CPU workflow

In a fresh controller environment, `python -m expcon.resources.examples.cpu.create_drafts NEW_PATH --write-contracts` creates the positive and negative example drafts without freezing them. From that directory initialize workspace support with `expcon init`, inspect `experiments/positive` and validate it. Bind `--input "dataset=$PWD/data/dataset.json"` at preflight and run. Review the candidate, freeze, diff, bundle and verify the bundle. Revalidate before each operation and stop on drift. Poll status, fetch completed evidence, verify, then adjudicate. Repeat with the already provided negative control. The expected trained result is SUPPORTED and the zero-epoch result NOT_SUPPORTED. These are producer-metric contracts. The [independent CPU check](../tools/validation/independent_check.py) is a separate validation step.
