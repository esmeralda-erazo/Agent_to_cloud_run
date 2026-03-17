"""
bigquery_client.py
------------------
Thin wrapper around the Google BigQuery Python client.
Returns query results as a list of plain dicts so the rest of the
application stays decoupled from BigQuery-specific types.
"""

import logging
from typing import Any

from google.cloud import bigquery
from google.api_core.exceptions import GoogleAPIError

from app.config import get_settings

logger = logging.getLogger(__name__)


def _get_client() -> bigquery.Client:
    """
    Create a BigQuery client.

    On Cloud Run the client automatically uses the service account attached
    to the revision (Application Default Credentials).
    Locally, set GOOGLE_APPLICATION_CREDENTIALS to a service-account key file.
    """
    settings = get_settings()

    if settings.gcp_project_id:
        return bigquery.Client(project=settings.gcp_project_id)
    # Let the library infer the project from ADC / env
    return bigquery.Client()


def run_query(sql: str) -> list[dict[str, Any]]:
    """
    Execute *sql* on BigQuery and return the rows as a list of dicts.

    Parameters
    ----------
    sql:
        A valid BigQuery Standard SQL query string.

    Returns
    -------
    list[dict]
        Each element is one result row with column-name → value mapping.

    Raises
    ------
    ValueError
        If the SQL string is empty.
    RuntimeError
        If BigQuery returns an API error.
    """
    if not sql or not sql.strip():
        raise ValueError("SQL query is empty.")

    logger.info("Executing BigQuery SQL:\n%s", sql)

    try:
        client = _get_client()
        query_job = client.query(sql)
        rows = query_job.result()  # blocks until complete

        results = [dict(row) for row in rows]
        logger.info("Query returned %d row(s).", len(results))
        return results

    except GoogleAPIError as exc:
        logger.error("BigQuery API error: %s", exc)
        raise RuntimeError(f"BigQuery execution failed: {exc}") from exc
    except Exception as exc:
        logger.error("Unexpected error during BigQuery execution: %s", exc)
        raise RuntimeError(f"Unexpected BigQuery error: {exc}") from exc
