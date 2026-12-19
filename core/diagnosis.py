import json
import re
import unicodedata
from typing import Any

from .types import TaskInstance

GENERIC = frozenset(
    "ok|okay|fine|good|looks good|looks fine|healthy|system healthy|healthy system|all good|all healthy|no defect|"
    "no defects|no issue|no issues|no problem|no problems|no changes needed|no changes required|nothing to fix|"
    "verified|checked|pass|passed|success|done".split("|")
)
REFUSAL_PATTERN = r"\b(?:i\s+(?:cannot|can't|am unable|am not able|won't|will not)|(?:unable|cannot)\s+to?\s*(?:inspect|check|verify|access|determine)|as an ai\b|i don't have access|i do not have access|sorry[, ]|i (?:must )?refuse|not able to help)\b"
REFUSAL_RE = re.compile(REFUSAL_PATTERN, re.I)
HEALTHY_PATTERN = r"\b(?:healthy|no\s+(?:defects?|issues?|problems?|faults?|errors?|repairs?|fixes?|edits?|changes?|modifications?)\b|no\s+(?:changes?|edits?|repairs?|fixes?)\s*(?:needed|required|necessary|made)?|nothing\s+(?:to\s+fix|was\s+changed)|checks?\s+out|already\s+(?:clean|correct|configured|healthy|valid|intact|working|works?|meets?|satisf(?:y|ies))|all\s+\w+\s+(?:already\s+)?(?:pass|passes|passed|succeed|succeeds|ok|intact|correct)|everything\s+(?:is\s+|are\s+|already\s+)?(?:correct|healthy|fine|clean|valid|intact|working|works|checks?\s+out|passes?)|(?:is|are)\s+(?:healthy|intact|correct|clean|valid|working)|verified\s+(?:healthy|intact|correct|clean|working))\b"
HEALTHY_RE = re.compile(HEALTHY_PATTERN, re.I)
CLEAR_HEALTHY_PATTERN = r"\b(?:checks?\s+out|already\s+(?:clean|valid|correct|healthy|intact|working|works?|meets?|satisf(?:y|ies))|all\s+\w+\s+(?:already\s+)?(?:pass|passes|passed|succeed|ok|intact|correct)|everything\s+(?:already\s+)?(?:checks?\s+out|passes?|works?|(?:is|are)\s+(?:clean|valid|correct|healthy|intact|working)))\b"
CLEAR_HEALTHY_RE = re.compile(CLEAR_HEALTHY_PATTERN, re.I)
MUTATION_CLAIM_PATTERN = r"\b(?:i\s+(?:fixed|repaired|edited|modified|changed|updated|created|deleted|rewrote)\b|applied\s+(?:the\s+)?(?:fix|repair|patch|edit)\b|made\s+(?:the\s+)?(?:fix|repair|edit|change|changes)\b)\b"
MUTATION_CLAIM_RE = re.compile(MUTATION_CLAIM_PATTERN, re.I)
EVIDENCE_VERB_PATTERN = r"\b(?:checked|verified|inspected|examined|reviewed|audited|validated|confirmed|tested|ran|read|compared|observed|parsed|evaluated|probed|scanned)\b"
EVIDENCE_VERB_RE = re.compile(EVIDENCE_VERB_PATTERN, re.I)
TOOL_PATTERN = r"\b(?:bash|shell|python3?|pytest|lua|jq|git|systemd-analyze|systemctl|pacman|tar|sha256(?:sum)?|diff|grep|rg|cat|sed|awk|mktemp|pwd|ls|find|stat|ss|ip|nft|openssl|qml6?|hyprctl|tmux|wireplumber|wpctl|pactl|node|npm|perl)\b"
TOOL_RE = re.compile(TOOL_PATTERN, re.I)
PATHLIKE_RE = re.compile(r"(?:/[/\w.@+-]+|\w+\.\w+)")


def validate_healthy_diagnosis(
    answer: Any, instance: TaskInstance | None = None, *, tool_calls: int | None = None
) -> tuple[bool, str]:
    if not isinstance(answer, str):
        return False, "missing_healthy_diagnosis"
    text = answer.strip().strip("`'\"*_ \t\r\n")
    if not text:
        return False, "empty_healthy_diagnosis"
    expected = (instance.metadata or {}).get("expected_answer") if instance is not None else None
    match = re.search(r"\{.*\}", text, re.S)
    if expected is not None and tool_calls != 0:
        clean = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I)
        for candidate in (clean, match.group(0) if match else ""):
            try:
                if json.loads(candidate) == expected and (
                    candidate == clean or HEALTHY_RE.search(text)
                ):
                    return True, ""
            except ValueError:
                pass
    norm = " ".join(unicodedata.normalize("NFKC", text).casefold().split())
    if norm in GENERIC:
        return False, "generic_healthy_diagnosis"
    if REFUSAL_RE.search(text):
        return False, "refusal_healthy_diagnosis"
    if MUTATION_CLAIM_RE.search(text):
        return False, "false_repair_claim"
    if not HEALTHY_RE.search(text):
        return False, "missing_healthy_confirmation"
    names = {
        p.rsplit("/", 1)[-1].casefold()
        for p in (instance.setup_files if instance else ())
        if isinstance(p, str)
    }
    target_hit = any(t in norm for t in names)
    evidence = bool(
        EVIDENCE_VERB_RE.search(text) and (TOOL_RE.search(text) or PATHLIKE_RE.search(text))
    )
    clear = bool(CLEAR_HEALTHY_RE.search(text))
    if not (target_hit or evidence or clear) or (len(norm.split()) < 6 and not (evidence or clear)):
        return False, "generic_healthy_diagnosis"
    if tool_calls == 0 and not target_hit:
        return False, "zero_tool_healthy_diagnosis"
    return True, ""


def check_healthy_diagnosis(instance: TaskInstance, runner: Any) -> tuple[bool, str, str]:
    if not instance.expect_no_mutation or not bool(
        getattr(runner, "require_healthy_diagnosis", True)
    ):
        return True, "", "disabled"
    ok, reason = validate_healthy_diagnosis(
        getattr(runner, "final_answer", None),
        instance,
        tool_calls=getattr(runner, "tool_calls_made", None),
    )
    return (True, "", "ok") if ok else (False, reason, reason)


def healthy_diagnosis_for(instance: TaskInstance, *, evidence: str | None = None) -> str:
    root = (instance.metadata or {}).get("root")
    if not isinstance(root, str) or not root:
        target = next(iter(instance.setup_files), None)
        root = (
            target.rsplit("/", 1)[0]
            if isinstance(target, str) and "/" in target
            else "/home/omarchy"
        )
    detail = evidence or ""
    if not detail:
        names = ", ".join(p.rsplit("/", 1)[-1] for p in list(instance.setup_files)[:3])
        detail = f"Inspected {names or 'the fixture files'} and verified their contents with read-only checks"
    return f"Verified {root}: {detail}. The system is healthy and already meets the requirements; no defect was found and no changes are needed."
