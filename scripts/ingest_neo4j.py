import json
import re
from pathlib import Path

from neo4j import GraphDatabase


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = PROJECT_ROOT / "data" / "processed_data.json"

NEO4J_URI = "bolt://localhost:7687"
NEO4J_USERNAME = "neo4j"
NEO4J_PASSWORD = "bispassword123"


# ============================================================
# NEO4J DRIVER
# ============================================================

driver = GraphDatabase.driver(
    NEO4J_URI,
    auth=(
        NEO4J_USERNAME,
        NEO4J_PASSWORD,
    ),
)


# ============================================================
# DATABASE SETUP
# ============================================================

def create_constraints(tx):

    tx.run("""
        CREATE CONSTRAINT standard_id_unique IF NOT EXISTS
        FOR (s:Standard)
        REQUIRE s.standard_id IS UNIQUE
    """)


# ============================================================
# CREATE STANDARD
# ============================================================

def create_standard(tx, standard):

    standard_id = standard.get("standard", "").strip()
    title = standard.get("title", "").strip()
    text = standard.get("text", "").strip()

    if not standard_id:
        return

    tx.run(
        """
        MERGE (s:Standard {standard_id: $standard_id})

        SET
            s.title = $title,
            s.text = $text

        """,
        standard_id=standard_id,
        title=title,
        text=text,
    )


# ============================================================
# EXTRACT STANDARD REFERENCES
# ============================================================

def extract_references(text):

    if not text:
        return []

    references = set()

    # Match IS standards
    is_matches = re.findall(
        r"\bIS\s*:?\s*(\d{3,5})\s*:\s*(\d{4})\b",
        text,
        flags=re.IGNORECASE,
    )

    for number, year in is_matches:

        canonical = f"IS {number}: {year}"

        references.add(canonical)

    # Match SP standards
    sp_matches = re.findall(
        r"\bSP\s*:?\s*(\d{1,3})\s*:\s*(\d{4})\b",
        text,
        flags=re.IGNORECASE,
    )

    for number, year in sp_matches:

        canonical = f"SP {number}: {year}"

        references.add(canonical)

    return sorted(references)

# ============================================================
# CREATE REFERENCES
# ============================================================

def create_references(tx, standard_id, text):

    references = extract_references(text)

    for reference in references:

        if reference == standard_id.upper():
            continue

        tx.run(
            """
            MATCH (source:Standard {
                standard_id: $source_id
            })

            MERGE (target:Standard {
                standard_id: $target_id
            })

            MERGE (source)-[:REFERENCES]->(target)
            """,
            source_id=standard_id,
            target_id=reference,
        )


# ============================================================
# LOAD DATA
# ============================================================

def load_data():

    print()
    print("=" * 60)
    print("LOADING BIS DATA")
    print("=" * 60)

    if not DATA_FILE.exists():

        raise FileNotFoundError(
            f"Data file not found: {DATA_FILE}"
        )

    with open(
        DATA_FILE,
        "r",
        encoding="utf-8",
    ) as file:

        data = json.load(file)

    print(
        f"Loaded {len(data)} BIS records"
    )

    return data


# ============================================================
# INGEST
# ============================================================

def ingest():

    data = load_data()

    print()
    print("Connecting to Neo4j...")

    driver.verify_connectivity()

    print("Neo4j connection successful!")

    # --------------------------------------------------------
    # Create constraints
    # --------------------------------------------------------

    with driver.session() as session:

        session.execute_write(
            create_constraints
        )

    print("Constraints created.")

    # --------------------------------------------------------
    # Create standards
    # --------------------------------------------------------

    print()
    print("Creating Standard nodes...")

    created = 0

    with driver.session() as session:

        for index, standard in enumerate(
            data,
            start=1,
        ):

            session.execute_write(
                create_standard,
                standard,
            )

            created += 1

            if index % 50 == 0:

                print(
                    f"  Processed {index}/{len(data)}"
                )

    print(
        f"Created/updated {created} Standard nodes."
    )

    # --------------------------------------------------------
    # Create references
    # --------------------------------------------------------

    print()
    print("Extracting standard references...")

    reference_count = 0

    with driver.session() as session:

        for index, standard in enumerate(
            data,
            start=1,
        ):

            standard_id = (
                standard.get(
                    "standard",
                    "",
                )
                .strip()
            )

            text = (
                standard.get(
                    "text",
                    "",
                )
                .strip()
            )

            if not standard_id:
                continue

            references = extract_references(
                text
            )

            if references:

                session.execute_write(
                    create_references,
                    standard_id,
                    text,
                )

                reference_count += len(
                    references
                )

            if index % 50 == 0:

                print(
                    f"  References processed "
                    f"{index}/{len(data)}"
                )

    print(
        f"Reference relationships processed: "
        f"{reference_count}"
    )


# ============================================================
# VERIFY GRAPH
# ============================================================

def verify_graph():

    print()
    print("=" * 60)
    print("VERIFYING NEO4J GRAPH")
    print("=" * 60)

    with driver.session() as session:

        result = session.run(
            """
            MATCH (s:Standard)
            RETURN count(s) AS count
            """
        )

        record = result.single()

        print(
            f"Standard nodes: {record['count']}"
        )

        result = session.run(
            """
            MATCH ()-[r:REFERENCES]->()
            RETURN count(r) AS count
            """
        )

        record = result.single()

        print(
            f"REFERENCE relationships: "
            f"{record['count']}"
        )


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    try:

        ingest()

        verify_graph()

        print()
        print("=" * 60)
        print("NEO4J INGESTION COMPLETE")
        print("=" * 60)

    except Exception as error:

        print()
        print("=" * 60)
        print("ERROR")
        print("=" * 60)

        print(error)

        raise

    finally:

        driver.close()