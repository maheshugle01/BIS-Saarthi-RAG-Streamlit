"""
BIS Knowledge Graph
===================
Neo4j interface for BIS standard nodes and REFERENCES relationships.

Graph schema (as confirmed by inspection):
  Node label : Standard
  Properties : standard_id, title (may be None), text (may be None)
  Relationship: REFERENCES  (Standard)-[:REFERENCES]->(Standard)

Reference-only nodes (214 of 779) have no title/text — handled safely.
"""

import logging
import os
from typing import Optional

from dotenv import load_dotenv
from neo4j import GraphDatabase
from neo4j.exceptions import ServiceUnavailable, AuthError

load_dotenv()

logger = logging.getLogger(__name__)

# ============================================================
# CONFIGURATION  (all from .env)
# ============================================================

NEO4J_URI      = os.getenv("NEO4J_URI",      "bolt://localhost:7687")
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "bispassword123")
NEO4J_DATABASE = os.getenv("NEO4J_DATABASE", "neo4j")


# ============================================================
# KNOWLEDGE GRAPH
# ============================================================

class BISKnowledgeGraph:
    """
    Thin wrapper around the Neo4j driver for BIS standard lookups.

    Usage::

        graph = KnowledgeGraph()
        std   = graph.get_standard("IS 383: 1970")
        rels  = graph.get_related_standards("IS 383: 1970", limit=5)
        graph.close()

    All methods return safe dicts — never crash on None title/text.
    """

    def __init__(self) -> None:
        logger.info("Connecting to Neo4j at %s ...", NEO4J_URI)
        try:
            self.driver = GraphDatabase.driver(
                NEO4J_URI,
                auth=(NEO4J_USERNAME, NEO4J_PASSWORD),
            )
            self.driver.verify_connectivity()
            logger.info("Neo4j connection established.")
        except (ServiceUnavailable, AuthError) as exc:
            logger.error("Neo4j connection failed: %s", exc)
            raise

    # ========================================================
    # GET A SINGLE STANDARD
    # ========================================================

    def get_standard(self, standard_id: str) -> Optional[dict]:
        """
        Fetch a Standard node by its standard_id property.

        Returns a dict with keys: standard, standard_id, title, text
        or None if the node does not exist.
        """
        cypher = """
        MATCH (s:Standard {standard_id: $standard_id})
        RETURN
            s.standard_id AS standard_id,
            s.title        AS title,
            s.text         AS text
        """
        try:
            with self.driver.session(database=NEO4J_DATABASE) as session:
                record = session.run(cypher, standard_id=standard_id).single()

            if record is None:
                logger.debug("No Standard node found for id: %r", standard_id)
                return None

            return {
                "standard":    record["standard_id"],
                "standard_id": record["standard_id"],
                "title":       record["title"] or "Reference-only Standard",
                "text":        record["text"]  or "",
            }
        except Exception as exc:
            logger.warning("get_standard(%r) failed: %s", standard_id, exc)
            return None

    # ========================================================
    # GET RELATED STANDARDS  (REFERENCES edges, depth 1–2)
    # ========================================================

    def get_related_standards(
        self, standard_id: str, limit: int = 5
    ) -> list[dict]:
        """
        Follow REFERENCES relationships up to 2 hops from *standard_id*.

        Returns a list of dicts — safe even for reference-only nodes
        (title/text may be empty strings).
        """
        cypher = """
        MATCH (s:Standard {standard_id: $standard_id})
              -[:REFERENCES*1..2]->
              (related:Standard)
        RETURN DISTINCT
            related.standard_id AS standard_id,
            related.title        AS title,
            related.text         AS text
        LIMIT $limit
        """
        try:
            with self.driver.session(database=NEO4J_DATABASE) as session:
                records = list(
                    session.run(cypher, standard_id=standard_id, limit=limit)
                )

            results = []
            for record in records:
                results.append(
                    {
                        "standard":    record["standard_id"],
                        "standard_id": record["standard_id"],
                        "title":       record["title"] or "Reference-only Standard",
                        "text":        record["text"]  or "",
                    }
                )
            logger.debug(
                "get_related_standards(%r) → %d results", standard_id, len(results)
            )
            return results

        except Exception as exc:
            logger.warning(
                "get_related_standards(%r) failed: %s", standard_id, exc
            )
            return []

    # ========================================================
    # SEARCH STANDARDS BY KEYWORD  (bonus utility)
    # ========================================================

    def search_standards(self, keyword: str, limit: int = 10) -> list[dict]:
        """
        Full-text search over standard_id and title in Neo4j.
        Useful for sanity-checking the graph contents.
        """
        cypher = """
        MATCH (s:Standard)
        WHERE toLower(s.standard_id) CONTAINS toLower($keyword)
           OR toLower(s.title)       CONTAINS toLower($keyword)
        RETURN
            s.standard_id AS standard_id,
            s.title        AS title,
            s.text         AS text
        LIMIT $limit
        """
        try:
            with self.driver.session(database=NEO4J_DATABASE) as session:
                records = list(
                    session.run(cypher, keyword=keyword, limit=limit)
                )
            return [
                {
                    "standard":    r["standard_id"],
                    "standard_id": r["standard_id"],
                    "title":       r["title"] or "Reference-only Standard",
                    "text":        (r["text"] or "")[:200],
                }
                for r in records
            ]
        except Exception as exc:
            logger.warning("search_standards(%r) failed: %s", keyword, exc)
            return []

    # ========================================================
    # CLEANUP
    # ========================================================

    def close(self) -> None:
        """Close the Neo4j driver — safe to call multiple times."""
        try:
            if self.driver:
                self.driver.close()
                logger.info("Neo4j connection closed.")
        except Exception:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()
