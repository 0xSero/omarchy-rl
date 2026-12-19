from core.diagnosis import check_healthy_diagnosis


def healthy_check(instance, runner, checks):
    if not instance.expect_no_mutation:
        return ""
    ok, reason, _ = check_healthy_diagnosis(instance, runner)
    checks["healthy_diagnosis"] = ok
    return "" if ok else reason


def failure_reason_for(instance, checks, diag_reason="", *, answer=False):
    if all(checks.values()):
        return ""
    if instance.expect_no_mutation and not checks.get("healthy_diagnosis", True):
        return diag_reason or "missing_healthy_diagnosis"
    if instance.expect_no_mutation and (not checks.get("unchanged", True) or not checks.get("restraint", True)):
        return "false_mutation"
    if not checks.get("preservation", False):
        return "false_mutation" if instance.expect_no_mutation else "preservation_failed"
    if not checks.get("integrity", False):
        return "vendor_integrity_failed"
    return "wrong_answer" if answer and "answer" in checks and not checks.get("answer", False) else "wrong_fix"
