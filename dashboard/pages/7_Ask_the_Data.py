
import streamlit as st
import duckdb
import sqlglot

from sqlglot import exp
from openai import OpenAI

from utils import setup, query, DB_PATH

setup("Ask the Data")

st.caption(
    "Ask business questions in natural language. "
    "AI generates SQL and explains database results."
)

ALLOWED_TABLES = {
    "margin_by_band",
    "margin_by_city_band",
    "margin_by_hour",
    "margin_by_week",
    "data_quality_audit"
}


@st.cache_data
def get_schema():

    schema = []

    for table in sorted(ALLOWED_TABLES):

        df = query(f"DESCRIBE {table}")

        columns = ", ".join(
            df["column_name"] + " " + df["column_type"]
        )

        schema.append(f"{table}: {columns}")

    return "\n".join(schema)


def validate_sql(sql):

    statements = sqlglot.parse(
        sql, read="duckdb"
    )

    if len(statements) != 1:
        raise ValueError("Only one query is allowed.")

    tree = statements[0]

    if not isinstance(tree, exp.Select):
        raise ValueError("Only SELECT queries are allowed.")

    if tree.args.get("with_") or tree.args.get("with"):
        raise ValueError("CTEs are not supported.")

    tables = list(tree.find_all(exp.Table))

    if not tables:
        raise ValueError("A permitted table is required.")

    for table in tables:

        if (
            not isinstance(table.this, exp.Identifier)
            or table.name.lower() not in ALLOWED_TABLES
            or table.db
            or table.catalog
        ):
            raise ValueError("Table access denied.")

    forbidden = {
        "read_csv", "read_csv_auto",
        "read_parquet", "read_json",
        "read_text", "read_blob",
        "glob", "query", "query_table",
        "getenv", "current_setting"
    }

    for function in tree.find_all(exp.Func):

        name = (
            function.name
            if isinstance(function, exp.Anonymous)
            else function.sql_name()
        ).lower()

        if name in forbidden:
            raise ValueError("Function access denied.")

    return tree.limit(100).sql(dialect="duckdb")


def execute_safe(sql):

    with duckdb.connect(
        str(DB_PATH),
        read_only=True,
        config={
            "enable_external_access": "false",
            "memory_limit": "256MB",
            "threads": "2"
        }
    ) as con:

        return con.execute(sql).df()


def ask_ai(question):

    client = OpenAI(
        api_key=st.secrets["GROQ_API_KEY"],
        base_url="https://api.groq.com/openai/v1"
    )

    model = st.secrets.get(
        "GROQ_MODEL",
        "openai/gpt-oss-120b"
    )

    prompt = f"""
DATA QUALITY RULES:
- The data_quality_audit table contains cleaning statistics.
- The issue column contains exact issue descriptions.
- The rows_affected column contains the affected row count.

EXACT ISSUE VALUES:
- 'Duplicate transactions'
- 'Mixed UTC and IST timestamps'
- 'Inconsistent city names'
- 'Test transactions'
- 'Cancelled transactions'
- 'Separate negative refund transactions'
- 'Missing promo codes'

EXAMPLE:
Question: How many raw UTC rows exist?

SQL:
SELECT rows_affected AS raw_utc_rows
FROM data_quality_audit
WHERE issue = 'Mixed UTC and IST timestamps';

EXAMPLE:
Question: How many duplicate transactions were removed?

SQL:
SELECT rows_affected AS duplicates_removed
FROM data_quality_audit
WHERE issue = 'Duplicate transactions';
DATABASE VALUE RULES:
- hour_band contains exactly 'Day' and 'Night'.
- Never use '00-04', 'nighttime' or other hour_band values.
- Night orders must use WHERE hour_band = 'Night'.
- City names are Bengaluru, Mumbai, Gurugram and Hyderabad.
- Experiment groups are 'control' and 'free_delivery'.

BUSINESS METRIC RULES:
- When asked for the worst or best city margin,
  use margin_per_order unless total margin is explicitly requested.
- For worst margin, sort margin_per_order ASC.
- For best margin, sort margin_per_order DESC.
- All monetary amounts are in Indian rupees (INR).

EXAMPLE:
Question: Which city has the worst night margin?

SQL:
SELECT city, margin_per_order
FROM margin_by_city_band
WHERE hour_band = 'Night'
ORDER BY margin_per_order ASC
LIMIT 1;
You are a business data analyst for Zippto Night Owl.

Generate exactly one DuckDB SELECT query.

Available tables:
{get_schema()}

Rules:
- Use only the listed aggregate tables.
- No CTEs, external functions or file access.
- Do not invent columns.
- All financial amounts are INR.
- Night means 00:00-04:00 IST.
- Margin tables cover the eight-week launch period.
- For total margin use total contribution margin.
- For per-order margin use the corresponding
  margin_per_order field.
- Do not average city-level margin ratios to
  calculate an overall margin.
- Return SQL only, without markdown.
- If the question cannot be answered using these
  tables, return UNSUPPORTED.
"""

    response = client.chat.completions.create(
        model=model,
        temperature=0,
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": question}
        ]
    )

    raw_sql = response.choices[0].message.content.strip()

    if raw_sql == "UNSUPPORTED":

        return {
            "answer": (
                "This question cannot be answered "
                "using the available aggregate tables."
            )
        }

    sql = validate_sql(raw_sql)

    result = execute_safe(sql)

    explanation = client.chat.completions.create(
        model=model,
        temperature=0,
        messages=[
            
            {
                "role": "system",
                "content": (
                    "Explain the SQL results concisely. "
                    "Use only the supplied results. "
                    "Do not invent numbers or causal claims. "
                    "State if the result is empty or incomplete. "
                    "Answer the business question directly. "
                    "Use INR for monetary values. "
                    "Do not discuss SQL row limits unless relevant. "
                    "Avoid unnecessary technical explanations."
                )
            },
            {
                "role": "user",
                "content": (
                    f"Question: {question}\n"
                    f"SQL: {sql}\n"
                    f"Results: {result.to_json(orient='records')}"
                )
            }
        ]
    )

    return {
        "answer": explanation.choices[0].message.content,
        "sql": sql,
        "data": result
    }


st.markdown("""
**Example questions**

- Which city has the worst night margin per order?
- Compare night and day profitability.
- How many duplicate transactions were removed?
- Which launch week had the highest night margin?
""")

if "GROQ_API_KEY" not in st.secrets:
    st.warning("Configure the API key to enable AI chat.")
    st.stop()

if "messages" not in st.session_state:
    st.session_state.messages = []

if st.button("Clear conversation"):
    st.session_state.messages = []
    st.rerun()

for message in st.session_state.messages:

    with st.chat_message(message["role"]):

        st.markdown(message["content"])

        if "sql" in message:

            with st.expander("View generated SQL"):
                st.code(message["sql"], language="sql")

            st.dataframe(message["data"])

question = st.chat_input(
    "Ask a question about Zippto..."
)

if question:

    st.session_state.messages.append({
        "role": "user",
        "content": question
    })

    with st.chat_message("user"):
        st.write(question)

    with st.chat_message("assistant"):

        try:

            with st.spinner("Analysing the data..."):

                result = ask_ai(question)

            st.markdown(result["answer"])

            message = {
                "role": "assistant",
                "content": result["answer"]
            }

            if "sql" in result:

                with st.expander("View generated SQL"):
                    st.code(result["sql"], language="sql")

                st.dataframe(result["data"])

                message["sql"] = result["sql"]
                message["data"] = result["data"]

            st.session_state.messages.append(message)

        except Exception:

            st.error(
                "Unable to complete the query. "
                "Try a simpler question or check "
                "your API configuration."
            )
