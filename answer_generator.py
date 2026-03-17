"""
answer_generator.py
-------------------
Takes the original question, the generated SQL, and the query result,
then asks the LLM to produce a human-readable explanation.
"""

import json
import logging
from typing import Any

from openai import OpenAI

from app.config import get_settings
from app.prompts import ANSWER_SYSTEM_PROMPT, answer_user_message

logger = logging.getLogger(__name__)


def generate_answer(
    question: str,
    sql: str,
    query_result: list[dict[str, Any]],
) -> str:
    """
    Generate a natural-language explanation of the query results.

    Parameters
    ----------
    question:
        The original user question.
    sql:
        The SQL that was executed.
    query_result:
        The list of row dicts returned by BigQuery.

    Returns
    -------
    str
        A human-readable answer summarising the results.

    Raises
    ------
    RuntimeError
        If the LLM call fails or returns an empty response.
    """
    settings = get_settings()

    client = OpenAI(
        api_key=settings.GEMINI_API_KEY,
        base_url=settings.openai_base_url,
    )

    # Serialize result to a compact JSON string for the LLM
    result_json = json.dumps(query_result, indent=2, default=str)

    user_message = answer_user_message(question, sql, result_json)

    logger.info("Generating natural-language answer for question: %s", question)

    try:
        response = client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": ANSWER_SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
            temperature=0.3,   # slight creativity for natural prose
            max_tokens=1024,
        )
    except Exception as exc:
        logger.error("LLM call failed during answer generation: %s", exc)
        raise RuntimeError(f"Answer generation LLM call failed: {exc}") from exc

    answer = (response.choices[0].message.content or "").strip()

    if not answer:
        raise RuntimeError("LLM returned an empty answer.")

    logger.debug("Generated answer: %s", answer)
    return answer
