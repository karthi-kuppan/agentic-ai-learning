"""Spans and structured logs. Spans go to state/spans.jsonl, or to OTLP if OTEL_EXPORTER_OTLP_ENDPOINT is set.

Never record prompts, tool inputs or answers here: help questions can contain secrets.
"""
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path

STATE = Path(os.environ.get("STATE_DIR", Path(__file__).parent / "state"))

try:
    from opentelemetry import trace
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter, SimpleSpanProcessor
except ImportError:  # plain python without the packages: logs still work
    trace = None

_tracer = None


def _get_tracer():
    global _tracer
    if _tracer is None:
        STATE.mkdir(parents=True, exist_ok=True)
        provider = TracerProvider(resource=Resource.create({"service.name": "helpdesk-agent"}))
        if os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
            provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
        else:
            out = open(STATE / "spans.jsonl", "a")
            provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter(
                out=out, formatter=lambda s: s.to_json(indent=None) + "\n")))
        trace.set_tracer_provider(provider)
        _tracer = trace.get_tracer("helpdesk")
    return _tracer


class _NoSpan:
    def set_attribute(self, *_):
        pass


@contextmanager
def span(name, attributes):
    if trace is None:
        yield _NoSpan()
        return
    with _get_tracer().start_as_current_span(name, attributes=attributes) as s:
        yield s


def log_event(event, **fields):
    STATE.mkdir(parents=True, exist_ok=True)
    with open(STATE / "events.jsonl", "a") as f:
        f.write(json.dumps({"ts": time.time(), "event": event, **fields}) + "\n")
