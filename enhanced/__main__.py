
"""Command-line interface for the network monitoring application."""

import argparse
import json
import sqlite3
import sys

from .database import Database
from .scanner import scan_observations


def build_parser() -> argparse.ArgumentParser:
    """Configure command-line arguments and available commands."""

    parser = argparse.ArgumentParser(
        description="Authorized local network monitoring and analysis."
    )

    parser.add_argument(
        "--db",
        default="lab.sqlite3",
        help="Path to the SQLite database (default: lab.sqlite3)"
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True
    )

    # Scan command
    scan_parser = subparsers.add_parser(
        "scan",
        help="Scan an authorized IPv4 loopback target"
    )

    scan_parser.add_argument("host", help="IPv4 loopback address")
    scan_parser.add_argument("start", type=int, help="Starting port")
    scan_parser.add_argument("end", type=int, help="Ending port")

    # History command
    history_parser = subparsers.add_parser(
        "history",
        help="Retrieve historical scan observations"
    )

    history_parser.add_argument("host", help="Target address")
    history_parser.add_argument(
        "--minimum",
        type=int,
        default=0,
        help="Minimum investigative priority score"
    )

    # Note command
    note_parser = subparsers.add_parser(
        "note",
        help="Attach an analyst note to a scan session"
    )

    note_parser.add_argument("session", type=int, help="Scan session ID")
    note_parser.add_argument("text", help="Analyst note")

    # Purge command
    purge_parser = subparsers.add_parser(
        "purge",
        help="Remove scan sessions older than the retention period"
    )

    purge_parser.add_argument(
        "days",
        type=int,
        help="Number of days to retain"
    )

    return parser


def handle_scan(args, db: Database) -> dict:
    """Execute a scan and persist its observations."""

    observations = scan_observations(
        args.host,
        args.start,
        args.end
    )

    session_id = db.save(
        observations[0].host,
        [item.to_tuple() for item in observations]
    )

    return {
        "session": session_id,
        "target": observations[0].host,
        "summary": {
            "total": len(observations),
            "open": sum(
                item.status == "open"
                for item in observations
            ),
            "closed_or_filtered": sum(
                item.status == "closed_or_filtered"
                for item in observations
            ),
            "unknown": sum(
                item.status == "unknown"
                for item in observations
            ),
        },
        "observations": [
            item.to_dict() for item in observations
        ],
    }


def handle_history(args, db: Database) -> list:
    """Retrieve historical observations."""

    if args.minimum < 0:
        raise ValueError("Minimum score cannot be negative")

    return db.history(args.host, args.minimum)


def handle_note(args, db: Database) -> dict:
    """Save an analyst note."""

    if args.session < 1:
        raise ValueError("Session ID must be positive")

    text = args.text.strip()

    if not text:
        raise ValueError("Analyst note cannot be empty")

    db.note(args.session, text)

    return {
        "saved": True,
        "session": args.session,
    }


def handle_purge(args, db: Database) -> dict:
    """Apply the requested data retention period."""

    return {
        "deleted_sessions": db.purge(args.days)
    }


def main(argv: list[str] | None = None) -> int:
    """Parse arguments, execute commands, and report results."""

    parser = build_parser()
    args = parser.parse_args(argv)

    handlers = {
        "scan": handle_scan,
        "history": handle_history,
        "note": handle_note,
        "purge": handle_purge,
    }

    db = None

    try:
        db = Database(args.db)

        handler = handlers[args.command]
        result = handler(args, db)

        print(json.dumps(result, indent=2))

        return 0

    except ValueError as error:
        print(f"Input error: {error}", file=sys.stderr)
        return 1

    except sqlite3.Error as error:
        print(f"Database error: {error}", file=sys.stderr)
        return 1

    except OSError as error:
        print(f"System error: {error}", file=sys.stderr)
        return 1

    finally:
        if db is not None:
            db.close()


if __name__ == "__main__":
    sys.exit(main())
