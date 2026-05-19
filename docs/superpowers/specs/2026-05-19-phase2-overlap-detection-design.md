# Phase 2: 重疊檢測 — 設計規格

> 2026-05-19 · awesome-catalogs v1.5.0

## 目標

在安裝新工具前，精準判斷它與已安裝工具的功能重疊程度，避免裝了功能重複的東西。

## 現狀問題

- `activity.json` 中的 item 只有 name/repo/domain，沒有功能描述
- `evaluate.py` 的 `eval_overlap()` 只做簡單的關鍵詞字串匹配
- 無法區分「輕度相關」和「高度重複」

## 設計

### 1. 資料結構擴充

activity.json 每個 item 新增三個欄位：

```json
{
  "name": "design",
  "domain": "Design",
  "description": "品牌設計、logo生成、UI調色板",
  "keywords": ["logo", "brand", "color", "palette"],
  "output_formats": ["html", "svg", "png"]
}
```

| 欄位 | 來源 | 用途 |
|------|------|------|
| `description` | SKILL.md 第一段 / README 摘要 | 場景比對 |
| `keywords` | 從 description + SKILL.md 提取 | 關鍵詞比對 |
| `output_formats` | 從 SKILL.md/README 檢測 | 輸出格式比對 |

### 2. 新模組：index.py

`awesome index` — 掃描所有已安裝 item，補齊 fingerprint。

**邏輯：**
- 遍歷 `activity.json` 中所有 item
- 對每個 item，找到對應的安裝目錄（`~/.claude/skills/<name>/`）
- 讀取 SKILL.md（skill）或 README.md（software/tool）
- 提取 description（前 120 字摘要）
- 提取 keywords（從 description + 功能描述區塊，最多 10 個）
- 檢測 output_formats（html/css/js → "html", pptx → "pptx", cli → "cli", pdf → "pdf" 等）
- 寫回 `activity.json`

### 3. 新模組：overlap.py

4 層加權比對引擎。

| 層 | 權重 | 比對方式 |
|----|------|----------|
| 功能關鍵詞 | 40% | 兩組 keywords 的 Jaccard 相似度 |
| 域匹配 | 25% | domain tag 相同 = 1.0，不同 = 0.0 |
| 輸出格式 | 20% | 輸出格式清單的 Jaccard 相似度 |
| 觸發場景 | 15% | description 文字相似度（共用關鍵詞密度） |

**最終分數公式：**

```
overlap_score = kw_score * 0.4 + domain_score * 0.25 + format_score * 0.2 + scenario_score * 0.15
```

產出 0.0–1.0，對應：

| 分數 | 等級 | 含義 |
|------|------|------|
| 0.0–0.2 | 無重疊 | 完全不同的工具 |
| 0.2–0.4 | 輕度相關 | 同域但功能不同 |
| 0.4–0.6 | 部分重疊 | 有共用功能但各有側重 |
| 0.6–0.8 | 高度重疊 | 功能大量重合 |
| 0.8–1.0 | 幾乎重複 | 可以考慮只留一個 |

### 4. CLI 指令

```
awesome index              # 掃描並補齊所有 item 的 fingerprint
awesome overlap <url>      # 計算一個新工具與所有已安裝 item 的重疊分數
awesome overlap            # 列出所有「重複功能群組」（同域 + 高分重疊對）
```

### 5. evaluate 整合

`eval_overlap()` 改用 `overlap.py` 引擎，不再用舊的簡單關鍵詞匹配。

### 6. SKILL.md 自然語言觸發

```
當使用者表達以下意圖時自動執行對應指令：

- 「想知道某工具值不值得裝」→ awesome evaluate <url>
- 「檢查是否和既有工具重複」→ awesome overlap <url>
- 「查看庫存中的重複項目」→ awesome overlap
- 「整理/更新/掃描已安裝項目」→ awesome index
```

## 檔案變更

| 檔案 | 動作 |
|------|------|
| `awesome_catalogs/index.py` | **新增** — index 模組 |
| `awesome_catalogs/overlap.py` | **新增** — overlap 引擎 |
| `awesome_catalogs/activity.py` | **修改** — install 時自動寫入 fingerprint |
| `awesome_catalogs/evaluate.py` | **修改** — eval_overlap 改用 overlap 引擎 |
| `awesome_catalogs/cli.py` | **修改** — 新增 index、overlap 子命令 |
| `SKILL.md` | **修改** — 新增自然語言觸發 |

## 測試

- `test_index.py` — 測試 fingerprint 提取
- `test_overlap.py` — 測試 4 層加權評分
