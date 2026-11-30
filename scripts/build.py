"""Embed the parsed intake data and the county map into the dashboard template.

Usage: build.py <data_dir> <template.html> <index.html> [fragment.html]

Writes a standalone HTML document (index.html), and optionally the same page
without the document skeleton (fragment.html) for hosts that add their own.
"""
import json
import math
import sys
import pandas as pd

out_dir, template, standalone_path = sys.argv[1:4]
fragment_path = sys.argv[4] if len(sys.argv) > 4 else None
Y = ["111", "112", "113", "114", "115"]
CHANNELS = ["個申", "考分", "繁星", "特選", "四技甄選", "四技技優", "四技特選"]
REGIONS = ["北部", "中部", "南部", "東部", "金馬", "境外臺校", "其他類別", "無法判定"]

dept = pd.read_csv(f"{out_dir}/dept_long.csv")
chan = pd.read_csv(f"{out_dir}/chan_long.csv")
head = pd.read_csv(f"{out_dir}/head.csv")
geo = pd.read_csv(f"{out_dir}/高中縣市對照.csv", dtype=str).fillna("").set_index("高中")

missing = sorted(set(head.school) - set(geo.index))
assert not missing, f"縣市對照表缺少：{missing}"
assert set(geo.loc[head.school, "地區"]) <= set(REGIONS), set(geo["地區"])

head = head.sort_values(["total", "school"], ascending=[False, True]).reset_index(drop=True)
schools = head.school.tolist()
s_idx = {s: i for i, s in enumerate(schools)}
colleges = dept.groupby("college")["dept_total"].sum().sort_values(ascending=False).index.tolist()
dtot = dept.groupby(["dept", "college"])["dept_total"].sum().reset_index()
dtot = dtot.sort_values(["dept_total", "dept"], ascending=[False, True])
depts = [{"n": r.dept, "c": r.college} for r in dtot.itertuples()]
d_idx = {d["n"]: i for i, d in enumerate(depts)}

county_tot = head.assign(c=head.school.map(geo["縣市"])).query("c != ''").groupby("c").total.sum()
counties = county_tot.sort_values(ascending=False).index.tolist()

# schools that share a 學校代碼 are the same school under an old and a new name
code_groups = geo[geo["學校代碼"] != ""].groupby("學校代碼").groups
school_rows = []
for s in schools:
    g = geo.loc[s]
    alias = [n for n in code_groups.get(g["學校代碼"], []) if n != s] if g["學校代碼"] else []
    school_rows.append({
        "n": s,
        "c": g["縣市"],
        "r": REGIONS.index(g["地區"]),
        "m": g["判定方式"],
        "a": alias,
    })

dept_m = [[] for _ in schools]  # sparse: [dept index, y111..y115] for departments with students
for _, r in dept.iterrows():
    vals = [int(r[y]) for y in Y]
    if any(vals):
        dept_m[s_idx[r.school]].append([d_idx[r.dept]] + vals)

chan_m = [[[0] * 5 for _ in CHANNELS] for _ in schools]
for _, r in chan.iterrows():
    chan_m[s_idx[r.school]][CHANNELS.index(r.channel)] = [int(r[y]) for y in Y]

# cross-check: both tables give the same school-year totals
for s in range(len(schools)):
    for y in range(5):
        a = sum(v[1 + y] for v in dept_m[s])
        b = sum(v[y] for v in chan_m[s])
        assert a == b, (schools[s], Y[y], a, b)


def county_map(path):
    """Project county outlines to SVG paths; 連江 and 金門 go in insets at the top left."""
    gj = json.load(open(path, encoding="utf-8"))
    k = math.cos(math.radians(23.7))
    insets = ["連江縣", "金門縣"]

    def rings(f):
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        return [ring for poly in polys for ring in poly]

    def bbox(fs):
        xs = [p[0] * k for f in fs for ring in rings(f) for p in ring]
        ys = [-p[1] for f in fs for ring in rings(f) for p in ring]
        return min(xs), min(ys), max(xs), max(ys)

    W, PAD = 320, 6
    main = [f for f in gj["features"] if f["properties"]["name"] not in insets]
    x0, y0, x1, y1 = bbox(main)
    scale = (W - 2 * PAD) / (x1 - x0)
    H = round((y1 - y0) * scale + 2 * PAD)

    def path(f, ox, oy):
        out = []
        for ring in rings(f):
            pts = [f"{(p[0] * k - ox) * scale + PAD:.1f},{(-p[1] - oy) * scale + PAD:.1f}" for p in ring]
            out.append("M" + "L".join(pts) + "Z")
        return "".join(out)

    paths = {f["properties"]["name"]: path(f, x0, y0) for f in main}
    boxes, top = [], 4
    for name in insets:
        f = next(f for f in gj["features"] if f["properties"]["name"] == name)
        bx0, by0, bx1, by1 = bbox([f])
        w, h = (bx1 - bx0) * scale + 2 * PAD, (by1 - by0) * scale + 2 * PAD
        # shift so the inset's box starts at (4, top); path() adds the padding
        paths[name] = path(f, bx0 - 4 / scale, by0 - top / scale)
        boxes.append({"n": name, "x": 4, "y": top, "w": round(w, 1), "h": round(h, 1)})
        top += h + 8
    return {"w": W, "h": H, "paths": paths, "boxes": boxes}


data = {
    "years": [int(y) for y in Y],
    "schools": school_rows,
    "regions": REGIONS,
    "counties": counties,
    "colleges": colleges,
    "depts": depts,
    "channels": CHANNELS,
    "dept": dept_m,
    "chan": chan_m,
    "map": county_map(f"{out_dir}/tw_counties.json"),
}
payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))

with open(template, encoding="utf-8") as f:
    tpl = f.read()
assert "/*DATA*/null" in tpl and "<!--BODY-->" in tpl
page = tpl.replace("/*DATA*/null", payload)
head_html, body = page.split("<!--BODY-->", 1)

if fragment_path:
    with open(fragment_path, "w", encoding="utf-8") as f:
        f.write(head_html + body)

doc = (
    '<!doctype html>\n<html lang="zh-Hant">\n<head>\n<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
    + head_html + "\n</head>\n<body>\n" + body + "\n</body>\n</html>\n"
)
with open(standalone_path, "w", encoding="utf-8") as f:
    f.write(doc)

print("schools", len(schools), "depts", len(depts), "counties", len(counties),
      "payload KB", round(len(payload.encode()) / 1024, 1))
