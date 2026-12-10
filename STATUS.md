# InferDoctor 兼管状态（RK Edge Doctor 线兼管，2026-11-05 起）

仓库：https://github.com/anguoyang/inferdoctor （PyPI: inferdoctor）；本地 ~/workspace/inferdoctor
定位：AI 应用证据驱动诊断 + 回归门禁 CLI（First Broken Layer / UNKNOWN 纪律），Doctor 家族
应用层，与 RK Edge Doctor（板卡层）同信条不同层。低成本维护规格，不抢 RK 主线。

## 基线（2026-11-05 接管时）
- v0.8.0（2026-08-22）后停滞；星 3；PyPI 月下载约 59。
- **PyPI 无现成发布通道**：.github/workflows 只有 tests.yml（无 trusted publishing），
  按派单规矩 v0.8.1 只发 GitHub Release，PyPI 缺通道一事报主会话、不临时要 token。
- issue #3（aYuhangZhang 的 i18n 扩展）：主会话 2026-11-05 已回复接续（console 输出先行）。

## 已完成
- **v0.8.1 续命版已发布（2026-11-05）**：https://github.com/anguoyang/inferdoctor/releases/tag/v0.8.1
  内容：console 报告器状态/系统标签接入既有 i18n（en/ja/zh，英文输出经 cmp+SHA 校验与 v0.8.0
  逐字节一致；文件报告/gate 语义/共享诊断文案未动，属 #3 后续步）、README 英日双版与
  rk-edge-doctor 互挂（对侧已同步推送）、CHANGELOG + 版本 0.8.1。全量测试 467 passed
  （基线 452 + 新增 15）。过程：首跑被网络断连未落盘；次跑按停止条件停下（console 摘要实际
  在 reporters/console.py 而非 cli.py），任务书范围修正后第三跑完成（commit 3b0eea3，已合 main）。
  issue #3 已回帖同步第一步落地。**PyPI 未发**：无现成发布通道，Release 说明中已如实注明。
  **用户 2026-11-08 晚间批复定版：暂不补发，PyPI 保持 0.8.0**，不登记 trusted publishing；
  本项结案，用户改口再重开。→ 主会话接续：XERJ 贡献者页（inferdoctor 已于 2026-11-08 提交，同 rk-bench 等三仓一样在 XERJ 检查队列，终态继续核验）。

## 热度试探（用户 2026-11-08 22:04 批准：「死马当活马医，先试试，效果还是不佳可以考虑封存」）
【2026-11-11 冻结注记】宣传全面暂停令（用户 11-11 11:03）：除知乎外全部停发——本计划的 dev.to 旗舰稿、Show HN/Product Hunt 事件票、r/RAG 稿全部停摆，只剩知乎路径经主会话；已完成的第一步实验数据保留。另：开源类开发引擎口径改为一律 Argon(agy)，没额度等恢复、不许 Codex 顶。
基线（2026-11-08 实查）：星 3、PyPI 月下载 59 / 周 7。楔子 = First Broken Layer 一个概念打透。
动作：①旗舰内容——RAG 分层人为退化实验（逐层弄坏，看普通评测只报分数掉、
InferDoctor 指出坏在哪层），英文 dev.to、中文只发知乎（用户 2026-11-10 令：中文 SNS 只留知乎、掘金停发）；②README 补 30 秒终端演示
（asciinema）+ 两分钟可跑的埋回归示例；③12 月初 Show HN 以本仓为优先载体、其后
Product Hunt（既定事件票）；④r/RAG 社区稿（用户亲发、Muse 备稿，讲实验不讲产品）。
判定：内容发出 30 天看星、PyPI 周下载、第一个陌生人 issue/问答；全零则换受众
（Agent 评测人群）再试一轮；再零则按用户口径封存（停维护投入、仓保持现状）。

## Open threads
- awesome 名单收录：tensorchord/Awesome-LLMOps PR #1108（Observability 类）、
  tugkanboz/awesome-ai-testing PR #188（LLM and AI System Testing 类），均 2026-11-05 已投、
  维护者身份已披露，跟进终态（合并/被拒都核验后销项）。

## 台账
- 本仓纳入开源矩阵台账与周一试探账本数据源（星数、PyPI 下载、issue/PR 动态），与四仓并列。

## 到期封存（2026-11-17 用户令）
按原热度试验口径到期封存：热度试验判定线（内容发出 30 天看星/PyPI 周下载/首个陌生人 issue）不再追加投入，D2–D11 未跑完即终止；仓保持现状、不删，PyPI 保持 0.8.0。外部 issue/PR 出现时仍按 48 小时口径回应。
