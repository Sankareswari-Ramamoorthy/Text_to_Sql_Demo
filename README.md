# 🔍 Guarded Text-to-SQL TPC-H Explorer
An in-memory, high-performance RAG Text-to-SQL analytical application that queries a dynamic **TPC-H** database using **DuckDB**, orchestrated with **LangGraph** & verified safe with **SQLGlot AST** parsing before execution.

## 🛠️ Architecture & Security Pipeline
Our application guarantees safety by routing the user's request through a compiled LangGraph workflow. Even if the LLM incorrectly compiles or outputs a malicious query, the AST validation intercepts it instantly.

```mermaid
flowchart TD
    A[User Input / Query] --> B[Gemini 3.5 Flash-lite Generator]
    B --> C[Generate Raw SQL Query]
    C --> D[SQLGlot Parser / Safety Validator]
    D -->|Contains INSERT/UPDATE/DELETE/ALTER/DROP| E[❌ Security Violation Blocked]
    D -->|Contains SELECT ONLY| F[✅ Safe Query Executed in DuckDB]
    F --> G[Tabular Pandas Results Displayed]
```

## 🚀 Getting Started
1. Ensure you have installed the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Configure your Google AI Studio API Key:
   * Set your `GOOGLE_API_KEY` environment variable.
3. Run the Flask Web interface locally:
   ```bash
   python app.py
   ```
4. Access the application on `http://127.0.0.1:8501`.
