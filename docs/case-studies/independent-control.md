# Why Autonomous Research Agents Need Independent Experiment Control

A program reports that it has saved 13 units of cost. It exits cleanly. The output file is present, its digest matches, and the results table contains a number that clears the target.

The shortcut takes a road that does not exist.

You can run this example in a few seconds with the [EXPCON route demo](../validation/README.md). The bug is intentional. The distinction it exposes is easy to miss in a long research session. Checking that a file survived collection tells you very little about the calculation that wrote it.

## Write down the question before running the program

In the example the question is whether a proposed route is cheaper than the direct edge **and** optimal. The estimator is useful for proposing candidates. The final decision requires a legal route and checks against the graph. A researcher can register that requirement before seeing a score. If the result later suggests a different question, keep the old one and register the change as a successor.

This matters when each session inherits thousands of records. In a [private campaign survey](../../SANTA_CASE_STUDY.md), fourteen sampled verification contracts tested consistency. A consistent report of unsuccessful search was a success under that rule. Counting all those green decisions as improvements would change the scientific question after the fact.

## Give the verifier something it can check

A single scalar leaves a reviewer little to do beyond trusting the producer. A route, reference graph and rule let the reviewer recompute the result. In the demo one checker enumerates legal paths and another relaxes edges. Both reject the nonexistent hop. The old score stays visible alongside the rejection.

The successor uses real edges, costs 7 against 15 and saves 8. The reported gain is smaller. This time the independent implementations can account for it. A result can also be valid, checked and disappointing. Recording that negative is part of doing the experiment.

## Measure the cost of control

We used [twelve paired synthetic graphs](../../VALIDATION_REPORT.md) to compare four controllers with the same scripted proposer. A volatile policy admitted 24 false improvements. A simple JSONL logger that reloaded earlier attempts admitted 12. Neither verified policy admitted one. All four policies admitted the same 13 distinct valid improvements across the graphs.

The tradeoff is real. Logging with retrieval matched the campaign on recovery and duplicate suppression. The verified policies took around 9.5 seconds per graph on this host. The simple policies took around 0.45 seconds. For small tasks, verification and provenance can dominate the time spent doing research.

## Keep the decision inspectable

A useful handoff names the frozen question, intervention, current evidence, rejected alternatives and next permitted action. A new agent should be able to reconstruct that state without a previous conversation. A human should be able to check the route, the verifier code, the attempted shortcut and the reason another experiment was allowed.

There are limits. The workload runs on a trusted host. Both checkers can share an assumption. A frozen fixture does not make a test secret. The comparison was scripted and does not show that an AI model became a better scientist. The practical question is smaller and testable. When a program reports a gain, can someone else reconstruct what counted as success and check whether the result earned it?
