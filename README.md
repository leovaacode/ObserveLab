# ObserveLab

**Detectar. Investigar. Compreender.**

Laboratório acadêmico de monitoramento, logs e observabilidade em aplicações web, desenvolvido para a disciplina de WEB II do Bacharelado em Sistemas de Informação — IFNMG, Campus Salinas.

- **Aplicação:** [observelab.onrender.com](https://observelab.onrender.com)
- **API:** [Swagger/OpenAPI](https://observelab.onrender.com/docs)
- **Health check:** [/api/health](https://observelab.onrender.com/api/health)

![Visão geral do ObserveLab no Render](docs/screenshots/dashboard.png)

## 1. Problema e objetivos

Aplicações web podem apresentar erros e degradação de desempenho mesmo quando continuam acessíveis. Detectar uma anormalidade não é suficiente para localizar sua origem. O ObserveLab oferece um ambiente controlado para estudar como os sinais de telemetria se complementam durante a investigação de incidentes.

O objetivo geral é implementar e demonstrar a integração entre monitoramento, logs e observabilidade. Os objetivos específicos são medir requisições HTTP, registrar eventos estruturados, rastrear operações internas, identificar anormalidades e correlacionar os sinais mediante um identificador comum (`trace_id`).

## 2. Fundamentação e funcionalidades

| Conceito | Aplicação no projeto |
|---|---|
| Monitoramento | Acompanhamento de volume de requisições, latência média e máxima, erros HTTP 5xx e requisições lentas. |
| Logs | Registros de eventos com horário, severidade, mensagem, serviço, trace ID e span ID. |
| Observabilidade | Investigação do comportamento interno por meio da correlação de métricas, logs e traces. |

A interface contém cinco módulos: visão geral, monitoramento, central de logs, observabilidade e simulador. Os alertas históricos são classificados como críticos quando há resposta HTTP 5xx e como avisos quando a latência ultrapassa 1.000 ms. O limite é didático, não um SLA de produção.

## 3. Materiais e métodos

### Tecnologias

| Tecnologia | Finalidade |
|---|---|
| Python, FastAPI e Uvicorn | Backend, API REST e servidor ASGI |
| HTML, CSS, JavaScript e Chart.js | Interface e visualização de métricas |
| SQLite | Armazenamento local da telemetria |
| Python Logging | Registro de eventos estruturados |
| OpenTelemetry SDK | Instrumentação e geração de traces e spans |
| asyncio | Operações concorrentes e controle de admissões |
| Pytest e TestClient | Testes automatizados da API |
| Git, GitHub e Render | Versionamento, publicação e hospedagem |

### Arquitetura

```mermaid
flowchart TD
    U[Usuário] --> F[Interface web]
    F --> A[FastAPI]
    A --> M[Middleware de observabilidade]
    M --> P[Controle de concorrência]
    P --> S[Simulador de incidentes]
    M --> R[Métricas de requisições]
    S --> L[Logs estruturados]
    M --> T[OpenTelemetry]
    S --> T
    R --> D[(SQLite)]
    L --> D
    T --> D
    D --> Q[API de consulta]
    F --> Q
```

A arquitetura é monolítica. O middleware mede as requisições do simulador, identifica o código HTTP e registra o contexto de rastreamento. As operações internas produzem spans e logs, persistidos no SQLite. A API de consulta disponibiliza os sinais ao frontend. Consultas ao dashboard não entram nas métricas dos experimentos. O SDK utiliza um exportador próprio para persistir spans.

As tabelas `requests`, `logs` e `spans` são relacionadas pelo `trace_id`. O cabeçalho HTTP `X-Trace-ID` permite ao frontend localizar a investigação correspondente.

### Cenários experimentais

| Cenário | Comportamento | HTTP esperado |
|---|---|---:|
| Normal | Validação e processamento bem-sucedidos | 200 |
| Lentidão | Atraso proposital de aproximadamente três segundos | 200 |
| Erro interno | Exceção de divisão por zero | 500 |
| Banco indisponível | Exceção de conexão simulada, sem derrubar o SQLite real | 503 |
| Concorrência | Operações internas assíncronas, limitadas a 20 por execução | 200 |

As falhas são induzidas intencionalmente, mas as durações, códigos HTTP, logs e spans são coletados durante execuções reais. O cenário de concorrência não equivale a um teste de carga HTTP externo.

![Simulador em ambiente local](docs/screenshots/simulador-local.png)

## 4. Relato de implementação

O desenvolvimento foi realizado de forma incremental: configuração do ambiente e da API; implementação dos cenários; persistência da telemetria; coleta de métricas por middleware; logs estruturados; rastreamento com OpenTelemetry; integração da interface; testes; proteção básica de concorrência; publicação no GitHub e deploy no Render.

A investigação integrada foi validada primeiro pela API e posteriormente pela interface. A proteção do simulador foi implementada com um semáforo assíncrono de três admissões simultâneas por processo, com espera máxima de 100 ms e resposta HTTP 429 quando o limite é excedido.

## 5. Resultados alcançados

Experimentos realizados em 06/12/2026, no horário de Brasília. Os resultados correspondem às amostras registradas durante a validação, e não a indicadores permanentes do serviço.

| Indicador | Ambiente local | Render |
|---|---:|---:|
| Requisições | 21 | 20 |
| Erros HTTP 5xx | 5 | 4 |
| Taxa de erros 5xx | 23,81% | 20% |
| Latência média | 732,43 ms | 664,91 ms |
| Latência máxima | 3.127,79 ms | 3.117,48 ms |
| Requisições lentas | 3 | 3 |
| Alertas históricos | 8 | 7 |

A amostra publicada contém quatro falhas intencionais e três operações lentas, todas identificadas pelo monitoramento. As amostras não são equivalentes e não permitem concluir que um ambiente seja mais rápido que o outro.

![Alertas no ambiente publicado](docs/screenshots/monitoramento.png)

![Central de logs](docs/screenshots/logs.png)

![Lista de traces](docs/screenshots/traces.png)

### Investigação integrada

Em uma falha simulada de banco no Render, a requisição retornou HTTP 503 e apresentou latência de 594,96 ms. O trace completo durou 613,13 ms; o span `database_connection` durou 507,44 ms, aproximadamente 82,76% da duração total. Isso permitiu localizar a operação que apresentou a falha e relacioná-la aos demais sinais. Spans aninhados podem se sobrepor, portanto suas durações não devem ser somadas indiscriminadamente.

![Investigação integrada no Render](docs/screenshots/investigacao.png)

### Testes automatizados e proteção

Na execução local registrada, os 13 testes automatizados foram aprovados em 6,76 segundos, com um aviso de depreciação do TestClient relacionado ao HTTPX e nenhuma falha. Foram testados os cinco cenários, health check, métricas, logs, correlação, alertas, trace inexistente, limite de operações e entrega do HTML. O teste de concorrência posterior enviou seis requisições de lentidão, obtendo três respostas HTTP 200 e três HTTP 429. A suíte de 13 testes foi registrada antes da inclusão dessa proteção; o teste manual da proteção foi realizado depois.

## 6. Executar localmente

Pré-requisitos: Git e uma versão do Python compatível com as dependências. O arquivo `.python-version` registra a versão configurada no repositório; a versão efetivamente utilizada pelo Render deve ser conferida nos logs de build.

```bash
git clone https://github.com/leovaacode/ObserveLab.git
cd ObserveLab
python -m venv .venv
```

Ativação no Windows (PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
```

Ativação no Linux/macOS:

```bash
source .venv/bin/activate
```

Instalação e execução:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Acesse http://127.0.0.1:8000 e utilize o simulador. A documentação interativa está em http://127.0.0.1:8000/docs. O banco de dados é inicializado automaticamente.

Para executar os testes:

```bash
python -m pytest tests/ -v
```

## 7. API REST

| Método | Endpoint | Finalidade |
|---|---|---|
| GET | `/` | Interface web |
| GET | `/api/health` | Health check |
| POST | `/api/simulate/normal` | Operação normal |
| POST | `/api/simulate/slow` | Lentidão |
| POST | `/api/simulate/error` | Erro interno |
| POST | `/api/simulate/database` | Falha simulada no banco |
| POST | `/api/simulate/load` | Operações concorrentes |
| GET | `/api/metrics` | Indicadores |
| GET | `/api/logs` | Logs e filtros |
| GET | `/api/traces` | Rastreamentos |
| GET | `/api/traces/{trace_id}` | Investigação integrada |
| GET | `/api/alerts` | Alertas históricos |

## 8. Estrutura do repositório

```text
ObserveLab/
├── app/                   # Backend e telemetria
├── static/                # CSS e JavaScript
├── templates/             # Interface HTML
├── tests/                 # Testes automatizados
├── docs/screenshots/       # Evidências da implementação
├── .gitignore
├── .python-version
├── requirements.txt
├── requirements-lock.txt
└── README.md
```

## 9. Deploy

O serviço foi publicado no Render, com deploy inicial concluído em 50,4 segundos e verificações de saúde retornando HTTP 200. A aplicação está disponível publicamente sem cadastro para os cenários demonstrativos.

![Deploy concluído](docs/screenshots/deploy.png)

Comando de build: `pip install -r requirements.txt`.

Comando recomendado de inicialização: `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`.

Health check: `/api/health`.

## 10. Limitações e trabalhos futuros

- A arquitetura é monolítica; os traces demonstram operações internas, não uma implantação de microsserviços distribuídos.
- O SQLite no plano gratuito do Render possui armazenamento efêmero; registros podem desaparecer após reinicialização ou novo deploy.
- Alertas são históricos, sem notificações externas ou ciclo de resolução.
- Foi observada redundância de spans HTTP na instrumentação, sem impedir a correlação dos sinais.
- O controle de concorrência não substitui autenticação, limitação de taxa por usuário, retenção de dados ou outras proteções de produção.
- Os gráficos dependem do carregamento do Chart.js por CDN.

Possíveis evoluções incluem armazenamento persistente, exportação OTLP para um backend especializado, instrumentação de múltiplos serviços, políticas de retenção e testes de carga HTTP controlados.

## 11. Conclusão

O ObserveLab demonstra que monitoramento, logs e observabilidade são complementares. A identificação de uma anormalidade por métricas, a análise dos eventos registrados e o rastreamento das operações permitiram investigar incidentes controlados em uma aplicação web. Os resultados e testes evidenciam a viabilidade da proposta no escopo acadêmico.

## 12. Integrantes

- Leonardo Viana
- Rharume Neres
- Erick Douglas
- Kayo Rodrigues
- Giovanna Cardoso

**IFNMG — Campus Salinas | Bacharelado em Sistemas de Informação | WEB II | 2026**

## 13. Referências técnicas

- [OpenTelemetry — Observability primer](https://opentelemetry.io/docs/concepts/observability-primer/)
- [OpenTelemetry — Signals](https://opentelemetry.io/docs/concepts/signals/)
- [FastAPI — Documentação](https://fastapi.tiangolo.com/)
- [Python — logging](https://docs.python.org/3/library/logging.html)
- [SQLite — Documentação](https://www.sqlite.org/docs.html)
- [Chart.js — Documentação](https://www.chartjs.org/docs/latest/)
- [Pytest — Documentação](https://docs.pytest.org/)
- [Render — Deploy FastAPI](https://render.com/docs/deploy-fastapi)
