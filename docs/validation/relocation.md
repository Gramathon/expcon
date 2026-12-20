# Checking a restored workspace

**Result.** All 24 original benchmark decisions were recoverable from separate copies. The copies also passed the independent nested record audit. Zero additional object bytes were written on the second export of each run. Retaining originals means each export still has a storage cost.

## Why the check changed

A [new regression test](../../tests/research/test_relocation.py) showed that the absolute path in a journal could lead a copied workspace to verify the old file while ignoring a damaged copy. A missing version also went unnoticed if the original remained accessible. With the original offline, an intact copy failed. These three failures were observed before [registering the additional study](relocation-amendment.md) in `ebf7d973c4df55a2a8f11966d0567936712c6358`.

The [controller](../../src/expcon/evidence/collection.py) now resolves the recorded run and version inside the current workspace. Its artifact view follows the same rule. The on-disk historical path is unchanged. A missing, substituted or linked version cannot supply a current verdict. The [CPU checker](../../tools/validation/independent_check.py) uses the directory containing the validation report, reads the sealed model, checks the bound dataset and compares recomputed measurements to the registered thresholds.

## Observations on 19 December 2026

The [measurement report](relocation-report.json) was generated at `49d186db3c0fa8ab8a69ff2a80b5939bdf4563d9` on Linux. This was an additional portability study using previously collected material. It did not rerun proposals or increase the E12 sample size.

* The candidate verified a copied v1 fixture created by the released 0.2.0 wheel. All 91 inventoried files matched, including the original bundle and retained evidence.
* A copied six-run CPU study produced five supported verdicts and one negative under a separate standard-library implementation. Appending a newline to the copied dataset and, in a different copy, to a sealed model preserved JSON meaning. Each altered study failed the expected byte check. The checker used Python `-I -O -B` throughout, so an optimized interpreter could not remove these checks.
* Each phase used an independent empty object store. Twelve original and twelve replication runs matched their public identities, decisions, transcript digests and private ZIP digests. All 24 manifests and referenced objects verified again in archive-only directories. All original and copied regular file hashes in the initial inventories matched after export.

| Observation | Original E12 | Later replication |
|---|---:|---:|
| Source files per inventory | 14,217 | 14,482 |
| Verified archive manifests | 12 | 12 |
| Logical file bytes referenced by exports | 68,009,385 | 69,151,779 |
| Distinct objects | 452 | 453 |
| Distinct object bytes | 16,347,270 | 16,573,643 |
| Manifest bytes | 259,524 | 261,432 |
| Allocated file blocks in bytes | 17,670,144 | 17,920,000 |
| New payload bytes in second pass | 0 | 0 |

Large repeated output copies make these studies unusually favorable for object deduplication. File blocks exclude directory overhead. The original evidence, second archive copy, independent study workspaces and environments are outside the two archive measurements. These numbers neither predict the cost of a private campaign nor establish a reduction in net disk usage.

## Reproduction

Run [the standalone migration check](../../MIGRATION_GUIDE.md) and create a fresh [CPU study](../RELEASING.md). For the two graph phases the raw workspaces must be retained locally. The original ZIP files contain local paths. Public readers can replay the [public traces](benchmark.md) without them. If collecting new runs, follow the exploratory procedure and use the resulting matching reports in an isolated research checkout. Do not relabel a new run as the original confirmation study.

The [recovery script](../../tools/validation/relocation.py) is specific to these public fixtures and the matching registered reports. It creates a new private directory. Inputs are existing **synthetic study roots**. The CPU root is the directory containing `validation.json`. Choose a disk with room for private copies and two sets of archive objects. Never point this helper at an operational workspace.

```bash
scratch=$(mktemp -d)
uv run --locked python -I -B tools/validation/relocation.py \
  --legacy "$LEGACY_STUDY" --cpu "$CPU_STUDY" \
  --confirmation "$ORIGINAL_STUDY" --replication "$LATER_STUDY" \
  --output "$scratch/private"
cat "$scratch/private/recovery-report.json"
```

The comparison checks every inventoried regular file and skips interpreter symlinks named `.venv`. It creates new outputs only under the specified destination. For each block, it validates the copied experiment, resolves its exact evidence version inside the copy, checks the current adjudication and compares the sealed transcript with the published one. It compares the original compact transcript digest before interpreting the formatted public JSON. The [nested-record audit](../../tools/validation/routes/records.py) rechecks the recorded ZIP independently of the controller.

Each phase starts with an empty archive. Re-export must reuse the same manifest and add zero new payload bytes. A further directory containing the archive alone must verify against all twelve retained manifest IDs. The script measures the logical file length, unique object lengths, manifest length and allocated file blocks within each archive. Original workspaces remain in place. [Archive semantics](../campaigns/README.md) require retaining trusted IDs and do not guarantee complete executable restoration.
