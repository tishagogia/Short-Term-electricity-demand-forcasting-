import pandas as pd
for m in ["lstm_v2", "xgboost"]:
    p = pd.read_csv(f"results/predictions_{m}_test.csv")
    p["ae"] = (p.actual - p.predicted).abs()
    print(m, p.groupby("horizon").ae.mean().loc[[1, 4, 12, 24, 36, 48]].round(0).to_dict())