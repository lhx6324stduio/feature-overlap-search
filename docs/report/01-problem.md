# 问题定义与命令行工具

贡献人 李程浩（组长），负责 Issue [#1](https://github.com/rootrisk/feature-overlap-search/issues/1)（PR [#6](https://github.com/rootrisk/feature-overlap-search/pull/6)）的共享接口、TSV 输入输出、命令行入口、课程小样例与主干集成，并担任 Issue [#4](https://github.com/rootrisk/feature-overlap-search/issues/4) 的代码审查人。

## 问题定义

给定 $N$ 个带标识符的参考对象及其特征集合，以及一批带标识符的查询。对查询特征集合 $Q$ 和参考对象的特征集合 $F_r$，匹配分数为 $\lvert Q \cap F_r \rvert$，即两者共有的不同特征数。特征权重相同，重复特征只计一次。每条查询按分数降序和参考对象标识符升序排列，返回至多 $k$ 个正分结果。

## 输入输出与调用流程

输入由两个 TSV 文件组成。参考表有 `ref_id` 和 `features` 两列，查询表有 `query_id` 和 `features` 两列。程序将逗号分隔的特征转换为集合，再调用所选算法的 `build` 函数构建一次预处理状态。每条查询复用这一状态调用 `search`。CLI 保留查询的输入顺序，为每条查询的结果生成从 1 开始的排名，并输出 `query_id`、`rank`、`ref_id`、`overlap` 四列。直接扫描和排序索引共用这一入口，可通过 `--algo` 切换。

课程样例中，查询 `Q1` 与 `R2` 和 `R1` 分别有 3 个和 2 个共同特征，所以排名依次为 `R2`、`R1`。当 `k=4` 时，`Q1` 只有这两条正分记录。

## 现场演示提纲（1 分 30 秒）

- **前 25 秒**　打开 `examples/reference.tsv` 和 `examples/queries.tsv`，用 `Q1` 手算 `R2` 的 3 分。
- **接下来 45 秒**　按 README 的两条命令运行 `scan` 和 `index`，展示结果文件的四列，以及两种模式如何复用同一入口。
- **最后 20 秒**　对照 `examples/expected.tsv` 解释排序和正分筛选，将演示交给负责算法的组员。
