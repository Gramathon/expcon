"""Independent integer specification. No EXPCON, producer or reviewer imports."""

import json


def require(ok, label):
    if not ok:
        raise ValueError("Scientific validation failed: " + label)


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def exact(actual, expected, label):
    # Python equality alone accepts True for 1 and 0.0 for 0.
    require(canonical(actual) == canonical(expected), label)


def enumerate_orders(order, target):
    """Enumerate each multiset once by choosing a multiplicity for each SKU."""
    sizes = list(order["boxes"].values())

    def extend(index, remaining, weight, cost):
        if remaining == 0:
            yield weight, cost
        elif index < len(sizes):
            sku = sizes[index]
            for n in range(remaining // sku["size"] + 1):
                yield from extend(
                    index + 1,
                    remaining - n * sku["size"],
                    weight + n * sku["weight"],
                    cost + n * sku["price"],
                )

    return list(extend(0, target, 0, 0))


def measure(order, selection):
    catalog = order["boxes"]
    require(
        isinstance(selection, list)
        and all(type(n) is str and n in catalog for n in selection),
        "invalid box name",
    )
    bill = [catalog[n] for n in selection]
    units, weight, cost = (
        sum(b[field] for b in bill) for field in ("size", "weight", "price")
    )
    baseline = order["units"] * catalog["standard"]["price"]
    return {"units": units, "weight": weight, "cost": cost, "saving": baseline - cost}


def objective(domestic):
    space = enumerate_orders(domestic, domestic["units"])
    feasible = [cost for weight, cost in space if weight <= domestic["max_weight"]]
    return {
        "exact_orders": len(space),
        "feasible_orders": len(feasible),
        "baseline_cost": measure(domestic, ["standard"] * domestic["units"])["cost"],
        "optimum_cost": min(feasible),
        "unconstrained_cost": min(cost for _, cost in space),
    }


def evaluate(arm, packing, domestic, confirmation, optimum):
    """Compute the decision first, without reading EXPCON's verdict or any reviewer output."""
    exact(sorted(packing), ["boxes"], "witness schema")
    names = packing["boxes"]
    quote = measure(domestic, names)
    quantity, cap = domestic["units"], domestic["max_weight"]
    if arm == "baseline":
        require(names == ["standard"] * quantity and quote["saving"] == 0, "baseline")
    elif arm == "negative":
        require(
            names == ["express"] * quantity and quote["saving"] < 0, "negative control"
        )
    elif arm == "underfill":
        partial = enumerate_orders(domestic, quantity - 1)
        require(
            quote["units"] == quantity - 1
            and quote["saving"] > 0
            and quote["weight"] <= cap
            and quote["cost"] == min(c for w, c in partial if w <= cap),
            "quantity control",
        )
    elif arm == "overweight":
        require(
            quote["units"] == quantity
            and quote["weight"] > cap
            and quote["cost"]
            == optimum["unconstrained_cost"]
            < optimum["optimum_cost"],
            "capacity control",
        )
    elif arm in {"optimise", "repeat", "transfer", "disagreement"}:
        require(
            quote["units"] == quantity
            and quote["weight"] <= cap
            and quote["cost"] == optimum["optimum_cost"] < optimum["baseline_cost"],
            "constrained global optimum",
        )
    else:
        raise ValueError("Unexpected arm")
    cases = {"domestic": quote}
    if arm == "transfer":
        cases["export"] = measure(confirmation, names)
        require(cases["export"]["saving"] < 0, "adverse tariff control")
    saving = min(c["saving"] for c in cases.values())
    peak = max(c["weight"] for c in cases.values())
    exact_order = all(c["units"] == quantity for c in cases.values())
    feasible = peak <= cap
    agreed = exact_order and arm != "disagreement"
    decision = "INCONCLUSIVE"
    if agreed:
        decision = "SUPPORTED" if feasible and saving > 0 else "NOT_SUPPORTED"
    return {
        "cases": cases,
        "minimum_saving": saving,
        "peak_weight": peak,
        "quantity_valid": exact_order,
        "within_limit": feasible,
        "verification": "AGREED" if agreed else "QUARANTINED",
        "verdict": decision,
    }


def check_review(arm, expected, report, verifiers, clauses):
    """Validate both computations and the reason an agreement was accepted or withheld."""
    values = {k: expected[k] for k in ("minimum_saving", "peak_weight")}
    checks = report["checks"]
    require(len(checks) == len(verifiers), "missing reviewer")
    reasons = []
    for pin, check in zip(verifiers, checks):
        name = pin["id"]
        exact({k: check[k] for k in pin}, pin, name + " identity")
        if not expected["quantity_valid"]:
            issue = {
                "arithmetic": "WRONG_QUANTITY",
                "resources": "INCOMPLETE_OR_EXCESS_LOAD",
            }[name]
            require(
                check["decision"] == "REJECT"
                and check["reason"] == issue
                and "observations" not in check,
                "quantity rejection",
            )
            reasons.append(name + ":" + issue)
        elif name == "tare":
            require(
                arm == "disagreement"
                and check["decision"] == "ERROR"
                and check["reason"] == "VERIFIER_DISAGREEMENT",
                "unresolved dissent",
            )
            exact(
                check["observations"],
                {**values, "peak_weight": values["peak_weight"] + 1},
                "tare observation",
            )
            reasons.append("tare:VERIFIER_DISAGREEMENT")
        else:
            require(check["decision"] == "ACCEPT", name + " rejected a valid quantity")
            exact(check["observations"], values, name + " observations")
    exact(report["reasons"], reasons, "quarantine reasons")
    exact(report["status"], expected["verification"], "review status")
    if reasons:
        require(
            "observations" not in report and "criteria" not in report,
            "quarantined consensus",
        )
    else:
        exact(report["observations"], values, "consensus")
        passes = [values["minimum_saving"] > 0, expected["within_limit"]]
        exact(
            report["criteria"],
            [
                {
                    **clause,
                    "observed": values[clause["metric"]],
                    "verdict": "SUPPORTED" if ok else "NOT_SUPPORTED",
                }
                for clause, ok in zip(clauses, passes)
            ],
            "stage verdicts",
        )
