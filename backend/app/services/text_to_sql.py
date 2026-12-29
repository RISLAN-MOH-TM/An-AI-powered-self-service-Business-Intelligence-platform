import json
from typing import Any, Optional

from app.services.llm import LLMGenerationResult, LLMProvider, get_llm_provider
from app.services.sql_security import APPROVED_TABLE_NAME


def build_text_to_sql_prompt(
    question: str,
    columns: list[dict[str, Any]],
    business_context: str = "",
    extra_tables_schema: Optional[dict[str, list[str]]] = None,
) -> str:
    schema_lines = []
    for col in columns:
        col_type = (col.get("confirmed_type") or col.get("inferred_type") or "text").upper()
        role = col.get("semantic_role") or "other"
        desc = col.get("description") or ""
        samples = (col.get("profile_json") or {}).get("sample_values") or []
        sample_str = f"; examples: {', '.join(str(s) for s in samples[:3])}" if samples else ""
        schema_lines.append(
            f"- {col['column_name']}: {col_type}; role: {role}; meaning: {desc}{sample_str}"
        )

    schema_block = "\n".join(schema_lines)
    extra_block = ""
    allowed_tables_rule = f"Query ONLY the table `{APPROVED_TABLE_NAME}`."
    if extra_tables_schema:
        lines = [f"- `{tname}`: {', '.join(cols)}" for tname, cols in extra_tables_schema.items()]
        extra_block = (
            "\nAll workbook sheets (query ANY sheet directly or JOIN multiple sheets together in ONE SQL query):\n"
            + "\n".join(lines)
            + "\n"
        )
        allowed_tables_rule = (
            "Query ANY of these workbook sheet tables (or JOIN them together using matching ID columns whenever needed): "
            + ", ".join(f"`{t}`" for t in extra_tables_schema.keys())
            + f", or `{APPROVED_TABLE_NAME}` (alias for the active sheet)."
        )
    context_block = f"\nAdditional business definitions:\n{business_context.strip()}\n" if business_context.strip() else ""

    return f"""You generate analytical SQL for a self-service Business Intelligence platform.

Return ONLY a valid JSON object with these exact keys:
{{
  "sql": "one DuckDB SELECT query, or null if the question cannot be answered",
  "explanation": "one concise sentence explaining what the query calculates",
  "clarification_needed": "null, or a helpful question if the request is ambiguous or missing columns"
}}

Strict rules:
- Use DuckDB SQL dialect.
- {allowed_tables_rule}
- Use ONLY the columns listed in the confirmed schema below. Do NOT invent column names or tables.
- Produce exactly ONE read-only SELECT statement (CTEs with WITH are allowed).
- NEVER use INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, ATTACH, COPY, INSTALL, LOAD, PRAGMA, file/URL readers, or system catalogs.
- Quote table or column names with double quotes if they contain spaces or special characters.
- If the user's question cannot be answered from the schema, set "sql" to null and explain in "clarification_needed".

Active table:
{APPROVED_TABLE_NAME}

Active sheet schema:
{schema_block}
{extra_block}{context_block}
User question:
{question.strip()}
"""


def parse_llm_sql_response(result: LLMGenerationResult) -> LLMGenerationResult:
    """Safely extract sql, explanation, and clarification_needed from untrusted model output."""
    text = (result.raw_text or "").strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            sql_val = parsed.get("sql")
            clar = parsed.get("clarification_needed")
            if isinstance(clar, str) and clar.strip().lower() in {"", "null", "none"}:
                clar = None
            return LLMGenerationResult(
                raw_text=result.raw_text,
                provider=result.provider,
                model=result.model,
                sql=str(sql_val).strip() if isinstance(sql_val, str) and sql_val.strip() else None,
                explanation=str(parsed.get("explanation") or "").strip(),
                clarification_needed=str(clar).strip() if clar else None,
                tokens_used=result.tokens_used,
            )
    except json.JSONDecodeError:
        pass

    # Fallback: treat raw text as candidate SQL so SQLGlot validator still decides safety
    return LLMGenerationResult(
        raw_text=result.raw_text,
        provider=result.provider,
        model=result.model,
        sql=text if text else None,
        explanation="",
        clarification_needed=None,
        tokens_used=result.tokens_used,
    )


def generate_candidate_sql(
    question: str,
    columns: list[dict[str, Any]],
    business_context: str = "",
    provider_name: Optional[str] = None,
    model_name: Optional[str] = None,
    provider_instance: Optional[LLMProvider] = None,
    extra_tables_schema: Optional[dict[str, list[str]]] = None,
) -> LLMGenerationResult:
    provider = provider_instance or get_llm_provider(provider_name)
    prompt = build_text_to_sql_prompt(
        question,
        columns,
        business_context,
        extra_tables_schema=extra_tables_schema,
    )
    raw_result = provider.generate(prompt, model=model_name)
    return parse_llm_sql_response(raw_result)


def _schema_fallback_questions(columns: list[dict[str, Any]], limit: int = 5) -> list[str]:
    """Generate realistic, dataset-specific questions purely from actual columns when an LLM is unavailable."""
    numeric_cols = [
        c["column_name"]
        for c in columns
        if (c.get("confirmed_type") or c.get("inferred_type")) in {"integer", "float"}
        and c.get("semantic_role") != "identifier"
    ]
    cat_cols = [
        c["column_name"]
        for c in columns
        if (c.get("confirmed_type") or c.get("inferred_type")) in {"categorical", "text", "boolean"}
        and c.get("semantic_role") != "identifier"
    ]
    date_cols = [
        c["column_name"]
        for c in columns
        if (c.get("confirmed_type") or c.get("inferred_type")) in {"date", "datetime"}
        or c.get("semantic_role") == "date"
    ]

    questions: list[str] = []
    if cat_cols and numeric_cols:
        questions.append(f"Which {cat_cols[0]} has the highest total {numeric_cols[0]}?")
        questions.append(f"Show the average {numeric_cols[0]} broken down by {cat_cols[0]}.")
    if date_cols and numeric_cols:
        questions.append(f"Show the {numeric_cols[0]} trend over {date_cols[0]}.")
    if len(cat_cols) > 1 and numeric_cols:
        questions.append(f"Compare total {numeric_cols[0]} across each {cat_cols[1]}.")
    if numeric_cols:
        questions.append(f"Show the top 5 rows with the highest {numeric_cols[0]}.")
    if len(numeric_cols) > 1:
        questions.append(f"What is the total and average {numeric_cols[1]}?")
    if cat_cols:
        questions.append(f"How many records exist for each {cat_cols[0]}?")
    if not questions and columns:
        first_col = columns[0]["column_name"]
        questions.append(f"How many records are in this dataset?")
        questions.append(f"Show 10 sample rows ordered by {first_col}.")

    # Deduplicate while preserving order
    seen: set[str] = set()
    unique: list[str] = []
    for q in questions:
        if q not in seen:
            seen.add(q)
            unique.append(q)
    return unique[:limit]


def suggest_questions_for_dataset(
    columns: list[dict[str, Any]],
    dataset_name: str = "dataset",
    provider_name: Optional[str] = None,
    model_name: Optional[str] = None,
    provider_instance: Optional[LLMProvider] = None,
    limit: int = 5,
    extra_tables_schema: Optional[dict[str, list[str]]] = None,
) -> dict[str, Any]:
    """Use the active LLM to generate answerable business questions tailored to the uploaded dataset schema.

    When multiple Excel sheets are present, suggests questions spanning ALL sheets (including JOINs).
    Falls back gracefully to schema-derived questions when the LLM is unreachable.
    """
    schema_lines = []
    for col in columns:
        col_type = (col.get("confirmed_type") or col.get("inferred_type") or "text").upper()
        role = col.get("semantic_role") or "other"
        samples = (col.get("profile_json") or {}).get("sample_values") or []
        sample_str = f" (examples: {', '.join(str(s) for s in samples[:3])})" if samples else ""
        schema_lines.append(f"- {col['column_name']}: {col_type}, role={role}{sample_str}")

    multi_sheet_block = ""
    if extra_tables_schema and len(extra_tables_schema) > 1:
        sheet_lines = [f"- Sheet `{name}`: {', '.join(cols)}" for name, cols in extra_tables_schema.items()]
        multi_sheet_block = (
            "\nAll sheets in this workbook (ALL are queried together automatically — include cross-sheet questions that JOIN sheets):\n"
            + "\n".join(sheet_lines)
            + "\n"
        )

    prompt = f"""You are a helpful Business Intelligence analyst.
Look at the uploaded dataset schema below and suggest {limit} short, practical, answerable English questions a non-technical user should ask about THIS specific dataset.

Return ONLY a valid JSON object in this exact format:
{{
  "questions": [
    "Question 1?",
    "Question 2?",
    "Question 3?",
    "Question 4?",
    "Question 5?"
  ]
}}

Rules:
- Use ONLY concepts that exist in the listed columns/sheets. Do NOT mention columns that are not listed.
- If multiple sheets are listed, include questions covering different sheets AND at least 2 cross-sheet questions.
- Vary the question types (ranking, totals/averages, breakdown, and time trend if a date column exists).
- Keep each question concise (under 14 words).

Dataset name: {dataset_name}
Active sheet schema:
{chr(10).join(schema_lines)}
{multi_sheet_block}"""

    try:
        provider = provider_instance or get_llm_provider(provider_name)
        res = provider.generate(prompt, model=model_name)
        text = (res.raw_text or "").strip()
        if text.startswith("```"):
            lines = text.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            text = "\n".join(lines).strip()
        parsed = json.loads(text)
        raw_qs = parsed.get("questions") if isinstance(parsed, dict) else None
        if isinstance(raw_qs, list):
            cleaned = [str(q).strip() for q in raw_qs if isinstance(q, str) and len(str(q).strip()) >= 8]
            if cleaned:
                return {
                    "questions": cleaned[:limit],
                    "source": "llm",
                    "provider": res.provider,
                    "model": res.model,
                    "note": "Generated by AI from your dataset's actual columns.",
                }
    except Exception:
        pass

    active_provider = (provider_name or "").strip().lower()
    if not active_provider:
        try:
            from app.core.config import get_settings

            active_provider = (get_settings().LLM_PROVIDER or "").strip().lower()
        except Exception:
            active_provider = ""
    if active_provider == "ollama":
        hint = "ensure Ollama is running locally"
    elif active_provider:
        hint = f"verify {active_provider.title()} API availability and configuration"
    else:
        hint = "verify your configured AI provider"

    return {
        "questions": _schema_fallback_questions(columns, limit=limit),
        "source": "schema_fallback",
        "provider": active_provider,
        "model": model_name or "",
        "note": f"Built from your dataset's real columns ({hint} for AI-written ideas).",
    }
