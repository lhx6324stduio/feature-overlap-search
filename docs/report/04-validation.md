# 正确性测试与持续集成

贡献人 古哲，负责 Issue [#4](https://github.com/rootrisk/feature-overlap-search/issues/4) 的 `tests/`、`.github/workflows/test.yml` 和本小节。

## 测试思路

两种算法互相对拍只能说明它们的结果一致，不能说明结果正确。如果两者对规则有相同的误解，或者共用的读入代码出错，对拍照样通过。课程数据也帮不上这个忙：两套数据里没有重复特征和空特征，也没有哪条查询的前 4 名出现同分或不足 4 个。所以测试分三层，前两层都不依赖“两种算法一致”。

1. **手算预期。** 按题目规则手工算出 10 个小用例的答案，写在 `tests/handcases.py`。每个用例走两条路径：直接调用算法的 `build` 和 `search`；写成 TSV 文件后运行真实命令行，逐行核对结果文件的表头、排名、对象 ID 和分数。
2. **独立的参考实现。** `tests/brute_force.py` 按题目定义直接写成：对每个参考对象求它与查询的交集大小，去掉 0 分，按 `(-overlap, ref_id)` 排序，取前 `k` 个。它不引用 `algorithms/` 里的任何代码。`scan` 和 `index` 各自与它比较 1,500 次小规模随机查询。
3. **课程数据全量对拍。** `tests/compare_results.py` 在同一批查询上比较两个实现的有序结果，并用数据自带 README 给出的分数核对每条查询。

## 手算用例

分数是查询与参考对象共有的不同特征数。排序规则是分数降序，同分按 `ref_id` 升序，只保留正分，最多 `k` 个。下表的预期都是手算的，没有运行任何实现。

| 用例 | 参考对象与查询 | 手算过程与预期 |
| --- | --- | --- |
| `course_example` | 课程小样例，`k=4` | Q1 与 R2 共有 a、b、f 得 3 分，与 R1 共有 a、b 得 2 分。Q2 与 R3 得 2 分，与 R1 得 1 分。 |
| `duplicate_features` | R1=`a,a,b`，R2=`a,c,c,c`，R3=`b,b,b,b`；查询 `b,a,b` | 去重后查询是 {a,b}。R1 得 2 分，R2 和 R3 各 1 分。重复计分会让 R3 超过 1 分。 |
| `tie_sorted_by_ref_id` | 参考表顺序为 R3、R4、R1、R2；查询 `a,b` | R1、R2、R3 都是 2 分，R4 是 1 分。输出必须重排成 R1、R2、R3、R4。 |
| `ref_id_compared_as_string` | R2、R10、R1 都含 a；查询 `a` | 三者都是 1 分。按字符串比较，"R10" 的第 2 个字符 '1' 小于 "R2" 的 '2'，所以顺序是 R1、R10、R2。 |
| `tie_at_kth_place` | 参考表顺序为 R5、R4、R1、R3、R2；查询 `a,b,c`，`k=2` | R1 得 3 分，R3、R4、R5 都是 2 分。第 2 名取同分中 ID 最小的 R3，尽管 R5、R4 在表里更靠前。 |
| `no_match` | 查询 `x,y`，没有对象含 x 或 y | 结果为空，结果文件只有表头。 |
| `empty_features` | R1 的特征为空，查询 Q1 的特征为空 | Q1 没有结果。Q2=`a` 只命中 R2，空结果不影响下一条查询。 |
| `fewer_than_k` | 查询 `a,b`，`k=4`，只有 R1、R2 得正分 | 输出 R2（2 分）、R1（1 分）两行，不用 0 分对象补足。 |
| `similar_feature_names` | R1=`a,ab,abc`，R2=`ab`，R4=`abcde`；查询 `ab,abcd` | 特征按整串匹配。R1 和 R2 各 1 分，R4 为 0 分。 |
| `query_order_preserved` | 查询文件顺序为 Q9、Q1 | 结果按查询文件的顺序输出，先 Q9 后 Q1。 |

重复特征和空字段在算法接口上看不到，因为接口传入的已经是集合。这两类情况由命令行测试覆盖，它从真实的 TSV 文件读起。命令行测试另外核对了 `examples/expected.tsv`，以及省略 `--k` 时默认输出 4 个结果。

**用例本身是否有效。** 用例通过只能说明没发现问题，所以反过来检查了一次：故意写出 5 个带典型错误的实现，确认每一个都会被对应的用例判为失败。

| 故意写错的实现 | 判它失败的用例 |
| --- | --- |
| 同分时保持参考表的输入顺序 | `tie_sorted_by_ref_id`、`tie_at_kth_place` |
| 把 ID 当数字比较 | `ref_id_compared_as_string` |
| 先截取前 `k` 个候选再排序 | `tie_at_kth_place` |
| 用 0 分对象补足 `k` 个 | `no_match`、`empty_features`、`fewer_than_k` |
| 把前缀相同当作匹配 | `similar_feature_names` |

另外临时把读入代码改成不去重，`--algo index` 的 12 个命令行测试中只有 `duplicate_features` 失败，说明这个用例确实在检查去重。

## 对拍脚本

```bash
python tests/compare_results.py --data-dir student_data/01_search/medium_10k --k 4
```

脚本读取目录下的 `reference.tsv` 和 `queries.tsv`，默认比较 `scan` 和 `index`。结果不一致时，对每条有差异的查询输出查询 ID、首个差异排名和双方的完整结果，退出码为 1。例如：

```text
DIFFERENT: scan and index disagree on 1 of 2 queries
query_id=Q1 first differing rank=2
  scan : [('R3', 3), ('R1', 2)]
  index: [('R3', 3), ('R2', 2)]
```

两个可选参数提供不依赖对拍的检查。

- `--algos brute index` 把其中一方换成参考实现。
- `--expect-overlaps 28,20,12,6` 要求每条查询的分数序列恰好是给定值。数据 README 写明 `medium_10k` 的每条查询有 28 个目标特征，另有三个干扰对象分别共有 20、12、6 个特征，所以预期的 Top-4 分数是 28、20、12、6。`large_100k` 对应 45、30、20、10。这组数来自数据说明，与我们的代码无关。

## 持续集成

`.github/workflows/test.yml` 在每次 PR 和 `main` 更新时运行 `python -m unittest discover -s tests`，覆盖 Ubuntu 和 Windows、Python 3.10 和最新的 3.x。测试只用标准库。某个算法模块缺失时，对应的测试直接报错，不会被悄悄跳过。

## 验收记录

验收时 `main` 上还没有代码，因此把 Issue #1 的 `feat/cli-io`（提交 `790891c`）和 Issue #3 的 PR 7（提交 `e770fcc`）合到本地目录后运行。环境为 Linux，Python 3.10、3.11、3.13 的结果相同。

| 检查 | 结果 |
| --- | --- |
| 参考实现：10 个手算用例 | 通过 |
| `index`：10 个手算用例，1,500 次随机查询与参考实现比较 | 通过 |
| 命令行 `--algo index`：10 个手算用例、`examples/expected.tsv`、默认 `k` | 通过 |
| 5 个故意写错的实现 | 全部被判为失败 |
| 对拍脚本的比较逻辑（首个差异排名、长度不同、退出码） | 通过 |
| `medium_10k`：`index` 与参考实现比较 | 200 条查询全部一致，共 800 行；分数序列全部是 28、20、12、6 |
| `large_100k`：`index` 与参考实现比较 | 500 条查询全部一致，共 2,000 行；分数序列全部是 45、30、20、10 |
| `scan` 的全部测试，以及 `scan` 与 `index` 的对拍 | 待测，等待 Issue #2 |

1,500 次随机查询中，530 次结果内有同分，332 次同分恰好跨过第 `k` 名，466 次结果为空，406 次结果不足 `k` 个。

全套共 79 个测试。目前可运行的 53 个全部通过，其余 26 个都需要 `algorithms/scan.py`。课程数据上的两条命令如下，`large_100k` 在测试环境中用时约 1 分钟。

```bash
python tests/compare_results.py --data-dir student_data/01_search/medium_10k --k 4 --algos brute index --expect-overlaps 28,20,12,6
python tests/compare_results.py --data-dir student_data/01_search/large_100k --k 4 --algos brute index --expect-overlaps 45,30,20,10
```

待验收事项：

- `algorithms/scan.py` 合入后运行分工指南中的三条命令，并把上表最后一行换成实际结果。

```bash
python -m unittest discover -s tests
python tests/compare_results.py --data-dir student_data/01_search/medium_10k --k 4 --expect-overlaps 28,20,12,6
python tests/compare_results.py --data-dir student_data/01_search/large_100k --k 4 --expect-overlaps 45,30,20,10
```

- GitHub Actions 的首次运行结果，包括 Windows 环境。
- 全部合并后从干净检出按 README 复现一次。

## 答辩提纲（1 分 15 秒）

- **前 15 秒**　对拍只能证明两种算法一致，不能证明正确，课程数据里也没有同分和重复特征。所以另外准备了手算用例和一个独立的参考实现。
- **接下来 35 秒**　打开 `tests/handcases.py` 的 `tie_at_kth_place`：`k=2`，R1 得 3 分，R3、R4、R5 都是 2 分，第 2 名应当是 ID 最小的 R3。运行 `python -m unittest discover -s tests -v`，指出该用例在两种算法和命令行上都通过。再展示 `duplicate_features`：`b,b,b,b` 只算 1 分。
- **最后 25 秒**　运行对拍命令，展示“全部一致”和分数序列 28、20、12、6 的检查结果。说明出现差异时脚本会给出查询 ID 和首个差异排名，交给对应实现的负责人修正。
