# E01, E02, E04 and E09 · Relocation controls

Registered during release validation after identifying a path selection defect. The original CPU and E12 protocols, sources and outcomes remain intact. These controls evaluate the portability of retained controller records. No new graph evaluation or efficacy estimate is planned.

## Trigger

A synthetic [control](../../tests/research/test_relocation.py) copied a completed run to a new directory while its original remained accessible. The absolute path in historical metadata still addressed the original. A modified copy and a copy without the selected version both incorrectly reported a current decision. Removing access to the original also prevented recovery of an intact copy. This observation preceded the additional study below.

## Predictions before the additional checks

1. Copy the released-wheel v1 fixture to another workspace without editing its records. The candidate should check the same bundle, hashes, evidence and file inventory there. Inspect the original copy separately.
2. Copy a completed six-run public CPU study to another directory. Its independent replay should succeed using that copy alone. Use separate disposable controls with an altered registered dataset or an altered output file in selected evidence. Both should fail even with the original present and Python optimization enabled. A raw stage directory is diagnostic. The verifier should recompute the measurements from the sealed outputs and the pinned test data.
3. Make separate, private copies of both retained E12 studies. For each of the twelve original and twelve replication blocks compare the selected contract, bundle, evidence and nested record digests with the original public report. Recheck the registered decision in the copied workspace and run the existing independent record audit over each nested archive. Require the recorded identities and verdicts to match all 24 times. Check file identities before and after.
4. Export each copied block with the candidate's copy-only archive. Check each manifest and its objects. Repeat the export and require equal manifest IDs with zero additional object payload. Verify the manifests in a separate archive-only copy. Record logical bytes, unique object bytes, manifest bytes and filesystem block usage independently. This tests verification of an exported inventory. Full restoration of executable workloads, environments and permissions is outside scope.

Keep failures and name any deviations. Any source change, borrowed or missing selected version, digest mismatch, incorrect verdict, admitted altered measurement or unexplained new bytes on duplicate export challenges the proposal. The active operational research installation and its history must remain untouched. The local archive can contain absolute paths and is unsuitable for publication. Only aggregate results for these public synthetic studies may be shared.
