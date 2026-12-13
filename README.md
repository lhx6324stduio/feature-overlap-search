# 大量数据中的快速检索

《高级算法设计与分析》课程大作业问题 1。项目将实现一个 Python 命令行工具，读取参考对象和查询的 TSV 文件，按共同特征数返回 Top-k。直接扫描作为基线，排序索引通过二分查找定位候选。

## 开始协作

1. 阅读[五人分工与 Agent 执行指南](./%E9%97%AE%E9%A2%981_%E4%BA%94%E4%BA%BA%E5%88%86%E5%B7%A5%E4%B8%8EAgent%E6%89%A7%E8%A1%8C%E6%8C%87%E5%8D%97.md)，查看共用接口和可复制的启动指令。
2. 打开下表中自己的 Issue，按建议分支开始工作。李程浩先提交共用接口和小样例，其他成员按接口并行开发。
3. 在 PR 描述中关联 Issue，并附上运行记录。完成两种算法的全量对拍后再测性能。

| Issue | 负责人 |
| --- | --- |
| [#1 实现命令行、TSV 接口与项目集成](https://github.com/rootrisk/feature-overlap-search/issues/1) | 李程浩（组长） |
| [#2 实现直接扫描基线](https://github.com/rootrisk/feature-overlap-search/issues/2) | 唐宇天 |
| [#3 实现排序索引与二分检索](https://github.com/rootrisk/feature-overlap-search/issues/3) | 郑敦凯 |
| [#4 建立正确性测试、全量对拍与 CI](https://github.com/rootrisk/feature-overlap-search/issues/4) | 古哲 |
| [#5 运行性能实验并分析时间与内存](https://github.com/rootrisk/feature-overlap-search/issues/5) | 刘恒星 |

## 安装与运行

安装 Python 3.10 或更高版本，从仓库根目录运行命令。命令行与 TSV 读写使用 Python 标准库，无需安装额外依赖。

```bash
python main.py search --help
```

`scan` 由 Issue #2 提供，`index` 由 Issue #3 提供。对应算法模块接入后，可用课程小样例运行以下命令。

```bash
python main.py search --db examples/reference.tsv --query examples/queries.tsv --algo scan --k 4 --out scan-results.tsv
python main.py search --db examples/reference.tsv --query examples/queries.tsv --algo index --k 4 --out index-results.tsv
```

对照 [expected.tsv](examples/expected.tsv) 核对表头和四条匹配记录。`--algo` 默认 `scan`，`--k` 默认 `4`，`--out` 指定结果文件。

## 输入输出与算法接口

- 参考表使用 `ref_id`、`features`，查询表使用 `query_id`、`features`。文件为 UTF-8 TSV，ID 在各自的表中唯一。特征以英文逗号分隔，读取时去重。空特征字段表示空集合。
- `search_io.read_references(path)` 和 `search_io.read_queries(path)` 返回按输入顺序排列的 `list[tuple[str, frozenset[str]]]`，每项包含 ID 和特征集合。
- `algorithms/scan.py` 和 `algorithms/index.py` 各提供 `build(references)` 与 `search(state, query_features, k)`。`build` 保持传入的参考数据不变，返回供多次查询复用的状态。`search` 返回有序的 `(ref_id, overlap)` 列表，按 `(-overlap, ref_id)` 排序，保留至多 `k` 个正分匹配。
- `search_io.write_results(path, results)` 接收按查询顺序产生的 `(query_id, matches)`，输出 `query_id`、`rank`、`ref_id`、`overlap` 四列。每条查询的排名从 1 开始，无正分匹配时跳过该查询。

## 配套数据

从课程数据包取得 `student_data/01_search/`，放在项目检出目录。使用课程小样例验证输出格式，再对 `medium_10k` 和 `large_100k` 运行正确性和性能实验。将下面的 `medium_10k` 路径替换成 `large_100k` 即可切换数据集。

```bash
python main.py search --db student_data/01_search/medium_10k/reference.tsv --query student_data/01_search/medium_10k/queries.tsv --algo index --k 4 --out medium-results.tsv
```

问题定义和现场演示步骤见[报告草稿](docs/report/01-problem.md)。
