"""Descriptive statistics and tests behind the dashboard's key findings.

Usage: analyze.py <data_dir>   (reads dept_long.csv, chan_long.csv, head.csv, 高中縣市對照.csv)
"""
import sys
import pandas as pd
from scipy.stats import chi2_contingency, linregress

d = sys.argv[1]
Y = ["111", "112", "113", "114", "115"]
YN = [111, 112, 113, 114, 115]
dept = pd.read_csv(f"{d}/dept_long.csv")
chan = pd.read_csv(f"{d}/chan_long.csv")
head = pd.read_csv(f"{d}/head.csv")
geo = pd.read_csv(f"{d}/高中縣市對照.csv", dtype=str).set_index("高中")
pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)
pd.set_option("display.max_rows", 80)

head["county"] = head.school.map(geo["縣市"]).fillna("")
head["region"] = head.school.map(geo["地區"])
head["code"] = head.school.map(geo["學校代碼"]).fillna("")
head["early"] = head[["111", "112"]].mean(axis=1)
head["late"] = head[["114", "115"]].mean(axis=1)
for df in (dept, chan):
    df["region"] = df.school.map(geo["地區"])
    df["county"] = df.school.map(geo["縣市"]).fillna("")
N = int(head.total.sum())


def section(t):
    print(f"\n\n######## {t} ########")


def trend(vals):
    lr = linregress(YN, [float(v) for v in vals])
    return round(lr.slope, 1), round(lr.rvalue ** 2, 3), lr.pvalue


section("1. 全體逐年")
yearly = head[Y].sum()
print("逐年人次:", yearly.tolist(), "合計", N)
print("年增率%:", (yearly.pct_change() * 100).round(1).tolist()[1:])
e, l = yearly[["111", "112"]].mean(), yearly[["114", "115"]].mean()
print(f"前兩年均 {e:.1f} → 後兩年均 {l:.1f}（{(l / e - 1) * 100:+.1f}%）")
print("線性趨勢 (slope, R2, p):", trend(yearly))
active = (head[Y] > 0).sum()
print("每年有學生的來源數:", active.tolist())

section("2. 來源集中度")
s = head.sort_values("total", ascending=False).reset_index(drop=True)
cum = s.total.cumsum() / N
for k in (10, 20, 50, 100):
    print(f"前 {k} 校占 {s.total.head(k).sum() / N * 100:.1f}%")
for p in (0.5, 0.8):
    print(f"累積 {p:.0%} 需要 {int((cum < p).sum()) + 1} 校")
bins = pd.cut(s.total, [0, 4, 9, 29, 99, 10000], labels=["1–4", "5–9", "10–29", "30–99", "100+"])
print("五年人數分組（校數 / 人次）:")
print(pd.DataFrame({"校數": bins.value_counts(), "人次": s.total.groupby(bins, observed=False).sum()}).sort_index().to_string())
print("\n前 20 校:")
print(s.head(20)[["school", "county"] + Y + ["total", "early", "late"]].to_string())

section("3. 地區與縣市")
reg = head.groupby("region")[Y + ["total"]].sum().sort_values("total", ascending=False)
reg["占比%"] = (reg.total / N * 100).round(1)
reg["校數"] = head.groupby("region").size()
reg["前2年均"] = reg[["111", "112"]].mean(axis=1)
reg["後2年均"] = reg[["114", "115"]].mean(axis=1)
reg["變化%"] = ((reg["後2年均"] / reg["前2年均"] - 1) * 100).round(1)
print(reg.to_string())
print("\n地區占比逐年%:")
print((reg[Y] / reg[Y].sum() * 100).round(1).to_string())
cty = head[head.county != ""].groupby("county")[Y + ["total"]].sum().sort_values("total", ascending=False)
cty["占比%"] = (cty.total / N * 100).round(1)
cty["校數"] = head[head.county != ""].groupby("county").size()
cty["前2年均"] = cty[["111", "112"]].mean(axis=1)
cty["後2年均"] = cty[["114", "115"]].mean(axis=1)
cty["變化%"] = ((cty["後2年均"] / cty["前2年均"] - 1) * 100).round(1)
cty["slope"], cty["R2"], cty["p"] = zip(*[trend(r[Y]) for _, r in cty.iterrows()])
print("\n縣市:")
print(cty.to_string())
print("\n臺中市占比逐年%:", (cty.loc["臺中市", Y] / yearly * 100).round(1).tolist())

section("4. 入學管道")
ch = chan.groupby("channel")[Y + ["chan_total"]].sum().sort_values("chan_total", ascending=False)
ch["占比%"] = (ch.chan_total / N * 100).round(1)
print(ch.to_string())
print("\n各年管道占比%:")
print((ch[Y] / ch[Y].sum() * 100).round(1).to_string())
rc = chan.pivot_table(index="region", columns="channel", values="chan_total", aggfunc="sum", fill_value=0)
print("\n地區 × 管道占比%:")
print((rc.div(rc.sum(axis=1), axis=0) * 100).round(1).to_string())
main4 = ["北部", "中部", "南部", "東部"]
x = rc.loc[main4, ["個申", "考分", "繁星"]]
c2 = chi2_contingency(x)
print(f"\n地區(北中南東) × 管道(個申/考分/繁星) 卡方: chi2={c2[0]:.1f}, df={c2[2]}, p={c2[1]:.2e}")
sc = chan.pivot_table(index="school", columns="channel", values="chan_total", aggfunc="sum", fill_value=0)
big = sc[sc.sum(axis=1) >= 50]
print(f"\n五年 ≥ 50 人的學校（{len(big)} 校）中，考分多於個申的:", big[big["考分"] > big["個申"]].index.tolist())
print("繁星占比最高（≥50 人）:", (big["繁星"] / big.sum(axis=1) * 100).round(1).sort_values(ascending=False).head(8).to_dict())
fourtech = sc[["四技甄選", "四技技優", "四技特選"]].sum(axis=1)
print("四技三管道主要來源:", fourtech.sort_values(ascending=False).head(8).to_dict(), "合計", int(fourtech.sum()))

section("5. 學院")
col = dept.groupby("college")[Y + ["dept_total"]].sum().sort_values("dept_total", ascending=False)
col["占比%"] = (col.dept_total / N * 100).round(1)
col["前2年"] = col[["111", "112"]].sum(axis=1)
col["後2年"] = col[["114", "115"]].sum(axis=1)
col["變化%"] = ((col["後2年"] / col["前2年"] - 1) * 100).round(1)
print(col.to_string())
rcol = dept.pivot_table(index="region", columns="college", values="dept_total", aggfunc="sum", fill_value=0)[col.index]
print("\n地區 × 學院 偏好指數（地區占比 ÷ 全體占比）:")
lq = rcol.div(rcol.sum(axis=1), axis=0) / (col.dept_total / N)
print(lq.round(2).to_string())
c2 = chi2_contingency(rcol.loc[main4])
print(f"\n地區(北中南東) × 學院 卡方: chi2={c2[0]:.1f}, df={c2[2]}, p={c2[1]:.2e}, 期望<5 格數={(c2[3] < 5).sum()}")
ccol = dept[dept.county != ""].pivot_table(index="county", columns="college", values="dept_total", aggfunc="sum", fill_value=0)[col.index]
clq = ccol.div(ccol.sum(axis=1), axis=0) / (col.dept_total / N)
print("\n縣市 × 學院 偏好指數 ≥ 1.5 且人數 ≥ 15:")
for c in ccol.index:
    hits = [(k, round(clq.loc[c, k], 2), int(ccol.loc[c, k])) for k in ccol.columns if clq.loc[c, k] >= 1.5 and ccol.loc[c, k] >= 15]
    if hits:
        print(" ", c, hits)

section("6. 學系")
dp = dept.groupby(["college", "dept"])[Y + ["dept_total"]].sum().reset_index().sort_values("dept_total", ascending=False)
dp["占比%"] = (dp.dept_total / N * 100).round(1)
dp["前2年"] = dp[["111", "112"]].sum(axis=1)
dp["後2年"] = dp[["114", "115"]].sum(axis=1)
dp["變化%"] = ((dp["後2年"] / dp["前2年"] - 1) * 100).round(1)
dp["來源校數"] = dp.dept.map(dept[dept.dept_total > 0].groupby("dept").school.nunique())
dp["臺中市占比%"] = dp.dept.map((dept[dept.county == "臺中市"].groupby("dept").dept_total.sum() / dept.groupby("dept").dept_total.sum() * 100).round(1))
print(dp.to_string(index=False))

section("7. 學校的成長與下滑（五年 ≥ 50 人）")
b = head[head.total >= 50].copy()
b["diff"] = b.late - b.early
b["ratio%"] = ((b.late / b.early - 1) * 100).round(0)
b["slope"], b["R2"], b["p"] = zip(*[trend(r[Y]) for _, r in b.iterrows()])
cols = ["school", "county"] + Y + ["total", "early", "late", "diff", "ratio%", "slope", "R2", "p"]
print("增加最多:")
print(b.sort_values("diff", ascending=False).head(12)[cols].to_string())
print("\n減少最多:")
print(b.sort_values("diff").head(12)[cols].to_string())
print(f"\n{len(b)} 校中，趨勢 p<0.05 的有 {(b.p < 0.05).sum()} 校：",
      b[b.p < 0.05].sort_values("slope")[["school", "slope", "p"]].round(3).values.tolist())

section("8. 學校代碼相同的來源（改名）")
coded = head[head.code != ""]
for code, g in coded.groupby("code"):
    if len(g) > 1:
        print(code, [(r.school, [int(r[y]) for y in Y]) for _, r in g.iterrows()])

section("9. 非學校類別與無法判定")
print(head[head.region.isin(["其他類別", "境外臺校", "無法判定", "金馬"])][["school", "region", "county", "total"]].sort_values("total", ascending=False).to_string())
