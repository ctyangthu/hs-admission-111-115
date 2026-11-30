# 東海大學 111–115 高中招生分析

國教署精進支持計畫：東海大學 111–115 學年度新生的來源高中（441 個來源、14,910 人次），依學系、入學管道、縣市與地區分列的互動儀表板。

線上版：<https://ctyangthu.github.io/hs-admission-111-115/>

## 檔案

| 路徑 | 內容 |
|---|---|
| `index.html` | 互動儀表板。資料與地圖已內嵌，下載後可離線開啟 |
| `data/dept_long.csv` | 來源 × 學院 × 學系 × 學年度人數 |
| `data/chan_long.csv` | 來源 × 入學管道 × 學年度人數 |
| `data/head.csv` | 各來源工作表表頭的逐年與五年總數 |
| `data/高中縣市對照.csv` | 每個來源的縣市、地區、判定方式與學校代碼（與教育部高中名錄比對） |
| `data/tw_counties.json` | 縣市界線（內政部 TGOS 1140318 版簡化） |
| `data/analysis.txt` | 描述統計、集中度、地區、偏好指數與卡方檢定結果 |
| `scripts/parse.py` | 讀取 Excel，統一學院與學系名稱，轉成長表並做一致性檢查（含總覽頁） |
| `scripts/analyze.py` | 產生 `data/analysis.txt` |
| `scripts/build.py`、`scripts/template.html` | 把資料與地圖嵌入網頁，產生 `index.html` |

## 更新資料

原始檔（目前是 `所有高中招生分析報告V2.xlsx`）沒有放進 repo。拿到新版 Excel 後：

```bash
pip install -r requirements.txt
python scripts/parse.py 所有高中招生分析報告V2.xlsx data
python scripts/analyze.py data > data/analysis.txt
python scripts/build.py data scripts/template.html index.html
```

`parse.py` 最後會列出它找到的資料問題。新增的來源要先補進 `data/高中縣市對照.csv`，否則 `build.py` 會停下來列出缺少的校名。網頁上「全部資料的重點」和「統計檢定」兩段是寫在 `scripts/template.html` 裡的文字，資料更新後要依 `data/analysis.txt` 手動修改。

## 資料處理

- 學系表和管道表是分開統計的，無法交叉。儀表板的管道篩選只影響摘要數字、管道圖、地圖、縣市長條和學校排行的人次。
- 縣市與地區來自 `data/高中縣市對照.csv`：名錄比對 361 校、人工比對 33 校、校名含縣市 27 校、推定 1 校（東山高中 → 臺中市）。非學校類別、境外臺校與無法判定共 19 個來源沒有縣市，不在地圖上。地區依國發會劃分。
- 學校代碼相同的 6 組是同一校改名，保持原檔分開列出。
- 三種四技管道 5 年合計 55 人，管道圖合為一色。
- 偏好指數 = 某縣市（或學校）某學院的占比 ÷ 全部來源該學院的占比。
