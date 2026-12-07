# Student AI Assistant

A local AI-powered academic assistant that combines **Llama 3.2 3B, Model Context Protocol (MCP), Retrieval-Augmented Generation (RAG), Streamlit and SQLite**. Students can manage academic records through natural language, track their progress on a live dashboard, and study from their own PDF notes using document-grounded summaries and question answering.

The project uses a hybrid agent architecture to balance LLM flexibility with deterministic validation, reliable database operations and efficient request handling. No paid external LLM API is required.

## Features

- **Academic AI Chat:** General educational assistance and personalised academic queries, with model-based MCP tool selection and validated Python routing.
- **Academic records:** Student profiles, semester grades, credit-weighted CGPA and SGPA, assessment marks and marks percentages.
- **Attendance:** Record attendance, view subject-wise percentages and estimate classes needed to reach an attendance target.
- **Assignments and study planning:** Manage assignments, deadlines, completion status, text notes and study sessions.
- **Live dashboard:** View grades, marks, attendance, assignments, study materials, subjects and timetable records from the shared database.
- **PDF study library:** Upload, store, select and download PDF notes from the dashboard or AI Chat. Identical uploads are detected automatically.
- **PDF RAG:** Generate summaries and answer questions using retrieved excerpts, with selectable page ranges and visible source passages.
- **Custom guardrails:** Validate tool arguments, ground academic responses in retrieved records, request confirmation for supported academic writes and verify saved records.
- **Execution transparency:** Inspect MCP calls and their results in the main agent, and source excerpts in PDF mode.

## Architecture

```mermaid
flowchart TD
    U[Student] --> UI[Streamlit interface]
    UI --> A[Academic AI Chat]
    UI --> P[PDF study library and chat]
    UI --> D[Live dashboard]
    A --> R[Student agent and intent router]
    R -->|General question| L[Ollama / Llama 3.2 3B]
    L -->|General answer| A
    R -->|Model-assisted selection or explicit route| V[Tool and argument validation]
    V -->|Read| C[MCP client]
    V -->|Write| H[User confirmation]
    H --> C
    C <-->|STDIO| S[FastMCP server]
    S <--> B[Backend services]
    B <--> DB[(SQLite database)]
    C --> G[Grounded answer / write verification]
    G --> A
    P -->|Upload| E[pypdf extraction and validation]
    E --> DB
    P -->|Question or summary| Q[PDF agent]
    Q --> C
    S <--> F[PDF retrieval service]
    F <--> DB
    C -->|Retrieved excerpts| Q
    Q --> PL[Llama 3.2 3B with document context]
    PL -->|Answer and source references| P
    DB -->|Read-only snapshot| D
```

### Academic query workflow

1. The user submits a question through AI Chat.
2. The agent recognises the request and chooses a general LLM response, a validated deterministic route or model-assisted tool selection.
3. For academic operations, the MCP client discovers tool schemas and executes permitted tools on the FastMCP server. Arguments are validated and supported write operations require confirmation.
4. Backend services retrieve or modify SQLite records. Responses use actual tool results, with read-back verification for supported writes.
5. The live dashboard reads the same database on rerun, without requiring an LLM call.

### PDF RAG workflow

1. Upload a text-based PDF through the dashboard or AI Chat. `pypdf` extracts text while preserving physical PDF page numbers.
2. The original PDF, metadata and page text are stored in SQLite. SHA-256 hashing identifies duplicate uploads for the active student.
3. Select a saved PDF, a page range and either **Summary** or **Ask a question**.
4. The PDF agent calls the read-only `retrieve_pdf_notes` MCP tool. Question answering ranks overlapping text chunks by keyword relevance; summarisation uses the available text within a bounded context budget.
5. Retrieved excerpts and the request are passed to Llama 3.2 3B. The model is instructed to answer using document evidence and cite physical page numbers. Actual retrieved passages are displayed separately for inspection.

This is a lightweight, keyword-based RAG implementation. It does not require an embedding model or vector database. Large-document summaries are explicitly labelled as partial when only sampled excerpts fit the context budget.

## MCP Tools

The upgraded server registers **27 MCP tools** across the following categories:

| Category | Tools |
| --- | --- |
| Student and subject management (5) | `create_student`, `create_subject`, `get_student_profile`, `list_subjects`, `set_academic_profile` |
| Attendance (3) | `check_attendance`, `mark_attendance`, `required_attendance` |
| Assignments (4) | `create_assignment`, `list_upcoming_assignments`, `list_assignments`, `update_assignment_status` |
| Grades and marks (5) | `record_marks`, `view_marks`, `calculate_average_percentage`, `get_semester_grades`, `get_academic_gpa` |
| Grade updates (1) | `upsert_semester_grade` |
| Study notes and sessions (5) | `save_note`, `find_notes`, `schedule_study_session`, `get_study_schedule_tool`, `update_study_session` |
| Timetable (1) | `get_timetable` |
| Write verification (1) | `get_saved_record` |
| PDF library and retrieval (2) | `list_pdf_notes`, `retrieve_pdf_notes` |

Not every registered tool is exposed to the model for arbitrary execution. The agent applies tool restrictions and validation. PDF uploads are explicitly initiated through the interface, while document retrieval uses MCP.

## Technology Stack

| Technology | Purpose |
| --- | --- |
| Python | Application and backend logic |
| Llama 3.2 3B | Main academic agent and PDF response generation |
| Ollama | Local LLM inference |
| MCP / FastMCP | Standardised tool discovery and execution |
| Streamlit | AI Chat and interactive dashboard |
| SQLite | Academic records, PDF files and extracted text |
| pypdf | PDF text extraction |
| JSON Schema / regular expressions | Argument validation and deterministic routing |
| Pytest / Python test scripts | Automated and integration testing |

The main agent defaults to `llama3.2:3b`. The retained legacy chat uses `llama3.2:1b`. The models are pretrained; no model weight fine-tuning was performed for this project.

## Getting Started

### Prerequisites

- Python 3.12 recommended (the PDF tests have also passed in a Python 3.14 Codespace).
- Git and [Ollama](https://ollama.com/download).
- Sufficient RAM and disk space for local model inference and downloads.

### 1. Clone the repository

```bash
git clone https://github.com/Heena-Sabharwal/Student-AI-Assistant.git
cd Student-AI-Assistant
```

If you open the repository directly in GitHub Codespaces, it is already cloned.

### 2. Create a virtual environment and install dependencies

Linux / macOS / GitHub Codespaces:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 3. Install and start Ollama

Install Ollama for your operating system. In a fresh Linux Codespace, use the official installer:

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

In **Terminal 1**, start the Ollama server if it is not already running:

```bash
ollama serve
```

Keep that terminal running. In **Terminal 2**, download the models:

```bash
ollama pull llama3.2:3b
ollama pull llama3.2:1b
ollama list
```

The 1B model is needed only if you use the legacy chat. Model downloads are normally a one-time setup per environment.

### 4. Launch the complete project

In Terminal 2, ensure you are in the project root and the virtual environment is active:

```bash
source .venv/bin/activate
python launch_demo.py
```

On Windows, use the PowerShell activation command in Step 2 instead.

`launch_demo.py` is the recommended demo entry point. It prepares the synthetic student database as needed, configures the active demo student and launches the existing Streamlit application. Private student databases are not distributed with the repository.

Open `http://localhost:8501` on your local machine. In GitHub Codespaces, open port **8501** from the **Ports** tab and keep its visibility private.

`app.py` remains the main Streamlit application. Direct startup with `python -m streamlit run app.py` is intended for an environment where the database path and active student ID are already configured. The demo launcher avoids that manual configuration.

## Using the Application

### Academic AI Chat

Open **AI Chat**, select **MCP Agent** and choose **Academic assistant** mode. Example requests:

| Request | Expected operation |
| --- | --- |
| What is my current semester? | Read the student profile |
| What is my CGPA? | Calculate GPA from recorded grades |
| What is my semester 7 SGPA? | Retrieve semester GPA |
| What is my attendance in Artificial Intelligence? | Retrieve subject-wise attendance |
| Explain binary search in simple words. | General LLM response |
| Show all my assignments. | Retrieve assignment records |
| Create an assignment titled RAG Project due on 2027-12-20. | Propose a write for confirmation |
| Record marks 85 out of 100 in Generative AI for semester 7. | Propose an assessment record for confirmation |

The initial synthetic dataset contains semester 7, CGPA 8.91, semester 7 SGPA 9.00 and AI attendance of 80%. These values can change when the demo records are updated.

### Live Dashboard and PDF Notes

Open **Dashboard → Live records** to view academic records. Open **Study workspace** to upload a PDF under **PDF study notes**. Alternatively, open **AI Chat → MCP Agent → PDF notes**.

Select a saved document, choose the page range, select **Summary** or **Ask a question**, and click **Generate answer with LLaMA**. For example, ask “Explain the main concept discussed in these notes” or a specific question from the selected document. For summaries, use the Summary task directly.

The shared library supports PDF files up to **10 MB and 150 pages**, subject to the extracted-text limit. Text-only notes and PDF notes are separate features. Retrieved source excerpts are available below the generated answer.

## Reliability and Guardrails

- **Intent routing and tool restrictions:** Academic and general requests follow appropriate paths, and tool execution is limited to allowed operations.
- **Argument validation:** JSON Schema and application logic validate tool parameters and bind the active student ID.
- **Grounded academic answers:** Distinguish missing records from real zero values, and numerical marks percentages from CGPA/SGPA.
- **Human-in-the-loop confirmation:** Supported academic writes in the main agent require explicit confirmation, followed by read-back checks where supported.
- **PDF validation:** File size, page count, extracted-text limits, duplicate detection and student-scoped storage.
- **Document grounding and isolation:** PDF text is treated as untrusted data; document generation has no academic write tools. Evidence is bounded and missing passages are reported rather than silently substituted.

These are custom application-level safeguards, not a dedicated external guardrails framework or a complete security boundary.

## Project Structure

Selected core files (development utilities and individual tests omitted for clarity):

```text
Student-AI-Assistant/
├── app.py                    # Main Streamlit application
├── launch_demo.py            # Demo startup and configuration
├── create_demo_db.py         # Synthetic academic dataset
├── student_agent.py          # Hybrid agent and tool orchestration
├── agent_chat_ui.py          # AI Chat and write confirmations
├── intent_routing.py         # Intent classification
├── academic_guardrails.py    # Data-grounded academic responses
├── fast_requests.py          # Optimised request routes
├── write_requests.py         # Write argument extraction
├── write_verification.py     # Saved-record verification
├── mcp_client.py             # MCP communication
├── dashboard_data.py         # Read-only academic data snapshots
├── dashboard_ui.py           # Live dashboard
├── pdf_agent.py              # Document-grounded generation
├── pdf_ui.py                 # Shared PDF library interface
├── src/
│   ├── server.py             # MCP tool registration
│   ├── database.py           # SQLite configuration and schema
│   ├── services.py           # Academic operations
│   ├── study_services.py     # Study sessions
│   ├── write_services.py     # Academic record updates
│   └── pdf_library.py        # PDF storage and keyword retrieval
├── check_mcp.py              # Tool discovery check
├── test_pdf_library.py        # PDF and MCP integration checks
├── tests/                    # Additional automated tests
├── requirements.txt
├── .gitignore
└── README.md
```

## Testing

With the virtual environment active, run these checks from the project root:

```bash
python check_mcp.py
python test_pdf_library.py
python test_pdf_library.py --mcp
```

`check_mcp.py` should list 27 tools, including `list_pdf_notes` and `retrieve_pdf_notes`. The PDF tests cover uploads, persistence, duplicate detection, download, student scoping, page retrieval, invalid files and document prompt safeguards. The `--mcp` option also checks live MCP retrieval.

Additional academic, agent and dashboard regression scripts are retained in the repository. Use synthetic or temporary databases when testing. Automated PDF tests and live MCP retrieval have passed in Codespaces; live Ollama answer quality and full end-to-end UI behaviour require separate manual verification.

## Limitations

- This is a local, single-user prototype. Authentication and production-grade per-student authorisation are not implemented; use synthetic data and avoid exposing the application publicly.
- GPA is calculated from recorded grades, not an official university transcript. Marks percentage is a separate metric.
- PDF retrieval is keyword-based rather than semantic. Scanned PDFs require prior OCR; images and diagrams are not interpreted by the text-only model. Encrypted PDFs are not supported.
- Long PDFs may receive partial summaries. Narrow the selected page range for more complete coverage.
- PDF questions are answered independently from retrieved context, not through persistent multi-turn document memory. The model may still generate incorrect or unsupported statements; inspect the source passages.
- CPU-only inference can be slow. The legacy interface may not share all safeguards of the upgraded MCP agent.

## Future Scope

- Semantic and hybrid retrieval using embeddings and a vector index.
- OCR, multimodal document understanding and cross-document search.
- Multi-turn PDF conversations and improved long-document summarisation.
- Authentication, per-user access control and stronger prompt-injection defenses.
- Faster model inference, external academic integrations and optional task-specific model fine-tuning.

## Project Attribution

This repository extends the original [Student MCP Server](https://github.com/purvasoni691-web/Student_mcp_server) team project. The upgraded implementation adds expanded MCP tools, model-assisted tool selection, deterministic routing, academic guardrails, confirmed and verified database operations, a live dashboard, persistent PDF notes and retrieval-augmented generation.
