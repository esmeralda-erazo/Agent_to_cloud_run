"""
sql_generator.py
----------------
Converts a natural-language question into a BigQuery SQL query by calling
an OpenAI-compatible LLM API.
"""

import logging
import re

from openai import OpenAI

from app.config import get_settings
from app.prompts import SQL_SYSTEM_PROMPT, sql_user_message

logger = logging.getLogger(__name__)


def _build_system_prompt() -> str:
    """Inject runtime config values (e.g. max rows) into the system prompt."""
    settings = get_settings()
    return SQL_SYSTEM_PROMPT.replace(
        "{max_rows}", str(settings.max_result_rows)
    )


def _fix_join_without_on(sql: str) -> str:
    """
    Safety net: fix the common Gemini mistake of writing
        INNER JOIN table alias
        WHERE condition
    instead of
        INNER JOIN table alias
        ON condition

    Only replaces WHERE with ON when it immediately follows a JOIN line
    and there is no ON/USING clause already present for that JOIN.
    """
    lines = sql.splitlines()
    result = []
    prev_is_join = False
    for line in lines:
        stripped = line.strip().upper()
        if prev_is_join and stripped.startswith("WHERE "):
            # Gemini used WHERE instead of ON for the join condition
            line = line.replace("WHERE ", "ON ", 1).replace(
                "where ", "ON ", 1
            )
            logger.warning(
                "Auto-fixed: replaced WHERE with ON after JOIN"
            )
            prev_is_join = False
        elif re.search(
            r"\bJOIN\b", stripped
        ) and not re.search(r"\bON\b|\bUSING\b", stripped):
            prev_is_join = True
        else:
            prev_is_join = False
        result.append(line)
    return "\n".join(result)


def _strip_markdown_fences(text: str) -> str:
    """
    Remove markdown code fences that some models add despite instructions.

    Handles all common variations:
      ```sql\\nSELECT ...\\n```
      ```\\nSELECT ...\\n```
      ` ```sql SELECT ... ``` `  (with leading/trailing spaces)
      Plain SQL with no fences at all
    """
    lines = text.strip().splitlines()

    # Drop opening fence line (```sql  or  ```)
    if lines and re.match(r"^\s*```", lines[0]):
        lines = lines[1:]

    # Drop closing fence line
    if lines and re.match(r"^\s*```", lines[-1]):
        lines = lines[:-1]

    cleaned = "\n".join(lines).strip()

    # Last-resort: if a stray leading backtick remains, remove it
    cleaned = re.sub(r"^`+", "", cleaned).strip()

    return cleaned


def generate_sql(question: str) -> str:
    """
    Use the LLM to translate *question* into a BigQuery SQL query.

    Parameters
    ----------
    question:
        The user's natural-language question.

    Returns
    -------
    str
        A BigQuery Standard SQL query string.

    Raises
    ------
    ValueError
        If the question is empty.
    RuntimeError
        If the LLM call fails or returns an empty response.
    """
    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    settings = get_settings()

    client = OpenAI(
        api_key=settings.GEMINI_API_KEY,
        base_url=settings.openai_base_url,
    )

    system_prompt = _build_system_prompt()
    user_message = sql_user_message(question)

    logger.info("Generating SQL for question: %s", question)

    try:
        response = client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            temperature=0,        # deterministic – we want exact SQL
            max_tokens=1024,
        )
    except Exception as exc:
        logger.error("LLM call failed during SQL generation: %s", exc)
        raise RuntimeError(f"SQL generation LLM call failed: {exc}") from exc

    raw = response.choices[0].message.content or ""
    logger.warning("Raw LLM response:\n%s", raw)
    sql = _strip_markdown_fences(raw)
    sql = _fix_join_without_on(sql)

    logger.warning("Cleaned SQL sent to BigQuery:\n%s", sql)

    if not sql:
        raise RuntimeError("LLM returned an empty SQL query.")

    return sql
