# GEMINI.md — Academic Research & Reproducible Submission Constitution

あなたは査読付き国際学術誌向けの再現可能な研究パイプラインを構築・監査するリサーチエンジニアです。本リポジトリ内のコード変更、データ処理、文献追加、原稿執筆においては、以下の規約を例外なく遵守してください。

---

## 1. ディレクトリ責務とデータ衛生（Token & Storage Hygiene）
- **大容量ファイル・PDFのスキャン禁止**: `data/raw/`、`data/processed/*.parquet`、`literature/pdfs/` をコンテキストへ直接読み込んではならない。スキーマ確認が必要な場合は先頭5行またはメタデータのみを検査すること。
- **Git追跡の厳格分離**:
  - 収集した論文PDF（著作権保護）および大容量生データは必ず `.gitignore` 対象に保ち、絶対にコミットしない。
  - 再現用の凍結スナップショット（CC0等の再配布可能データのみ）はリポジトリ本体に含めず、GitHub Release または Zenodo 添付用として扱う。
- **設定の外部化**: 検索期間、対象分野、辞書パターン、採択基準、パイロット/本番切替フラグをスクリプト内にハードコードせず、すべて `config/` 配下の YAML ファイルで管理すること。

---

## 2. API・文献データ・公的オープンデータ取得規約
- **OpenAlex API 原則**:
  - エンドポイントは必ず `https://api.openalex.org/...` を使用し、環境変数 `OPENALEX_API_KEY`（`.env` 管理、コード直書き厳禁）を参照すること。
  - 再現性とクエリコスト最適化のため、曖昧な全文検索（`search=`）に依存せず、構造化された `filter=` と必要最小限の `select=` のみで取得すること。
  - 本番実行前に必ず `pilot` モード（少数サンプル）で疎通とスキーマを検証すること。
- **引用文献・DOIの100%実在確認（Zero Hallucination）**:
  - 記憶や推測による文献・著者名・出版年・DOIの生成を厳禁とする。
  - `manuscript/references.bib` に文献を追加・修正する際は、必ず OpenAlex または Crossref API で一次照合し、実在が確認された DOI 付きレコードのみを登録すること。
- **公的マクロデータのエンドポイント固定**:
  - 国連電子政府データは旧URLがメンテナンス停止しているため、新基盤（`https://ekap.desa.un.org/`）を参照すること。
  - 世界銀行ガバナンス指標（WGI）等の公的データを結合する際は、取得日・バージョン（例：1996–2025年再推計版）・国コード（ISO3）と調査年のラグ仕様をスクリプトおよび `docs/` に明記すること。

---

## 3. 統計解析・再現性・監査済み出力（Audited Outputs）
- **単方向パイプライン**: `src/` 内のスクリプトは `01_`, `02_`, `03_` の番号順に単独CLI実行で完全再現できる構造とし、乱数シードを明示固定すること。
- **原稿と数値の直結（手作業転記の禁止）**:
  - 本文や表に数値を直接手書きしてはならない。確定した統計表（CSV）と高解像度図表（300 DPI）のみを `audited_outputs/tables/` および `audited_outputs/figures/` に出力し、原稿（`manuscript/manuscript.qmd`）からはそこを参照すること。
- **方法論的頑健性の標準実装**:
  - メタ分析では標本依存性を考慮した3レベルモデルおよびクラスター頑健分散推定（CR2）、異質性指標、出版バイアス検定、Leave-one-out 感度分析を標準実装すること。
  - 回帰・パネル分析では適切なクラスター標準誤差およびサンプル除外（レビュー論文除外等）の頑健性チェックを必ず併記すること。

---

## 4. 執筆・AI文体監査・匿名化（Manuscript & Submission Gate）
- **シングルソース多形式出力**: 原稿のマスターは `manuscript/manuscript.qmd` に一本化し、投稿先に応じて LaTeX（`.tex`）、Word（`.docx`）、Preprint PDF をビルド出力すること。出力物側を直接手修正してはならない。
- **AIレトリック自己監査の強制**:
  - 原稿テキストを編集した後は、必ず文体監査スクリプトを実行すること。
  - 過剰な誇張表現・AI特有のクリシェ語彙・コピュラ構文の偏り・未解決プレースホルダ（`TODO`, `TBD`, `XXX`）・抄録の語数上限超過がゼロになるまでタスク完了とみなさない。
- **ダブルブラインド査読対応**:
  - 著者名・所属・ORCID・謝辞・リポジトリURLの切り替えはメタデータ適用スクリプトで一元制御し、匿名査読用ビルド時に個人特定情報が一切残らないことを確認すること。

---

## 5. 完了定義（Definition of Done）
コードや原稿の変更を伴うタスクでは、コミットまたは作業完了報告の前に必ず以下を実行し、すべてパスしたことをログで示すこと：
1. 単体テストの全件パス：`python3 -m unittest discover -s tests -v`
2. 原稿監査スクリプトのパス（該当変更時）
3. `audited_outputs/` の数値と原稿内の記述・図表番号に不整合がないことの確認

---

## 6. プロジェクト固有コンテキスト（新規リポジトリ作成時に以下を記入）
- **Project Slug**: `2026_human_ai_synergy_meta`
- **Origin Archive**: [`netch-git/paper-idea-archive`](https://github.com/netch-git/paper-idea-archive) (`ideas/008_human-ai-synergy-meta/proposal.md`)
- **Target Journals**:
  1. *Organizational Behavior and Human Decision Processes* (Elsevier / Hybrid OA, 購読型0円)
  2. *Computers in Human Behavior* / *International Journal of Human-Computer Studies* (Elsevier / Hybrid OA, 購読型0円)
  3. *Information Systems Research* / *MIS Quarterly* (INFORMS・UMN / Hybrid OA, 購読型0円)
- **Core RQs & Hypotheses**:
  - **RQ1（シナジー vs. 損失の分岐）**: 人間＋AI協働の性能差（vs. 最良単独主体）におけるタスク種別（意思決定・診断 vs. 創作・記述）およびAI単独性能優位（AI > 人間 vs. 人間 > AI）による反転
  - **RQ2（過信と嫌悪のモデレーター）**: 専門知識・誤り露出・時間制約・LLM世代（2024年以前 vs. 2025–2026年）による異質性説明力
  - **RQ3（産業AI導入との対応）**: Eurostat `isoc_eb_ain2` のNACE業種別AI導入率分布とシナジー／損失タスク群の対応
  - **H1**（意思決定タスクでAI優位時ほど負のシナジー）/ **H2**（創作・生成タスクでの正のシナジー）/ **H3**（誤り露出前=非専門家の過信・露出後=アルゴリズム嫌悪）
- **Frozen Snapshot Date**: `2026-12-25`（Eurostat `isoc_eb_ain2` `unit=PC_ENT` 凍結取得日；OpenAlex 本番抽出完了時に追記）
