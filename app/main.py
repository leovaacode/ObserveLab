import asyncio
import time

from pathlib import Path
from datetime import datetime, timezone
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse, FileResponse

from opentelemetry.trace import (
    SpanKind,
    Status,
    StatusCode
)

from app.database import init_db

from app.monitoring import (
    record_request,
    SLOW_THRESHOLD_MS
)

from app.logger import write_log
from app.tracing import tracer

from app.simulator import router as simulator_router
from app.telemetry import router as telemetry_router


# ==========================================
# CONFIGURAÇÕES GERAIS
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

MAX_CONCURRENT_SIMULATIONS = 3
SIMULATION_TIMEOUT = 0.1


# ==========================================
# CICLO DE VIDA DA APLICAÇÃO
# ==========================================

@asynccontextmanager
async def lifespan(app: FastAPI):

    # Inicializar banco de dados
    init_db()

    # Configurar limite de simulações simultâneas
    app.state.simulation_limit = asyncio.Semaphore(
        MAX_CONCURRENT_SIMULATIONS
    )

    # Registrar inicialização da aplicação
    write_log(
        "INFO",
        "ObserveLab iniciado com sucesso."
    )

    yield


# ==========================================
# CONFIGURAÇÃO DO FASTAPI
# ==========================================

app = FastAPI(
    title="ObserveLab",
    description=(
        "Laboratório integrado de monitoramento, "
        "logs e observabilidade."
    ),
    version="1.0.0",
    lifespan=lifespan
)


# ==========================================
# ARQUIVOS ESTÁTICOS DO FRONTEND
# ==========================================

app.mount(
    "/static",
    StaticFiles(directory=BASE_DIR / "static"),
    name="static"
)


# ==========================================
# MIDDLEWARE DE PROTEÇÃO DO SIMULADOR
# ==========================================

@app.middleware("http")
async def protect_simulator(
    request: Request,
    call_next
):

    # Aplicar proteção somente ao simulador
    if not request.url.path.startswith("/api/simulate/"):
        return await call_next(request)

    simulation_limit = request.app.state.simulation_limit

    try:

        await asyncio.wait_for(
            simulation_limit.acquire(),
            timeout=SIMULATION_TIMEOUT
        )

    except asyncio.TimeoutError:

        write_log(
            "WARNING",
            "Limite de simulações simultâneas atingido."
        )

        return JSONResponse(
            status_code=429,
            content={
                "detail": (
                    "Limite de simulações simultâneas "
                    "atingido. Tente novamente."
                )
            },
            headers={
                "Retry-After": "3"
            }
        )

    try:

        return await call_next(request)

    finally:

        simulation_limit.release()


# ==========================================
# MIDDLEWARE DE OBSERVABILIDADE
# ==========================================

@app.middleware("http")
async def observability_middleware(
    request: Request,
    call_next
):

    path = request.url.path

    # Monitorar somente os cenários do simulador.
    # Consultas ao dashboard e arquivos estáticos
    # não interferem nas métricas dos experimentos.

    if not path.startswith("/api/simulate/"):
        return await call_next(request)

    start = time.perf_counter()

    with tracer.start_as_current_span(
        f"{request.method} {path}",
        kind=SpanKind.SERVER
    ) as span:

        # Identificador único do rastreamento

        trace_id = format(
            span.get_span_context().trace_id,
            "032x"
        )

        # Registrar atributos iniciais do span

        span.set_attribute(
            "http.request.method",
            request.method
        )

        span.set_attribute(
            "url.path",
            path
        )

        # Registrar início da requisição

        write_log(
            "INFO",
            f"Requisição recebida: {request.method} {path}"
        )

        # Executar a requisição

        try:

            response = await call_next(request)

        except Exception as error:

            # Registrar exceção no OpenTelemetry

            span.record_exception(error)

            # Registrar log de erro

            write_log(
                "ERROR",
                f"Exceção inesperada: {type(error).__name__}"
            )

            response = JSONResponse(
                status_code=500,
                content={
                    "detail": "Erro interno."
                }
            )

        # Calcular o tempo de resposta

        duration_ms = (
            time.perf_counter() - start
        ) * 1000

        status_code = response.status_code

        # Registrar atributos finais do span

        span.set_attribute(
            "http.response.status_code",
            status_code
        )

        span.set_attribute(
            "request.duration_ms",
            round(duration_ms, 2)
        )

        # Classificar o resultado da requisição

        if status_code >= 500:

            span.set_status(
                Status(StatusCode.ERROR)
            )

            level = "ERROR"

        elif status_code >= 400:

            level = "WARNING"

        elif duration_ms > SLOW_THRESHOLD_MS:

            level = "WARNING"

        else:

            level = "INFO"

        # Armazenar métricas no SQLite

        record_request(
            method=request.method,
            endpoint=path,
            status_code=status_code,
            duration_ms=duration_ms,
            trace_id=trace_id
        )

        # Registrar conclusão da requisição

        write_log(
            level,
            (
                f"HTTP {status_code} - "
                f"{path} - "
                f"{duration_ms:.2f} ms"
            )
        )

        # Disponibilizar o identificador ao frontend

        response.headers["X-Trace-ID"] = trace_id

    return response


# ==========================================
# REGISTRO DAS ROTAS
# ==========================================

app.include_router(simulator_router)
app.include_router(telemetry_router)


# ==========================================
# PÁGINA PRINCIPAL — FRONTEND
# ==========================================

@app.get("/", include_in_schema=False)
def home():

    return FileResponse(
        BASE_DIR / "templates" / "index.html"
    )


# ==========================================
# HEALTH CHECK
# ==========================================

@app.get("/api/health", tags=["Sistema"])
def health_check():

    return {
        "status": "healthy",
        "service": "observelab-api",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }