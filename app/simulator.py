import asyncio
import sqlite3
import time

from fastapi import APIRouter, HTTPException, Query

from app.logger import write_log
from app.tracing import tracer


router = APIRouter(
    prefix="/api/simulate",
    tags=["Simulador de incidentes"]
)


# CENÁRIO 1 — Funcionamento normal

@router.post("/normal")
async def simulate_normal():

    start = time.perf_counter()

    write_log("INFO", "Operação normal iniciada.")

    with tracer.start_as_current_span("validation"):
        await asyncio.sleep(0.03)
        write_log("DEBUG", "Validação concluída.")

    with tracer.start_as_current_span("processing"):
        await asyncio.sleep(0.07)
        write_log("INFO", "Processamento concluído.")

    duration = (time.perf_counter() - start) * 1000

    return {
        "scenario": "normal",
        "status": "success",
        "duration_ms": round(duration, 2)
    }


# CENÁRIO 2 — Lentidão

@router.post("/slow")
async def simulate_slow():

    start = time.perf_counter()

    write_log("INFO", "Simulação de lentidão iniciada.")

    with tracer.start_as_current_span("validation"):
        await asyncio.sleep(0.03)

    with tracer.start_as_current_span("slow_processing") as span:

        span.set_attribute("simulation", True)

        write_log(
            "WARNING",
            "Processamento com atraso proposital."
        )

        await asyncio.sleep(3)

    duration = (time.perf_counter() - start) * 1000

    write_log("WARNING", "Operação lenta concluída.")

    return {
        "scenario": "slow",
        "status": "warning",
        "duration_ms": round(duration, 2)
    }


# CENÁRIO 3 — Erro interno

@router.post("/error")
async def simulate_error():

    write_log("INFO", "Operação iniciada.")

    try:
        with tracer.start_as_current_span(
            "business_processing"
        ):

            try:
                result = 10 / 0

                return {"result": result}

            except ZeroDivisionError:
                write_log(
                    "ERROR",
                    "Erro de divisão por zero."
                )
                raise

    except ZeroDivisionError as error:

        raise HTTPException(
            status_code=500,
            detail="Erro interno durante o processamento."
        ) from error


# CENÁRIO 4 — Banco de dados indisponível

@router.post("/database")
async def simulate_database_error():

    write_log("INFO", "Consulta ao banco iniciada.")

    with tracer.start_as_current_span("validation"):
        await asyncio.sleep(0.05)

    try:

        with tracer.start_as_current_span(
            "database_connection"
        ) as span:

            span.set_attribute("db.system", "sqlite")
            span.set_attribute("simulation", True)

            await asyncio.sleep(0.5)

            write_log(
                "ERROR",
                "Falha simulada na conexão com o banco."
            )

            raise sqlite3.OperationalError(
                "Simulated connection failure"
            )

    except sqlite3.OperationalError as error:

        raise HTTPException(
            status_code=503,
            detail="Banco indisponível (simulação)."
        ) from error


# CENÁRIO 5 — Operações concorrentes

@router.post("/load")
async def simulate_load(
    operations: int = Query(default=10, ge=1, le=20)
):

    start = time.perf_counter()

    write_log(
        "INFO",
        f"Iniciando {operations} operações concorrentes."
    )

    async def execute_operation(index):

        with tracer.start_as_current_span(
            "concurrent_operation"
        ) as span:

            span.set_attribute("operation.index", index)

            await asyncio.sleep(0.2)

            write_log(
                "DEBUG",
                f"Operação {index} concluída."
            )

            return True

    with tracer.start_as_current_span("concurrent_batch"):

        results = await asyncio.gather(
            *[
                execute_operation(i)
                for i in range(1, operations + 1)
            ]
        )

    duration = (time.perf_counter() - start) * 1000

    write_log("INFO", "Operações concorrentes concluídas.")

    return {
        "scenario": "load",
        "status": "success",
        "operations": len(results),
        "duration_ms": round(duration, 2)
    }