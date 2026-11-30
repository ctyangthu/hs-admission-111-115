"""Parse the per-school sheets into long tables and run consistency checks.

Usage: parse.py <workbook.xlsx> <out_dir>

The workbook has one sheet per source school plus an overview sheet
(所有高中總覽) that lists every school's yearly totals.
"""
import sys
import openpyxl
import pandas as pd

YEARS = [111, 112, 113, 114, 115]
OVERVIEW = "所有高中總覽"
src, outdir = sys.argv[1], sys.argv[2]
wb = openpyxl.load_workbook(src, data_only=True)

dept_rows, chan_rows, head_rows, issues = [], [], [], []

for ws in wb.worksheets:
    if ws.title == OVERVIEW:
        continue
    rows = list(ws.iter_rows(values_only=True))
    school = rows[1][1]
    if school != ws.title:
        issues.append(f"[{ws.title}] 工作表名稱與B2高中名稱不同：B2='{school}'")
    # header block
    head = {"school": school, "sheet": ws.title, "total": rows[2][1]}
    for i, y in enumerate(YEARS):
        head[y] = rows[3 + i][1]
    head_rows.append(head)

    # department block
    hdr = next(i for i, r in enumerate(rows) if r[0] == "學院")
    i = hdr + 1
    while i < len(rows) and rows[i][0] is not None and not str(rows[i][0]).startswith("二、"):
        r = rows[i]
        rec = {"school": school, "college": r[0], "dept": r[1]}
        for j, y in enumerate(YEARS):
            rec[y] = r[2 + j]
        rec["dept_total"] = r[7]
        rec["college_total_cell"] = r[8]
        dept_rows.append(rec)
        i += 1

    # channel block
    hdr = next(i for i, r in enumerate(rows) if r[0] == "管道")
    i = hdr + 1
    while rows[i][0] != "年度總計":
        r = rows[i]
        rec = {"school": school, "channel": r[0]}
        for j, y in enumerate(YEARS):
            rec[y] = r[1 + j]
        rec["chan_total"] = r[6]
        chan_rows.append(rec)
        i += 1
    tot = rows[i]
    for j, y in enumerate(YEARS):
        if tot[1 + j] != head[y]:
            issues.append(f"[{ws.title}] 管道年度總計 {y} = {tot[1+j]}，但表頭為 {head[y]}")

dept = pd.DataFrame(dept_rows)
chan = pd.DataFrame(chan_rows)
head = pd.DataFrame(head_rows)

# --- clean-up: each of these is an inconsistency in the source file ---
for col, aliases, label in [
    ("college", {"國經學院": "國際學院"}, "學院"),
    ("dept", {"健運學程": "健運系"}, "學系"),
]:
    for name, canonical in aliases.items():
        hit = sorted(dept.loc[dept[col] == name, "school"].unique())
        if hit:
            issues.append(f"{label}名稱「{name}」統一為「{canonical}」：{len(hit)} 校 {hit[:10]}")
    dept[col] = dept[col].replace(aliases)

# 未命名的管道列無法判斷是哪個管道，留空讓 build.py 直接失敗
for _, r in chan[chan.channel.isna()].iterrows():
    issues.append(f"[{r.school}] 管道表有未命名的列（{r.chan_total} 人），需要人工確認")

for _, r in dept[dept[YEARS].isna().any(axis=1)].iterrows():
    issues.append(f"[{r.school}] {r.dept} 逐年欄位空白（五年總人數 {r.dept_total}），視為 0")
dept[YEARS] = dept[YEARS].fillna(0).astype(int)

# --- consistency checks ---
for df, totcol, label in [(dept, "dept_total", "學系"), (chan, "chan_total", "管道")]:
    calc = df[YEARS].sum(axis=1)
    bad = df[calc != df[totcol]]
    for _, r in bad.iterrows():
        key = r.get("dept", r.get("channel"))
        issues.append(f"[{r.school}] {label} {key} 五年總人數={r[totcol]}，逐年加總={calc[_]}")

# college total cells (written on one dept row of each college)
for (s, c), g in dept.groupby(["school", "college"], sort=False):
    cell = g["college_total_cell"].dropna()
    if len(cell) != 1:
        issues.append(f"[{s}] {c} 學院總數欄位數量異常：{len(cell)}")
    elif cell.iloc[0] != g["dept_total"].sum():
        issues.append(f"[{s}] {c} 學院總數={cell.iloc[0]}，學系加總={g['dept_total'].sum()}")

d_year = dept.groupby("school")[YEARS].sum()
c_year = chan.groupby("school")[YEARS].sum()
for _, h in head.iterrows():
    for y in YEARS:
        if d_year.loc[h.school, y] != h[y]:
            issues.append(f"[{h.school}] {y} 學系加總={d_year.loc[h.school, y]}，表頭={h[y]}")
        if c_year.loc[h.school, y] != h[y]:
            issues.append(f"[{h.school}] {y} 管道加總={c_year.loc[h.school, y]}，表頭={h[y]}")
    if sum(h[y] for y in YEARS) != h.total:
        issues.append(f"[{h.school}] 逐年合計={sum(h[y] for y in YEARS)}，總人次={h.total}")

# every school lists the same departments and channels
for frame, col, label in [(dept, "dept", "學系"), (chan, "channel", "管道")]:
    full = set(frame[col].dropna())
    for s, g in frame.groupby("school"):
        missing = full - set(g[col])
        if missing:
            issues.append(f"[{s}] 缺少{label}：{sorted(missing)}")
        dup = g[col][g[col].duplicated()]
        if len(dup):
            issues.append(f"[{s}] {label}重複：{list(dup)}")

# every department belongs to exactly one college
for name, g in dept.groupby("dept"):
    if g.college.nunique() != 1:
        issues.append(f"{name} 出現在多個學院：{sorted(g.college.unique())}")

# overview sheet vs per-school sheets
if OVERVIEW in wb.sheetnames:
    ov = [r for r in wb[OVERVIEW].iter_rows(min_row=3, values_only=True) if r[0] is not None]
    ov_names = {r[0] for r in ov}
    for r in ov:
        if r[0] not in set(head.sheet):
            issues.append(f"總覽列出 {r[0]}，但沒有這個工作表")
            continue
        h = head[head.sheet == r[0]].iloc[0]
        if [r[1 + j] for j in range(5)] != [h[y] for y in YEARS] or r[6] != h.total:
            issues.append(f"總覽的 {r[0]} 逐年人數和工作表不同")
    for s in head.sheet:
        if s not in ov_names:
            n = int(head[head.sheet == s].total.iloc[0])
            issues.append(f"工作表 {s}（{n} 人）沒有列在總覽")

dept.to_csv(f"{outdir}/dept_long.csv", index=False)
chan.to_csv(f"{outdir}/chan_long.csv", index=False)
head.to_csv(f"{outdir}/head.csv", index=False)

print("schools:", len(head), "persons:", int(head.total.sum()))
print("dept rows:", len(dept), "unique depts:", dept.dept.nunique(), "colleges:", dept.college.nunique())
print("channels:", chan.channel.unique().tolist())
print("\n--- ISSUES ---")
print("\n".join(issues) if issues else "none")
