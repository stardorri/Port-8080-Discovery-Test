
"""Network Exposure Monitor dashboard."""

import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

from enhanced.database import Database
from enhanced.scanner import scan_observations, MAX_PORTS

DB_PATH = Path(__file__).resolve().parent / "monitor.sqlite3"


st.set_page_config(
    page_title="Network Exposure Monitor",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def show_overview(db):
    """Display historical scan activity and exposure metrics."""

    st.header("Overview")

    report = db.integrity_report()
    sessions = db.list_sessions(limit=50)

    latest = (
        db.session_summary(sessions[0]["session_id"])
        if sessions
        else None
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total scans",
        report["record_counts"]["scan_sessions"]
    )

    col2.metric(
        "Open ports",
        latest["open_ports"] if latest else 0
    )

    col3.metric(
        "Flagged observations",
        latest["flagged_observations"] if latest else 0
    )

    col4.metric(
        "Maximum severity",
        latest["maximum_severity"] if latest else 0
    )

    st.caption(
        "Exposure metrics represent the latest scan session."
    )

    if not sessions:
        st.info(
            "No scan history is available yet. "
            "Run a local scan to begin collecting data."
        )
        return

    st.divider()

    st.subheader("Historical exposure trends")

    history = pd.DataFrame(sessions)

    history = history.sort_values(
        "session_id"
    ).set_index("session_id")

    left, right = st.columns(2)

    with left:
        st.markdown("**Open ports per session**")

        st.line_chart(
            history["open_ports"],
            x_label="Session ID",
            y_label="Open ports",
        )

    with right:
        st.markdown("**Maximum severity per session**")

        st.line_chart(
            history["maximum_severity"],
            x_label="Session ID",
            y_label="Severity score",
        )

    st.caption(
        "Trends include up to 50 recent scan sessions."
    )

    st.divider()

    st.subheader("Recent scan activity")

    st.dataframe(
        pd.DataFrame(sessions[:10]),
        hide_index=True,
    )

    st.divider()

    st.subheader("Prioritized findings")

    findings = db.search_findings(
        minimum=1,
        limit=10
    )

    if findings:
        st.dataframe(
            pd.DataFrame(findings),
            hide_index=True,
        )
    else:
        st.success(
            "No flagged observations recorded."
        )

    st.caption(
        "Severity scores represent investigative "
        "priorities, not confirmed security incidents."
    )


def show_scan(db):
    """Run an authorized local TCP port scan."""

    st.header("New Scan")

    st.info(
        "Scanning is restricted to IPv4 loopback "
        "addresses. Only authorized local testing "
        "is supported."
    )

    with st.form("scan_form"):

        host = st.text_input(
            "Target address",
            value="127.0.0.1",
        )

        left, right = st.columns(2)

        with left:
            start = st.number_input(
                "Starting port",
                min_value=1,
                max_value=65535,
                value=8075,
                step=1,
            )

        with right:
            end = st.number_input(
                "Ending port",
                min_value=1,
                max_value=65535,
                value=8085,
                step=1,
            )

        st.caption(
            f"Maximum ports per scan: {MAX_PORTS}"
        )

        authorized = st.checkbox(
            "I confirm this scan is authorized."
        )

        submitted = st.form_submit_button(
            "Run Scan",
            type="primary",
        )

    if submitted:

        if not authorized:
            st.warning(
                "Confirm authorization before scanning."
            )
            return

        try:
            with st.spinner("Scanning local ports..."):

                observations = scan_observations(
                    host.strip(),
                    int(start),
                    int(end),
                )

                session_id = db.save_observations(
                    observations[0].host,
                    observations,
                )

            st.session_state["last_scan_id"] = session_id

        except (ValueError, sqlite3.Error, OSError) as error:
            st.error(f"Scan failed: {error}")
            return

    session_id = st.session_state.get("last_scan_id")

    if session_id is None:
        return

    summary = db.session_summary(session_id)

    if summary is None:
        return

    details = db.session_details(session_id)

    st.success(
        f"Scan session #{session_id} saved successfully."
    )

    st.subheader("Scan results")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Ports scanned",
        summary["total_ports"]
    )

    col2.metric(
        "Open",
        summary["open_ports"]
    )

    col3.metric(
        "Closed or filtered",
        summary["closed_or_filtered_ports"]
    )

    col4.metric(
        "Unknown",
        summary["unknown_ports"]
    )

    st.metric(
        "Maximum severity",
        summary["maximum_severity"]
    )

    st.dataframe(
        pd.DataFrame(details),
        hide_index=True,
    )

    st.caption(
        "Severity scores indicate investigative "
        "priority, not confirmed security incidents."
    )


def show_history(db):
    """Browse historical scan sessions."""

    st.header("Scan History")

    host = st.text_input(
        "Filter by target address",
        placeholder="Leave blank for all targets",
    )

    limit = st.selectbox(
        "Maximum sessions",
        [10, 25, 50, 100],
        index=2,
    )

    sessions = db.list_sessions(
        host=host.strip() or None,
        limit=limit,
    )

    if not sessions:
        st.info("No matching scan sessions.")
        return

    st.dataframe(
        pd.DataFrame(sessions),
        hide_index=True,
    )

    st.divider()

    st.subheader("Session details")

    session_id = st.selectbox(
        "Select a scan session",
        [session["session_id"] for session in sessions],
        format_func=lambda value: f"Session #{value}",
    )

    summary = db.session_summary(session_id)

    st.caption(
        f"Target: {summary['host']} | "
        f"Created: {summary['created_at']}"
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Ports scanned",
        summary["total_ports"]
    )

    col2.metric(
        "Open ports",
        summary["open_ports"]
    )

    col3.metric(
        "Flagged observations",
        summary["flagged_observations"]
    )

    col4.metric(
        "Maximum severity",
        summary["maximum_severity"]
    )

    minimum = st.number_input(
        "Minimum severity",
        min_value=0,
        value=0,
        step=10,
    )

    details = db.session_details(
        session_id,
        minimum=int(minimum),
    )

    if details:
        st.dataframe(
            pd.DataFrame(details),
            hide_index=True,
        )
    else:
        st.info("No observations match this filter.")


def show_findings(db):
    """Filter and investigate prioritized observations."""

    st.header("Findings")

    st.caption(
        "Investigative priorities based on historical "
        "changes and expected service configuration."
    )

    left, right = st.columns(2)

    with left:
        host = st.text_input(
            "Target address",
            placeholder="All targets",
        )

        minimum = st.number_input(
            "Minimum severity",
            min_value=0,
            value=1,
            step=1,
        )

    with right:
        status = st.selectbox(
            "Port status",
            [
                "All",
                "open",
                "closed_or_filtered",
                "unknown",
            ],
        )

        limit = st.selectbox(
            "Maximum results",
            [10, 25, 50, 100, 250],
            index=2,
        )

    findings = db.search_findings(
        host=host.strip() or None,
        status=None if status == "All" else status,
        minimum=int(minimum),
        limit=limit,
    )

    st.metric(
        "Matching observations returned",
        len(findings),
    )

    if not findings:
        st.info("No observations match these filters.")
        return

    st.dataframe(
        pd.DataFrame(findings),
        hide_index=True,
    )

    st.divider()

    st.subheader("Finding investigation")

    selected = st.selectbox(
        "Select an observation",
        range(len(findings)),
        format_func=lambda index: (
            f"Session #{findings[index]['session_id']} | "
            f"{findings[index]['host']}:"
            f"{findings[index]['port']} | "
            f"Score {findings[index]['severity']}"
        ),
    )

    finding = findings[selected]

    col1, col2, col3 = st.columns(3)

    col1.metric("Port", finding["port"])
    col2.metric("Severity", finding["severity"])
    col3.metric("Current status", finding["status"])

    st.write(
        "**Previous status:**",
        finding["previous_status"] or "Not recorded",
    )

    st.write("**Scoring explanation:**")

    reasons = finding["reasons"]

    if reasons is None:
        st.info(
            "This historical record does not contain "
            "stored scoring explanations."
        )

    elif reasons:
        for reason in reasons:
            st.markdown(f"- {reason}")

    else:
        st.write("No scoring conditions were triggered.")

    st.caption(
        "Findings are investigative leads, "
        "not confirmed vulnerabilities or attacks."
    )


def show_notes(db):
    """Manage investigative notes for scan sessions."""

    st.header("Analyst Notes")

    sessions = db.list_sessions(limit=100)

    if not sessions:
        st.info("Run a scan before creating analyst notes.")
        return

    session_id = st.selectbox(
        "Select a scan session",
        [session["session_id"] for session in sessions],
        format_func=lambda value: f"Session #{value}",
    )

    summary = db.session_summary(session_id)

    st.caption(
        f"Target: {summary['host']} | "
        f"Maximum severity: {summary['maximum_severity']}"
    )

    st.subheader("Add investigation note")

    with st.form("add_note", clear_on_submit=True):

        note = st.text_area(
            "Investigation details",
            max_chars=500,
            placeholder="Document your findings...",
        )

        submitted = st.form_submit_button(
            "Save Note",
            type="primary",
        )

    if submitted:
        try:
            db.note(session_id, note)
            st.success("Analyst note saved.")

        except (ValueError, sqlite3.Error) as error:
            st.error(str(error))

    st.divider()

    st.subheader("Recorded notes")

    notes = db.list_notes(session_id)

    if not notes:
        st.info("No notes recorded for this session.")
        return

    for item in notes:

        note_id = item["note_id"]

        with st.expander(f"Note #{note_id}"):

            st.text(item["note"])

            with st.form(f"edit_note_{note_id}"):

                updated = st.text_area(
                    "Edit note",
                    value=item["note"],
                    max_chars=500,
                    key=f"note_text_{note_id}",
                )

                save = st.form_submit_button(
                    "Save Changes"
                )

            if save:
                try:
                    db.update_note(note_id, updated)
                    st.rerun()

                except (ValueError, sqlite3.Error) as error:
                    st.error(str(error))

            confirmed = st.checkbox(
                "Confirm permanent deletion",
                key=f"confirm_delete_{note_id}",
            )

            if st.button(
                "Delete Note",
                key=f"delete_note_{note_id}",
                disabled=not confirmed,
            ):
                db.delete_note(note_id)
                st.rerun()


def show_health(db):
    """Display database integrity diagnostics."""

    st.header("Database Health")

    st.caption(
        "Inspect database structure, relationships, "
        "schema compatibility, and stored analysis data."
    )

    report = db.integrity_report()

    if report["healthy"]:
        st.success("All database integrity checks passed.")
    else:
        st.error("Database integrity issues detected.")

    st.subheader("Database inventory")

    counts = report["record_counts"]

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Targets", counts["targets"])
    col2.metric("Sessions", counts["scan_sessions"])
    col3.metric("Observations", counts["observations"])
    col4.metric("Analyst notes", counts["analyst_notes"])

    st.divider()

    st.subheader("Integrity diagnostics")

    checks = [
        {
            "Check": "SQLite integrity",
            "Passed": report["integrity_messages"] == ["ok"],
        },
        {
            "Check": "Foreign key enforcement",
            "Passed": report["foreign_keys_enabled"],
        },
        {
            "Check": "Foreign key relationships",
            "Passed": not report["foreign_key_violations"],
        },
        {
            "Check": "Schema compatibility",
            "Passed": (
                report["schema_version"]
                == report["expected_schema_version"]
            ),
        },
        {
            "Check": "Stored analysis validity",
            "Passed": not report["invalid_analysis"],
        },
    ]

    for check in checks:

        if check["Passed"]:
            st.success(f"PASS — {check['Check']}")
        else:
            st.error(f"FAIL — {check['Check']}")

    st.divider()

    left, right = st.columns(2)

    left.metric(
        "Schema version",
        report["schema_version"],
    )

    right.metric(
        "Legacy observations",
        report["legacy_observations"],
    )

    if report["foreign_key_violations"]:
        st.subheader("Foreign key violations")

        st.dataframe(
            pd.DataFrame(
                report["foreign_key_violations"]
            ),
            hide_index=True,
        )

    if report["invalid_analysis"]:
        st.subheader("Invalid analysis records")

        st.dataframe(
            pd.DataFrame(report["invalid_analysis"]),
            hide_index=True,
        )

    with st.expander("Raw diagnostic report"):
        st.json(report)

    st.button("Refresh Diagnostics")

    st.caption(
        "Diagnostics are read-only and do not "
        "automatically repair or delete records."
    )


def main():
    st.sidebar.title("Exposure Monitor")

    page = st.sidebar.radio(
        "Navigation",
        [
            "Overview",
            "New Scan",
            "Scan History",
            "Findings",
            "Analyst Notes",
            "Database Health",
        ],
    )

    st.sidebar.divider()
    st.sidebar.caption("Version 0.9.0")
    st.sidebar.caption("Authorized local testing only")
    st.sidebar.caption(f"Database: {DB_PATH.name}")

    st.title("Network Exposure Monitor")

    st.caption(
        "Local network exposure analysis and "
        "investigative monitoring"
    )

    st.divider()

    db = None

    try:
        db = Database(DB_PATH)

        if page == "Overview":
            show_overview(db)

        elif page == "New Scan":
            show_scan(db)

        elif page == "Scan History":
            show_history(db)

        elif page == "Findings":
            show_findings(db)

        elif page == "Analyst Notes":
            show_notes(db)

        elif page == "Database Health":
            show_health(db)

    except (sqlite3.Error, ValueError, OSError) as error:
        st.error(f"Application error: {error}")

    finally:
        if db is not None:
            db.close()


if __name__ == "__main__":
    main()
