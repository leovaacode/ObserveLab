from fastapi import APIRouter, HTTPException, Query

from app.monitoring import get_metrics, get_alerts
from app.logger import get_logs
from app.tracing import get_traces, get_trace_details


router = APIRouter(
    prefix="/api",
    tags=["Telemetria"]
)


@router.get("/metrics")
def metrics():
    return get_metrics()


@router.get("/logs")
def logs(
    level: str | None = None,
    trace_id: str | None = None,
    limit: int = Query(default=100, ge=1, le=500)
):

    return get_logs(
        level=level,
        trace_id=trace_id,
        limit=limit
    )


@router.get("/traces")
def traces(
    limit: int = Query(default=50, ge=1, le=200)
):

    return get_traces(limit)


@router.get("/traces/{trace_id}")
def trace_details(trace_id: str):

    result = get_trace_details(trace_id)

    if not result["spans"]:
        raise HTTPException(
            status_code=404,
            detail="Trace não encontrado."
        )

    return result


@router.get("/alerts")
def alerts():
    return get_alerts()