# Student AI Assistant

A local LLM-powered academic assistant built with **Llama 3.2 3B, Model Context Protocol (MCP), Streamlit and SQLite**. It combines conversational academic assistance with persistent student-record management and a live dashboard.

## Features

- **AI chatbot:** Answers educational questions and retrieves personalised academic records using a hybrid agent with native LLM tool calling and deterministic routing.
- **Academic management:** View and update academic year, semester and letter grades; calculate credit-weighted CGPA and SGPA; record numerical assessment marks separately.
- **Attendance:** Record attendance, resolve subject names to IDs, calculate percentages and estimate classes needed to reach a target.
- **Assignments:** Create assignments, view deadlines and update completion status.
- **Study workspace:** Save and search notes, schedule study sessions and update session status.
- **Verified database writes:** Validate arguments, request user confirmation and check saved records through MCP in the main agent.
- **Live dashboard:** Display grades, marks, attendance, assignments, study sessions, notes, subjects and timetable records from the shared database.
- **Execution transparency:** Inspect MCP tool calls, arguments, results and selection routes.

## Architecture

```mermaid
flowchart TD
    U[Student] --> UI[Streamlit AI Chat]
    UI --> A[Student Agent and Intent Router]
    A -->|General question| L[Ollama - Llama 3.2 3B]
    L -->|General answer| UI
    A -->|Model-assisted academic request| M[LLM Tool Selection]
    M --> V[Argument Validation]
    A -->|Supported explicit request| V
    V -->|Writes require confirmation| C[MCP Client]
    C <-->|STDIO| S[FastMCP Server]
    S <--> B[Academic Services]
    B <--> DB[(SQLite)]
    C --> G[Grounded Response / Write Verification]
    G --> UI
    DB --> D[Read-only Live Dashboard]
```

The server exposes **25 MCP tools** for academic retrieval, management and record verification. The agent discovers tool schemas dynamically. Llama handles general questions and model-assisted tool selection; supported structured requests use validated Python routes to reduce inference overhead. Academic answers are grounded in tool results. The dashboard independently reads the same SQLite database.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.12 | Application and backend |
| Llama 3.2 3B / Ollama | Local language inference and tool selection |
| MCP / FastMCP | Standardised tool discovery and execution |
| Streamlit | Chat interface and live dashboard |
| SQLite | Persistent academic records |
| JSON Schema / regex | Argument validation and deterministic routing |
| Pytest / Python test scripts | Testing |

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/Heena-Sabharwal/Student-AI-Assistant.git
cd Student-AI-Assistant
```

### 2. Create a Python environment and install dependencies

Linux / macOS / GitHub Codespaces:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Use Python 3.12. Install [Ollama](https://ollama.com/download) for your operating system, then start `ollama serve` in a separate terminal if the service is not already running. Download the model:

```bash
ollama pull llama3.2:3b
```

### 3. Initialise synthetic demonstration data

Private academic databases are not included. On a fresh clone, run:

```bash
python create_demo_db.py
```

This creates `demo_phase42.db` and prints the demo student ID (normally `1`). It does not overwrite an existing database. Set `ACTIVE_STUDENT_ID` in `app.py` to the printed ID (the current source defaults to `18`). Configure the database path in the terminal used to launch the app:

```bash
export STUDENT_AI_DB_PATH="$PWD/demo_phase42.db"
```

PowerShell equivalent:

```powershell
$env:STUDENT_AI_DB_PATH = "$PWD/demo_phase42.db"
```

### 4. Launch the application

```bash
python -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```

Open `http://localhost:8501` locally, or forward port `8501` privately in Codespaces. Select **MCP Agent** in AI Chat and **Live records** in Dashboard. The MCP client launches the server automatically. The legacy chat defaults to the older 1B model and is retained for compatibility; use MCP Agent for the current 3B workflow.

## Example Queries

| Query | Operation |
|---|---|
| Explain binary search in simple words. | General LLM response |
| What is my CGPA? | Retrieve calculated cumulative GPA |
| What is my SGPA for semester 7? | Retrieve semester-specific GPA |
| What is my attendance in Artificial Intelligence? | Resolve subject and retrieve attendance |
| Create an assignment titled NLP Project due on 2027-12-15. | Confirm and save an assignment |
| Record marks 85 out of 100 in Generative AI for semester 7 | Confirm and save assessment marks |
| Show all my assignments. | Retrieve assignment records |

After confirming a write, open the relevant dashboard tab to see the saved data. Use synthetic records for testing.

## Project Structure

```text
Student-AI-Assistant/
├── app.py                    # Streamlit entry point
├── agent_chat_ui.py          # Chat and write confirmation
├── student_agent.py          # LLM and MCP orchestration
├── intent_routing.py         # Request classification
├── academic_guardrails.py    # Grounded academic responses
├── fast_requests.py          # Optimised request handling
├── write_requests.py         # Write argument extraction
├── write_verification.py     # Post-write checks
├── mcp_client.py             # MCP STDIO communication
├── dashboard_data.py         # Read-only database snapshots
├── dashboard_ui.py           # Live dashboard
├── src/
│   ├── server.py             # MCP tool registry
│   ├── database.py           # SQLite schema and connections
│   ├── services.py           # Academic business logic
│   ├── study_services.py     # Study session operations
│   └── write_services.py     # Profile, grade and record updates
├── create_demo_db.py         # Synthetic dataset generator
└── requirements.txt
```

## Testing

Run from the project root with the virtual environment active:

```bash
python check_mcp.py
python backend_smoke_test.py --mcp
python test_phase42.py
python test_phase43.py --mcp
python test_dashboard.py
```

These checks cover tool discovery, agent regression cases, database operations and dashboard synchronisation. Use temporary or synthetic databases when testing. Full live acceptance testing is separate from automated tests.

## Limitations and Future Scope

- Designed as a local, single-user prototype; authentication and per-student authorisation are not implemented.
- GPA is calculated from recorded grades and may differ from official institutional results. Numerical marks percentage is a separate metric.
- CPU-only model inference can be slow. Some operations require explicit command formats, and model outputs can still be incorrect.
- Conversation memory is session-based. Advanced timetable editing and file handling remain limited or in legacy mode.
- Future work includes stronger natural-language handling, authentication, external academic integrations, performance improvements and optional model fine-tuning. The current model has not been fine-tuned for this project.

## Project Attribution

This repository extends the original [Student MCP Server](https://github.com/purvasoni691-web/Student_mcp_server) team project. Major improvements include an expanded MCP tool registry, native LLM tool selection, academic guardrails, confirmed and verified database writes, optimised request handling and a synchronised live dashboard.
