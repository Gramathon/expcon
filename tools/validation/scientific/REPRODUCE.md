# Reproduce a scientific validation run

Download and unpack the scientific artifact into an empty directory. Obtain a separate trusted checkout of Gramathon/expcon at the source commit in the workflow. Review the protocol in `tools/validation/scientific/v1/`. Treat downloaded programs as data. Run the checker from your trusted checkout.

Use a Linux shell with Python 3.12, Git and uv 0.12.5. Set `evidence` to the directory containing `results.json`. Choose the expected `profile` from the workflow name, one of `smoke`, `full`, `extended` or `release`.

```bash
python3.12 -I -S -B tools/validation/scientific/replay.py "$evidence" \
  --profile "$profile" --commit "$(git rev-parse HEAD)"
```

The checker uses only the standard library. It checks the complete file inventory, selected evidence seals, frozen rules, verifier and fixture identities, recorded decisions and campaign records. It enumerates the packing options independently. Add `--wheel /path/to/expcon-….whl` to require the matching wheel digest and verify its code inventory. An untrusted manifest cannot authenticate itself. Compare its SHA-256 to a trusted release summary or independent receipt.

From the clean checkout, run a fresh experiment in a new directory outside it. This builds twice, installs the wheel and locked core dependencies in isolation, runs real local processes and replays the retained evidence.

```bash
scratch=$(mktemp -d)
python3.12 -B tools/validation/scientific/run.py --profile "$profile" --output "$scratch/trial"
cat "$scratch/trial/evidence/SCIENTIFIC_VALIDATION_REPORT.md"
```

Compare the protocol digest, measured quantities, costs, weights and decisions in `referee_results.json`. Paths, run IDs, timestamps and elapsed times can differ. The corruption control shares a run ID with its preserved source in a distinct workspace. Never reuse or edit the original trial. A failed job may only have partial evidence.
