# 研究テーマ提案シート：人間とAIの協働はいつ「シナジー」から「過信・嫌悪の損失」へ転じるのか？

* **ID**: `008`
* **作成日**: 2026年12月25日
* **ステータス**: `spun-out`（個別リポジトリ移行完了・実行コード＆Colab格納済み）
* **スピンアウト先リポジトリ**: [`netch-git/human-ai-synergy-meta`](https://github.com/netch-git/human-ai-synergy-meta)
* **前提条件**: **追加アンケート・独自実験・有料DBは一切不要**（0円運用可能な多層メタ分析＋欧州企業AI導入パネル統合検証）
* **基本ルール**: [`netch-git/paper-template`](https://github.com/netch-git/paper-template) 準拠

---

## 1. 仮タイトルと投稿候補ジャーナル（個人単著・追加費用0円前提）

* **仮タイトル（日本語）**：人間とAIの協働はいつ「シナジー」から「過信・嫌悪の損失」へ転じるのか？―意思決定・創作・誤り露出を分離した多層メタ分析と欧州企業AI導入パネルの統合検証
* **仮タイトル（英語）**：*When Does Human–AI Collaboration Yield Synergy Versus Loss? A Multilevel Meta-Analysis Separating Task Type, Error Exposure, and Expertise, Integrated with European Enterprise AI Adoption Data*

| ジャーナル名（出版社） | 方法論・スコープ適合性 | 出版形態・APC目安 |
| :--- | :--- | :--- |
| **Organizational Behavior and Human Decision Processes**（Elsevier） | Logg et al. (2019) をはじめアルゴリズム受容・過信・意思決定バイアスの実証研究の中核誌。 | **ハイブリッド**（購読型は **APC 0円**） |
| **Computers in Human Behavior** / **International Journal of Human-Computer Studies**（Elsevier） | ヒューマン・AIチーミングのタスク別効果量や時間圧力・専門性による調整効果を扱うメタ分析と好相性。 | **ハイブリッド**（購読型は **APC 0円**） |
| **Information Systems Research** / **MIS Quarterly**（INFORMS・UMN） | 経営情報システム分野で企業のAI導入実態（Eurostat `isoc_eb_ain2`）とミクロ実験のギャップを架橋する研究に適する。 | **ハイブリッド**（購読型は **APC 0円**） |

（※APCや最新のOA規定・AI利用開示ポリシーは投稿前に各誌の公式Author Guidelinesで確認すること。）

---

## 2. 新規性・リサーチギャップ、RQと仮説モデル

### リサーチギャップと新規性
1. **「人間単独より改善（Augmentation）」と「最良の単独主体より改善（Synergy）」の混同**：Vaccaro et al. (2024) のメタ分析は、人間＋AIの組み合わせが平均すると人間単独・AI単独のどちらか優れた方を下回る（$g = -0.23$）一方、創作タスクでは正のシナジーが生じ、意思決定タスクでは損失が生じることを示した。
2. **「アルゴリズム嫌悪（Aversion）」と「自動化バイアス（Over-reliance）」の同時整理不足**：古典研究では「誤りを見ると避ける嫌悪」（Dietvorst et al., 2015）と「非専門家が過度に頼る選好」（Logg et al., 2019）が対立的に論じられてきたが、LLM時代（2024–2026年）の実験では時間圧力・誤り露出・専門性によって正反対のバイアスが同居する。これを欧州の業種別AI導入率（Eurostat `isoc_eb_ain2`）と突合し、「現場でどの業務から人間主導／AI主導を切り替えるべきか」を定量化した統合研究はまだ希少である。

### リサーチクエスチョン（RQ）
* **RQ1（シナジー vs. 損失の分岐）**：人間＋AI協働の性能差（vs. 最良単独主体）は、タスク種別（意思決定・診断 vs. 創作・記述）およびAIの単独性能優位（AI > 人間 vs. 人間 > AI）によってどの程度反転するか。
* **RQ2（過信と嫌悪のモデレーター）**：専門知識（専門家 vs. 非専門家）、誤り露出の有無、時間制約、LLM世代（2024年以前 vs. 2025–2026年）は、効果量の異質性を有意に説明するか。
* **RQ3（産業AI導入との対応）**：欧州各国のNACE業種別AI導入率（Eurostat `isoc_eb_ain2`）の分布は、メタ分析で「シナジーが出やすいタスク群」と「自動化バイアスによる損失が出やすいタスク群」のどちらに偏っているか。

### 主要仮説
* **H1**：意思決定タスクでは、AIが人間単独を上回る場合ほど人間側の介入・アンカリングによる負のシナジーが大きくなりやすい。
* **H2**：創作・生成タスクでは、人間単独・AI単独のいずれと比較しても正のシナジーが維持される。
* **H3**：誤り露出がない初期状態では非専門家ほど過信（自動化バイアス）が強まり、明確な誤り提示後には一転してアルゴリズム嫌悪（過小利用）が顕在化する。

---

## 3. オープンデータ × メタ分析のデータ設計

### オープンデータ（すべて無料公開・API/CSV取得可）

| データセット名（提供機関） | 公式URL | 観測単位・期間・主要変数 |
| :--- | :--- | :--- |
| **Eurostat: Artificial intelligence by NACE Rev. 2 activity（`isoc_eb_ain2`）** | https://ec.europa.eu/eurostat/databrowser/view/isoc_eb_ain2/ | 欧州各国のNACE Rev. 2業種別・年次AI導入率（2021–2025年、2026年12月更新）。用途別・企業規模別の導入比率を業種プロファイルとして結合。 |
| **OECD.AI Policy Observatory（政策・トレンド公開データ）** | https://oecd.ai/en/ | 各国のAI政策・イニシアティブ（900件超）およびAI関連ライブ指標。研究実施国×年のガバナンス文脈（規制・リテラシー施策）を補足する調整変数として活用。 |

### メタ分析設計（PRISMA 2020準拠・0円運用）
* **検索データベース**：OpenAlex API、Semantic Scholar、PubMed/PMC、Crossref、arXiv、PsyArXiv、J-STAGE（有料DB非アクセスによる限界は Limitations に明記）。
* **英語検索クエリ例**：
  ```text
  ("human-AI" OR "human-algorithm" OR "LLM-assisted" OR "AI-assisted")
  AND
  ("synergy" OR "collaboration" OR "teaming" OR "automation bias" OR "algorithm aversion" OR "algorithm appreciation")
  AND
  ("experiment" OR "RCT" OR "randomized" OR "decision making" OR "diagnostic")
  ```
* **組み入れ基準**：(1) 2015–2026年公表の実験・RCT・準実験、(2) 人間単独・AI単独・人間＋AI協働の3条件（または参照ベースライン2条件）の客観的タスク成績を報告、(3) Hedges' $g$ に変換可能な平均・SD・$t/F$/正答率差と標本サイズ $N$ が報告されていること。
* **除外基準**：自己報告の満足度・信頼感のみ（客観的タスク成績の欠如）、定性的ケーススタディ、AI単独性能が未報告でシナジー評価不能な研究。

---

## 4. 統計解析プロトコル（Python / R 再現設計・Colab CPU対応）

1. **二重ベースラインの3水準メタ分析（R `metafor` + `clubSandwich`）**
   * Vaccaro et al. (2024) の公開OSF枠組みをベンチマークに、① **Synergy効果量**（人間＋AI vs. 最良単独主体）と ② **Augmentation効果量**（人間＋AI vs. 人間単独）を別々に算出（Hedges' $g$、REML推定＋CR2頑健標準誤差）。
2. **2024–2026年LLM拡張・メタ回帰・出版バイアス検証**
   * モデレーターとして `task_type`（意思決定 vs. 創作）、`model_generation`（従来ML vs. LLM）、`expertise`（専門家 vs. 非専門家）、`error_exposure`（誤り提示有無）、`time_pressure`（時間制約有無）を投入。
   * $Q$ 検定、水準別 $I^2$、$\tau^2$、95%予測区間、Contour-enhanced Funnel Plot、多層 Egger 検定、Selection Model を報告。
3. **産業AI導入率とのマッピング**
   * 各実験のドメイン（医療・金融・法務・IT・クリエイティブ等）を NACE Rev. 2 セクターに対応づけ、Eurostat `isoc_eb_ain2` の導入率と「シナジー／損失効果量」の散布図・重み付き集計を作成する。

---

## 5. 裏取り済みの主要先行研究（APA第7版準拠）

1. Dietvorst, B. J., Simmons, J. P., & Massey, C. (2015). Algorithm aversion: People erroneously avoid algorithms after seeing them err. *Journal of Experimental Psychology: General*, *144*(1), 114–126. https://doi.org/10.1037/xge0000033
2. Logg, J. M., Minson, J. A., & Moore, D. A. (2019). Algorithm appreciation: People prefer algorithmic to human judgment. *Organizational Behavior and Human Decision Processes*, *151*, 90–103. https://doi.org/10.1016/j.obhdp.2018.12.005
3. Vaccaro, M., Almaatouq, A., & Malone, T. (2024). When combinations of humans and AI are useful: A systematic review and meta-analysis. *Nature Human Behaviour*, *8*(12), 2293–2303. https://doi.org/10.1038/s41562-024-02024-1

---

## 6. 想定される査読者の指摘と事前対策

* **「Vaccaro et al. (2024) のメタ分析との差分・新規性は何か？」**
  → ①2024年以降のLLM・生成AI実験の大幅拡充、②「誤り露出・専門性・時間圧力」による嫌悪 vs. 過信の同時分岐検定、③Eurostat `isoc_eb_ain2` との業種別導入マップ統合の3点を冒頭で明確に比較表化する。
* **「実験タスクの産業マッピング（NACE対応）が恣意的にならないか？」**
  → 実験タスクとNACE業種の対応規則をOSFで事前登録し、マッピング不確かな汎用タスクは「未割当（`UNASSIGNED`）」として除外する感度分析を併記する。
* **「個人単著でのスクリーニング客観性は確保されているか？」**
  → AI補助の一次判定＋著者本人の全件目視確認＋2週間間隔の再コーディング一致率（Intra-rater reliability, Cohen's $\kappa$）を報告し、AIツール利用範囲を投稿誌ポリシーに沿って簡潔に開示する。

---

## 7. 最初の一歩（今週着手できる3ステップ）

- [ ] **産業AI導入パネル取得**：`src/01_fetch_eurostat_oecd.py` で Eurostat `isoc_eb_ain2` を取得し、2021–2025年の業種別AI導入率推移表を作成する。
- [ ] **Vaccaro et al. (2024) のOSF構造確認**：先行論文のコーディング項目と公開リポジトリを確認し、`protocol/coding_template.csv` の追加項目（`model_generation`, `error_exposure`, `time_pressure`）を確定する。
- [ ] **2024–2026年LLM実験の試験抽出（15–20本）**：`src/02_fetch_openalex_pilot.py` で OpenAlex API クエリを回し、3条件が揃う最新論文の件数と効果量欠損率を確認する。
