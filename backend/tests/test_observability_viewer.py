import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch
from uuid import uuid4

from backend.app.observability_viewer import main, run_viewer


def event(trace_id=None, **overrides):
    item = {
        "timestamp": "2026-11-17T12:00:00Z",
        "event": "request.completed",
        "trace_id": trace_id or str(uuid4()),
        "route": "/search-runs",
        "method": "POST",
        "status": 200,
        "duration_ms": 12.5,
        "outcome": "succeeded",
        "run_status": "completed",
        "failure_category": None,
        "run_id": str(uuid4()),
        "stage": None,
    }
    item.update(overrides)
    return item


class ObservabilityViewerTest(unittest.TestCase):
    def test_success_and_failed_run_are_grouped_and_only_failure_alerts(self):
        success_trace = str(uuid4())
        failed_trace = str(uuid4())
        failed_run = str(uuid4())
        lines = [
            event(success_trace),
            event(
                failed_trace,
                status=None,
                outcome="failed",
                run_status="failed",
                run_id=failed_run,
                failure_category="discovery_failed",
            ),
            event(
                failed_trace,
                event="workflow.stage",
                route="/search-runs",
                status=None,
                run_status="failed",
                outcome="failed",
                stage="discover",
                run_id=failed_run,
                failure_category="discovery_failed",
            ),
        ]
        output = io.StringIO()
        run_viewer(io.StringIO("".join(json.dumps(line) + "\n" for line in lines)), output)
        rendered = output.getvalue()

        self.assertEqual(rendered.count("ALERT failed search"), 1)
        self.assertIn(f"trace_id={failed_trace}", rendered)
        self.assertIn(f"run_id={failed_run}", rendered)
        self.assertIn("failure_category=discovery_failed", rendered)
        self.assertIn("NEXT inspect workflow events", rendered)
        self.assertIn(f"SUMMARY trace_id={success_trace}", rendered)
        self.assertIn("stages=discover", rendered)
        self.assertNotIn("ALERT failed search", rendered.split(f"SUMMARY trace_id={success_trace}")[1])

    def test_duplicate_failure_completion_alerts_once_and_4xx_never_alerts(self):
        trace_id = str(uuid4())
        failed = event(
            trace_id,
            status=502,
            outcome="failed",
            run_status="failed",
            failure_category="workflow_failed",
        )
        client_error = event(
            str(uuid4()),
            status=422,
            outcome="failed",
            run_status=None,
            failure_category="invalid_request",
        )
        output = io.StringIO()
        run_viewer(io.StringIO("".join(json.dumps(item) + "\n" for item in [failed, failed, client_error])), output)
        self.assertEqual(output.getvalue().count("ALERT failed search"), 1)
        self.assertIn("status=422", output.getvalue())

    def test_trace_filter_and_unknown_fields_never_print_sensitive_values(self):
        trace_id = str(uuid4())
        other_trace_id = str(uuid4())
        selected = event(
            trace_id,
            profile="PROFILE_PRIVATE_MARKER",
            query="QUERY_PRIVATE_MARKER",
            source_listing_id="LISTING_ID_PRIVATE_MARKER",
            title="TITLE_PRIVATE_MARKER",
            job_description="DESCRIPTION_PRIVATE_MARKER",
            evidence="EVIDENCE_PRIVATE_MARKER",
            authorization="CREDENTIAL_PRIVATE_MARKER",
            exception="RAW_EXCEPTION_PRIVATE_MARKER",
            unknown_secret="UNKNOWN_FIELD_PRIVATE_MARKER",
        )
        other = event(other_trace_id)
        output = io.StringIO()
        run_viewer(
            io.StringIO(json.dumps(selected) + "\n" + json.dumps(other) + "\n"),
            output,
            trace_filter=trace_id,
        )
        rendered = output.getvalue()
        self.assertIn(f"trace={trace_id}", rendered)
        self.assertNotIn(other_trace_id, rendered)
        for marker in (
            "PROFILE_PRIVATE_MARKER",
            "QUERY_PRIVATE_MARKER",
            "LISTING_ID_PRIVATE_MARKER",
            "TITLE_PRIVATE_MARKER",
            "DESCRIPTION_PRIVATE_MARKER",
            "EVIDENCE_PRIVATE_MARKER",
            "CREDENTIAL_PRIVATE_MARKER",
            "RAW_EXCEPTION_PRIVATE_MARKER",
            "UNKNOWN_FIELD_PRIVATE_MARKER",
        ):
            self.assertNotIn(marker, rendered)

    def test_malformed_unrelated_oversized_and_unrecognized_lines_are_safe(self):
        good = json.dumps(event())
        data = (
            "docker startup PRIVATE_STARTUP_MARKER\n"
            "{broken RAW_EXCEPTION_PRIVATE_MARKER\n"
            + ("X" * 70_000 + " OVERSIZED_PRIVATE_MARKER\n")
            + good
            + "\n"
            + json.dumps({"event": {"raw": "UNRECOGNIZED_PRIVATE_MARKER"}})
            + "\n"
        )
        output = io.StringIO()
        run_viewer(io.StringIO(data), output)
        rendered = output.getvalue()
        self.assertIn("IGNORED malformed_or_unrecognized_lines=4", rendered)
        for marker in (
            "PRIVATE_STARTUP_MARKER",
            "RAW_EXCEPTION_PRIVATE_MARKER",
            "OVERSIZED_PRIVATE_MARKER",
            "UNRECOGNIZED_PRIVATE_MARKER",
        ):
            self.assertNotIn(marker, rendered)
        self.assertIn("request.completed", rendered)

    def test_group_retention_is_bounded_by_max_groups(self):
        events = [event(str(uuid4())) for _ in range(3)]
        output = io.StringIO()
        run_viewer(io.StringIO("".join(json.dumps(item) + "\n" for item in events)), output, max_groups=2)
        summaries = [line for line in output.getvalue().splitlines() if line.startswith("SUMMARY ")]
        self.assertEqual(len(summaries), 2)
        self.assertNotIn(events[0]["trace_id"], "\n".join(summaries))

    def test_module_cli_reads_stdin_and_accepts_trace_filter(self):
        trace_id = str(uuid4())
        output = io.StringIO()
        with patch("sys.stdin", io.StringIO(json.dumps(event(trace_id)) + "\n")), redirect_stdout(output):
            self.assertEqual(main(["--trace-id", trace_id]), 0)
        self.assertIn(f"trace={trace_id}", output.getvalue())

    def test_keyboard_interrupt_flushes_summary_for_events_already_seen(self):
        trace_id = str(uuid4())
        encoded = json.dumps(event(trace_id)) + "\n"

        class InterruptAfterFirstLine(io.StringIO):
            calls = 0

            def readline(self, size=-1):
                self.calls += 1
                if self.calls == 1:
                    return super().readline(size)
                raise KeyboardInterrupt

        output = io.StringIO()
        run_viewer(InterruptAfterFirstLine(encoded), output)
        rendered = output.getvalue()
        self.assertIn(f"EVENT ", rendered)
        self.assertIn(f"SUMMARY trace_id={trace_id}", rendered)


if __name__ == "__main__":
    unittest.main()
