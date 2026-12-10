# TechAbout Python Developer Assessment

This repository contains the completed technical assessment for the **Python Developer** role at **TechAbout**. It is structured into two main parts: a data cleaning pipeline with comprehensive financial/chronological audit logging (**Part A**), and a polite, cached metadata crawler for TECHi.com (**Part B**).

## 📂 Repository Structure

```text
├── Part_A_Data_Cleaning/
│   ├── clean.py               # Main data cleaning and pipeline script
│   ├── clean.csv              # Standardized clean target dataset
│   ├── issues.csv             # Detailed data quality and action audit log
│   └── tests/
│       └── test_clean.py      # Unit tests for domain, money, status, and cycle parsers
├── Part_B_Scraper_Audit/
│   ├── techi_audit.py         # Polite metadata scraper with sitemap discovery & caching
│   ├── techi_articles.csv     # Extracted article metadata dataset (20 articles)
│   └── tests/
│       └── test_techi_dates.py # Unit tests for parsing relative and absolute dates
├── NOTES.md                   # Chronological renewal analysis, rules, and assumptions (As of 2026-08-03)
├── renewals_raw.csv           # Original messy synthetic dataset
└── README.md                  # Project setup, architectural decisions, and tradeoffs
```

---

## ⚙️ Setup & Execution Instructions

### Prerequisites
- **Python 3.10+**
- External packages: `requests`, `beautifulsoup4`, and `pytest` (Optional, only for offline test suites)

To install dependencies:
```bash
pip install requests beautifulsoup4 pytest
```

### Running Part A (Data Cleaning Pipeline)
Navigate to the folder and execute `clean.py` passing the raw dataset file pathway:
```bash
cd Part_A_Data_Cleaning
python clean.py ../renewals_raw.csv
```
This generates `clean.csv` and a granular error/issue tracking log in `issues.csv` alongside a terminal output summarizing status-wise billing volumes.

### Running Part B (TECHi.com Scraper Audit)
Navigate to the scraper folder and execute `techi_audit.py`:
```bash
cd Part_B_Scraper_Audit
python techi_audit.py
```
This discovers URLs dynamically from `robots.txt` and exports article metadata cleanly into `techi_articles.csv`.

### Running Unit Tests
Execute the offline testing suites from the repository root using `pytest`:
```bash
pytest -v
```

---

## 🧠 Architectural Decisions & Tradeoffs

### Part A: Data Standardization & Deduplication
- **Strict Validation vs Lossless Tracking**: Dropping rows was limited strictly to cases where the canonical domain was missing or the renewal date (`renews_on`) was completely unparseable. All other anomalies (e.g., negative values, invalid registration dates, non-PKR currencies) were retained with fields left blank or flagged explicitly in `issues.csv` to ensure 100% transparency.
- **Duplicate Strategy**: Duplication was defined across all normalized data points. Identical entries with matching amounts are auto-merged. For potential duplicates with conflicting prices, both rows are intentionally kept and logged in the issues file to prevent critical revenue leaks.

### Part B: Polite Scraper Auditing
- **Dynamic Discovery**: The scraper respects crawlers by downloading `robots.txt` dynamically to check allowed paths and extract sitemaps instead of using hardcoded target endpoints.
- **Politeness Guidelines**: Integrated a **1-second throttle interval** between consecutive HTTP requests, customized an explicit `User-Agent` indicating author credit, and implemented a robust **local disk cache** (`techi_cache/` retaining records for 7 days) to minimize server stress during repetitive testing sessions.
- **Defensive Parsing**: Used fallback logic to retrieve publication dates from semantic JSON-LD structures, HTML Meta properties (`og:title`, etc.), and `<time>` tags to combat structural layout drift.

---

## 📈 Future Improvements & Scalability
1. **Dynamic Currency Conversion**: Integrate a lightweight, cached exchange rate API to process foreign billing records (e.g., USD) rather than excluding them.
2. **Continuous Integration**: Configure a GitHub Actions workflow to run pytest suites on every push.
3. **Asynchronous Scraping**: Implement a polite, throttled asynchronous connection client (e.g., `aiohttp`) to scale crawling operations securely for larger sites.
