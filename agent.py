"""
agent.py
--------
Orchestration layer.  The Agent class wires together:
    1. SQL generation   (sql_generator)
    2. BigQuery execution (bigquery_client)
    3. Answer generation  (answer_generator)

Keeping orchestration in its own module makes it straightforward to add
steps (e.g. query validation, caching, retry logic) without touching the
API layer or the individual tools.
"""

import json
import logging
from dataclasses import dataclass
from typing import Any

from app.sql_generator import generate_sql
from app.bigquery_client import run_query
from app.answer_generator import generate_answer

logger = logging.getLogger(__name__)


@dataclass
class AgentResponse:
    """Structured response returned by the agent for every question."""
    question: str
    generated_sql: str
    query_result: list[dict[str, Any]]
    answer: str


class FraudAnalysisAgent:
    """
    End-to-end agent that answers natural-language questions about fraud data.

    Usage
    -----
    agent = FraudAnalysisAgent()
    response = agent.ask("How many fraudulent transactions exist?")
    """

    def ask(self, question: str) -> AgentResponse:
        """
        Process a question through the full pipeline.

        Parameters
        ----------
        question:
            Natural-language question from the user.

        Returns
        -------
        AgentResponse
            Contains the question, SQL, raw results, and human-readable answer.

        Raises
        ------
        ValueError
            If the question is empty.
        RuntimeError
            If any pipeline step fails.
        """
        logger.info("Agent received question: %s", question)

        # ── Step 1: Convert question → SQL ────────────────────────────────────
        sql = generate_sql(question)
        logger.info("SQL generated successfully.")

        # ── Step 2: Execute SQL on BigQuery ───────────────────────────────────
        query_result = run_query(sql)
        logger.info("BigQuery returned %d row(s).", len(query_result))

        # ── Step 3: Convert result → natural-language answer ─────────────────
        answer = generate_answer(question, sql, query_result)
        logger.info("Answer generated successfully.")

        return AgentResponse(
            question=question,
            generated_sql=sql,
            query_result=query_result,
            answer=answer,
        )
