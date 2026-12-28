# AI-Powered Self-Service Business Intelligence Platform
## Complete Development Master Guide

**Project title:** Design and Development of an AI-Powered Self-Service Business Intelligence Platform Using Automated Data Understanding and Context-Aware Natural Language Querying

**Programme:** BSc (Hons) Computer Science – Artificial Intelligence and Data Science  
**Project type:** Final-year software development and applied data science project  
**Primary users:** Small-business owners and other non-technical business users

---

# 1. Project Overview

## 1.1 What the system will do

The system is a web-based self-service Business Intelligence (BI) platform. A user uploads a supported structured dataset, such as CSV, Excel or JSON. The system profiles the data, explains the likely meaning of its columns, identifies data-quality problems and suggests corrections. The user can review and approve cleaning suggestions.

After confirming the dataset structure, the user can ask business questions in plain English, for example:

- Which products generated the highest revenue?
- What were the monthly sales trends?
- Which product category had the lowest sales?
- Which month had the highest number of orders?
- What is the average order value by region?

An AI language model converts the question into a candidate SQL query using the confirmed dataset schema and business definitions. The backend validates the SQL before executing it in a read-only analytical environment. The system displays the result as a table and suitable charts.

A separate retail forecasting module uses historical sales data to predict future sales. It compares a simple baseline with a Random Forest model and uses SHAP to explain which input features influenced predictions.

## 1.2 Main contribution

Natural-language-to-SQL and AI-assisted BI already exist in commercial and research systems. This project does not claim to invent those technologies. Its contribution is to develop and evaluate one guided workflow that combines:

1. Automated data profiling and suggested business-column meanings.
2. Data-quality assessment and user-reviewed, reversible cleaning suggestions.
3. Context-aware natural-language-to-SQL generation.
4. Backend SQL validation and read-only execution controls.
5. Interactive analytical dashboards.
6. Retail sales forecasting with explainability.

## 1.3 Core user journey

1. User registers and signs in.
2. User creates a workspace.
3. User uploads a CSV, Excel or JSON file.
4. Backend checks file type, size and structure.
5. System previews and profiles the dataset.
6. System suggests column types and possible business meanings.
7. User confirms or corrects the suggestions.
8. Data-quality engine reports missing values, duplicates, inconsistent formats, invalid types and possible outliers.
9. User reviews suggested cleaning actions.
10. System applies approved changes to a working copy and retains the original upload.
11. Prepared data is registered in DuckDB for analytical queries.
12. User asks a question in English.
13. LLM proposes SQL using the confirmed schema and business context.
14. Backend validates the SQL and enforces read-only restrictions.
15. Approved SQL is executed.
16. Results appear in a table and suitable Plotly visualisation.
17. User can view query history and, where supported, run the retail forecasting workflow.

---

# 2. Scope: Build This First

## 2.1 Mandatory core features

| Feature | Required implementation |
|---|---|
| Authentication | Register, login, logout and protected workspace pages |
| Dataset upload | CSV, Excel (`.xlsx`) and JSON |
| Dataset preview | Show a limited number of rows and columns |
| Data profiling | Column names, inferred types, null counts, unique values and basic statistics |
| Business meaning suggestions | Suggest likely meanings such as date, product, quantity, price, revenue and region |
| User confirmation | Let the user correct column types and business meanings |
| Data-quality report | Missing values, duplicate rows, inconsistent formats, invalid types and possible outliers |
| Cleaning workflow | Preview, approve, apply to a copy, retain original and record actions |
| Natural-language querying | English question to candidate SQL |
| SQL safety | Validate SQL and permit only approved read-only queries |
| Query results | Result table, errors and query history |
| Visualisation | Suitable Plotly charts |
| Forecasting | Retail sales forecast using a baseline and Random Forest |
| Explainability | SHAP feature-contribution explanation |
| Evaluation | Accuracy, safety, performance and usability tests |

## 2.2 Optional features: only after the core works

- A read-only connector to one relational database.
- Retrieval-Augmented Generation (RAG) over business glossary documents.
- Additional forecasting models.
- Tamil natural-language query support for a small, verified set of patterns.
- More advanced user roles and sharing.

Do not make optional features a dependency for completing the core project.

## 2.3 Out of scope

- Supporting every possible file format.
- Guaranteed understanding of every dataset.
- Unrestricted SQL or database administration.
- Automatic modification of the original uploaded file.
- Speech recognition.
- A multilingual conversational assistant as a core requirement.
- Training a large language model from scratch.
- Guaranteed forecasting accuracy for every business dataset.

---

# 3. Recommended Technology Stack

| Layer | Recommended technology | Responsibility |
|---|---|---|
| Frontend | React.js + Vite | User interface |
| Styling | Tailwind CSS or Bootstrap | Responsive interface |
| Charts | Plotly.js / React Plotly | Interactive charts |
| Backend API | Python + FastAPI | Business logic and API |
| Data processing | Pandas, NumPy | Loading, profiling and cleaning |
| Analytical SQL | DuckDB | Query uploaded structured datasets |
| Metadata database | PostgreSQL | Users, workspaces, dataset metadata, query history and audit logs |
| SQL parser | SQLGlot | Parse and inspect generated SQL |
| Baseline and ML | scikit-learn | Baseline and Random Forest forecasting |
| Explainable AI | SHAP | Feature contribution explanations |
| Validation | Pydantic | API request and response validation |
| Testing | Pytest, HTTPX, Playwright or equivalent | Backend, API and browser tests |
| Version control | Git + GitHub | Source control and project history |
| Containers | Docker / Docker Compose | Reproducible local deployment |
| LLM integration | Provider adapter | Switch between local and hosted language models |

**Important design decision:** Keep the LLM provider separate from the BI application. The application should be able to change from a local model to a hosted provider without rewriting the SQL validation or execution system.

---

# 4. System Architecture

```text
                        React Frontend
                             |
                         FastAPI API
                             |
       +---------------------+----------------------+
       |                     |                      |
 Authentication        Dataset Service         BI Query Service
       |                     |                      |
 PostgreSQL           File Validation          LLM Provider Adapter
                             |                      |
                       Pandas Loader          Candidate SQL
                             |                      |
                     Profiling Engine          SQLGlot Parser
                             |                      |
                    Data Quality Engine       SQL Safety Validator
                             |                      |
                    User-approved Cleaning    Read-only DuckDB
                             |                      |
                       DuckDB Data <---------------+
                             |
                 Forecasting and SHAP Service
                             |
                    Plotly Result Responses
```

## 4.1 Main backend modules

Create separate modules rather than placing all logic in one large Python file.

- `auth`: authentication and authorisation.
- `users`: user profile and account functions.
- `workspaces`: workspace creation and ownership.
- `datasets`: upload, storage, listing and deletion.
- `data_loader`: CSV, Excel and JSON parsing.
- `profiling`: schema, statistics and column suggestions.
- `data_quality`: issue detection and quality scores.
- `cleaning`: proposed actions, previews and approved transformations.
- `llm`: provider interface and provider implementations.
- `text_to_sql`: prompt creation and SQL generation.
- `sql_security`: SQL parsing, policy checks and query limits.
- `query_execution`: controlled DuckDB execution.
- `visualisation`: chart recommendations and response formatting.
- `forecasting`: time-series preparation, baseline and Random Forest.
- `explainability`: SHAP calculations.
- `audit`: query and cleaning action records.

---

# 5. Suggested Repository Structure

```text
ai-self-service-bi/
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   ├── components/
│   │   ├── features/
│   │   │   ├── auth/
│   │   │   ├── dashboard/
│   │   │   ├── datasets/
│   │   │   ├── data-quality/
│   │   │   ├── ai-query/
│   │   │   └── forecasting/
│   │   ├── layouts/
│   │   ├── pages/
│   │   ├── hooks/
│   │   └── App.jsx
│   └── package.json
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── repositories/
│   │   └── main.py
│   ├── tests/
│   ├── uploads/
│   ├── requirements.txt
│   └── .env.example
├── data/
│   ├── sample/
│   └── processed/
├── docs/
│   ├── architecture.md
│   ├── dataset-card.md
│   ├── evaluation-plan.md
│   └── user-guide.md
├── scripts/
├── docker-compose.yml
├── .gitignore
└── README.md
```

Do not commit uploaded datasets containing personal or confidential information, API keys, passwords, database files or `.env` files to Git.

---

# 6. Data Sources and Dataset Plan

## 6.1 Dataset types to collect

Use a small, well-understood collection of public or synthetic datasets. The project should demonstrate that the platform can work with different business domains, not only one fixed retail file.

| Dataset | Example columns | What to demonstrate |
|---|---|---|
| Retail sales | Order ID, Order Date, Product, Category, Quantity, Unit Price, Revenue, Region | Revenue, product performance and sales forecasting |
| Inventory | Product ID, Product Name, Stock Quantity, Reorder Level, Warehouse | Low stock and inventory analysis |
| Customer orders | Customer ID, Order ID, Order Date, Order Value, Region | Order trends and customer-level summaries |
| Supermarket transactions | Invoice, Date, Item, Quantity, Unit Price, Branch | Category and branch analysis |
| Employee records (synthetic or suitably anonymised) | Employee ID, Department, Join Date, Salary Band, Status | Non-retail profiling and quality checks |

Do not use personal or sensitive data unless necessary, authorised and covered by ethics approval. Synthetic employee data is safer for a student prototype.

## 6.2 Public dataset sources to investigate

Check the licence and terms on the individual dataset page before downloading or redistributing any dataset.

- **Kaggle:** https://www.kaggle.com/datasets  
  Search for retail sales, supermarket sales, inventory and e-commerce datasets. Dataset licences vary; do not assume all Kaggle datasets are open for every use.
- **UCI Machine Learning Repository:** https://archive.ics.uci.edu/  
  Useful for structured datasets and documented research datasets. Check the licence and citation requirements for each dataset.
- **Google Dataset Search:** https://datasetsearch.research.google.com/  
  A search engine for datasets; it is not itself a licence. Follow the source link and inspect the original terms.
- **World Bank Open Data:** https://data.worldbank.org/  
  Useful for country-level economic and development indicators. Check the applicable terms and attribution requirements.
- **Our World in Data:** https://ourworldindata.org/  
  Useful for documented public datasets. Check the licence and source attribution for the particular chart or dataset.
- **Government open-data portals:** use the official portal for the country and subject area. Terms differ by portal and dataset.

## 6.3 Dataset selection checklist

Before selecting a dataset, record:

- Dataset title and original source URL.
- Publisher or creator.
- Download date and dataset version.
- File format and approximate size.
- Licence and permitted use.
- Required attribution or citation.
- Whether personal or sensitive data is present.
- Number of rows and columns.
- Meaning of important columns.
- Missing-value and duplicate patterns.
- Whether there is a valid date column for forecasting.
- Whether the dataset is suitable for the planned evaluation questions.

Create a dataset card for every dataset. Do not combine datasets with incompatible meanings without documenting the transformation.

## 6.4 Recommended initial dataset set

Start with:
1. One retail sales dataset with a valid date column for forecasting.
2. One inventory or supermarket dataset for a second business use case.
3. One small synthetic dataset deliberately containing missing values, duplicate rows, inconsistent date formats and incorrect data types for testing data-quality functions.

Use the same retail dataset for the initial end-to-end demonstration. Add the second real dataset after the first workflow is stable.

---

# 7. Data Upload and Preparation

## 7.1 Upload validation

The backend must:
- Accept only `.csv`, `.xlsx` and `.json` initially.
- Enforce a configurable maximum file size.
- Generate a server-side random storage name.
- Never trust the original filename or MIME type alone.
- Reject unsupported or malformed files with a clear message.
- Store files outside the publicly served frontend directory.
- Associate each upload with the authenticated user and workspace.
- Avoid executing formulas, macros or embedded content.
- Apply safe parsing options and resource limits.

For Excel, initially support ordinary `.xlsx` worksheets. Let the user select a worksheet when a workbook has multiple sheets.

For JSON, document whether the first version accepts a JSON array of objects. Reject or clearly report unsupported nested structures rather than silently flattening them incorrectly.

## 7.2 Data loading

Use Pandas for:
- CSV: `read_csv`.
- Excel: `read_excel`.
- JSON: `read_json` or a controlled JSON parser.

Preserve the uploaded original. Load a working DataFrame for profiling and cleaning.

## 7.3 Profiling output

For every column, calculate:
- Original column name.
- Inferred data type.
- Non-null count.
- Missing count and percentage.
- Unique-value count.
- Example values.
- Minimum and maximum for suitable numeric/date columns.
- Mean and median for suitable numeric columns.
- Most frequent values for categorical columns.

Do not send the entire dataset to the LLM. Send only the minimum metadata needed, such as column names, types, a few safe example values and user-confirmed business definitions.

## 7.4 Business meaning suggestions

Use a combination of:
- Column-name rules and synonyms.
- Data-type checks.
- Value-pattern checks.
- Optional LLM suggestions using schema metadata.

Possible semantic roles include:
- Identifier
- Date or timestamp
- Product
- Category
- Quantity
- Unit price
- Revenue or sales amount
- Customer
- Region
- Stock quantity

These are suggestions, not facts. The user must be able to confirm or correct them.

---

# 8. Data-Quality Engine

## 8.1 Issues to detect

| Issue | Detection approach | Example |
|---|---|---|
| Missing values | `isna()` counts and percentages | Blank product category |
| Duplicate rows | `duplicated()` | Repeated transaction |
| Incorrect data type | Compare inferred type with confirmed semantic role | Date stored as text |
| Inconsistent formats | Pattern and normalisation checks | `Colombo`, `colombo`, `COLOMBO` |
| Invalid values | Domain/range rules | Negative quantity where not allowed |
| Potential outliers | IQR or domain thresholds | Unusually high order value |

An outlier is not automatically an error. Report it as a potential issue and let the user decide.

## 8.2 Quality report

For each issue, return:
- Column or row reference.
- Issue type.
- Number of affected records.
- Example values, where safe.
- Explanation.
- Suggested correction.
- Potential effect of the correction.
- Whether the action is reversible.

A simple overall quality score can be included, but document its formula. Do not present it as a universal measure of dataset quality.

## 8.3 Cleaning workflow

1. Detect issue.
2. Create a suggested action.
3. Show before-and-after preview.
4. Ask the user to approve or reject.
5. Apply the approved change to a working copy.
6. Record the action and affected row/column.
7. Allow undo by restoring the previous working version or reapplying from the original.

Examples:
- Missing numeric value: suggest median or leave unchanged.
- Missing category: suggest `Unknown` or leave unchanged.
- Duplicate row: show duplicate count and ask whether to remove.
- Date format: propose a parse format and report unparsed values.
- Text inconsistency: propose trimming whitespace or standardising case.

Never automatically delete records or overwrite the original upload.

## 8.4 Great Expectations

Great Expectations can be used for selected, explicit validation rules, such as:
- Required columns exist.
- Quantity is non-negative.
- Order date is parseable.
- Revenue is non-negative where appropriate.
- Identifiers are not unexpectedly null.

Use custom Pandas checks for project-specific profiling and cleaning. Do not add a framework merely to increase the technology list; demonstrate why each rule is useful.

---

# 9. Storage and Database Design

## 9.1 DuckDB

Use DuckDB as the analytical query engine for uploaded datasets. Register or load the prepared working dataset as a controlled table/view. The query service should expose only the intended dataset or approved views to the generated SQL.

Do not allow a user-generated query to read arbitrary local files or access the host filesystem.

## 9.2 PostgreSQL

Use PostgreSQL for application metadata, not as the main storage engine for every uploaded file.

Suggested tables:

### `users`
- `id`
- `email`
- `password_hash`
- `created_at`

### `workspaces`
- `id`
- `user_id`
- `name`
- `created_at`

### `datasets`
- `id`
- `workspace_id`
- `original_filename`
- `storage_path`
- `file_type`
- `row_count`
- `column_count`
- `status`
- `created_at`

### `dataset_columns`
- `id`
- `dataset_id`
- `column_name`
- `inferred_type`
- `confirmed_type`
- `semantic_role`
- `description`

### `quality_issues`
- `id`
- `dataset_id`
- `column_name`
- `issue_type`
- `affected_count`
- `details`
- `status`

### `cleaning_actions`
- `id`
- `dataset_id`
- `action_type`
- `action_details`
- `approved_by`
- `created_at`

### `query_history`
- `id`
- `workspace_id`
- `dataset_id`
- `question`
- `generated_sql`
- `provider`
- `model`
- `execution_status`
- `latency_ms`
- `created_at`

### `audit_logs`
- `id`
- `user_id`
- `event_type`
- `event_details`
- `created_at`

Use foreign keys, indexes and user/workspace ownership checks. Store password hashes, never plain-text passwords.

---

# 10. LLM and Text-to-SQL Model Strategy

## 10.1 What the LLM is responsible for

The LLM should:
- Interpret the user's English business question.
- Use the confirmed schema and column descriptions.
- Use confirmed business definitions.
- Generate one candidate read-only SQL query.
- Explain briefly what the query is intended to calculate, if useful.

The LLM must **not**:
- Connect directly to the database.
- Execute SQL.
- Decide whether its own SQL is safe.
- Receive the full uploaded dataset by default.
- Receive passwords, API keys or unrelated personal data.

The backend is responsible for validation and execution.

## 10.2 Recommended model options

Use a provider adapter so the project can compare local and hosted models. Model availability, names, context windows, free quotas and terms can change; verify them at implementation time.

### Option A — Local model through Ollama

**Purpose:** Development and offline/local testing without per-token API charges.

- Install Ollama: https://ollama.com/
- Browse available models: https://ollama.com/library
- Start by testing a small quantised instruct model from the Qwen family that is available in Ollama.
- Compare another suitable small code/instruct model if hardware allows.
- Use a model size that runs reliably on the available 16 GB system memory.
- Measure response speed and SQL correctness before choosing the final model.

A local model avoids a hosted API bill, but it is not cost-free in computing resources. Larger models may be slow or fail to fit comfortably in memory. Do not assume that the laptop's integrated graphics provides the same performance as a dedicated NVIDIA GPU.

### Option B — Groq hosted inference

**Purpose:** Fast hosted inference for development and comparison.

- Official site: https://groq.com/
- Developer documentation: https://console.groq.com/docs
- Check the current free-plan model list, rate limits and token quotas in the account dashboard.
- Do not hard-code a model name without checking current availability.

### Option C — OpenRouter

**Purpose:** Access to multiple hosted models through one API interface.

- Official site: https://openrouter.ai/
- Documentation: https://openrouter.ai/docs
- Check which models are marked free at the time of use.
- Free model availability and request limits can change.
- Record the exact provider and model used for every experiment.

### Option D — Google Gemini API

**Purpose:** A further hosted model for comparison.

- Official documentation: https://ai.google.dev/gemini-api/docs
- Check current model availability, free-tier eligibility, regional availability and rate limits.
- Keep API keys in backend environment variables.

### Option E — Other providers

You may evaluate another provider if it offers a suitable documented API and acceptable terms. Do not add many providers before the basic application works.

## 10.3 Recommended development decision

1. Build the provider interface first.
2. Test a small Ollama model locally.
3. Test the same question set with one hosted provider, such as Groq.
4. Optionally compare OpenRouter or Gemini.
5. Choose the model based on measured SQL execution correctness, safe-query compliance, latency, quota reliability and cost.
6. Keep the other providers configurable as fallbacks, not as mandatory dependencies.

There is no reliable promise that a provider will always offer one million free tokens. Providers may limit requests per minute, tokens per minute, daily requests, daily tokens, or trial credits. Check current account-specific terms.

## 10.4 Provider interface

Implement one common function, for example:

```python
def generate_sql(
    question: str,
    confirmed_schema: dict,
    business_context: dict,
    provider_config: dict
) -> dict:
    """
    Return a candidate SQL query and a short explanation.
    This function must not execute SQL.
    """
```

Possible provider implementations:
- `OllamaProvider`
- `GroqProvider`
- `OpenRouterProvider`
- `GeminiProvider`

Return a consistent response shape, for example:

```json
{
  "sql": "SELECT category, SUM(revenue) AS total_revenue FROM uploaded_data GROUP BY category",
  "explanation": "Calculates total revenue for each category.",
  "provider": "provider-name",
  "model": "model-name"
}
```

Treat model output as untrusted input. Parse and validate it before use.

## 10.5 Text-to-SQL prompt design

Give the model:
- The user's question.
- The confirmed table name.
- Allowed column names.
- Confirmed data types.
- User-confirmed business meanings.
- The SQL dialect.
- A strict instruction to return one read-only SELECT query.
- A strict instruction not to invent columns or tables.

Example prompt:

```text
You generate analytical SQL for a business intelligence application.

Return one candidate SQL SELECT query only, using the DuckDB SQL dialect.
Use only the table and columns listed below.
Do not invent table names or column names.
Do not use INSERT, UPDATE, DELETE, DROP, ALTER, CREATE, ATTACH,
COPY, INSTALL, LOAD, or multiple statements.
Do not access local files, remote URLs, extensions or system metadata.
If the question cannot be answered from the supplied schema, return
a structured clarification/error instead of inventing a query.

Confirmed table:
uploaded_data

Schema:
- order_date: DATE; business meaning: order date
- product: VARCHAR; business meaning: product name
- category: VARCHAR; business meaning: product category
- quantity: INTEGER; business meaning: units sold
- revenue: DOUBLE; business meaning: sales revenue

Business definitions:
- Revenue means the recorded sales amount.
- Quantity means the number of units sold.

User question:
Which product category generated the highest revenue?
```

The SQL validator, not this prompt, is the security boundary.

## 10.6 Model evaluation

Prepare 30–50 questions with expected answers across at least two datasets.

Measure:
- SQL parse success.
- Execution success.
- Correct result compared with expected result.
- Correct use of confirmed columns.
- Unsafe-query rejection.
- Response latency.
- Token usage or provider cost, where available.
- Provider quota failures.

Include straightforward, ambiguous, aggregation, date-filtering, sorting and grouping questions. Record failures and improve schema context and prompts.

---

# 11. SQL Security: Critical Implementation Requirement

Never execute raw model output directly.

## 11.1 Validation pipeline

1. Receive candidate SQL from the LLM.
2. Extract the SQL field from the model response.
3. Parse it using SQLGlot with the DuckDB dialect.
4. Reject parse errors.
5. Require exactly one statement.
6. Require a permitted read-only query type.
7. Reject write, DDL, administrative and file/network-related operations.
8. Confirm every referenced table and column is in the approved schema.
9. Reject unknown schemas, catalog references and unapproved functions.
10. Add a maximum result-row limit if appropriate.
11. Execute with a read-only connection or equivalent restricted design.
12. Apply a query timeout and resource limits.
13. Return a safe error message and record the audit event.

## 11.2 Important protections

- Use a dedicated analytical database context.
- Expose only approved dataset views.
- Do not allow arbitrary file paths, URLs, extensions or attachment operations.
- Reject multiple SQL statements.
- Use a strict function allow-list where practical.
- Restrict result size and execution time.
- Do not reveal stack traces, file paths, secrets or database credentials to users.
- Log the question, model/provider, candidate SQL, validation outcome and execution status, while avoiding sensitive content.
- Test security with deliberately prohibited SQL.

Examples that must be rejected include:

```sql
DELETE FROM uploaded_data;
```

```sql
UPDATE uploaded_data SET revenue = 0;
```

```sql
DROP TABLE uploaded_data;
```

Also reject file access, remote access, extension loading, unapproved system/catalog queries and multiple statements. A simple text search for the word `SELECT` is not sufficient. Use a real SQL parser and enforce a restrictive policy.

---

# 12. Query Result and Visualisation

Return structured results from the backend:
- Column names.
- Rows.
- Row count.
- Execution duration.
- Short explanation.
- Recommended chart type, if appropriate.

Use Plotly for:
- Bar chart: compare categories or products.
- Line chart: trends over time.
- Pie/donut: a small number of meaningful proportions only.
- Scatter plot: relationship between two numeric variables.
- Table: detailed records.

Do not force a chart when a table is more appropriate. Limit the number of returned rows and provide pagination or a clear result limit.

---

# 13. Retail Sales Forecasting

## 13.1 Forecasting objective

Use historical retail sales to estimate future sales for a clearly defined time period, such as daily or monthly revenue. The dataset must have a valid date column and a numeric target such as sales or revenue.

Do not claim that a forecasting model can predict every business outcome. The forecast is an estimate based on available historical patterns.

## 13.2 Data preparation

1. Confirm the date column and target variable with the user.
2. Parse dates and report invalid records.
3. Aggregate transactions to the chosen frequency, such as daily or monthly.
4. Sort chronologically.
5. Inspect missing time periods.
6. Create time-based and lag features using past information only.
7. Split data chronologically, not randomly.

## 13.3 Models to compare

### Baseline: naïve persistence

Use the most recent observed value as the next-period prediction, or use a clearly defined seasonal-naïve baseline if the dataset supports it. Document the exact baseline.

### Main model: Random Forest Regressor

Use scikit-learn's `RandomForestRegressor` as the main supervised model. Candidate features:
- Previous period sales (`lag_1`).
- Previous week or month sales, where suitable.
- Rolling mean calculated from previous periods only.
- Day, week or month indicators.
- Trend-related date features.

Avoid using future information when creating features. Fit preprocessing and models on training data only.

## 13.4 Evaluation

Use a chronological holdout set. Compare both models using:
- MAE (Mean Absolute Error).
- RMSE (Root Mean Squared Error).

Explain what each metric means in the report. If a model performs worse than the baseline, report that result honestly.

## 13.5 SHAP explainability

Use SHAP to explain which features contribute to Random Forest predictions. Show a clear feature-importance view and, where suitable, an explanation for an individual prediction.

Do not describe SHAP values as proof of causation. They explain model output, not real-world causal effects.

---

# 14. API Design

Suggested endpoints (adjust names and response schemas as implementation develops).

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/register` | Create account |
| POST | `/api/auth/login` | Sign in |
| GET | `/api/workspaces` | List user's workspaces |
| POST | `/api/workspaces` | Create workspace |
| POST | `/api/datasets/upload` | Upload dataset |
| GET | `/api/datasets/{id}` | Dataset details |
| GET | `/api/datasets/{id}/preview` | Preview rows |
| POST | `/api/datasets/{id}/profile` | Generate profiling report |
| POST | `/api/datasets/{id}/confirm-schema` | Save confirmed column meanings |
| POST | `/api/datasets/{id}/quality-check` | Run quality checks |
| POST | `/api/datasets/{id}/cleaning-preview` | Preview proposed cleaning |
| POST | `/api/datasets/{id}/cleaning-apply` | Apply approved cleaning |
| POST | `/api/datasets/{id}/query` | Ask a natural-language question |
| GET | `/api/datasets/{id}/queries` | Query history |
| POST | `/api/datasets/{id}/forecast` | Run sales forecasting |
| GET | `/api/datasets/{id}/forecast/{run_id}` | Retrieve forecast result |

Every endpoint must check that the signed-in user owns the relevant workspace and dataset.

---

# 15. Frontend Pages

## 15.1 Pages to implement

1. Login and registration.
2. Main dashboard.
3. Workspace list and creation.
4. Dataset upload.
5. Dataset preview and profile.
6. Schema/business meaning confirmation.
7. Data-quality report.
8. Cleaning review and approval.
9. AI query workspace.
10. Query result and visualisation.
11. Query history.
12. Forecasting workspace.
13. Settings and account.

## 15.2 Main AI query workspace

Include:
- Dataset and active table indicator.
- Confirmed schema summary.
- Natural-language question input.
- Example questions.
- Loading state.
- Generated SQL in an expandable review area.
- Clear validation/execution status.
- Results table.
- Chart view.
- Helpful error and clarification messages.

For transparency, allow the user to inspect the generated SQL. Do not imply that AI answers are guaranteed to be correct.

---

# 16. Development Phases and Order

Build in this order. Do not start with the LLM or forecasting before the upload and data pipeline work.

| Phase | Work | Completion condition |
|---|---|---|
| 1. Project setup | Git, React, FastAPI, PostgreSQL and environment configuration | Frontend and backend run locally |
| 2. Authentication | Register, login, protected routes and ownership checks | Users can access only their own workspace |
| 3. Upload | CSV, Excel and JSON validation and storage | Supported files upload and preview correctly |
| 4. Profiling | Types, statistics, nulls, unique values and examples | Profile report is correct on test datasets |
| 5. Schema confirmation | Business meaning suggestions and user corrections | Confirmed schema is saved |
| 6. Quality engine | Missing, duplicate, format, type and outlier checks | Quality report is generated |
| 7. Cleaning workflow | Preview, approval, reversible working-copy changes | Original remains unchanged |
| 8. DuckDB integration | Register approved prepared data | Controlled analytical query works |
| 9. LLM adapter | Local model first, hosted provider optional | Candidate SQL is returned consistently |
| 10. SQL safety | SQLGlot and restrictive validation | Safe SELECT passes; prohibited SQL is rejected |
| 11. Query interface | Question, SQL review, results and history | End-to-end question works |
| 12. Visualisation | Plotly charts and result tables | Correct chart is selected and displayed |
| 13. Forecasting | Baseline, Random Forest and chronological evaluation | Forecast metrics are produced |
| 14. SHAP | Explain feature contributions | Explanation is displayed |
| 15. Integration | Error handling, loading states and audit logs | Complete user workflow works |
| 16. Evaluation | Accuracy, security, performance and usability tests | Evidence and results are recorded |
| 17. Finalisation | Documentation, deployment and demonstration | Project is ready for assessment |

---

# 17. Testing and Evaluation Plan

## 17.1 Functional testing

Test:
- Valid and invalid file uploads.
- Empty files and malformed files.
- Large files and unsupported extensions.
- CSV, Excel and JSON parsing.
- Incorrect and ambiguous column types.
- Missing values and duplicates.
- Cleaning approval, rejection and undo.
- Correct workspace ownership.
- Query history and error handling.

## 17.2 Data-quality evaluation

Create a controlled test dataset with known injected issues. Keep a clean reference copy. Measure:
- True positives.
- False positives.
- False negatives.
- Precision.
- Recall.
- F1-score.

Report results separately for each issue type. An outlier detector should not be evaluated as though every unusual value is definitely wrong.

## 17.3 Text-to-SQL evaluation

Prepare 30–50 natural-language questions with independently calculated expected results.

Include:
- Filtering.
- Sorting.
- Grouping.
- Aggregation.
- Date ranges.
- Top-N questions.
- Questions with ambiguous wording.
- Questions that cannot be answered from the schema.

Measure execution accuracy, query validity, correct column use and clarification behaviour.

## 17.4 Security testing

Test that:
- `SELECT` queries using approved columns can execute.
- `DELETE`, `UPDATE`, `DROP`, `ALTER`, `INSERT` and other write/DDL statements are blocked.
- Multiple statements are blocked.
- Unapproved tables and columns are blocked.
- File and remote access attempts are blocked.
- Queries exceeding limits are stopped.
- Users cannot access another user's datasets.
- Errors do not disclose secrets or internal paths.

## 17.5 Forecasting evaluation

- Use chronological train/test split.
- Compare Random Forest with the selected naïve baseline.
- Report MAE and RMSE.
- Document the forecast horizon and aggregation frequency.
- Avoid data leakage.
- Report limitations and cases where the model does not outperform the baseline.

## 17.6 Usability evaluation

If user testing is approved:
- Recruit a small group appropriate to the ethics approval.
- Explain the task and obtain informed consent.
- Ask participants to upload a dataset, identify a quality issue and answer a business question.
- Record task completion, errors, time and feedback.
- Avoid collecting unnecessary personal information.
- Allow withdrawal according to the approved procedure.

Do not begin recruitment or user-data collection before ethics approval.

---

# 18. Security, Privacy and Responsible AI

- Use public, licensed or synthetic datasets for development and demonstration.
- Do not upload confidential business records to a hosted LLM.
- Send schema metadata rather than full rows wherever possible.
- Store API keys in backend environment variables.
- Add `.env` to `.gitignore`.
- Hash passwords with a suitable password-hashing library.
- Enforce user/workspace ownership on every data endpoint.
- Restrict upload size and file types.
- Preserve the original dataset.
- Make cleaning actions reviewable and reversible.
- Validate every LLM-generated query independently.
- Keep SQL execution read-only and limited.
- Explain that generated answers and forecasts may be inaccurate.
- Cite dataset sources and respect licence conditions.
- Follow the institution's ethics approval process.

---

# 19. Environment Setup

## 19.1 Backend

Create a Python virtual environment and install the packages needed for the first phase. Example package groups:

```text
fastapi
uvicorn
pydantic
pandas
numpy
openpyxl
duckdb
sqlglot
sqlalchemy
psycopg
scikit-learn
shap
plotly
python-multipart
python-dotenv
pytest
httpx
```

Choose compatible package versions and save them in `requirements.txt` after testing. Add authentication and migration packages when implementing those features. Do not install every package at once if the current phase does not need it.

## 19.2 Frontend

Create a React application with Vite. Add only the libraries needed for:
- Routing.
- API requests.
- UI styling.
- Plotly visualisations.
- Form validation and state management, if needed.

## 19.3 Environment variables

Example `.env.example`:

```env
APP_ENV=development
SECRET_KEY=replace-with-a-long-random-secret
DATABASE_URL=postgresql://user:password@localhost:5432/ai_bi
UPLOAD_DIR=./uploads
MAX_UPLOAD_MB=25

LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=your-tested-model

GROQ_API_KEY=
OPENROUTER_API_KEY=
GEMINI_API_KEY=
```

Use real secrets only in a local `.env` file or secure deployment secret store. Never commit the real `.env` file.

---

# 20. Suggested GitHub Workflow

1. Create a private GitHub repository while the project is under development.
2. Add the README, `.gitignore` and project structure.
3. Use meaningful branches or small commits for each feature.
4. Commit working changes regularly.
5. Write tests alongside backend services.
6. Keep sample datasets small and check their licence before adding them.
7. Do not upload private data, API keys, passwords or large generated files.
8. Document how to install, configure and run the application.
9. Before submission, verify that a clean clone can be set up using the README.

Suggested commit examples:

```text
chore: initialise React and FastAPI projects
feat: add dataset upload validation
feat: generate dataset profiling report
feat: add data quality checks
feat: add reversible cleaning workflow
feat: integrate DuckDB query service
feat: add LLM provider adapter
feat: validate read-only SQL
feat: display query results with Plotly
feat: add Random Forest sales forecasting
test: add SQL security test cases
docs: add setup and evaluation guide
```

---

# 21. Coding Assistant Instructions

When using an AI coding assistant, do not ask it to generate the entire application in one request. Work phase by phase.

Use this instruction at the start of a coding session:

```text
You are helping develop a final-year university project:
an AI-powered self-service Business Intelligence platform.

Follow the architecture and requirements in this master guide.
Do not skip phases or invent completed features.
Keep React frontend and FastAPI backend separate.
Use Pandas for data processing, DuckDB for controlled analytical
queries and PostgreSQL for application metadata.
Support CSV, XLSX and JSON only in the core upload workflow.

Important safety requirements:
- Never execute raw LLM output.
- Use SQLGlot and a restrictive read-only SQL policy.
- Reject multiple statements, write/DDL commands, unapproved
  tables/columns and file or remote access.
- Preserve original uploads.
- Cleaning must be reviewed by the user and reversible.
- Check workspace ownership on every dataset endpoint.
- Keep API keys on the backend only.

Before coding:
1. Inspect the existing repository.
2. Explain which files you intend to create or change.
3. Implement only the requested phase.
4. Add tests.
5. Run the tests and report actual results.
6. List remaining limitations.
Do not claim that a feature works unless it has been tested.
```

## Phase-specific prompt template

```text
Implement Phase [NUMBER]: [PHASE NAME] from the master guide.

First inspect the current repository and existing code.
Do not rewrite unrelated working modules.
Explain the implementation plan briefly.
Implement the backend and frontend parts required for this phase.
Add validation and error handling.
Add automated tests for normal, invalid and edge cases.
Run the relevant tests.
At the end, report:
- Files created or changed.
- Features implemented.
- Commands used to test.
- Actual test results.
- Known limitations.
- Exact next step.
```

---

# 22. Project Documentation to Maintain

Maintain these documents as development progresses:

- `README.md`: project overview, installation and run instructions.
- `architecture.md`: components, data flow and design decisions.
- `dataset-card.md`: source, licence, columns and limitations for each dataset.
- `model-card.md`: model name/version, provider, configuration, intended use and limitations.
- `evaluation-plan.md`: test questions, expected outputs and metrics.
- `security-tests.md`: prohibited SQL tests and results.
- `user-guide.md`: how to upload, profile, clean, query and forecast.
- `CHANGELOG.md`: meaningful changes by development phase.

For every LLM experiment, record provider, exact model identifier, date, prompt version, latency, token usage if available, SQL validation result and execution correctness. This makes the model comparison reproducible.

---

# 23. Suggested 31-Week Schedule

| Weeks | Activity | Milestone |
|---|---|---|
| 1 | Topic pitch and approval | Confirm title, aim, objectives and scope |
| 2–3 | Proposal and ethics application | Submit proposal and ethics documents |
| 4–6 | Literature review | Review research and existing BI tools |
| 7–8 | Requirements and system design | Complete architecture, database and UI design |
| 9–12 | Initial implementation | React/FastAPI foundation, upload, profile and basic dashboard |
| 13–16 | Data profiling and quality | Profiling, quality checks and reversible cleaning |
| 17–21 | AI and Text-to-SQL | LLM adapter, schema context and secure query execution |
| 22–25 | Forecasting and dashboard | Random Forest, SHAP and interactive dashboards |
| 26–27 | Integration and optional work | Integrate core modules; optional features only if feasible |
| 28–29 | Testing and evaluation | Accuracy, security, performance and usability evidence |
| 30 | Final report | Complete report and supporting evidence |
| 31 | Viva preparation | Presentation and system demonstration |

---

# 24. Final Acceptance Checklist

## Application
- [ ] User can register and log in.
- [ ] User can create a workspace.
- [ ] User can upload CSV, Excel and JSON.
- [ ] User can preview and profile the dataset.
- [ ] User can confirm or correct column meanings.
- [ ] User can view data-quality issues.
- [ ] User can approve or reject cleaning suggestions.
- [ ] Original uploaded data remains unchanged.
- [ ] User can ask an English business question.
- [ ] LLM returns candidate SQL using confirmed schema.
- [ ] SQL validator blocks unsafe queries.
- [ ] Approved read-only query executes in DuckDB.
- [ ] Results appear in a table and suitable chart.
- [ ] Query history is saved.
- [ ] Retail forecast can be generated.
- [ ] Random Forest is compared with a baseline.
- [ ] SHAP explanation is displayed.

## Evaluation
- [ ] Dataset sources and licences are recorded.
- [ ] Data-quality test cases have known expected outcomes.
- [ ] Text-to-SQL questions have independently checked expected results.
- [ ] Unsafe SQL test cases are blocked.
- [ ] Forecast uses chronological splitting and past-only features.
- [ ] MAE and RMSE are reported.
- [ ] Limitations are documented.
- [ ] User evaluation has ethics approval, if conducted.

## Submission
- [ ] Source code is organised.
- [ ] README setup instructions work on a clean environment.
- [ ] `.env` and secrets are excluded from Git.
- [ ] Dataset citations and licences are included.
- [ ] Screenshots and test evidence are collected.
- [ ] Final report matches the implemented system.
- [ ] Viva demonstration has been rehearsed.

---

# 25. Important Development Rules

1. Complete the upload, profiling and data-quality workflow before starting advanced AI integration.
2. Use a pre-trained LLM; training a model from scratch is unnecessary for this project.
3. Do not send complete datasets to an LLM when schema metadata is sufficient.
4. Treat all LLM output as untrusted.
5. Never let the LLM execute SQL.
6. Preserve original data and make cleaning reversible.
7. Use a real SQL parser and strict read-only policy.
8. Use a chronological split for forecasting.
9. Compare Random Forest with a simple baseline.
10. Report actual evaluation results, including failures.
11. Verify dataset licences and provider quotas at the time of use.
12. Build a stable, testable core system before optional features.

**Recommended first development task:** Create the repository, run a minimal React frontend and FastAPI backend, connect PostgreSQL, and implement a CSV upload plus preview. Do not integrate the LLM until this first data workflow is working and tested.
