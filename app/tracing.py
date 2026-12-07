import json

from opentelemetry import trace

from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider

from opentelemetry.sdk.trace.export import (
    SpanExporter,
    SpanExportResult,
    SimpleSpanProcessor
)

from app.database import get_connection


class SQLiteSpanExporter(SpanExporter):

    def export(self, spans):

        try:
            with get_connection() as conn:

                for span in spans:

                    trace_id = format(
                        span.context.trace_id, "032x"
                    )

                    span_id = format(
                        span.context.span_id, "016x"
                    )

                    parent_id = (
                        format(span.parent.span_id, "016x")
                        if span.parent
                        else None
                    )

                    duration_ms = (
                        span.end_time - span.start_time
                    ) / 1_000_000

                    conn.execute("""
                        INSERT INTO spans (
                            trace_id,
                            span_id,
                            parent_span_id,
                            name,
                            start_time,
                            end_time,
                            duration_ms,
                            status,
                            attributes
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        trace_id,
                        span_id,
                        parent_id,
                        span.name,
                        span.start_time,
                        span.end_time,
                        round(duration_ms, 2),
                        span.status.status_code.name,
                        json.dumps(
                            dict(span.attributes or {}),
                            default=str
                        )
                    ))

            return SpanExportResult.SUCCESS

        except Exception:
            return SpanExportResult.FAILURE


resource = Resource.create({
    "service.name": "observelab-api",
    "service.version": "1.0.0"
})


provider = TracerProvider(resource=resource)

provider.add_span_processor(
    SimpleSpanProcessor(SQLiteSpanExporter())
)

trace.set_tracer_provider(provider)

tracer = trace.get_tracer("observelab")


def get_traces(limit=50):

    with get_connection() as conn:
        rows = conn.execute("""
            SELECT
                trace_id,
                name,
                start_time,
                duration_ms,
                status
            FROM spans
            WHERE parent_span_id IS NULL
            ORDER BY start_time DESC
            LIMIT ?
        """, (limit,)).fetchall()

    return [dict(row) for row in rows]


def get_trace_details(trace_id):

    with get_connection() as conn:

        spans = conn.execute("""
            SELECT *
            FROM spans
            WHERE trace_id = ?
            ORDER BY start_time ASC
        """, (trace_id,)).fetchall()

        logs = conn.execute("""
            SELECT *
            FROM logs
            WHERE trace_id = ?
            ORDER BY id ASC
        """, (trace_id,)).fetchall()

        request = conn.execute("""
            SELECT *
            FROM requests
            WHERE trace_id = ?
        """, (trace_id,)).fetchone()

    span_list = []

    for row in spans:
        item = dict(row)
        item["attributes"] = json.loads(
            item["attributes"] or "{}"
        )
        span_list.append(item)

    return {
        "trace_id": trace_id,
        "request": dict(request) if request else None,
        "spans": span_list,
        "logs": [dict(row) for row in logs]
    }