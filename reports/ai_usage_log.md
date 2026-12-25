
# Zippto Night Owl — AI judgment log

## Tools and scope
- ChatGPT: proposed project structure, cleaning pipeline, SQL, statistical tests, forecasting, Streamlit code and report drafting.
- Groq: selected by project owner for the natural-language data assistant. The chat's generated SQL and returned results should be visible to the evaluator.

## Validation evidence
| AI-assisted work | Check | Evidence |
|---|---|---|
| Cleaning | Normalize source timestamps and city aliases, check duplicate business fields, reconcile row counts | 340,249 raw → 336,547 deduplicated → 335,647 non-test → 316,981 delivered; 3,702 duplicates; 102,224 UTC rows. |
| Refund linkage | Strip -R from refund IDs and reconcile positive linked amount to deduplicated negative GMV | 10,005 unique refunds; Q2 and Q9 use net GMV and refunded GMV. |
| Unit economics | Compare formula to cost sheet and reconcile complete calendar | 16 × 56 × INR 2,300 = INR 2,060,800; day CM/order 97.17, night -21.52. |
| Experiment | Retain zero-order users, check SRM and city balance, estimate customer-level CIs and Holm-adjusted p-values | 42,000 assigned; 14.85% frequency lift; total CM/user difference -14.16, CI [-20.39, -7.93]. |
| Forecast | Four rolling validation windows; select model by MAE | One model per city; forecast period 23 Nov–20 Dec 2026. |
| Dashboard / assistant | Compare unfiltered KPIs with answer table; inspect SQL and results; test filters, unsupported requests and secret handling | Public deployment and end-to-end verification remain pending. |

## Actual AI error and correction
ChatGPT's preliminary city profitability benchmark gave Hyderabad night contribution margin/order as INR -52.12. The executed DuckDB output in margin_by_city_band.csv and Q7 is INR -52.14. The preliminary figure was not the final SQL result. We corrected it in the report and CFO memo, and use exported SQL results as the source of truth.

A second interpretation issue: ChatGPT previously treated the fee-waiver experiment's daytime spillover analysis as completion of the night-user/daytime-order bonus. The experiment compares assigned arms, not night adopters versus non-adopters. The report labels the former correctly and does not claim an adopter-cohort result.

## Human judgment and limitations
- The official goods-margin formula is taken from the supplied cost sheet; refund adjustment is a separate sensitivity assumption.
- The experiment tests free delivery, not the causal impact of launching night operations. Shared fixed-cost allocations complicate causal margin interpretations.
- Statistical uncertainty, multiple testing, short forecast history and potential service effects are visible in the report.
- Never expose the Groq key. Limit the assistant to safe, read-only aggregate queries; validate outputs and acknowledge unsupported questions.
- This log records checks supported by the supplied report summary and the conversation. Before submitting, personally verify local tests and the dashboard and update this log with actual testing details.

### AI Error — Incorrect SQL Generation

During live dashboard testing, the Groq chatbot
generated a filter using hour_band = '00-04'.

The actual database stores this category as 'Night'.
Consequently, the query returned no results.

The chatbot also selected total contribution margin
instead of margin per order.

Correction:
- Added valid database category values to the prompt.
- Clarified business metric definitions.
- Compared generated SQL with the verified Q7 query.
- Retested against the expected Hyderabad result
  of INR -52.14 per order.

  ### AI Business Intelligence Assistant

- Powered by Groq.
- Natural-language question answering.
- Access to 31 approved analytical sources.
- Covers profitability, customer behaviour, experiments,
  forecasting, refunds and delivery performance.
- Provides supporting data and verified SQL where available.
- Prevents arbitrary AI-generated SQL execution.