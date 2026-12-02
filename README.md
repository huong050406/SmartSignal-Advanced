# SmartSignal
### A Technical Analysis, Pattern Recognition and Research Platform for the Vietnamese Stock Market

SmartSignal is a research-oriented stock market analysis platform designed to organize historical market data, identify technical chart patterns, evaluate trading signals and study historical trade outcomes.

The project combines **Python, Streamlit, SQLite and SSI FastConnect API** in a modular workflow from market-data collection to technical analysis, signal scoring, historical simulation and data auditing.

> **Project status:** Academic and personal research project. The application is not an automated trading system and does not provide guaranteed investment returns.

---

## 1. Project Overview

Technical analysis often requires users to combine multiple indicators, inspect chart structures, recognize patterns and evaluate whether historical signals were meaningful.

SmartSignal aims to make this workflow more systematic by providing:

- Historical OHLCV data collection and local storage.
- Technical indicators, Pivot points and divergence analysis.
- S7/S8 chart-pattern recognition.
- A learning environment for studying historical pattern examples.
- Stock screening and chart analysis.
- Multi-factor signal evaluation.
- Event-level historical trade simulation.
- Data and pipeline consistency auditing.

The system is designed with an emphasis on traceability, reproducibility and transparent research assumptions.

## 2. Core Features

| Module | Main responsibilities |
|---|---|
| D1 – Data | Collect and manage market data from SSI FastConnect |
| D2 – Indicators | Calculate technical indicators, Pivot points and divergence events |
| D3 – Patterns | Detect and track S7/S8 chart-pattern events |
| D4 – Pattern Academy | Explore and study historical pattern examples |
| D5 – Smart Radar | Screen stocks and inspect chart structures |
| D6 – Confluence | Evaluate signals using multiple technical factors |
| D7 – Trade Lab | Simulate historical trades and analyze outcomes |
| D8 – Audit | Check data integrity and consistency across processing stages |

### Pattern Recognition

The main recognition scope contains 32 patterns:

- 19 S8 patterns.
- 13 S7 patterns.

The educational library contains an additional 68-pattern catalog:

| Category | Number |
|---|---:|
| Official S8 patterns | 19 |
| Extended S8 research patterns | 24 |
| Advanced patterns | 15 |
| Harmonic patterns for learning | 10 |
| **Total educational catalog** | **68** |

The extended research, advanced and Harmonic categories should not be interpreted as 49 additional production-ready recognition algorithms.

### Main User-facing Modules

- **Smart Radar:** stock screening and signal observation.
- **Chart Analyzer:** visual inspection of price structures and technical indicators.
- **Pattern Academy:** pattern education and historical examples.
- **S8 Expansion:** extended pattern research and exploration.
- **D6 Confluence:** multi-factor signal evaluation.
- **Trade Lab:** historical event-level strategy analysis.

## 3. System Architecture

```text
                 SSI FastConnect API
                          |
                          v
                  D1 - Data Collection
                          |
                          v
                     SQLite DB
                          |
          +---------------+---------------+
          |               |               |
          v               v               v
     D2 - Indicators  D3 - Patterns   Historical Data
          |               |
          +-------+-------+
                  |
                  v
          D4 - Pattern Academy
                  |
                  v
          D5 - Smart Radar
                  |
                  v
          D6 - Signal Evaluation
                  |
                  v
          D7 - Trade Lab
                  |
                  v
          D8 - Data Audit
                  |
                  v
          Streamlit Application
```

D1–D8 represent connected processing stages, not eight independent predictive models.

For additional details, see:

- [System Architecture](docs/ARCHITECTURE.md)
- [Research Methodology](docs/METHODOLOGY.md)
- [Windows Installation Guide](docs/SETUP_WINDOWS.md)

## 4. Technology Stack

| Technology | Role |
|---|---|
| Python | Main programming language |
| Streamlit | Interactive web application |
| SQLite | Local relational database |
| Pandas | Data manipulation |
| NumPy | Numerical computation |
| Plotly | Interactive financial charts |
| Requests | HTTP communication |
| WebSocket Client | WebSocket communication |
| Pytest | Automated testing |

## 5. Repository Structure

```text
SmartSignal-Advanced/
|-- app.py                       # Streamlit entry point
|-- requirements.txt
|-- src/
|   |-- apps/                    # Dashboard pages
|   |-- data/smartsignal.db       # Bundled demo database (Git LFS)
|   |-- engine/                   # Indicators and signal scoring
|   |-- patterns/                 # Pattern detection and education
|   `-- pipeline/                 # Data synchronization and processing
|-- docs/
|-- research/
|-- tests/
`-- tools/
```

## 6. Installation and Quick Start

1. [Download the full project ZIP](https://github.com/huong050406/SmartSignal-Advanced/archive/refs/heads/main.zip) and extract it.
2. Install Python 3.12 if needed. Open PowerShell in the extracted folder that contains `app.py`.
3. Run the following commands. Internet access is needed to install dependencies.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8504
```

Open [the dashboard on localhost](http://localhost:8504). The ZIP includes `src/data/smartsignal.db` (about 446 MB after extraction), with historical data through 2 December 2026. Viewing the dashboard requires no SSI account, API key, or separate data download.

If you use `git clone`, install Git LFS before cloning so Git retrieves the bundled database.

## 7. Daily Processing Pipeline

Run these optional maintenance commands from the repository root after installing dependencies.

```powershell
.\.venv\Scripts\python.exe -m src.pipeline.daily_pipeline --status
.\.venv\Scripts\python.exe -m src.pipeline.daily_pipeline --apply
.\.venv\Scripts\python.exe -m src.pipeline.daily_pipeline --rebuild
```

The status command is read-only. Apply uses SSI credentials to fetch updates. Rebuild uses existing SQLite data. Back up the database before applying updates or rebuilding.

## 8. Historical Research and Trade Lab

Trade Lab evaluates historical confirmed pattern events using an event-level simulation framework.

The documented D7 simulation assumptions include:

| Parameter | Research assumption |
|---|---|
| Entry | Next trading session open |
| Stop loss | 1.5 × ATR |
| Risk/reward | 1:2 |
| Target | 3.0 × ATR |
| Maximum holding period | 20 trading sessions |
| Transaction cost assumption | 10 bps per side |
| Same-bar stop/target ambiguity | Stop-first |
| Incomplete future horizon | Excluded or marked censored |

These are historical research assumptions, not recommendations for actual trading.

The simulation does not represent a fully funded portfolio. Trades may overlap, and hypothetical short positions do not represent ordinary spot-market execution in Vietnam.

See [METHODOLOGY.md](docs/METHODOLOGY.md) for definitions, assumptions and limitations.

## 9. Data and Security

The repository includes a SQLite snapshot for the dashboard demo. SSI FastConnect credentials are required for authenticated data updates. Store them in local environment variables or a local `.env` file. Keep API keys, secrets, tokens and local backups out of Git.

## 10. Testing and Quality Assurance

The project includes:

- Python source files and modular processing scripts.
- Audit utilities for data consistency.
- D8 validation reports.
- Test files under `tests/`.
- Historical simulation outputs generated locally.

A successful syntax check does not prove that all analytical algorithms are correct. Database-dependent tests and application-level checks must be evaluated separately.

Historical audit results should always be reported with their corresponding data date and software version.

## 11. Limitations

- Technical patterns are observations of historical price structures, not guarantees of future price movements.
- Pattern recognition can produce false positives and false negatives.
- Market-data quality, corporate actions and price adjustments can affect historical analysis.
- Event-level trade results do not account for portfolio capital constraints or overlapping position management.
- Hypothetical short-side results are not equivalent to executable Vietnamese spot-market trades.
- Transaction-cost assumptions may differ from actual brokerage charges, taxes and slippage.
- Historical backtests do not guarantee future performance.

## 12. Disclaimer

SmartSignal is an academic and personal research project.

It is intended for educational purposes, technical analysis exploration and historical strategy evaluation. It does not provide personalized investment advice, execute live orders or guarantee investment performance.

Users should independently verify market data, methodology and trading risks before making any financial decision.

## 13. Author and Repository

**Project:** SmartSignal  
**Data provider:** SSI FastConnect  
**Application:** Python / Streamlit  
**Database:** SQLite  
**Repository:** [github.com/huong050406/SmartSignal-Advanced](https://github.com/huong050406/SmartSignal-Advanced)

---

*SmartSignal – From market data to structured technical analysis and historical research.*
