# -----------------------------------------------------------------------------
# Copyright (c) 2026 Salvatore D'Angelo, Code4Projects
# Licensed under the MIT License. See LICENSE.md for details.
# -----------------------------------------------------------------------------
from chatterpy.bootstrap import ChatServices, build_chat_services, load_app_settings, start_logging
from chatterpy.conversation.application.session_service import SessionService
from chatterpy.conversation.domain.session import Session
from chatterpy.core import AppSettings, LoggerManager
from chatterpy.interfaces.cli.add_documents import add_documents
from chatterpy.knowledge.domain.source import Source, SourceStatus

# Load .env and the configuration file
settings: AppSettings = load_app_settings()

# Initialize logging first
start_logging(settings.log)

# Create a main logger
logger = LoggerManager.get_logger(name="main")

# Create the application services
services: ChatServices = build_chat_services(settings)
session_service: SessionService = services.sessions


class Selection:
    """The session the CLI is talking in. The services hold no selection: every call names its session."""

    session_id: str = ""

    @classmethod
    def ensure(cls) -> str:
        """
        The selected session. When there is none, or the selected one was deleted, the most recent session is
        selected, or a new one is created if there are no sessions.
        """
        sessions: list[Session] = session_service.list_sessions()
        if not any(session.id == cls.session_id for session in sessions):
            cls.session_id = sessions[-1].id if sessions else session_service.create_session().id
        return cls.session_id


Selection.ensure()
logger.info(f"Session ID: {Selection.session_id}")

# Print a welcome message for the ChatterPy command-line interface.
print("Welcome to the ChatterPy command-line interface!")
print(f"Session ID: {Selection.session_id}")
print("\nCommands:")
print("  /new       - Create a new session")
print("  /delete    - Delete a session")
print("  /list      - List all sessions")
print("  /switch    - Switch to a different session")
print("  /clear     - Clear current conversation")
print("  /add       - Add documents to the current session: /add <PDF file, folder or Wikipedia URL>")
print("  /sources   - List the documents of the current session")
print("  quit       - Exit the application")
print("\nStart the conversation (Type 'quit' or press 'CTRL-D' to exit)")


def print_sessions(numbered: bool) -> list[Session]:
    """Print the sessions, marking the selected one, and return them in the printed order."""
    sessions: list[Session] = session_service.list_sessions()
    for i, session in enumerate(sessions, 1):
        marker = "*" if session.id == Selection.session_id else " "
        prefix = f"{i}. " if numbered else ""
        print(f"  {prefix}{marker} {session.name} ({session.id})")
    return sessions


def print_sources() -> None:
    """Print the documents of the selected session, with their status."""
    sources: list[Source] = services.knowledge.ingestion.list_sources(Selection.session_id)
    print(f"\nDocuments ({len(sources)}):")
    for source in sources:
        if source.status is SourceStatus.READY:
            detail = f"{source.chunk_count} chunks"
        elif source.status is SourceStatus.FAILED:
            detail = f"failed: {source.error}"
        else:
            detail = "being ingested"
        print(f"  {source.name} ({source.kind.value}, {detail})")
    if not sources:
        print("  none: add a PDF file, a folder of PDF files or a Wikipedia page with /add")
    print()


def choose_session(prompt: str) -> Session | None:
    """Print the numbered sessions and ask for one; None if cancelled or invalid."""
    print("\nAvailable sessions:")
    sessions: list[Session] = print_sessions(numbered=True)
    try:
        choice = input(f"\n{prompt} (or press Enter to cancel): ").strip()
        if not choice:
            return None
        idx = int(choice) - 1
        if 0 <= idx < len(sessions):
            return sessions[idx]
        print("✗ Invalid session number")
    except ValueError:
        print("✗ Invalid input")
    return None


def handle_command(command: str) -> None:
    """
    Handle CLI commands for session and document management.

    Args:
        command: The command string starting with '/'
    """
    cmd: str = command.lower().strip()
    name, *argument = command.split(maxsplit=1)  # only /add has an argument, whose letter case matters

    if cmd == "/new":
        Selection.session_id = session_service.create_session().id
        print(f"✓ Created and switched to new session: {Selection.session_id}")
        logger.info(f"Created new session: {Selection.session_id}")

    elif cmd == "/list":
        print(f"\nSessions ({len(session_service.list_sessions())}):")
        print_sessions(numbered=False)
        print()

    elif cmd == "/switch":
        session = choose_session("Enter session number to switch to")
        if session is not None:
            Selection.session_id = session.id
            print(f"✓ Switched to session: {session.id}")
            logger.info(f"Switched to session: {session.id}")

    elif cmd == "/delete":
        session = choose_session("Enter session number to delete")
        if session is not None:
            confirm = input(f"Delete session '{session.name}' ({session.id})? (y/N): ").strip().lower()
            if confirm == "y":
                session_service.delete_session(session.id)
                print(f"✓ Deleted session: {session.name} ({session.id}), with its documents")
                logger.info(f"Deleted session: {session.id}")
                if session.id == Selection.session_id:
                    print(f"✓ Switched to session: {Selection.ensure()}")

    elif name.lower() == "/add":
        location: str = argument[0] if argument else ""
        for success, message in add_documents(services.knowledge, Selection.session_id, location):
            print(f"{'✓' if success else '✗'} {message}")

    elif cmd == "/sources":
        print_sources()

    elif cmd == "/clear":
        session_service.clear_conversation(Selection.session_id)
        print("✓ Conversation cleared")
        logger.info("Conversation cleared")

    else:
        print(f"✗ Unknown command: {command}")
        print("Available commands: /new, /delete, /list, /switch, /clear, /add, /sources")


# This is the main entry point of the ChatterPy command-line interface.
# It uses the application services built by the composition root, and
# facilitates a conversation with the ChatterPy until the user chooses to exit.
def main() -> None:
    try:
        while True:
            # Ask input from the user
            user_message: str = input("you> ")
            if user_message.lower() == "quit":
                print("\nBye.")
                break

            # Handle commands
            if user_message.startswith("/"):
                handle_command(user_message)
                continue

            # Log user message
            logger.info(f"user> {user_message}")

            # Generate and print the chatbot's response in streaming mode
            print("")
            print("assistant> ", end="", flush=True)

            response_parts: list[str] = []
            for fragment in services.answering.get_answer(session_id=Selection.session_id, question=user_message):
                print(fragment, end="", flush=True)
                response_parts.append(fragment)

            response: str = "".join(response_parts)
            print("")

            # Log AI response
            logger.info(f"assistant> {response}")

    except EOFError:
        # Terminate the conversation
        print("\nBye.")
    finally:
        # Clean up resources before exit
        services.knowledge.retrieval.close()


if __name__ == "__main__":
    # Call the main function when the script is executed.
    main()
