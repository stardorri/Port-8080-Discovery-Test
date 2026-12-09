
# Network Exposure Monitor

A Python-based network exposure monitoring and investigative analysis application developed as a Computer Science capstone project.

**Developer:** Angel Silva

**Technologies:** Python · SQLite · Streamlit · Pandas · Git · unittest

## Project Overview

Network Exposure Monitor began as a simple Python script designed to determine whether TCP port 8080 was open on a local machine.

The original artifact was progressively enhanced into a modular application that performs authorized local network scans, maintains historical observations, detects changes in service exposure, prioritizes investigative findings, and provides an interactive dashboard for analysis.

The project demonstrates practical applications of software engineering, algorithms and data structures, database management, and security-conscious software development.

## Features

- Authorized IPv4 loopback TCP scanning
- Interactive web-based dashboard
- Historical scan comparison
- Explainable severity scoring
- Prioritized investigative findings
- Advanced filtering and search
- Persistent SQLite storage
- Database schema migrations
- Analyst note management
- Database integrity diagnostics
- Command-line interface
- Automated regression testing
- Reproducible performance benchmarks

## Dashboard

The application provides six interactive pages:

| Page | Purpose |
|---|---|
| Overview | Exposure metrics and historical trends |
| New Scan | Perform and save authorized local scans |
| Scan History | Browse and inspect previous scan sessions |
| Findings | Filter and investigate prioritized observations |
| Analyst Notes | Create, edit, and delete investigation notes |
| Database Health | Inspect database integrity and schema compatibility |


### Dashboard Preview

#### Overview

![Dashboard Overview](screenshots/overview.png)

#### Interactive Scanning

![New Scan](screenshots/new-scan.png)

#### Historical Analysis

![Scan History](screenshots/scan-history.png)

#### Finding Investigation

![Findings](screenshots/findings.png)

#### Analyst Notes

![Analyst Notes](screenshots/analyst-notes.png)

#### Database Health

![Database Health](screenshots/database-health.png)


## Architecture

The application separates presentation, scanning, analysis, and persistence into dedicated components.

```mermaid
flowchart TD
    A[User] --> B[Streamlit Dashboard]
    A --> C[Command-Line Interface]
    B --> D[Scanner]
    C --> D
    D --> E[Structured Observations]
    E --> F[Analysis Engine]
    F --> G[Database Layer]
    G <--> H[(SQLite Database)]
    G --> B
    G --> C
```

### Core Components

| Component | Responsibility |
|---|---|
| scanner.py | Target validation and TCP connectivity checks |
| models.py | Structured observations, findings, and scoring policies |
| analysis.py | Historical comparison and priority algorithms |
| database.py | Persistence, queries, notes, and integrity diagnostics |
| migrations.py | Database schema version management |
| schema.sql | Relational database structure |
| __main__.py | Command-line interface |
| dashboard.py | Interactive Streamlit interface |

## Severity Scoring

Observations are evaluated against historical scan results and expected service configuration.

| Condition | Default Score |
|---|---:|
| Newly open service | +50 |
| Unexpected open service | +20 |
| Previously open service now unavailable | +10 |

Scoring conditions can be combined.

For example, a previously unavailable port that becomes open and is not part of the expected service configuration receives a score of 70.

The default expected service port is TCP 8080.

Severity scores represent investigative priorities rather than confirmed vulnerabilities, attacks, or security incidents.

## Technical Enhancements

### Software Engineering and Design

- Modular application architecture
- Separation of responsibilities
- Immutable structured data models
- Input validation and exception handling
- Command-line and graphical interfaces
- Automated regression testing

### Algorithms and Data Structures

- Dictionary-based historical observation indexing
- Set-based expected service membership checks
- Heap-based finding prioritization
- Memory-efficient Top-K retrieval
- Configurable scoring policies
- Deterministic priority ordering

### Databases

- Relational SQLite database
- Parameterized SQL queries
- Transaction-based persistence
- Foreign key enforcement
- Schema versioning and migrations
- Indexed analytical queries
- Historical observation storage
- Analyst note management
- Data retention controls
- Database integrity diagnostics

## Performance Benchmarks

Controlled synthetic benchmarks were conducted using Python 3.12.4 on Windows 11.

| Optimization | Baseline | Enhanced | Speedup |
|---|---:|---:|---:|
| Historical lookups | 0.179081 s | 0.001026 s | 174.53x |
| Top-K priority retrieval | 0.026859 s | 0.015049 s | 1.78x |
| Indexed database query | 0.005976 s | 0.003441 s | 1.74x |

Additional results:

- Top-K retrieval reduced peak traced Python memory allocations by 77.67%.
- Database indexing reduced measured query execution time by 42.42%.
- Correctness checks verified equivalent results between compared approaches.

Dictionary indexing improves lookup performance at the cost of additional memory.

These results represent specific synthetic workloads and are not guarantees of performance in other environments.

Detailed methodology and results are available in the [benchmarks directory](benchmarks/README.md).

## Installation

Python 3.12 is recommended. Development and testing were performed using Python 3.12.4.

### 1. Clone the repository

```bash
git clone https://github.com/stardorri/Port-8080-Discovery-Test.git
cd Port-8080-Discovery-Test
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate the environment on Windows Command Prompt:

```cmd
.venv\Scripts\activate.bat
```

On Linux or macOS:

```bash
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Launch the dashboard

```bash
python -m streamlit run dashboard.py
```

Open the application in your browser:

http://127.0.0.1:8501

The included Streamlit configuration restricts the dashboard server to the local loopback interface.

## Command-Line Usage

The application also supports operation without the graphical dashboard.

### Display available commands

```bash
python -m enhanced --help
```

### Perform a local scan

```bash
python -m enhanced --db monitor.sqlite3 scan 127.0.0.1 8075 8085
```

### Retrieve historical findings

```bash
python -m enhanced --db monitor.sqlite3 history 127.0.0.1 --minimum 1
```

### Add an analyst note

```bash
python -m enhanced --db monitor.sqlite3 note 1 "Authorized local service verified."
```

Replace the session ID with an existing scan session.

### Apply a retention policy

```bash
python -m enhanced --db monitor.sqlite3 purge 30
```

Warning: The purge command permanently removes scan sessions older than the specified retention period and their associated records.

## Controlled Demonstration

The following procedure demonstrates historical exposure detection in an authorized local environment.

1. Launch the dashboard.
2. Scan 127.0.0.1 across ports 8075 through 8085.
3. Confirm that port 8081 is not open.
4. Start a temporary HTTP server in a separate terminal:

```bash
python -m http.server 8081 --bind 127.0.0.1
```

5. Repeat the same scan.
6. Open the Findings page.
7. Inspect the newly open and unexpected service finding.

With the default scoring policy, port 8081 should receive a severity score of 70.

Stop the temporary HTTP server using Ctrl+C and repeat the scan to observe the service becoming unavailable.

## Testing

The project includes 161 automated backend tests covering:

- Target and port validation
- TCP connectivity checks
- Structured data models
- Severity scoring
- Priority ordering
- Top-K retrieval
- Command-line behavior
- Database persistence
- Schema migrations
- Transaction rollback
- Analytical queries
- Analyst note operations
- Database integrity
- Session counting

Run the complete test suite:

```bash
python -m unittest discover -s tests -v
```

Latest reported result:

```text
Ran 161 tests

OK
```

Saved regression test results are available in [test_results.txt](test_results.txt).

The graphical interface is evaluated separately through manual functional testing.

## Security and Ethical Considerations

This application is intentionally restricted to authorized local testing.

Security controls include:

- IPv4 loopback-only target validation
- Maximum of 128 ports per scan
- Valid TCP port range enforcement
- Socket connection timeouts
- Parameterized SQL statements
- Database foreign key constraints
- Local-only dashboard configuration
- Explicit scan authorization acknowledgment
- Confirmation before analyst note deletion

The application does not perform exploitation, credential attacks, or vulnerability exploitation.

The authorization acknowledgment is not an authentication mechanism. The dashboard is intended for local use and should not be exposed publicly.

## Limitations

- Scanning is restricted to IPv4 loopback addresses.
- TCP connectivity checks cannot reliably distinguish closed ports from filtered ports.
- The application does not identify service versions or confirmed vulnerabilities.
- Severity scoring is heuristic and requires human interpretation.
- Scanning is synchronous.
- SQLite records are not encrypted by the application.
- Analyst notes do not provide a tamper-resistant audit trail.
- The application is not intended to replace enterprise security monitoring platforms.

## Repository Structure

```text
.
├── .streamlit/
│   └── config.toml
├── benchmarks/
│   ├── __init__.py
│   ├── benchmark_analysis.py
│   ├── benchmark_database.py
│   ├── benchmark_results.txt
│   ├── database_results.txt
│   └── README.md
├── enhanced/
│   ├── __init__.py
│   ├── __main__.py
│   ├── analysis.py
│   ├── database.py
│   ├── migrations.py
│   ├── models.py
│   ├── scanner.py
│   └── schema.sql
├── original/
│   └── Port_Scanner.py
├── tests/
├── .gitignore
├── dashboard.py
├── requirements.txt
├── test_results.txt
└── README.md
```

## Original Artifact

The original port scanner is preserved in the [original directory](original/Port_Scanner.py) to demonstrate the progression from the initial artifact to the enhanced capstone application.

## Academic Context

This project was developed for CS 499: Computer Science Capstone at Southern New Hampshire University.

It demonstrates competency across three technical enhancement categories:

1. Software Engineering and Design
2. Algorithms and Data Structures
3. Databases

The project also reflects an interest in cybersecurity, security operations, investigative analysis, and secure software development.

## Author

**Angel Silva**

Computer Science Capstone Project

GitHub: [stardorri](https://github.com/stardorri)
