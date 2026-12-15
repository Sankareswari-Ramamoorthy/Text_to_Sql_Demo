from flask import Flask, render_template_string, request
import duckdb
import pandas as pd
from google import genai
import sqlglot
from sqlglot import exp
import os

app = Flask(__name__)

# Helper to initialize DuckDB and retrieve schemas
def get_schema_and_db():
    conn = duckdb.connect(database=':memory:')
    conn.execute("INSTALL tpch; LOAD tpch; CALL dbgen(sf=0.1);")

    tables_info = conn.execute("SHOW TABLES;").fetchall()
    schemas = []
    for table_info in tables_info:
        table_name = table_info[0]
        ddl = conn.execute(f"SELECT sql FROM sqlite_master WHERE name = '{table_name}'").fetchone()
        if ddl and ddl[0]:
            schemas.append(ddl[0])
        else:
            cols_info = conn.execute(f"DESCRIBE {table_name};").fetchall()
            col_desc = ", ".join([f"{col[0]} {col[1]}" for col in cols_info])
            schemas.append(f"CREATE TABLE {table_name} ({col_desc});")

    schema_str = "\n\n".join(schemas)
    return conn, schema_str

# Dynamic safety guardrail to validate AST before DB run
def check_query_safety(sql_text: str) -> bool:
    try:
        parsed_expressions = sqlglot.parse(sql_text, read="duckdb")
        for expression in parsed_expressions:
            if not expression:
                continue
            if not isinstance(expression, exp.Select):
                return False
            for node in expression.walk():
                if isinstance(node, (exp.Drop, exp.Delete, exp.Update, exp.Insert, exp.Alter, exp.Create)):
                    return False
        return True
    except Exception:
        return False

# Bootstrap Flask state
db_conn, schema_context = get_schema_and_db()

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>RAG Text-to-SQL TPC-H Explorer</title>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css">
</head>
<body class="bg-light">
    <div class="container py-5">
        <h2 class="mb-4">🔍 RAG Text-to-SQL TPC-H Explorer (DuckDB & Flask)</h2>
        <p class="text-muted">Enter your credentials and query the real-world TPC-H DuckDB dataset safely.</p>

        {% if error %}
        <div class="alert alert-danger">{{ error }}</div>
        {% endif %}

        <form method="POST" class="card p-4 shadow-sm mb-4">
            <div class="mb-3">
                <label class="form-label fw-bold">🔑 Google Gemini API Key</label>
                <input type="password" name="api_key" class="form-control" value="{{ api_key }}" placeholder="Enter your API Key" required>
            </div>
            <div class="mb-3">
                <label class="form-label fw-bold">💬 Ask a question about the database</label>
                <input type="text" name="user_query" class="form-control" value="{{ user_query }}" placeholder="e.g., Show top 5 customers with highest account balance." required>
            </div>
            <button type="submit" class="btn btn-primary w-100">Generate and Run Query</button>
        </form>

        {% if generated_sql %}
        <div class="card p-4 shadow-sm mb-4">
            <h4 class="text-primary">Generated SQL</h4>
            <pre class="bg-dark text-white p-3 rounded"><code>{{ generated_sql }}</code></pre>
        </div>
        {% endif %}

        {% if tables %}
        <div class="card p-4 shadow-sm mb-4" style="overflow-x: auto;">
            <h4 class="text-success">Execution Results</h4>
            {{ tables|safe }}
        </div>
        {% endif %}

        <div class="card p-4 shadow-sm">
            <h5 class="text-secondary">🗃️ View TPC-H Database Schema DDL</h5>
            <pre class="bg-secondary text-white p-3 rounded" style="font-size: 0.85rem;"><code>{{ schema }}</code></pre>
        </div>
    </div>
</body>
</html>
"""

@app.route("/", methods=["GET", "POST"])
def home():
    api_key = ""
    user_query = ""
    generated_sql = ""
    tables = ""
    error = ""

    if request.method == "POST":
        api_key = request.form.get("api_key", "")
        user_query = request.form.get("user_query", "")

        try:
            client = genai.Client(api_key=api_key)
            prompt = f"""You are an expert SQL assistant.
Given the following DuckDB database schema, write a valid SQL query to answer the user's question.
Return ONLY the raw SQL code block. Do not include markdown block formatting, explanation or extra characters.

Schema:
{schema_context}

Question: {user_query}
SQL Query:"""

            response = client.models.generate_content(
                model='gemini-3.5-flash-lite',
                contents=prompt
            )
            generated_sql = response.text.replace('```sql', '').replace('```', '').strip()

            # Apply Security Guardrail AST validation check
            if check_query_safety(generated_sql):
                # Execute Query against our in-memory DuckDB connection
                df = db_conn.execute(generated_sql).df()
                tables = df.to_html(classes="table table-striped table-hover", index=False)
            else:
                error = "Security Exception Blocked: Non-SELECT or destructive statement detected! Action aborted."
                
        except Exception as e:
            error = f"An error occurred: {e}"

    return render_template_string(
        HTML_TEMPLATE,
        schema=schema_context,
        api_key=api_key,
        user_query=user_query,
        generated_sql=generated_sql,
        tables=tables,
        error=error
    )

if __name__ == "__main__":
    app.run(port=8501, host="0.0.0.0")
