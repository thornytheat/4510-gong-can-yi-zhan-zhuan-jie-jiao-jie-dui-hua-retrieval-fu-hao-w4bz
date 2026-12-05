# 共餐驿站转介交接对话检索运行约束

AI/ML - 搜索与推荐。站点权限与备忘版次 → 按时窗和职责检索 → 拼成交接答复 → 权限变更后禁止回读。

## 功能模块

| 职责 | 执行动作 | 对外入口 | 源码 | 单元测试 |
|---|---|---|---|---|
| M1 转介会话范围 | 解释查询并核对词语范围 | `词典变更与查询` | `src/mealhandoff/transfer_context/contracts.py` `src/mealhandoff/transfer_context/phrases.py` `src/mealhandoff/transfer_context/service.py` | `tests/test_transfer_context.py` |
| M2 交接备忘版次 | 审核更正与索引条目 | `目录变更与回滚` | `src/mealhandoff/handoff_memos/contracts.py` `src/mealhandoff/handoff_memos/postings.py` `src/mealhandoff/handoff_memos/service.py` | `tests/test_handoff_memos.py` |
| M3 站点职责授权 | 核对权限与生效窗 | `限制变更与查询` | `src/mealhandoff/station_scope/contracts.py` `src/mealhandoff/station_scope/eligibility.py` `src/mealhandoff/station_scope/service.py` | `tests/test_station_scope.py` |
| M4 交接原文召回 | 读取匹配与候选来源 | `ask-handoff` | `src/mealhandoff/memo_recall/contracts.py` `src/mealhandoff/memo_recall/matching.py` `src/mealhandoff/memo_recall/service.py` | `tests/test_memo_recall.py` |
| M5 驿站时窗报数 | 核对可见的站点观测 | `观测变更与查询` | `src/mealhandoff/desk_availability/contracts.py` `src/mealhandoff/desk_availability/history.py` `src/mealhandoff/desk_availability/service.py` | `tests/test_desk_availability.py` |
| M6 转介答复合成 | 输出可执行的业务结果 | `ask-handoff` | `src/mealhandoff/handoff_brief/contracts.py` `src/mealhandoff/handoff_brief/selection.py` `src/mealhandoff/handoff_brief/service.py` | `tests/test_handoff_brief.py` |
| M7 引文绑定 | 写入并回读版本凭据 | `GET /api/receipt/{id}` | `src/mealhandoff/handoff_citations/contracts.py` `src/mealhandoff/handoff_citations/audit.py` `src/mealhandoff/handoff_citations/service.py` | `tests/test_handoff_citations.py` |

## 已知边界与回归

| 登记号 | 条件 | 系统处理 | 实现 | 用例 |
|---|---|---|---|---|
| TRAP-19 | 同短语的候选规则竞争 | 按明确优先级与稳定标识选择 | `src/mealhandoff/transfer_context/phrases.py` | `tests/test_transfer_context.py::TestQueryUnderstanding::test_overlapping_dictionary_priority_is_deterministic` |
| TRAP-23 | 邻接窗口共用一个时点 | 开始计入且结束排除 | `src/mealhandoff/station_scope/eligibility.py` | `tests/test_station_scope.py::TestEligibilityRules::test_adjacent_window_does_not_block` |
| TRAP-26 | 两个草稿基于同一世代同时签发 | 按事务内的世代比较拦截迟到提交 | `src/mealhandoff/operations.py` | `tests/test_register_workflow.py::TestRegisterWorkflow::test_two_prepared_changes_do_not_overwrite_each_other` |
| TRAP-35 | 授权条件过滤后没有可用条目 | 空集合不计排名与关联词 | `src/mealhandoff/memo_recall/service.py` | `tests/test_memo_recall.py::TestCandidateDiscovery::test_empty_acl_mask_produces_no_rank_scores` |
| TRAP-42 | 已采样数据在请求完成后才到达 | 同时检查时间窗与观测可见时点 | `src/mealhandoff/desk_availability/history.py` | `tests/test_desk_availability.py::TestObservations::test_excludes_future_and_late_observation` |
| TRAP-43 | 没有相关词项时计算权重 | 空召回给明确结果 | `src/mealhandoff/memo_recall/matching.py` | `tests/test_memo_recall.py::TestCandidateDiscovery::test_no_relevant_token_yields_empty_lexical_index` |
| TRAP-45 | 全角字符和组合重音混排 | 存储到原文字符区间的映射 | `src/mealhandoff/transfer_context/phrases.py` | `tests/test_transfer_context.py::TestQueryUnderstanding::test_normalized_phrase_keeps_original_unicode_span` |
| TRAP-50 | 通道的原始得分尺度不同 | 按名次归并保留来源 | `src/mealhandoff/memo_recall/matching.py` | `tests/test_memo_recall.py::TestCandidateDiscovery::test_lane_scale_invariant_and_derived_from_ranks` |
| TRAP-53 | 长短查询混跑导致上下文串扰 | 每次检索单独处理请求的候选与上下文 | `src/mealhandoff/memo_recall/service.py` | `tests/test_memo_recall.py::TestCandidateDiscovery::test_mixed_query_sequence_does_not_poison_the_recall` |
| TRAP-54 | 授权窗口或上游版本变化 | 拒绝旧回执的回读与复用 | `src/mealhandoff/handoff_citations/audit.py` | `tests/test_handoff_citations.py::TestReceiptGuard::test_reverification_rejects_changed_document_window` |
