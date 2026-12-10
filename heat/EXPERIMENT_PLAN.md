# InferDoctor「RAG 分层人为退化实验」— 事实清单 + 实验设计 + 第一组真实数据

- 工具版本：InferDoctor 0.8.1（仓内 commit `da045d2`），Python 3.12.3，从源码以 `python3 -m inferdoctor` 运行（仓目录即包目录，无需安装）。
- 本文件所有数字均来自真实运行，原始输出在 `heat/raw/`，实验台脚本在 `heat/mini_rag.py`。未改动工具本体任何代码，未发布任何东西。

---

## 一、事实清单：工具实际吃什么、诊断什么、输出什么

### 1.1 定位（先纠正一个常见误解）

InferDoctor 的 RAG 诊断**不运行你的 RAG**。它是一个**离线证据诊断器**：你的 RAG 系统（任何框架）把一次执行的全过程记录成标准 Trace，你把 Case + Trace 喂给它，它做确定性分层归因。它不调模型、不算 embedding、不需要 GPU。唯一的例外是 Gold Context Probe（见 1.5），那是它唯一会主动发请求的功能。

### 1.2 输入：Case + Trace 两个 JSON

**Case**（`inferdoctor.rag.case.v1`，描述「这道题应该怎么答」）：

- 必填：`case_id`、`question`、`language`、`category`、`why_bad`
- 判据：`expected_sources`（必需源，带 `source_id`/`required`）、`required_facts`、`forbidden_claims`
- 事实/断言匹配是**确定性子串匹配**（NFKC 归一化 + casefold），模式 `all_terms` / `any_term` / `exact_phrase` / `human_review`。没有 LLM judge。
- 注意：自由文本的 `expected_answer`、`expected_behavior` 各被计为 **1 条 human-review 判据**（见 3.3 的实测影响）。

**Trace**（`inferdoctor.rag.trace.v1`，描述「这一次执行实际发生了什么」），必填顶层段：`system`、`pipeline`、`input`、`retrieval`、`context_selection`、`generation`、`postprocessing`、`timings`、`privacy`。诊断实际读取的关键字段：

| 段 | 关键字段 | 用途 |
|---|---|---|
| `retrieval` | `candidates[]`：`chunk_id`、`rank`、`score`、`source_id`、`text`/`text_sha256` | 源在不在、排第几 |
| `context_selection` | `selected_chunk_ids`、`dropped_chunk_ids`、`drop_reasons{}`、`context_text`、`truncated` | 选没选、为什么丢、上下文全不全 |
| `prompt` | `grounding_instruction_present`（布尔） | 提示词层归因的唯一开关证据 |
| `generation` | `raw_answer` | 原始答案的事实覆盖 |
| `postprocessing` | `final_answer` | 最终答案的事实覆盖、禁用断言检查 |
| `conversation` | `history_included`、`possible_contamination_signals` | 对话污染（可选段） |
| `privacy` | `content_included`、`redaction_applied`、`private_data_present`、`export_mode` | 内容可脱敏：只留 ID/哈希/长度也能诊断，缺失字段判 UNKNOWN 而非失败 |

### 1.3 诊断的层与类别（以 `core/rag.py` 的 `diagnose_rag` 实际代码为准）

层序（`layer_chain` 输出顺序）：conversation → **retrieval → ranking → context_selection → context → prompt → generation → postprocessing**。

| 类别 | 层 | 触发证据条件（代码级） | 置信 |
|---|---|---|---|
| `retrieval_failure` | retrieval | 必需源不在候选 `source_id` 集合中（候选带齐 source_id 时），或候选列表显式为空 | high |
| `ranking_failure` | ranking | 必需源被检索到但未入选，且 (a) `drop_reasons` 含 rank/top_k/cutoff/score threshold 字样，或 (b) 已选块恰好构成 rank 1..N 前缀且必需源最佳 rank 在前缀之外 | (a) high / (b) medium |
| `context_selection_failure` | context_selection | 必需源被检索到但未入选，且排序证据不成立（保守归因，不硬说是排序的错） | — |
| `context_truncation` | context | `truncated=true` 且最终上下文文本缺必需事实 | medium |
| `prompt_grounding_failure` | prompt | 上下文事实齐全、最终答案缺事实、且 `grounding_instruction_present=false` | medium（warn） |
| `model_reasoning_limitation` | generation | **diagnose 本身不直接下这个结论**：上下文+grounding 都成立但答案仍错时，diagnose 只给 `insufficient_evidence` 并推荐 Gold Context Probe；只有探针（金标上下文直喂模型仍答错）才能把锅落到生成层 | — |
| `answer_postprocessing_failure` | postprocessing | raw_answer 事实覆盖 > final_answer 事实覆盖 | high |
| `conversation_memory_contamination` | conversation | `history_included` 且有污染信号 | medium（warn） |
| `insufficient_evidence` | — | 任一关键字段缺失/脱敏不可见 → 对应层 UNKNOWN，不编造结论 | — |
| `no_clear_failure` | — | 证据下无确定性失败 | pass |

每个诊断带：evidence、evidence_strength、confidence、known/unknown 清单、next_experiment。整体输出还带 `evidence_sufficiency`（SUFFICIENT / PARTIAL / INSUFFICIENT）和 `minimal_next_probe`（按最早未决因果边界选的下一个最小探针）。

### 1.4 输出与命令

```bash
inferdoctor rag case init --output cases.jsonl        # 生成 Case 模板
inferdoctor rag case validate cases.jsonl
inferdoctor rag trace validate trace.json
inferdoctor rag diagnose --case case.json --trace trace.json [--format console|json|markdown]
inferdoctor rag compare --case case.json --before before.json --after after.json   # verdict: improved/regressed/unchanged/incompatible + 事实覆盖 delta
inferdoctor rag gate --cases cases.jsonl --before dir/ --after dir/               # PASS/BLOCKED/INCONCLUSIVE；退出码 0/1/2 可直接进 CI
inferdoctor rag probe gold-context --case case.json --context-file gold.md --endpoint URL --model M [--dry-run]
inferdoctor rag capture dify-knowledge ...            # Dify 检索结果转标准 Trace（唯一的现成 adapter）
```

### 1.5 环境事实（本次实测）

- 本机无本地 LLM 端点（Ollama 未运行）、无 sentence-transformers；有 numpy。→ 实验台用 TF-IDF 词法检索 + 确定性抽取式生成桩（见第二节），Gold Context Probe 本轮只做设计、未真跑。
- 仓库自带 `tests/test_rag.py` 的 `case()`/`trace()` 夹具构造器与 `init_case_template` 的虚构退货政策示例，是现成的 schema 参照，本实验的 Case/Trace 字段形状与之对齐。
- 仓库隐私口径：公开示例只许虚构数据。本实验语料为自编虚构公司手册，合规。

---

## 二、实验设计（可执行）

### 2.1 实验台 mini_rag.py（已建成，在 `heat/mini_rag.py`）

一个真实运行的最小 RAG，刻意不用任何 ML 框架，保证任何人零安装可复跑：

- **语料**：虚构《Northwind 手册》6 个小节 = 6 个 chunk（一节一块，`chunk_id = <source_id>#1`）：退货政策（必需源）、物流、保修、配件退货（14 天，干扰项）、退款时效、客服时间。
- **分块**：一节一块。**向量/检索**：TF-IDF + 余弦相似（纯 Python），候选池 top-5，带 rank/score/text/sha256。**选择**：top-3 入上下文。**提示词**：固定模板，`grounding_instruction_present` 记入 trace。**生成**：确定性抽取桩——返回上下文中与问题内容词子串重合最多（同分取更长）的句子；无重合则明确回答「I don't know based on the provided documents」。**后处理**：恒等。
- 每跑一次，从管线真实状态组装一份完整 Trace。退化 = 对管线动一个开关，其余保持健康。

> 诚实声明（文章里必须写）：生成层是抽取桩不是真 LLM——它模拟的是「胜任的生成器」的可观察行为（上下文里有事实就答出事实、没有就拒答/答偏）。本实验验证的是**trace 层归因**，不是模型能力。换真模型只需替换生成步并重跑，设计不变。

### 2.2 Case（已建成，`heat/raw/case.json`）

问题：*What is the return window for the blue widget?* 必需源 `returns-policy`；必需事实 `["30 days","return"]`（all_terms）；禁用断言 `["no refunds","cannot be returned"]`（any_term）。

### 2.3 对照指标（每组跑法）

- **「普通评测」列**：最终答案必需事实覆盖（1/1 → 0/1）+ 必需源是否进候选池。这就是一般 eval 工具能给的全部：一个掉下去的分数，不知道坏在哪。
- **InferDoctor 列**：diagnose 的 status / First Broken Layer / 类别 / evidence_sufficiency；compare 的 verdict 与 `final_required_fact_delta`；gate 的结论与退出码。
- **命中判定**：First Broken Layer 是否等于人为注入的层。

### 2.4 退化矩阵（注入方式 → 预期诊断）

| # | 注入（动哪一处） | 注入层 | 预期 First Broken Layer / 类别 | 备注 |
|---|---|---|---|---|
| D1 | 索引构建时丢掉必需源文档（模拟摄入/索引失败） | 索引 | retrieval / `retrieval_failure` | **已实跑，命中**（第三节） |
| D2 | 分块把「30 days」事实句切碎/埋进噪声块，事实块 TF-IDF 分数跌出候选池 | 分块 | retrieval / `retrieval_failure` | 工具无独立「分块层」：分块与索引的问题一律在 retrieval 层现形，这是工具层模型的真实边界，文章应如实写 |
| D3 | 查询用字符 n-gram、文档用词级 tokenizer 编码（模拟 embedding 模型/版本错位） | 向量 | retrieval / `retrieval_failure` | 工具无法区分「向量坏了」与「文档没了」——两者同落 retrieval，区分证据只在 score 元数据里；正好演示 UNKNOWN 纪律的边界 |
| D4 | 重排器把必需块（rank 6）压在干扰块之后，选择取干净 top-3 前缀；或在 `drop_reasons` 写 `dropped by top_k cutoff` | 重排 | ranking / `ranking_failure` | 前缀法 medium 置信；显式 drop reason 法 high 置信，两种各跑一次 |
| D5 | 必需块 rank 2 却被选择器跳过（过滤 bug），已选 rank 集合 {1,3,4} 非前缀，drop_reason 写非排序原因如 `deduplicated` | 选择 | context_selection / `context_selection_failure` | 与 D4 对照：同样是「检索到没入选」，证据不同、归因不同 |
| D6 | 必需块入选，但上下文预算截断把事实句切掉，`truncated=true`、context_text 缺事实 | 上下文 | context / `context_truncation` | |
| D7 | `grounding_instruction_present=false`，生成桩切「无 grounding 模式」：无视上下文、答通用话术（缺事实词） | 提示词 | prompt / `prompt_grounding_failure` | 若 flag=true 而答案仍错，工具按设计只给 insufficient_evidence + 推荐金标探针——把这一格也跑出来，是全文最有说服力的一幕 |
| D8 | 上下文与提示词都健康，生成桩（或真模型）仍拒答/答错 | 生成 | diagnose 不定罪 → Gold Context Probe 定层 | 需真实 OpenAI 兼容端点才能完成探针；本机无端点，本格只做设计 + `--dry-run` 展示探针请求形状 |
| D9 | raw 答案正确，后处理器把答案截成前 N 字（模拟摘要/格式化 bug） | 后处理 | postprocessing / `answer_postprocessing_failure` | high 置信，最干净的一格 |
| D10 | （可选）trace 里加 `conversation.history_included=true` + 污染信号 | 对话 | conversation / `conversation_memory_contamination` | 实验台无对话状态，属 trace 字段级注入，标注清楚即可 |
| D11 | （对照）把健康 trace 的候选列表字段删掉 | 证据 | `insufficient_evidence`，retrieval 层 UNKNOWN | 演示「日志不全时工具拒绝下结论」，与 D1 对照（空列表≠没记录） |

### 2.5 全矩阵执行步骤（写文章时照此跑）

1. 语料扩到 ~10 节、3 个 Case（退货 30 天 / 保修 2 年 / 退款 10 天），每 Case 一个必需源；健康基线全跑一遍存 `traces-before/`。
2. `mini_rag.py` 加 `--variant` 开关实现 D1–D7、D9（每个 variant 只改一处管线行为）；每次只对**一个** Case 的管线注入退化，其余 Case 保持健康，存 `traces-after/`。
3. 每 variant 跑：`trace validate` → 逐 Case `diagnose --format json` → 逐 Case `compare` → 全量 `gate`。预期 gate 每次 BLOCKED 且只点名被注入的那个 Case + 那一层。
4. 汇总表从 JSON 输出程序化生成（禁止手抄数字）：列 = variant / 注入层 / 普通评测覆盖 before→after / compare verdict / FBL / sufficiency / 是否命中。
5. D8 在有端点的机器上补跑（任一本地 Ollama / OpenAI 兼容服务即可），无端点则用 `--dry-run` 输出作展品并在文中标注未真跑。

---

## 三、已跑出的第一组真实数据（D1：健康基线 + 索引丢源）

运行时间 2026-11-08，命令与全部原始输出在 `heat/raw/`（`out-*.txt`、`diagnosis-*.json`、`metrics.json`、两份 trace）。

### 3.1 普通评测视角（只有分数）

| 跑法 | 最终答案 | 事实覆盖 | 必需源进候选池 |
|---|---|---|---|
| 健康 | "The blue widget can be returned within 30 days of delivery." | **1/1** | 是 |
| D1 退化 | "Standard shipping for the blue widget takes 5 business days." | **0/1** | 否 |

普通评测到此为止：分数 1→0，答案错得还挺像样（物流句冒充退货答案），坏在哪一层——无信息。

### 3.2 InferDoctor 视角

健康基线 diagnose（退出码 0）：

- status **PASS**，类别 `no_clear_failure`，First Broken Layer 未确立，八层全部 UNKNOWN（无证据不乱标 PASS，这是它的纪律）。
- 附带一个真实细节：evidence_sufficiency 为 **PARTIAL**，minimal_next_probe = HUMAN_REVIEW——原因见 3.3。

D1 退化 diagnose（退出码 1）：

- status **FAIL**，类别 `retrieval_failure`，**First Broken Layer: retrieval**，evidence_sufficiency **SUFFICIENT**，证据原文：`Required source not retrieved: returns-policy`；下一步建议：`Probe retrieval with the expected source terms and inspect indexing or source availability.`（正好指向索引/源可用性——与注入点吻合）

compare（退出码 1）：verdict **regressed**，`final_required_fact_delta: -1`，`context_required_fact_delta: -1`，`forbidden_claim_delta: 0`。

gate（退出码 1，CI 可直接拦截）：

```
Cases: 1   Regressed: 1
QUALITY GATE: BLOCKED
returns-window-001
  First broken layer: retrieval
  Evidence sufficiency: SUFFICIENT
```

### 3.3 跑的过程中发现的三个真实细节（都可写进文章）

1. **自由文本判据会让健康基线停在 PARTIAL**：Case 里的 `expected_answer`、`expected_behavior` 各算 1 条 human-review 判据，确定性检查全过也消不掉，于是健康诊断的 sufficiency 是 PARTIAL 并附一个人审探针。想让健康基线拿到 SUFFICIENT，要么去掉自由文本字段只留确定性判据，要么接受并如实说明。这不是 bug，是它「不把没验过的算验过」的口径。
2. **生成桩调了两次才像样**：第一版抽取按词重合选句，选中了「Keep the receipt…」；第二版标题句「Blue widget returns.」与事实句同分先赢。改成子串匹配 + 同分取长句后才稳定选中事实句。教训与文章主题正好同构：**基线不先验健康，退化实验全是假的**——每格退化跑之前必须先证明同配置健康跑法是 PASS。
3. **分块/向量没有独立层**：工具的层链从 retrieval 开始。分块切坏、embedding 错位、文档没入索引，三种根因在 trace 上的可观察形态都是「必需源不在候选里」，同落 `retrieval_failure`。工具的 next_experiment 会让你查 indexing/source availability，但层内细分靠人。这是 InferDoctor 现行层模型的真实边界，文章不回避反而是可信度加分项。

---

## 四、卡点与限制（如实）

- **生成层（D8）本轮未真跑**：本机无 LLM 端点、无 embedding 模型库，`pip` 大下载不在本轮授权内。设计已落到可执行（2.4/2.5），探针命令与判定语义已核（`docs/rag/gold_context_probe.md`）；补跑条件 = 任一台有 Ollama/OpenAI 兼容端点的机器，约半小时工作量。
- **生成桩是本实验最大的方法论折扣**：已在 2.1 声明。缓解：全文数据的归因逻辑只依赖 trace 字段（候选、选择、上下文、raw/final 答案），这些字段由真实管线状态生成；换真模型只换 generation 一步的产生方式。
- 其余设计（D2–D7、D9–D11）未跑，属设计交付；每格的预期类别都已对照 `diagnose_rag` 源码条件逐条核过（见 1.3 表），不是凭文档猜的。

## 五、下一步（按序）

1. 给 `mini_rag.py` 加 `--variant` 与多 Case 支持，按 2.5 跑全矩阵，程序生成汇总表。
2. 在有端点的机器上补 D8 金标探针真跑（含 flag=true 答案仍错 → insufficient_evidence 的对照格 D7b）。
3. 用汇总表 + gate 输出截图写旗舰稿（中英各一版），文中带 2.1 的方法论声明与 3.3 的三条真实细节。
