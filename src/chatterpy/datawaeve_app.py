# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
import argparse
import sys
from argparse import ArgumentParser, Namespace

from dotenv import load_dotenv

from chatterpy.core import LoggerManager, chatterpy_config, setup_logging
from chatterpy.datawaeve.datawaeve_cli import DataWeaveCLI
from chatterpy.rag.knowledge_space import KnowledgeSpace

# Load environment variables
load_dotenv()

# Initialize logging first
setup_logging(
    level=chatterpy_config.datawave_log.level,
    console=chatterpy_config.datawave_log.console,
    file=chatterpy_config.datawave_log.file,
    rotation=chatterpy_config.datawave_log.rotation,
    retention=chatterpy_config.datawave_log.retention,
    compression=chatterpy_config.datawave_log.compression,
)

# Create a main logger
logger = LoggerManager.get_logger(name="main")


# This is the main entry point of the DataWeave command-line interface.
def main() -> None:
    parser: ArgumentParser = argparse.ArgumentParser(
        description="DataWeave CLI: Populate a vector database with data coming from different sources."
    )
    parser.add_argument(
        "--pdf",
        type=str,
        action="append",
        required=False,
        help="Specify the path of a PDF file or a folder containing multiple PDF files.",
    )
    parser.add_argument(
        "--wikipedia", type=str, action="append", required=False, help="Specify the URL of a Wikipedia page."
    )
    parser.add_argument(
        "--session",
        type=str,
        required=True,
        help=(
            "ID of the chat session that owns the knowledge space to ingest into. "
            "Get it from the running chatbot: '/list' in the CLI, or the sidebar in the GUI. "
            "Required so documents are never accidentally written to a shared collection."
        ),
    )

    args: Namespace = parser.parse_args()

    # Check if at least one source is provided
    if not args.pdf and not args.wikipedia:
        parser.print_help()
        return

    # Derive the session's knowledge space collection (1 session = 1 collection)
    collection_name: str = KnowledgeSpace(knowledge_space_id=args.session).vector_collection_name
    print(f"Target session: {args.session}")
    print(f"Target collection: {collection_name}")

    # Load data from all the supported data sources
    try:
        datawaeve_cli: DataWeaveCLI = DataWeaveCLI()
        datawaeve_cli.load_pdf_sources(pdf_paths=args.pdf) if args.pdf else []
        datawaeve_cli.load_wikipedia_sources(wikipedia_urls=args.wikipedia) if args.wikipedia else []
        datawaeve_cli.process_sources(collection_name=collection_name)
    except ConnectionError as e:
        _fail(f"Connection error: {e}")
    except RuntimeError as e:
        if "already accessed by another instance" in str(e):
            _fail(
                "Qdrant local storage is already in use by another running process "
                "(e.g. chatterpy_app.py or chatterpy_gui.py). Stop it first, then retry this command - "
                "local Qdrant only allows one process to access its storage folder at a time."
            )
        else:
            _fail(f"An unexpected error occurred: {e}")
    except Exception as e:
        _fail(f"An unexpected error occurred: {e}")


def _fail(message: str) -> None:
    """Log an error and make sure it is also visible on the console before exiting."""
    logger.error(message)
    print(f"✗ {message}", file=sys.stderr)
    sys.exit(1)


if __name__ == "__main__":
    main()
