SELECT contract,COUNT(*) AS customers,
       SUM(CONVERT(int,churned)) AS churned_customers,
       SUM(CONVERT(bigint,monthly_charge_cents)) AS monthly_charge_cents,
       SUM(CASE WHEN churned=1 THEN CONVERT(bigint,monthly_charge_cents) ELSE 0 END) AS churned_charge_cents
FROM #customers GROUP BY contract ORDER BY contract;
