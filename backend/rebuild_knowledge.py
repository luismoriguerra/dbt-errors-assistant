#!/usr/bin/env python3
"""
Rebuild Agno knowledge bases.

Usage:
    python rebuild_knowledge.py           # Rebuild all knowledge bases
    python rebuild_knowledge.py --dbt     # Rebuild only dbt knowledge
    python rebuild_knowledge.py --snowflake  # Rebuild only snowflake knowledge
"""

import argparse
import sys


def rebuild_dbt_knowledge() -> None:
    """Rebuild the dbt knowledge base."""
    print("Rebuilding dbt knowledge base...")
    from knowledge import build_knowledge

    build_knowledge(recreate=True)
    print("dbt knowledge base rebuilt successfully.")


def rebuild_snowflake_knowledge() -> None:
    """Rebuild the Snowflake knowledge base."""
    print("Rebuilding Snowflake knowledge base...")
    from knowledge.snowflake_knowledge import build_snowflake_knowledge

    build_snowflake_knowledge(recreate=True)
    print("Snowflake knowledge base rebuilt successfully.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Rebuild Agno knowledge bases after updating documents."
    )
    parser.add_argument(
        "--dbt",
        action="store_true",
        help="Rebuild only the dbt knowledge base",
    )
    parser.add_argument(
        "--snowflake",
        action="store_true",
        help="Rebuild only the Snowflake knowledge base",
    )

    args = parser.parse_args()

    # If no specific flag, rebuild all
    rebuild_all = not args.dbt and not args.snowflake

    if args.dbt or rebuild_all:
        rebuild_dbt_knowledge()

    if args.snowflake or rebuild_all:
        rebuild_snowflake_knowledge()

    print("\nKnowledge rebuild complete.")


if __name__ == "__main__":
    sys.exit(main() or 0)
