"""Seed-level summaries and paired bootstrap contrasts. Never impute a censored time."""

import random
import statistics


def interval(values, settings):
    if not values:
        return None
    rng = random.Random(settings["seed"])
    samples = sorted(
        statistics.fmean(rng.choices(values, k=len(values)))
        for _ in range(settings["replicates"])
    )
    return {
        "n": len(values),
        "mean": statistics.fmean(values),
        "percentile_95": [
            samples[round(p * (len(samples) - 1) / 100)]
            for p in settings["percentiles"]
        ],
    }


def summarize(records, protocol):
    metrics = list(records[0]["arms"]["A"])
    rows = [row["arms"] for row in records]
    summary = {}
    for arm in "ABCD":
        summary[arm] = {}
        for metric in metrics:
            values = [row[arm][metric] for row in rows if row[arm][metric] is not None]
            summary[arm][metric] = {
                "observed": len(values),
                "mean": statistics.fmean(values) if values else None,
                "median": statistics.median(values) if values else None,
                "sum": sum(values) if values else None,
            }
    paired = {}
    for a, b in ("DA", "DB", "DC", "CA", "CB"):
        paired[f"{a}-{b}"] = {
            metric: interval(
                [
                    row[a][metric] - row[b][metric]
                    for row in rows
                    if row[a][metric] is not None and row[b][metric] is not None
                ],
                protocol["paired_bootstrap"],
            )
            for metric in metrics
        }
    return {"descriptive": summary, "paired": paired}
