# 🌙 Zippto Night Owl Analytics

### Are late-night orders making or losing money?

An end-to-end business intelligence and Gen AI analytics
project developed for **AccioJob India AI Open**.

## Live Project
- [Live Dashboard](https://zippto-night-owl-souvik.streamlit.app/)
- [Business Report](reports/final_report.pdf)
- [CFO Decision Memo](reports/cfo_memo.pdf)
- [12 Business Questions and SQL Answers](reports/answer_table.csv)
- [AI Usage and Validation Log](reports/ai_usage_log.md)

## Business Problem

Zippto, a 10-minute grocery delivery platform, introduced
midnight-to-4 AM delivery across four cities.

A randomly assigned customer group received free delivery.

The objective is to evaluate whether night delivery creates
sustainable financial value and whether free delivery
improves demand without sacrificing profitability.

## Key Findings

| Metric | Result |
|---|---:|
| Raw transaction rows | 340,249 |
| Clean delivered orders | 316,981 |
| Post-launch night orders | 29,343 |
| Night order share | 16.89% |
| Night contribution margin per order | -₹21.52 |
| Day contribution margin per order | ₹97.17 |
| Total night contribution loss | Approximately ₹6.32 lakh |
| Night customer repeat rate | 85.72% |
| Free-delivery demand lift | 14.85% |
| Total margin treatment effect per assigned user | -₹14.16 |
| Worst-performing night city | Hyderabad |

## Business Recommendation

Do not expand blanket free delivery under the current
operating economics.

Instead:

- Test targeted promotions and minimum basket requirements.
- Review individual night-store profitability.
- Evaluate operational cost reductions.
- Monitor customer retention and promotional novelty.
- Use break-even scenarios before expanding night operations.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Analytical pipeline |
| Pandas and NumPy | Cleaning and transformation |
| DuckDB | Analytical database and SQL |
| SciPy and Statsmodels | Statistical experiment analysis |
| Scikit-learn | Forecast evaluation |
| Plotly | Interactive visualisations |
| Streamlit | Business intelligence dashboard |
| Groq | Natural-language data assistant |
| Pytest | Automated data validation |
| Git and GitHub | Version control |

## Project Architecture

```mermaid
flowchart TD

    A[Raw Zippto Dataset] --> B[Data Quality Audit]
    B --> C[Python Cleaning Pipeline]
    C --> D[Processed Parquet Files]
    D --> E[(DuckDB Analytical Database)]

    E --> F[Unit Economics]
    E --> G[12 Business Questions]
    E --> H[AB Experiment]
    E --> I[Demand Forecast]
    E --> J[Customer Behaviour]

    F --> K[Verified Analytical Outputs]
    G --> K
    H --> K
    I --> K
    J --> K

    E --> L[Streamlit Dashboard]
    K --> L
    K --> M[Groq Data Assistant]
    M --> L

    K --> N[Business Report]
    K --> O[CFO Decision Memo]

    L --> P[Public Deployment]
```

## Dashboard Modules

1. Executive Overview
2. Unit Economics
3. City Analysis
4. A/B Experiment
5. Customer Behaviour
6. Demand Forecast
7. Ask the Data
8. Profitability Simulator
9. Store Recommendations
10. Customer Retention Cohorts


## Dashboard Preview

### Executive Dashboard

![Executive Dashboard](assets/screenshots/home.png)

### Unit Economics

![Unit Economics](assets/screenshots/economics.png)

### A/B Experiment

![Experiment Analysis](assets/screenshots/experiment.png)

### Profitability Simulator

![Profitability Simulator](assets/screenshots/simulator.png)

### Customer Retention

![Retention Cohorts](assets/screenshots/retention.png)

### Gen AI Assistant

![AI Assistant](assets/screenshots/ai_assistant.png)


## Analytical Features

### Data Quality

- Standardisation of city aliases.
- UTC-to-IST timestamp conversion.
- Transaction-level duplicate detection.
- Test and cancelled order exclusion.
- Refund reconciliation.
- Referential integrity validation.

### Unit Economics

Contribution margin is calculated using the supplied
cost-sheet definition:

Net Revenue = 22% × (GMV − Discount) + Delivery Fee

Contribution Margin = Net Revenue − Rider Cost
− Packaging Cost − Night Store Cost

All eligible store-nights are included, even when
no orders occur.

Refund-adjusted margin is available as a sensitivity analysis.

### Experiment Analysis

- Customer-level intention-to-treat analysis.
- Sample ratio mismatch checks.
- Pre-launch behaviour balance.
- Standardised mean differences.
- Statistical significance and confidence intervals.
- Customer-level bootstrap analysis.
- Weekly novelty effect analysis.
- Incremental variable contribution margin.
- Delivery fee verification.

### Customer Retention

Weekly cohort analysis measures whether night customers
return after their first observed night order.

Unobserved future cohort weeks are excluded rather than
treated as zero retention.

### Demand Forecasting

Four-week city-level night demand forecasts using:

- Seasonal Naive
- Moving Average
- Holt-Winters

Models are selected using rolling-origin validation
and Mean Absolute Error.

### Profitability Simulator

Interactive scenario analysis covering:

- Additional delivery fees
- Changes in night demand
- Rider cost savings
- Night-store cost reductions
- Break-even demand
- Projected contribution margin

These are assumption-based scenarios rather than
causal predictions of customer demand.

### Store Recommendations

Store-level performance analysis classifies stores as:

- Continue
- Optimise
- Review

Recommendations consider contribution margin, break-even
demand and assumed avoidable operating costs.

### Gen AI Data Assistant

The Groq-powered assistant supports:

- Natural-language business questions
- Approved analytical data retrieval
- Verified SQL and supporting evidence
- Conversation memory
- Interactive charts
- Suggested follow-up questions
- Downloadable evidence

The assistant cannot execute arbitrary AI-generated SQL.

## Project Structure

```text
zippto-night-owl/
├── .streamlit/
│   └── config.toml
├── dashboard/
│   ├── app.py
│   ├── bootstrap.py
│   ├── utils.py
│   └── pages/
├── data/
│   ├── raw/
│   └── processed/
├── notebooks/
├── outputs/
│   ├── business_questions/
│   ├── experiment/
│   ├── experiment_validation/
│   └── forecast/
├── reports/
│   ├── final_report.pdf
│   ├── cfo_memo.pdf
│   ├── answer_table.csv
│   ├── data_quality_audit.csv
│   └── ai_usage_log.md
├── sql/
├── src/
├── tests/
├── .gitignore
├── requirements.txt
└── README.md
```

## Local Installation

### 1. Clone the repository

```bash
git clone https://github.com/souvik-1068/zippto-night-owl-analytics.git
cd zippto-night-owl-analytics
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

Linux or macOS:

```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Prepare the dataset

Download the Zippto Night Owl v1.1 dataset from the
official competition link and extract the supplied
files into `data/raw/`.

Raw data and generated local databases are excluded
from version control.

### 5. Execute the pipeline

```bash
python src/clean_data.py
python src/build_database.py
python src/unit_economics.py
python src/business_questions.py
python src/experiment.py
python src/forecast.py
python src/experiment_validation.py
```

### 6. Run automated tests

```bash
python -m pytest tests/ -v
```

### 7. Configure the optional AI assistant

Create `.streamlit/secrets.toml` with:

```toml
GROQ_API_KEY = "YOUR_GROQ_API_KEY"
GROQ_MODEL = "YOUR_SUPPORTED_GROQ_MODEL"
```

Never commit credentials to GitHub.

### 8. Launch the dashboard

```bash
streamlit run dashboard/app.py
```

## Limitations

- Only eight weeks of post-launch observations are available.
- The experiment estimates the effect of free delivery,
  not the causal impact of introducing night delivery.
- Observational retention and night-adopter comparisons
  do not establish causation.
- Forecasts assume broadly unchanged operating conditions.
- Simulator results depend on manually specified assumptions.
- Allocated accounting costs and avoidable incremental costs
  represent different financial concepts.
- AI answers require validation against supporting evidence.

## AI Judgment

Generative AI was used for code development, SQL assistance,
statistical workflows, debugging and dashboard design.

All important analytical findings are checked against
executed SQL results and data reconciliation tests.

During testing, the AI generated an incorrect hour-band
filter and confused total margin with margin per order.
The assistant was subsequently redesigned to retrieve
approved analytical results instead of executing arbitrary
generated SQL.

See [AI Usage Log](reports/ai_usage_log.md) for details.

## Author

**Souvik**

AccioJob India AI Open — Data Analyst (Gen AI)

[GitHub Profile](https://github.com/souvik-1068)
