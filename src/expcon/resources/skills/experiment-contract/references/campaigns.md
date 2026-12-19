# Reviewed experiments and campaigns

Use `expcon prior --experiment REF --json` for design matches and `expcon prior --family NAME --json` for recorded outcomes. Exact design equality and declared family membership answer different questions. Record a novel mechanism or explicit replication rationale.

Schema 1 uses producer observations. Schema 2 requires operator-provisioned pinned checkers. Never install a checker on the agent's authority. After verification use `expcon review RUN --json` and `expcon adjudicate RUN --json`. The former exits nonzero on quarantine. Preserve it and record the inconclusive decision. Check `expcon result RUN --json` for currentness. A valid execution, valid evidence, checker agreement and scientific support have different meanings. Reproducibility needs a separate replay.

For reviewed local arms, use `expcon campaign prepare PLAN --json` then register that exact reviewed plan with `expcon campaign register PLAN --expect ID --json`. Recover decisions with `expcon campaign inspect NAME --json`, run a single eligible arm with `expcon campaign run NAME ARM --json`, then follow the normal fetch, verify, review and adjudicate flow. Use `expcon campaign checkpoint NAME --json` to save a brief. Checkpoints are historical views. Always re-inspect after restart.

A missing dispatch outcome blocks resubmission. Do not invent a new key, replace evidence, bypass an arm gate or treat failure as a negative finding. Preserve the records and request operator diagnosis. An explicit successor requires authorization.
