import json
import logging

from datetime import datetime, timezone
from opentelemetry import trace

from app.database import get_connection


logger = logging.getLogger("observelab")
logger.setLevel(logging.DEBUG)
logger.propagate = False


if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)


def write_log(level, message, service="observelab-api"):
    level = level.upper()

    span = trace.get_current_span()
    context = span.get_span_context()

    trace_id = None
    span_id = None

    if context.is_valid:
        trace_id = format(context.trace_id, "032x")
        span_id = format(context.span_id, "016x")

    timestamp = datetime.now(timezone.utc).isoformat()

    entry = {
        "timestamp": timestamp,
        "level": level,
        "message": message,
        "service": service,
        "trace_id": trace_id,
        "span_id": span_id
    }

    logger.log(
        getattr(logging, level, logging.INFO),
        json.dumps(entry, ensure_ascii=False)
    )

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO logs (
                timestamp,
                level,
                message,
                service,
                trace_id,
                span_id
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            timestamp,
            level,
            message,
            service,
            trace_id,
            span_id
        ))

    return entry


def get_logs(level=None, trace_id=None, limit=100):
    query = "SELECT * FROM logs WHERE 1=1"
    params = []

    if level:
        query += " AND level = ?"
        params.append(level.upper())

    if trace_id:
        query += " AND trace_id = ?"
        params.append(trace_id)

    query += " ORDER BY id DESC LIMIT ?"
    params.append(limit)

    with get_connection() as conn:
        rows = conn.execute(query, params).fetchall()

    return [dict(row) for row in rows]