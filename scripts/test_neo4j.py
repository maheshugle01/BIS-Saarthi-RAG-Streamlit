from neo4j import GraphDatabase

URI = "bolt://localhost:7687"
USERNAME = "neo4j"
PASSWORD = "bispassword123"


def main():
    print("Connecting to Neo4j...")

    driver = GraphDatabase.driver(
        URI,
        auth=(USERNAME, PASSWORD)
    )

    try:
        driver.verify_connectivity()

        print("Neo4j connection successful!")

        with driver.session() as session:
            result = session.run(
                "RETURN 'BIS Knowledge Graph' AS message"
            )

            record = result.single()

            print(
                "Neo4j response:",
                record["message"]
            )

    finally:
        driver.close()


if __name__ == "__main__":
    main()