"""Delete the demo index. (To stop all charges, also delete the project in the Elastic Cloud console.)"""
from __future__ import annotations

import argparse

import config


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--yes", action="store_true", help="confirm deletion")
    args = parser.parse_args()
    if not args.yes:
        raise SystemExit(f"This deletes index '{config.INDEX_NAME}'. Re-run with --yes to confirm.")
    es = config.get_client()
    if es.indices.exists(index=config.INDEX_NAME):
        es.indices.delete(index=config.INDEX_NAME)
        print(f"Deleted index '{config.INDEX_NAME}'.")
    else:
        print(f"Index '{config.INDEX_NAME}' does not exist.")


if __name__ == "__main__":
    main()
