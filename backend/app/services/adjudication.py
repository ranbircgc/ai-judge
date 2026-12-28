"""Conservative evidence-aware preference reporting; no calibrated probability."""
from math import isfinite

RUBRIC_MARGIN = 3.0  # explicit policy heuristic, not a statistical interval


def adjudicate(ranked, *, expected_count, profile, judge, reviewer, pairs, objective, calls):
    """Keep model preferences distinct from exact-answer outcomes and abstentions."""
    flags = []
    complete = len(ranked) == expected_count
    margin = round(ranked[0].scores["total"] - ranked[1].scores["total"], 2) if len(ranked) > 1 else None
    rubric_winner = ranked[0].model_name if margin is not None and margin > 0 else None
    pair_winner = None
    if profile == "deep" and complete:
        for row in ranked:
            relevant = [p for p in pairs if row.answer_id in (p["a"], p["b"])]
            if len(relevant) == expected_count - 1 and expected_count > 1 and all(p["status"] == "consistent" and p["winner"] == row.answer_id for p in relevant):
                pair_winner = row.model_name
                break
    if not complete: flags.append("Not all requested generators returned scorable answers.")
    if margin is not None and margin <= RUBRIC_MARGIN: flags.append("Rubric scores are within the 3-point abstention margin.")
    if any(r.model_name == judge for r in ranked): flags.append("Judge also generated a candidate; self-preference is possible.")
    if profile != "fast" and (not reviewer or reviewer == judge or any(r.model_name == reviewer for r in ranked)):
        flags.append("Review is not independent of both judge and generators.")
    if any(c.get("role") == "generation" and c.get("truncated") for c in calls): flags.append("At least one generator reached its output limit.")
    if profile == "deep" and any(p["status"] in {"unstable", "incomplete"} for p in pairs): flags.append("Pairwise order instability or missing judgment.")
    if profile == "deep" and rubric_winner and pair_winner and rubric_winner != pair_winner: flags.append("Rubric and pairwise preferences disagree.")
    model_winner = pair_winner if profile == "deep" else rubric_winner
    exact_winner = None
    preference_check = None
    if objective is not None:
        checks = objective.get("generators", {})
        passed = [row.model_name for row in ranked if checks.get(row.model_name, {}).get("status") == "pass"]
        scored = len(checks) == expected_count and all(v.get("status") in {"pass", "fail"} for v in checks.values())
        # If only one answer passes the exact contract, it wins regardless of subjective grades.
        if complete and scored and len(passed) == 1 and expected_count > 1: exact_winner = passed[0]
        if model_winner:
            state = checks.get(model_winner, {}).get("status")
            preference_check = state if state in {"pass", "fail"} else "unscored"
            if state == "fail": flags.append("Judge preferred a response that failed the exact benchmark.")
        else: preference_check = "abstained"
        winner, basis = exact_winner, "exact_benchmark"
    elif not complete or len(ranked) < 2 or any(c.get("role") == "generation" and c.get("truncated") for c in calls):
        winner, basis = None, "insufficient_evidence"
    elif profile == "deep":
        winner, basis = (pair_winner if not rubric_winner or rubric_winner == pair_winner else None), "pairwise"
    else:
        winner, basis = (rubric_winner if margin is not None and margin > RUBRIC_MARGIN else None), "rubric"
    return {"winner": winner, "basis": basis, "rubric_winner": rubric_winner, "pairwise_winner": pair_winner,
            "score_margin": margin, "abstention_margin": RUBRIC_MARGIN, "judge_preference_check": preference_check,
            "exact_winner": exact_winner, "flags": flags}


def usage_summary(calls):
    """Provider-reported metrics only; never present missing usage as zero."""
    result = {"calls": len(calls), "valid_calls": sum(c.get("status") in {"valid", "complete"} for c in calls), "reported_input_tokens": 0, "reported_output_tokens": 0, "input_missing": 0, "output_missing": 0, "wall_ms": 0}
    for c in calls:
        for key, reported, missing in (("prompt_eval_count", "reported_input_tokens", "input_missing"), ("eval_count", "reported_output_tokens", "output_missing")):
            v = c.get(key)
            if type(v) is int and v >= 0: result[reported] += v
            else: result[missing] += 1
        v = c.get("wall_ms")
        if isinstance(v, (int, float)) and isfinite(v) and v >= 0: result["wall_ms"] += v
    return result
