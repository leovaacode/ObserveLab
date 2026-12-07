from datetime import datetime, timezone

from app.database import get_connection


SLOW_THRESHOLD_MS = 1000


def record_request(
    method,
    endpoint,
    status_code,
    duration_ms,
    trace_id
):
    with get_connection() as conn:
        conn.execute("""
            INSERT INTO requests (
                timestamp,
                method,
                endpoint,
                status_code,
                duration_ms,
                trace_id
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            datetime.now(timezone.utc).isoformat(),
            method,
            endpoint,
            status_code,
            round(duration_ms, 2),
            trace_id
        ))


def get_metrics():
    with get_connection() as conn:

        summary = conn.execute("""
            SELECT
                COUNT(*) AS total_requests,

                SUM(
                    CASE WHEN status_code >= 500
                    THEN 1 ELSE 0 END
                ) AS total_errors,

                AVG(duration_ms) AS avg_latency,

                MAX(duration_ms) AS max_latency,

                SUM(
                    CASE WHEN duration_ms > ?
                    THEN 1 ELSE 0 END
                ) AS slow_requests

            FROM requests
        """, (SLOW_THRESHOLD_MS,)).fetchone()

        recent = conn.execute("""
            SELECT *
            FROM requests
            ORDER BY id DESC
            LIMIT 50
        """).fetchall()

    total = summary["total_requests"]
    errors = summary["total_errors"] or 0

    return {
        "total_requests": total,

        "total_errors": errors,

        "error_rate": round(
            errors / total * 100, 2
        ) if total else 0,

        "avg_latency_ms": round(
            summary["avg_latency"] or 0, 2
        ),

        "max_latency_ms": round(
            summary["max_latency"] or 0, 2
        ),

        "slow_requests": summary["slow_requests"] or 0,

        "recent_requests": [
            dict(row) for row in reversed(recent)
        ]
    }


def get_alerts():
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT *
            FROM requests
            WHERE status_code >= 500
            OR duration_ms > ?
            ORDER BY id DESC
            LIMIT 50
        """, (SLOW_THRESHOLD_MS,)).fetchall()

    alerts = []

    for row in rows:

        if row["status_code"] >= 500:
            severity = "critical"
            message = f"Erro HTTP {row['status_code']}"

        else:
            severity = "warning"
            message = "Latência acima de 1000 ms"

        alerts.append({
            "id": row["id"],
            "timestamp": row["timestamp"],
            "severity": severity,
            "message": message,
            "endpoint": row["endpoint"],
            "duration_ms": row["duration_ms"],
            "trace_id": row["trace_id"]
        })

    return alerts