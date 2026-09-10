"""
BIS Query Classifier

Uses a fast keyword-based check first.
For queries without obvious keywords, uses Cohere for classification.

No Ollama or OpenAI dependency.
"""

import os
from functools import lru_cache

import cohere
from dotenv import load_dotenv


load_dotenv()


# ============================================================
# CONFIGURATION
# ============================================================

COHERE_API_KEY = os.getenv("COHERE_API_KEY")
# COHERE_CLASSIFIER_MODEL is now explicitly set in .env
COHERE_MODEL = os.getenv("COHERE_CLASSIFIER_MODEL", "command-r-08-2024")

_cohere_client = None

if COHERE_API_KEY:
    _cohere_client = cohere.ClientV2(
        api_key=COHERE_API_KEY
    )


# ============================================================
# BUILDING MATERIAL KEYWORDS
# ============================================================

BUILDING_MATERIAL_KEYWORDS = {
    "cement",
    "concrete",
    "steel",
    "aggregate",
    "abrasion",
    "crushing",
    "brick",
    "block",
    "tile",
    "mortar",
    "sand",
    "gravel",
    "asbestos",
    "gypsum",
    "lime",
    "pozzolana",
    "fly ash",
    "slag",
    "pipe",
    "precast",
    "masonry",
    "timber",
    "roofing",
    "cladding",
    "plaster",
    "coating",
    "paint",
    "adhesive",
    "sealant",
    "insulation",
    "glass",
    "window",
    "door",
    "frame",
    "fastener",
    "bolt",
    "weld",
    "rebar",
    "reinforcement",
    "formwork",
    "scaffold",
    "safety",
    "ppe",
    "equipment",
    "machinery",
    "building",
    "construction",
    "structure",
    "foundation",
    "beam",
    "column",
    "slab",
    "wall",
    "floor",
    "roof",
    "stair",
    "bis",
    "is code",
    "indian standard",
    "standard",
    "specification",
    "specifications",
    "requirement",
    "requirements",
    "testing",
    "test",
}


# ============================================================
# KEYWORD CHECK
# ============================================================

def has_material_keywords(query):
    """
    Fast check for construction/material/BIS-related terms.
    """

    query_lower = query.lower()

    return any(
        keyword in query_lower
        for keyword in BUILDING_MATERIAL_KEYWORDS
    )


# ============================================================
# COHERE CLASSIFIER
# ============================================================

@lru_cache(maxsize=128)
def classify_query_with_llm(query):
    """
    Classify whether a query belongs to the BIS
    building/construction/material domain.

    Returns:
        tuple:
            (is_relevant: bool, confidence: str)
    """

    # --------------------------------------------------------
    # FAST PATH
    # --------------------------------------------------------

    if has_material_keywords(query):
        return True, "keyword_match"


    # --------------------------------------------------------
    # COHERE PATH
    # --------------------------------------------------------

    if _cohere_client is None:

        print(
            "Warning: COHERE_API_KEY not configured. "
            "Using keyword fallback."
        )

        return has_material_keywords(query), "fallback"


    try:

        prompt = f"""
You are a classifier for a BIS (Bureau of Indian Standards)
knowledge system focused on building materials and construction.

Determine whether the following query is related to:

- building materials
- construction materials
- civil engineering materials
- construction products
- building components
- construction testing
- material testing
- material specifications
- BIS standards
- Indian Standards
- technical requirements for construction products

Query:
"{query}"

Respond with ONLY:

YES

or

NO
"""

        response = _cohere_client.chat(
            model=COHERE_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": prompt,
                }
            ],
        )

        answer = response.message.content[0].text.strip().upper()

        if answer == "YES":
            return True, "cohere_classified"

        if answer == "NO":
            return False, "cohere_classified"

        # Unexpected response
        return has_material_keywords(query), "fallback"


    except Exception as e:

        print(
            f"Warning: Cohere classification failed ({e}), "
            "using keyword fallback."
        )

        return has_material_keywords(query), "fallback"


# ============================================================
# QUERY VALIDATION
# ============================================================

def validate_query(query):
    """
    Validate whether a user query is suitable for the
    BIS building-material knowledge system.
    """

    # --------------------------------------------------------
    # EMPTY / SHORT QUERY
    # --------------------------------------------------------

    if not query or len(query.strip()) < 3:

        return {
            "is_valid": False,
            "confidence": "too_short",
            "message": (
                "Query too short. Please provide a more "
                "detailed product or standards query."
            ),
        }


    # --------------------------------------------------------
    # CLASSIFICATION
    # --------------------------------------------------------

    is_relevant, method = classify_query_with_llm(query)


    # --------------------------------------------------------
    # VALID
    # --------------------------------------------------------

    if is_relevant:

        return {
            "is_valid": True,
            "confidence": method,
            "message": (
                "Query is building-material related"
            ),
        }


    # --------------------------------------------------------
    # INVALID
    # --------------------------------------------------------

    return {
        "is_valid": False,
        "confidence": method,
        "message": (
            "Query does not appear to be about building "
            "materials or construction standards. "
            "Please describe a relevant BIS/building-material query."
        ),
    }