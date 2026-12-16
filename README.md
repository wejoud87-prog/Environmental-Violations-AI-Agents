# Environmental Violations Review – Multi-Agent AI System

## Project Overview
An educational prototype for committee secretaries and legal reviewers to triage synthetic environmental violation appeals. Specialized agents separate validation, evidence retrieval, analysis and review. All rules and amounts are fictional; no real legal decision is produced.

## Project Structure
- `main.py`: four agents, LangGraph orchestration and CLI
- `demo_rules.csv`: fictional reference database
- `test_project.py`: automated tests
- `requirements.txt`: dependencies
- `sample_case.json`: synthetic example

## Architecture Diagram
```mermaid
graph TD
 A[Coordinator] --> B{Valid and complete?}
 B -->|No| X[Stop]
 B -->|Yes| C[Document Analysis]
 C --> D[Compliance Agent]
 D --> E[Review Agent]
 E -->|Retry, maximum two attempts| D
 E -->|Verified| F[Pending human approval]
 E -->|Review failed| G[Manual review]
```
## Workflow and Agent Roles
1. Coordinator validates an allowlisted schema and screens for prompt injection.
2. Document Analysis retrieves synthetic reference data using pandas CSV reading.
3. Compliance compares evidence with case attributes and optionally invokes Groq for analysis.
4. Reviewer verifies evidence identifiers and flags, requests a bounded reflection retry, and constructs a structured report for human approval.

## Technologies and AI Tools
Python, LangGraph, pandas, LangChain Groq, pytest, logging. Offline mode is deterministic; use Groq mode to demonstrate LLM-based reasoning. Guardrails include strict schema validation, rejection of extra personal-data fields, basic injection detection and allowlisted final findings. Injection detection is heuristic, not comprehensive. Logs capture stage duration, tool calls and errors without case contents.

## Installation and Setup
```bash
pip install -r requirements.txt
```
Set `GROQ_API_KEY` as an environment variable for AI mode; never commit keys. The default model is `openai/gpt-oss-20b`. Optionally set `GROQ_MODEL` to another chat model available in your Groq account.

## How to Run
```bash
python main.py --case sample_case.json
python main.py --groq --case sample_case.json
pytest -q
```
Inspect `execution.log` for monitoring. Tests cover normal, invalid, incomplete, injection, extra personal fields, provider failure and reflection retry. Human approval is a required downstream status, not an implemented approval interface.

## Demonstration Results
The Colab run reported 7 passing tests and HTTP 200 OK for the Groq request using `openai/gpt-oss-20b`. The synthetic sample flagged an amount mismatch and permit verification, with status `pending_human_approval`.

## Future Improvements
Authorized legal RAG, document parsing, stronger injection defense, RBAC, real approval interface and secure audit storage. Real deployment requires legal validation and security review.

## SDAIA Academy
https://github.com/SDAIAAcademy
