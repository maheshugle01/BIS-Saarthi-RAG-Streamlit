# BIS AI Assistant Dataset (Problem Statement 26107)

## Overview
This repository contains the ground-truth context data for the Smart India Hackathon AI Assistant project. It is structured to feed an agentic RAG (Retrieval-Augmented Generation) pipeline.

## Structure
* `00_MASTER_INDEX_BIS_Standards.csv`: Quick-reference index of all covered products.
* `01_Raw_Source_PDFs/`: Contains product summaries and official source links for all 6 target categories.
* `02_Structured_Metadata_JSON/`: Contains structured JSON payloads to be ingested into ChromaDB for semantic search and metadata filtering.
* `03_Testing_Labs_Directory/`: Contains structured files mapping BIS-recognized labs for the agent's tool-calling logic.

## Supported Products (Demo Scope)
1. Packaged Drinking Water (IS 14543)
2. LED Lamps (IS 16102)
3. Gold Hallmarking (IS 1417)
4. Household Electricals (IS 302)
5. Helmets (IS 4151)
6. Lithium-ion Batteries (IS 16046)
