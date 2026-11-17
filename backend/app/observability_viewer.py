"""Local stdin viewer for the allowlisted application JSONL event stream."""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import OrderedDict, deque
from datetime import datetime
from typing import TextIO
from uuid import UUID

from backend.app.observability import SAFE_FAILURE_CATEGORIES, SAFE_ROUTES, SAFE_STAGES, SAFE_METHODS

EVENT_NAMES = frozenset({"request.completed", "workflow.stage", "readiness.checked"})
OUTCOMES = frozenset({"succeeded", "failed", "running"})
RUN_STATUSES = frozenset({"pending", "running", "completed", "failed"})
MAX_INPUT_CHARS = 65_536
MAX_GROUPS_LIMIT = 1_000
MAX_ALERT_IDS = 512


def _canonical_uuid(value: object) -> str | None:
    if not isinstance(value, str) or len(value) > 40:
        return None
    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        return None


def _timestamp(value: object) -> str | None:
    if not isinstance(value, str) or len(value) > 40:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.isoformat().replace("+00:00", "Z")


def sanitize_event(value: object) -> dict[str, object] | None:
    """Return only schema-approved, validated fields; never retain unknown input."""
    if not isinstance(value, dict):
        return None
    event = value.get("event")
    trace_id = _canonical_uuid(value.get("trace_id"))
    if not isinstance(event, str) or event not in EVENT_NAMES or trace_id is None:
        return None

    route_value = value.get("route")
    route = route_value if isinstance(route_value, str) and route_value in SAFE_ROUTES else None
    method_value = value.get("method")
    method = method_value if isinstance(method_value, str) and method_value in SAFE_METHODS else None
    outcome_value = value.get("outcome")
    outcome = outcome_value if isinstance(outcome_value, str) and outcome_value in OUTCOMES else None
    run_status_value = value.get("run_status")
    run_status = run_status_value if isinstance(run_status_value, str) and run_status_value in RUN_STATUSES else None
    failure = value.get("failure_category")
    if not isinstance(failure, str) or failure not in SAFE_FAILURE_CATEGORIES:
        failure = None
    stage_value = value.get("stage")
    stage = stage_value if isinstance(stage_value, str) and stage_value in SAFE_STAGES else None
    status = value.get("status")
    if not isinstance(status, int) or isinstance(status, bool) or not 100 <= status <= 599:
        status = None
    duration = value.get("duration_ms")
    if not isinstance(duration, (int, float)) or isinstance(duration, bool) or duration < 0:
        duration = None
    elif isinstance(duration, int) and duration > 1_000_000_000:
        duration = 1_000_000_000.0
    elif isinstance(duration, float) and not math.isfinite(duration):
        duration = None
    elif duration > 1_000_000_000:
        duration = 1_000_000_000.0
    else:
        duration = round(float(duration), 3)

    return {
        "timestamp": _timestamp(value.get("timestamp")),
        "event": event,
        "trace_id": trace_id,
        "route": route,
        "method": method,
        "status": status,
        "duration_ms": duration,
        "outcome": outcome,
        "run_status": run_status,
        "failure_category": failure,
        "run_id": _canonical_uuid(value.get("run_id")),
        "stage": stage,
    }


def _lines(stream: TextIO):
    """Yield lines up to a fixed cap and discard oversized lines in bounded chunks."""
    while True:
        line = stream.readline(MAX_INPUT_CHARS + 1)
        if line == "":
            return
        if len(line) <= MAX_INPUT_CHARS or line.endswith("\n"):
            yield line
            continue
        while line and not line.endswith("\n"):
            line = stream.readline(MAX_INPUT_CHARS + 1)
        yield None


def _display(event: dict[str, object]) -> str:
    values = (
        event["timestamp"] or "time-unknown",
        f"trace={event['trace_id']}",
        f"run={event['run_id'] or '-'}",
        str(event["event"]),
        f"route={event['route'] or '-'}",
        f"method={event['method'] or '-'}",
        f"status={event['status'] if event['status'] is not None else '-'}",
        f"duration_ms={event['duration_ms'] if event['duration_ms'] is not None else '-'}",
        f"run_status={event['run_status'] or '-'}",
        f"failure={event['failure_category'] or '-'}",
        f"stage={event['stage'] or '-'}",
    )
    return "EVENT " + " ".join(values)


def _alert(event: dict[str, object]) -> str | None:
    if event["event"] != "request.completed" or event["route"] != "/search-runs" or event["method"] != "POST":
        return None
    failed = (event["status"] is not None and event["status"] >= 500) or event["run_status"] == "failed"
    if not failed:
        return None
    return (
        "ALERT failed search "
        f"trace_id={event['trace_id']} run_id={event['run_id'] or '-'} "
        f"status={event['status'] if event['status'] is not None else '-'} "
        f"failure_category={event['failure_category'] or '-'}"
    )


def _summary(group: dict[str, object]) -> str:
    stages = ",".join(sorted(group["stages"])) or "-"
    return (
        "SUMMARY "
        f"trace_id={group['trace_id']} run_id={group['run_id'] or '-'} "
        f"events={group['events']} stages={stages} "
        f"status={group['status'] if group['status'] is not None else '-'} "
        f"run_status={group['run_status'] or '-'} "
        f"failure_category={group['failure_category'] or '-'}"
    )


def run_viewer(
    stream: TextIO,
    output: TextIO,
    *,
    trace_filter: str | None = None,
    max_groups: int = 128,
) -> None:
    if not 1 <= max_groups <= MAX_GROUPS_LIMIT:
        raise ValueError("max_groups must be between 1 and 1000")

    groups: OrderedDict[str, dict[str, object]] = OrderedDict()
    alert_ids: deque[str] = deque(maxlen=MAX_ALERT_IDS)
    alert_id_set: set[str] = set()
    ignored_count = 0

    try:
        for line in _lines(stream):
            if line is None:
                ignored_count = min(ignored_count + 1, 2_147_483_647)
                continue
            try:
                parsed = json.loads(line)
            except (json.JSONDecodeError, ValueError, RecursionError):
                ignored_count = min(ignored_count + 1, 2_147_483_647)
                continue
            event = sanitize_event(parsed)
            if event is None:
                ignored_count = min(ignored_count + 1, 2_147_483_647)
                continue
            if trace_filter is not None and event["trace_id"] != trace_filter:
                continue

            trace_id = str(event["trace_id"])
            run_id = event["run_id"]
            key = f"trace:{trace_id}" if trace_id else f"run:{run_id}"
            group = groups.get(key)
            if group is None:
                group = {
                    "trace_id": trace_id,
                    "run_id": run_id,
                    "events": 0,
                    "stages": set(),
                    "status": None,
                    "run_status": None,
                    "failure_category": None,
                }
                groups[key] = group
                if len(groups) > max_groups:
                    groups.popitem(last=False)
            groups.move_to_end(key)
            group["events"] = min(group["events"] + 1, 2_147_483_647)
            if run_id is not None:
                group["run_id"] = run_id
            if event["stage"] is not None:
                group["stages"].add(event["stage"])
            if event["status"] is not None:
                group["status"] = event["status"]
            if event["run_status"] is not None:
                group["run_status"] = event["run_status"]
            if event["failure_category"] is not None:
                group["failure_category"] = event["failure_category"]

            output.write(_display(event) + "\n")
            alert = _alert(event)
            if alert is not None:
                alert_key = str(event["trace_id"])
                if alert_key not in alert_id_set:
                    if len(alert_ids) == alert_ids.maxlen:
                        expired = alert_ids.popleft()
                        alert_id_set.discard(expired)
                    alert_ids.append(alert_key)
                    alert_id_set.add(alert_key)
                    output.write(alert + "\n")
                    output.write(
                        "NEXT inspect workflow events for this trace; "
                        "for database_unavailable check local GET /health; "
                        "otherwise inspect the matching failure category before deciding on a manual retry.\n"
                    )
            output.flush()
    except KeyboardInterrupt:
        # Ctrl+C ends a live log stream; retain and print only the bounded,
        # allowlisted summary accumulated so far.
        pass

    for group in groups.values():
        output.write(_summary(group) + "\n")
    if ignored_count:
        output.write(f"IGNORED malformed_or_unrecognized_lines={ignored_count} (contents omitted)\n")
    output.flush()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="View allowlisted local backend JSONL events from stdin.")
    parser.add_argument("--trace-id", help="show only events for this UUID trace")
    parser.add_argument("--max-groups", type=int, default=128, help="maximum recent trace groups to retain (1-1000)")
    args = parser.parse_args(argv)
    trace_filter = None
    if args.trace_id:
        trace_filter = _canonical_uuid(args.trace_id)
        if trace_filter is None:
            parser.error("--trace-id must be a UUID")
    try:
        run_viewer(sys.stdin, sys.stdout, trace_filter=trace_filter, max_groups=args.max_groups)
    except ValueError as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
