# Telecom Customer Churn Analysis

A retention reporting layer and a separate applied ML benchmark using IBM’s fictional telecom sample. The data are one row per customer and the source provides a snapshot churn label. It cannot establish a future prediction horizon.

## Source and reproducibility

The input comes from [IBM’s archived repository](https://github.com/IBM/telco-customer-churn-on-icp4d) at revision `d5371f5d83a446ad5673cbcca3b814b926491f8a`. SHA-256 is `16320c9c1ec72448db59aa0a26a0b95401046bef5d02fd3aeb906448e3055e91`. The source repository publishes an [Apache 2.0 license](https://github.com/IBM/telco-customer-churn-on-icp4d/blob/master/LICENSE). The CSV is acquired independently and excluded from this repository.

~~~powershell
python -m pip install -r requirements.txt
New-Item -ItemType Directory -Force data
curl.exe -fL 'https://raw.githubusercontent.com/IBM/telco-customer-churn-on-icp4d/d5371f5d83a446ad5673cbcca3b814b926491f8a/data/Telco-Customer-Churn.csv' -o data/telco.csv
python analyze.py data/telco.csv --sql-server '.\SQLEXPRESS'
~~~

## SQL Server reporting

The descriptive analysis groups unique customers, churned customers and monthly charges by contract. Pandas and SQL Server matched all groups. Among 7,043 customers, 1,869 were marked churned. Month-to-month customers had 1,655 churn labels among 3,875 customers (42.7%), compared with 166 of 1,473 on one-year contracts (11.3%) and 48 of 1,695 on two-year contracts (2.8%). Monthly charges associated with churned customers represent snapshot exposure. The data provide no realized revenue-loss ledger or causal evidence.

## Predictive benchmark

A stratified holdout has 1,761 customers and 26.52% churn prevalence. The feature allowlist includes tenure, monthly charges and service/contract fields. Identifiers, demographics, total charges and outcome fields are excluded. Both pipelines fit preprocessing on training customers only.

| Model | Average precision | ROC AUC | Brier loss | Recall at top 20% |
| --- | ---: | ---: | ---: | ---: |
| Logistic regression | 0.6342 | 0.8402 | 0.1390 | 48.82% |
| Random forest | 0.6466 | 0.8393 | 0.1378 | 48.61% |

The held-out results describe a cross-sectional dataset. A real retention decision would require timestamped pre-outcome inputs, a forward validation period and a measured campaign outcome.

Developed on 12 December 2026 with AI assistance. [Persian interview guide](INTERVIEW_GUIDE_FA.md)

## Power BI

Open [TelecomRetention.pbip](powerbi/TelecomRetention.pbip) in standard Power BI Desktop. The report uses only aggregated contract KPIs. It displays no customer records or predicted scores.

[The DAX verification query](powerbi/verify.dax) ran in standard Power BI Desktop and matched 7,043 customers, 1,869 churn labels, 26.54% observed churn, and 139,130.85 in associated monthly charges. The refreshed canvas displayed those KPI cards and two contract-level charts.

View the [Contract retention screenshot](docs/screenshots/contract-retention.png) captured in Desktop.
