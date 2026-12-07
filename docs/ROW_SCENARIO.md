# 同排四屏整卡换语与更正切换

本场景由 `tools/build_row_scenario.py` 生成 `fixtures/row_scenario.json`，在全新数据库用
`python3 -m service --db state/row.sqlite3 demo --scenario fixtures/row_scenario.json` 回放。
共 34 步，覆盖两个资料架：主排 `row-a-shelf`（四屏换语与两版更正）和 `row-b-shelf`
（等精度步骤冲突的整卡停发）。生成脚本可重复运行，产物与已签入的清单逐字节一致。

## 主排：四屏清单与备用语言

| 屏幕 | 首选 `zh-cn` 资料 | 备用 `en` 资料 | 基线决策 |
| --- | --- | --- | --- |
| `seat-row-a1` | open/select/confirm 完整 | 完整 | 首选语言，`fallback=false` |
| `seat-row-a2` | 完整 | 完整 | 首选语言，`fallback=false` |
| `seat-row-a3` | 缺 `confirm` | 完整 | 整组改用英文，`fallback=true`，三步齐全 |
| `seat-row-a4` | 完整 | 完整 | 首选语言，`fallback=false` |

第三屏首选语言缺少确认步骤，因此该屏整套采用同一备用语言，不与首选语言混拼；其余三屏
仍发首选语言。每张卡的 open/select/confirm 都必须完整，缺步时不会拼凑不同语言的步骤。

## 两版更正稿与版本选择

晚到记录宣布旧的遥控器确认键作废。两份更正草案都基于同一代（generation 1）暂存，都覆盖
四屏，且只有发布动作才会原子切换当前版次；先暂存不决定结果。

- **甲版（选用，`correction-jia`）**：四屏的 `confirm` 来源统一改写为
  “使用屏幕侧键确认语言。”，措辞与本地固件现状一致，发布后四屏全部回到首选语言、步骤完整。
  代价是四张卡全部重印。
- **乙版（不选，`correction-yi`）**：保留一、二、四屏已印好的旧确认卡，只补第三屏并重印
  复看；它仍引用已作废的旧遥控器确认措辞。选择乙版的代价是三块屏继续向观众展示失效的旧
  确认键说明，且发布后仍需再做一次全排更正才能与本地固件对齐。

甲版发布后 generation 升到 2。乙版仍以 generation 1 为基线，发布时返回 409 `draft_stale`，
不能整卡切换——整卡不允许混用两个版本。若要改用乙版，必须按当前代重新暂存。

## 旧回执失效

甲版发布前为第三屏的备用英文路径开档并签发了 `row-a-receipt`。发布后资料证明（proof）
变化，再次签发同一回执返回 410 `copy_stale`；更正仅暂存未发布时，旧回执仍可签发，
证明“发布”而不是“暂存”才是失效边界。

## 整卡停发

`row-b-shelf` 中同一屏的 `confirm` 步骤出现两份同等适用、措辞不同的更正来源
（屏幕侧键 vs 旧遥控器键），固件区间同为 `[20,45)`、控件同为 `remote`，权重相同。
决策返回 `layout_steps_conflict`、`issuable=false`、`conflicts=["confirm"]`，即指出冲突
屏号对应步骤并整卡停发；此时新的副本准备被 409 `review_required` 拒绝，旧回执再次签发
返回 410 `copy_stale`。

## 相关领域规则

- 备用语言只能整套采用（`DOMAIN.md` 边界与退化）。
- 同控件下固件适用区间更窄的步骤优先；实现见 `decisions.relevance`，区间宽度作为同控件
  候选的次序项，控件专用说明仍优先于通用说明。
- 同一语言同一发布线的等精度步骤冲突返回 `layout_steps_conflict`，即使存在完整的备用语言
  指南也不得静默改用备用语言。
