"""Offline, deterministic quality-review monitor for fictional ISP support chats."""
import argparse
import csv
import json
import re
import sys
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CODES = {"OUTAGE_CONTRADICTION", "OUTAGE_UNVERIFIED", "RESTART_LOOP", "MISSED_HANDOFF"}

# These are deliberately small, auditable starter vocabularies, not a language model.
DENIAL = re.compile(r"\b(?:no (?:active )?outages?|hakuna (?:outage|hitilafu ya mtandao|tatizo la mtandao)|network (?:is|iko) (?:fine|sawa))\b")
DENIAL_QUALIFIER = re.compile(r"\b(?:if|whether|cannot (?:confirm|verify|say)|can't (?:confirm|verify|say)|not sure|unable to (?:confirm|verify)|siwezi kuthibitisha|sijui kama|kama)\b")
RESTART = re.compile(r"(?:^|\b(?:please|kindly|try|tafadhali|jaribu)\s+)(?:restart|reboot|restarting|rebooting|kurestart|ku-restart|kureboot|power cycle|kuzima)\b[^.!?;]{0,55}\brouter\b")
NEGATED_RESTART = re.compile(r"\b(?:do not|don't|no need to|not necessary to|usirestart|usizime)\b")
COMPLETED_ACTION = re.compile(r"\b(?:restarted|rebooted|power cycled|nimerestart|nime-restart|nisharestart|nimeizima|nimewasha)\b")
COMPLETION_CUE = re.compile(r"\b(?:done|i did that|i tried that|nimefanya|nimejaribu)\b")
NEGATED_COMPLETION = re.compile(r"\b(?:haven't|have not|didn't|did not|never|not yet)\s+(?:yet\s+)?(?:restarted|rebooted|restart|reboot|power cycle[d]?)\b")
FAILED = re.compile(r"\b(?:still (?:doesn't|does not|isn't|is not|not working|no internet|no net|offline|down|red)|bado(?:\s+(?:(?:net|internet|wifi)\s+)?(?:hakuna|haifanyi|imekataa|iko red|haijarudi|haijawaka)|$)|nothing changed|didn't work|haijasaidia)\b")
RESOLVED = re.compile(r"\b(?:now (?:it's |it is )?working|working now|internet is back|net imerudi|imepona|sasa inafanya kazi)\b")
HUMAN_REQUEST = re.compile(r"\b(?:speak to|talk to|connect me (?:to|with)|transfer me (?:to|with)|speak with|talk with)\s+(?:a |an |your )?(?:human|person|agent|support agent)\b|\b(?:human agent please|(?:i need|can i get) (?:a |an )?(?:human|person|agent|support agent)|nataka (?:kuongea na mtu|agent)|naomba (?:kuongea na mtu|agent)|nipee agent|niunganishe na (?:agent|mtu|support)|uniunganishe na (?:agent|mtu|support))\b")
NEGATED_HUMAN_REQUEST = re.compile(r"\b(?:do not want to|don't want to|no need to|sitaki)\b")
ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*\Z")


@dataclass(frozen=True)
class Flag:
    code: str
    evidence: str
    reason: str


def normalize(text):
    """NFKC handles common Unicode forms; casefold handles case; keep punctuation."""
    text = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    return " ".join(text.split())


def clauses(text):
    return [part.strip() for part in re.split(r"[.!?;]+", normalize(text)) if part.strip()]


def denies_outage(text):
    # Avoid treating conditional or explicitly uncertain language as confident denial.
    return any(DENIAL.search(part) and not DENIAL_QUALIFIER.search(part)
               for part in clauses(text))


def requests_restart(text):
    return any(RESTART.search(part) and not NEGATED_RESTART.search(part)
               for part in clauses(text))


def parse_time(value):
    if not isinstance(value, str):
        raise ValueError("timestamp must be an ISO-8601 string")
    try:
        result = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"invalid timestamp: {value}") from exc
    if result.utcoffset() is None:
        raise ValueError("timestamps must include a UTC offset")
    return result


def load_json(path):
    with Path(path).open(encoding="utf-8") as stream:
        return json.load(stream)


def require_id(value, kind, seen):
    if not isinstance(value, str) or not ID_PATTERN.fullmatch(value) or value in seen:
        raise ValueError(f"invalid or duplicate {kind} ID: {value!r}")
    seen.add(value)


def validate_conversations(conversations):
    if not isinstance(conversations, list):
        raise ValueError("conversations must be a list")
    seen = set()
    for conv in conversations:
        if not isinstance(conv, dict):
            raise ValueError("each conversation must be an object")
        require_id(conv.get("id"), "conversation", seen)
        area = conv.get("area")
        if area is not None and (not isinstance(area, str) or not area.strip()):
            raise ValueError("area must be a non-empty string or null")
        messages = conv.get("messages")
        if not isinstance(messages, list) or not messages:
            raise ValueError("each conversation needs at least one message")
        previous = None
        for msg in messages:
            if not isinstance(msg, dict):
                raise ValueError("each message must be an object")
            when = parse_time(msg.get("timestamp"))
            if previous is not None and when < previous:
                raise ValueError("messages must be in chronological order")
            previous = when
            role = msg.get("role")
            if role == "system":
                if msg.get("event") not in {"handoff_confirmed", "handoff_failed"}:
                    raise ValueError("unknown system event")
            elif role in {"customer", "assistant"}:
                if not isinstance(msg.get("text"), str) or not msg["text"].strip():
                    raise ValueError("customer and assistant messages need text")
            else:
                raise ValueError(f"unknown role: {role!r}")


def build_outage_index(records):
    """Validate and group time-bounded network status by normalized service area."""
    if not isinstance(records, list):
        raise ValueError("outage records must be a list")
    index = {}
    seen = set()
    for record in records:
        if not isinstance(record, dict):
            raise ValueError("each network record must be an object")
        require_id(record.get("id"), "network record", seen)
        area = record.get("area")
        if not isinstance(area, str) or not area.strip():
            raise ValueError("network record requires a service area")
        start = parse_time(record.get("valid_from"))
        end = parse_time(record.get("valid_until"))
        status = record.get("status")
        if start >= end or status not in {"active", "clear"}:
            raise ValueError("invalid network status or interval")
        index.setdefault(normalize(area), []).append((start, end, status, record["id"]))
    for area, intervals in index.items():
        intervals.sort()
        for earlier, later in zip(intervals, intervals[1:]):
            if earlier[1] > later[0]:
                raise ValueError(f"overlapping network status records for {area}")
    return index


def outage_at(index, area, when):
    """Unknown is distinct from clear. Intervals include start, exclude end."""
    for start, end, status, record_id in index.get(normalize(area or ""), []):
        if start <= when < end:
            return status, record_id
    return "unknown", None


def analyze(conversation, outage_index):
    """Return at most one evidence-bearing flag per reason code per chat."""
    flags = {}
    pending_restart = False
    last_failed_restart = None
    # Pending handoff reasons start at the trigger, not at conversation start.
    human_request_at = None
    loop_at = None
    failed_transfer_at = None

    def flag(code, evidence, reason):
        flags.setdefault(code, Flag(code, evidence, reason))

    for number, msg in enumerate(conversation["messages"], start=1):
        role = msg["role"]
        if role == "system":
            if msg["event"] == "handoff_confirmed":
                human_request_at = loop_at = failed_transfer_at = None
            elif msg["event"] == "handoff_failed":
                failed_transfer_at = number
            continue

        text = normalize(msg["text"])
        if role == "customer":
            if any(HUMAN_REQUEST.search(part) and not NEGATED_HUMAN_REQUEST.search(part)
                   for part in clauses(text)):
                human_request_at = number
            if RESOLVED.search(text) and not FAILED.search(text):
                pending_restart = False
                last_failed_restart = None
                # Resolution clears loop-driven escalation, not an explicit human request.
                loop_at = None
                if human_request_at is None:
                    failed_transfer_at = None
                continue
            # Explicit restart reports work even before a bot instruction;
            # generic completion cues require an earlier bot instruction.
            completed = COMPLETED_ACTION.search(text) or (pending_restart and COMPLETION_CUE.search(text))
            if completed and FAILED.search(text) and not NEGATED_COMPLETION.search(text):
                last_failed_restart = number
                pending_restart = False
            continue

        # Only assistant statements can be outage denials or restart instructions.
        if denies_outage(text):
            when = parse_time(msg["timestamp"])
            status, source = outage_at(outage_index, conversation.get("area"), when)
            if status == "active":
                flag("OUTAGE_CONTRADICTION", f"message {number}; record {source}",
                     "Assistant denied an outage while a matching active network record existed.")
            elif status == "unknown":
                flag("OUTAGE_UNVERIFIED", f"message {number}",
                     "Assistant denied an outage without a matching time-valid network record.")

        if requests_restart(text):
            if last_failed_restart is not None:
                flag("RESTART_LOOP", f"messages {last_failed_restart} and {number}",
                     "Assistant requested another restart after the customer reported a failed restart.")
                if loop_at is None:
                    loop_at = number
            pending_restart = True

    if human_request_at is not None or loop_at is not None or failed_transfer_at is not None:
        evidence = []
        reasons = []
        if human_request_at is not None:
            evidence.append(f"human request at message {human_request_at}")
            reasons.append("explicit customer request")
        if loop_at is not None:
            evidence.append(f"restart loop at message {loop_at}")
            reasons.append("unresolved repeated troubleshooting")
        if failed_transfer_at is not None:
            evidence.append(f"failed transfer event at message {failed_transfer_at}")
            reasons.append("a failed transfer event")
        flag("MISSED_HANDOFF", "; ".join(evidence),
             "No confirmed handoff following " + " and ".join(reasons) + " by the end of the chat.")
    return list(flags.values())


def csv_safe(value):
    """Guard cells against accidental spreadsheet formula interpretation."""
    value = str(value)
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def export_flags(path, results):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["conversation_id", "flag_code", "evidence", "reason"])
        for cid, flags in results.items():
            for item in flags:
                writer.writerow([csv_safe(v) for v in (cid, item.code, item.evidence, item.reason)])


def evaluate(results, labels):
    """Compare independently specified expectations with actual flag sets."""
    if not isinstance(labels, dict) or set(results) != set(labels):
        raise ValueError("label IDs must exactly match the conversation IDs")
    tp = tn = fp = fn = exact = 0
    mismatches = []
    for cid, flags in results.items():
        label = labels[cid]
        if not isinstance(label, dict) or not isinstance(label.get("flags"), list):
            raise ValueError(f"invalid label for {cid}")
        if any(not isinstance(code, str) or code not in CODES for code in label["flags"]):
            raise ValueError(f"unknown flag code in labels for {cid}")
        expected = set(label["flags"])
        actual = {f.code for f in flags}
        if actual == expected:
            exact += 1
        else:
            mismatches.append((cid, sorted(expected - actual), sorted(actual - expected)))
        if expected and actual:
            tp += 1
        elif expected:
            fn += 1
        elif actual:
            fp += 1
        else:
            tn += 1

    def ratio(n, d):
        return n / d if d else None

    return {"tp": tp, "tn": tn, "fp": fp, "fn": fn,
            "accuracy": ratio(tp + tn, len(results)),
            "precision": ratio(tp, tp + fp), "recall": ratio(tp, tp + fn),
            "f1": ratio(2 * tp, 2 * tp + fp + fn),
            "exact": exact, "total": len(results), "mismatches": mismatches}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--conversations", type=Path, default=ROOT / "data" / "conversations.json")
    parser.add_argument("--outages", type=Path, default=ROOT / "data" / "outages.json")
    parser.add_argument("--output", type=Path, default=ROOT / "reports" / "flagged_conversations.csv")
    parser.add_argument("--labels", type=Path, help="optional expected flag sets for evaluation")
    args = parser.parse_args(argv)
    try:
        conversations = load_json(args.conversations)
        validate_conversations(conversations)
        index = build_outage_index(load_json(args.outages))
        results = {conv["id"]: analyze(conv, index) for conv in conversations}
        metrics = evaluate(results, load_json(args.labels)) if args.labels else None
        export_flags(args.output, results)
    except (OSError, ValueError, TypeError) as exc:
        print(f"Monitor error: {exc}", file=sys.stderr)
        return 2

    count = sum(bool(flags) for flags in results.values())
    total_flags = sum(len(flags) for flags in results.values())
    print(f"Reviewed {len(results)} conversations; {count} need review; {total_flags} flag reasons.")
    for cid, flags in results.items():
        if flags:
            print(f"  {cid}: {', '.join(item.code for item in flags)}")
    print(f"CSV: {args.output}")
    if metrics is not None:
        print("Conversation classification: "
              f"TP={metrics['tp']} TN={metrics['tn']} FP={metrics['fp']} FN={metrics['fn']}")
        for name in ("accuracy", "precision", "recall", "f1"):
            score = metrics[name]
            print(f"  {name}: {score:.1%}" if score is not None else f"  {name}: N/A")
        print(f"Exact match of full reason sets: {metrics['exact']}/{metrics['total']}")
        for cid, missing, extra in metrics["mismatches"]:
            print(f"  {cid}: missing={missing}; extra={extra}")
        if metrics["mismatches"]:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

