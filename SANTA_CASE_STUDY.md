# Lessons from Long-Horizon Agentic Algorithm Discovery

*An observational infrastructure case study of the Santa 2026 workspace. No competition instances, solutions, frontier values or private implementations are included.*

## A correct record of a failed search

A retained phase report had candidates, a shortlist and completed solves. It had zero legal outcomes. Its experiment could still satisfy the frozen acceptance rule. That rule asked whether the report was internally consistent. It never asked whether the search had improved the final objective.

Both results are useful. Consistency makes a negative result inspectable. Conflating the two makes a later agent more likely to pursue a direction on the strength of the wrong signal. The release work started by asking which facts a controller could check again without relying on an agent's account of the research.

## Evidence and method

The [artifact inventory and sampling notes](SANTA_RESEARCH_LESSONS.md) describe a read-only survey of the operational workspace on 19 December 2026. Records covered 19 November to 19 December. The workspace was changing and no global lock was taken. We reconciled run references and stored labels, inspected trial, campaign and deployment records, and sampled fourteen later offline checks across five series. The private research code and evaluations were left in place.

| Evidence | Observation | Interpretation |
|---|---|---|
| S1–S2, root run census | 3,136 runs, including 2,981 adjudications and 122 failed executions | Execution failures and negative scientific findings need separate denominators. |
| S2, selected decisions | 1,912 NOT_SUPPORTED, 1,068 SUPPORTED and one INCONCLUSIVE | These are recorded predicate outcomes. They cannot be read as counts of discoveries. |
| S3, purposive sample | All 14 retained evidence sets and frozen rules passed read-only checks. Every metric was `consistent`. | The sample checks custody and the interpretation of that predicate. It cannot estimate a campaign-wide error rate. |
| S4, one model trial ledger | Of 181 entries, 28 were errors. The evaluator credited no positive saving to the other 153 despite distinct algorithm digests. | Byte diversity alone was a poor progress indicator in this ledger. |
| S5–S6, handoffs and deployment records | Stop markers, resumable queues, multiple kinds of device records and a large provenance store | A single chat, backend label or latest-file lookup omits relevant state. |

The audit did not rerun the private arithmetic or scheduling referees. It checked retained files against the expected run, evidence inventory, linked report and acceptance rule. It did not establish that either private algorithm was correct. Independent verification of every historical record and reconstruction of every conversation were outside this sample.

## Four changes of practice

### Preserve the reason for continuing

The same statement could cover many interventions. There were 485 exact statements and 3,065 distinct scientific design hashes across 3,136 records. Fifty-one design groups repeated. A repeated design may be a useful control or a cost with no remaining question. Before another attempt, recover prior evidence and identify what new outcome would discriminate among hypotheses. Make a deliberate replication explicit. Stop when a preregistered budget or objective is reached. The [campaign interface](docs/campaigns/README.md) enforces that small part of the policy and leaves semantic novelty to the researcher.

### Make a handoff reconstructible

Some records carried opening states, constraints, prior failures and pending reviews. Others captured an interrupted attempt with the same request key. These are the facts a new agent needs first. We found no matched before-and-after conversation record proving that context compaction caused a particular repeat. A fresh-process recovery test is a narrower, falsifiable substitute. A checkpoint summarizes evidence. A returning researcher still has to inspect the live record when a decision matters.

### Check the endpoint separately

The operational harness kept replay logic apart from candidate generation. A candidate with a good arithmetic count can fail a feasibility check in a later schedule. A ranking on a synthetic panel can fail to transfer to a historical opening. A larger catalog of possibilities need not yield a shorter final witness. These are distinct failure modes to test. The sampled records establish the consistency-versus-achievement issue directly. They do not quantify how often every proposed explanation occurred.

The public response is an operator-provisioned [checker interface](docs/verification/README.md) that recomputes a terminal metric and required gates. It allows a report to be accurate about a negative outcome, distinguishes invalid evidence from an invalid witness and records disagreement. A [small route demo](docs/validation/README.md) reproduces the structure of this problem without a competition workload.

### Account for compute and evidence independently

Allocation records, remote job archives, firmware descriptions, serial parity rows and timing reports answer different questions. A backend field alone did not identify where every computation occurred. Parity is a useful test before timing. A performance claim still requires a matched reference and measurement of the full path including transfer. The [candidate comparison](docs/compute-backends/README.md) reports a narrower output-byte result and leaves unmeasured hardware claims explicit.

The root run directories had about 122.4 GB of apparent size including directories, excluding other archives. The candidate's copy-only exporter deduplicates payloads while preserving originals. In the [three-run public example](docs/validation/campaign-example.json), allocated blocks exceeded logical payload size. That result argues for measuring actual deployment cost before recommending any change to retention.

## What the public experiment adds

The [paired controller study](VALIDATION_REPORT.md) deliberately offered a false shortcut and a repeated proposal on twelve small graphs. The two verified policies admitted no invalid improvements. Both incurred substantial overhead, and conventional logging with retrieval matched the campaign on duplicate avoidance and recovery. The study provides an inspectable check of a mechanism. It offers no counterfactual estimate of Santa performance, no evidence of improved model reasoning and no basis for attributing competition outcomes to EXPCON.

The operational campaign remains on its existing controller and private extensions. [Migration](MIGRATION_GUIDE.md) requires separate compatibility evidence. A useful next study would prospectively compare new, previously unseen domains, with independently held fixtures and a decision log for every continuation.
