
# Zippto Night Owl Analytics

### Are late-night orders making or losing money?

An end-to-end data analytics and generative AI project
developed for AccioJob India AI Open 2026.

## Project Links

- [Live Dashboard](https://zippto-night-owl-souvik.streamlit.app/)
- [Business Report](reports/final_report.pdf)
- [CFO Memo](reports/cfo_memo.pdf)
- [Business Questions and Answers](reports/answer_table.csv)
- [AI Judgment Log](reports/ai_usage_log.md)

## Business Problem

Zippto introduced midnight-to-4 AM grocery delivery
across four Indian cities and randomly offered free
delivery to half its customers.

This project evaluates whether late-night operations
and free delivery create sustainable business value.

## Key Findings

| Metric | Result |
|---|---:|
| Cleaned delivered orders | 316,981 |
| Post-launch night orders | 29,343 |
| Night order share | 16.89% |
| Night contribution margin/order | -INR 21.52 |
| Day contribution margin/order | INR 97.17 |
| Total night contribution loss | INR 631,513.43 |
| Night repeat rate | 85.72% |
| Free-delivery demand lift | 14.85% |
| Total margin effect per assigned user | -INR 14.16 |

## Recommendation

Do not expand blanket free delivery.

Prioritize a controlled paid-delivery pilot in Bengaluru
and Mumbai, evaluate store consolidation in Hyderabad
and Gurugram, and test alternative promotional strategies.

High customer repeat rates are encouraging but do not
establish long-term causal loyalty benefits.

## Features

- Reproducible data cleaning pipeline
- Automated data quality validations
- DuckDB analytical database
- All 12 business questions answered using SQL
- City, hour and weekly unit economics
- Customer-level A/B experiment analysis
- Statistical significance and confidence intervals
- Customer segmentation and repeat behaviour
- Four-week city-level demand forecasting
- Interactive Streamlit dashboard
- Groq-powered natural-language data assistant

## Technology Stack

Python, Pandas, NumPy, DuckDB, SQL, SciPy,
Statsmodels, Scikit-learn, Plotly, Streamlit,
Groq, Jupyter and GitHub.

## Project Structure

    zippto-night-owl/
    ├── dashboard/
    ├── data/
    ├── notebooks/
    ├── outputs/
    ├── reports/
    ├── sql/
    ├── src/
    ├── tests/
    ├── requirements.txt
    └── README.md

## Local Installation

Clone the repository:

    git clone https://github.com/souvik-1068/zippto-night-owl-analytics.git
    cd zippto-night-owl-analytics

Create a Python virtual environment and install:

    pip install -r requirements.txt

Download the official Zippto Night Owl v1.1 dataset
from the competition brief and extract its files
into data/raw/.

## Reproduce the Analysis

Run the following commands in order:

    python src/clean_data.py
    python src/build_database.py
    python src/unit_economics.py
    python src/business_questions.py
    python src/experiment.py
    python src/forecast.py

## Run Automated Tests

    python -m pytest tests/ -v

## Launch Dashboard

    streamlit run dashboard/app.py

## AI Assistant Configuration

Configure your Groq API credentials privately
in .streamlit/secrets.toml.

Never commit API credentials to GitHub.

## Methodology

- All timestamps standardized to IST.
- Night window: 00:00 to 04:00 IST (exclusive).
- Launch date: 28 September 2026.
- Analysis uses cleaned delivered orders.
- Refunds reconciled against original transactions.
- All eligible store-nights included in costs.
- Customer-level intention-to-treat analysis.
- 95% confidence intervals and Holm correction.
- Rolling-origin forecast validation.

## Limitations

- Eight weeks of post-launch observations.
- Store costs are allocated accounting costs.
- Forecasts assume unchanged operating conditions.
- Randomisation identifies the fee-waiver effect,
  not the causal impact of launching night delivery.

## Dataset

Zippto Night Owl v1.1, provided by AccioJob
India AI Open.

Raw data, local databases and credentials are excluded
from version control.

## Author

Souvik Ghosh

[GitHub Profile](https://github.com/souvik-1068)
