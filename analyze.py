"""Separate snapshot retention reporting from a held-out churn classification benchmark."""
from argparse import ArgumentParser
from contextlib import closing
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, confusion_matrix, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

NUMERIC = ["tenure", "MonthlyCharges"]
CATEGORY = ["Contract", "InternetService", "PaymentMethod", "TechSupport", "OnlineSecurity", "PaperlessBilling"]
FEATURES = NUMERIC + CATEGORY


def load(path):
    frame = pd.read_csv(path, usecols=["customerID", "Churn", *FEATURES])
    if frame["customerID"].isna().any() or frame["customerID"].duplicated().any():
        raise ValueError("customer identifiers must be present and unique")
    if not frame["Churn"].isin(["Yes", "No"]).all():
        raise ValueError("Churn must be Yes or No")
    if frame[NUMERIC].lt(0).any().any():
        raise ValueError("tenure and monthly charges cannot be negative")
    return frame


def audit(frame):
    # Decimal conversion keeps the reporting sums comparable with SQL Server.
    cents = frame["MonthlyCharges"].map(
        lambda value: int(Decimal(str(value)) * 100) if pd.notna(value) else 0
    )
    staged = frame.assign(churned=frame["Churn"].eq("Yes"), cents=cents)
    staged["lost_cents"] = staged["cents"].where(staged["churned"], 0)
    return staged.groupby("Contract", dropna=False).agg(
        customers=("customerID", "size"), churned_customers=("churned", "sum"),
        monthly_charge_cents=("cents", "sum"), churned_charge_cents=("lost_cents", "sum")
    ).reset_index()


def verify_sql(frame, expected, server):
    import pyodbc
    settings = (
        "DRIVER={ODBC Driver 18 for SQL Server};Trusted_Connection=yes;TrustServerCertificate=yes;"
        f"SERVER={{{server.replace('}', '}}')}}};DATABASE=master;"
    )
    with closing(pyodbc.connect(settings)) as conn:
        c = conn.cursor()
        c.execute("SET NOCOUNT ON; CREATE TABLE #customers (customer_id varchar(24) PRIMARY KEY, contract varchar(40), churned bit NOT NULL, monthly_charge_cents int NOT NULL);")
        c.executemany("INSERT #customers VALUES (?,?,?,?)", [
            (r.customerID,r.Contract,int(r.Churn=="Yes"),int(Decimal(str(r.MonthlyCharges))*100) if pd.notna(r.MonthlyCharges) else 0)
            for r in frame.itertuples(index=False)
        ])
        c.execute(Path(__file__).with_name("report.sql").read_text(encoding="utf-8"))
        actual = [tuple(row) for row in c.fetchall()]
    if actual != list(expected.itertuples(index=False, name=None)):
        raise ValueError("Pandas retention KPIs do not reconcile to SQL Server")


def classifier(estimator):
    preprocess = ColumnTransformer([
        ("numeric", Pipeline([("fill", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), NUMERIC),
        ("category", Pipeline([("fill", SimpleImputer(strategy="most_frequent")),
                              ("encode", OneHotEncoder(handle_unknown="ignore"))]), CATEGORY),
    ])
    return Pipeline([("preprocess", preprocess), ("model", estimator)])


def benchmark(frame):
    labels = frame["Churn"].eq("Yes")
    train, test = train_test_split(frame, test_size=0.25, random_state=42, stratify=labels)
    if set(train["customerID"]) & set(test["customerID"]):
        raise ValueError("customer leakage between train and test")
    actual = test["Churn"].eq("Yes").to_numpy()
    models = {
        "logistic_regression": LogisticRegression(max_iter=1000, random_state=42),
        "random_forest": RandomForestClassifier(n_estimators=300,min_samples_leaf=10,random_state=42,n_jobs=2),
    }
    scores = {}
    top_n = max(1, round(0.20 * len(test)))
    for name, estimator in models.items():
        pipe = classifier(estimator).fit(train[FEATURES], train["Churn"].eq("Yes"))
        probabilities = pipe.predict_proba(test[FEATURES])[:, 1]
        top = np.argsort(-probabilities, kind="stable")[:top_n]
        scores[name] = {
            "pr_auc_average_precision": average_precision_score(actual, probabilities),
            "roc_auc": roc_auc_score(actual, probabilities),
            "brier": brier_score_loss(actual, probabilities),
            "confusion_matrix_at_half": confusion_matrix(actual, probabilities >= 0.5).tolist(),
            "top_20_percent_recall": float(actual[top].sum() / actual.sum()),
        }
    return {"train_rows": len(train), "holdout_rows": len(test), "holdout_churn_prevalence": float(actual.mean()), "models": scores}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path)
    parser.add_argument("--sql-server",help="verify the descriptive KPIs against SQL Server")
    args = parser.parse_args()
    frame = load(args.input)
    descriptive = audit(frame)
    if args.sql_server:
        verify_sql(frame,descriptive,args.sql_server)
    print(json.dumps({"input_sha256":sha256(args.input.read_bytes()).hexdigest(),
                      "retention_reporting":descriptive.to_dict(orient="records"),
                      "sql_verified":bool(args.sql_server),
                      "classification_benchmark":benchmark(frame)},indent=2))


if __name__ == "__main__":
    main()
