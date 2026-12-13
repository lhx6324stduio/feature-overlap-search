# 性能实验与结果分析

刘恒星负责实验脚本、运行记录和本节分析。关联 [Issue #5](https://github.com/rootrisk/feature-overlap-search/issues/5)，审查人郑敦凯。

## 测量方法

- **建库与查询时间**。同一进程只读一次 `reference.tsv` 和 `queries.tsv`，两种算法复用同一批输入。用 `time.perf_counter_ns()` 分别测量一次 `build` 和一次整批 `search`。每轮重新建库，随后用该状态依次执行所有查询。查询结果随每次调用释放。输入解析、结果 TSV 序列化与写出、实验 TSV 写出均在测量范围之外。
- **额外内存**。计时全部完成后另做内存轮次。输入已载入并持续保留时启动 `tracemalloc`，以此时的已追踪字节数为基线。每个阶段开始前重置峰值，记录阶段峰值减去同一基线，单位为字节。建库峰值包含构建过程中的临时分配，整批查询峰值包含仍驻留的建库状态和查询分配。测量范围为 Python 跟踪到的分配，整进程 RSS、解析输入所占的内存和结果写出均在此范围之外。
- **重复与记录**。两类测量均使用 `k=4`、3 轮，每轮交换两种算法的先后顺序。TSV 保留每轮的时间和内存值，以及各指标的最小值、中位数、最大值。每个时间值对应同一轮次独立采集的内存值。TSV 还记录实际对象数、查询数、运行参数、环境、命令、Git HEAD 和参与实验的源文件内容摘要。复跑时可固定 `PYTHONHASHSEED=0`。

## 小样例验证

在 Windows 构建 26300、AMD Ryzen 9 8945HX（32 个逻辑处理器）、CPython 3.10.10 上运行。算法和读入代码来自 Git HEAD `28c1543`，实验脚本的版本由 TSV 中的 `source_sha256` 一并标识。全套 79 个现有测试通过。小样例有 3 个参考对象、2 条查询，两种算法的有序结果全部一致，各 4 行。

在仓库根目录用 PowerShell 复跑。

```powershell
$env:PYTHONHASHSEED = '0'
python -m unittest discover -s tests
python tests/compare_results.py --data-dir examples --k 4
python benchmarks/run.py --data-dir examples --k 4 --repeat 3 --out benchmarks/example-results.tsv
```

下表为 3 轮中位数，逐轮结果及最小值、最大值见 [example-results.tsv](../../benchmarks/example-results.tsv)。

| 算法 | 建库（µs） | 整批查询（µs） | 建库额外峰值（B） | 查询额外峰值（B） |
| --- | ---: | ---: | ---: | ---: |
| 直接扫描 | 1.2 | 4.9 | 208 | 816 |
| 排序索引 | 4.9 | 5.4 | 1,472 | 1,716 |

样例中两种算法的整批查询只需数微秒，轮次波动超过中位数差值。这组数据用于验证测量流程。

## 正式实验

2026 年 12 月 13 日在 `perf/search-benchmark` 上运行，Git HEAD 为 `28c1543`，环境为 Windows 构建 26300、AMD Ryzen 9 8945HX（32 个逻辑处理器）、CPython 3.10.10。两套数据均先完成全量对拍，再依次进行性能实验。

| 数据集 | 参考对象 | 查询 | 每种算法的结果行数 | 所有查询的 Top-4 分数 |
| --- | ---: | ---: | ---: | --- |
| `medium_10k` | 10,000 | 200 条全部一致 | 800 | 28、20、12、6 |
| `large_100k` | 100,000 | 500 条全部一致 | 2,000 | 45、30、20、10 |

将课程数据包的 `student_data/01_search/` 放在仓库根目录，用以下命令复现。每条对拍命令成功后再进行后续测量。

```powershell
$env:PYTHONHASHSEED = '0'
python tests/compare_results.py --data-dir student_data/01_search/medium_10k --k 4 --expect-overlaps 28,20,12,6
python tests/compare_results.py --data-dir student_data/01_search/large_100k --k 4 --expect-overlaps 45,30,20,10
python benchmarks/run.py --data-dir student_data/01_search/medium_10k --k 4 --repeat 3 --out benchmarks/medium-results.tsv
python benchmarks/run.py --data-dir student_data/01_search/large_100k --k 4 --repeat 3 --out benchmarks/large-results.tsv
```

下表为 3 轮中位数。查询均摊时间为整批查询中位数除以实际查询数。每轮原始值、各指标的最小值和最大值、运行命令及源码摘要见 [medium-results.tsv](../../benchmarks/medium-results.tsv) 和 [large-results.tsv](../../benchmarks/large-results.tsv)。

| 数据集 | 算法 | 建库（ms） | 整批查询（ms） | 查询均摊（ms/条） | 建库额外峰值（MiB） | 查询额外峰值（MiB） |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `medium_10k` | 直接扫描 | 0.723 | 952.895 | 4.764 | 0.158 | 0.090 |
| `medium_10k` | 排序索引 | 477.915 | 24.992 | 0.125 | 30.933 | 6.218 |
| `large_100k` | 直接扫描 | 16.016 | 44,955.705 | 89.911 | 1.527 | 0.812 |
| `large_100k` | 排序索引 | 14,001.040 | 328.396 | 0.657 | 462.539 | 91.713 |

![两种算法在两套课程数据上的建库时间、整批查询时间和两阶段额外内存峰值，点为中位数，横线为三轮最小值至最大值](05-benchmarks.png)

## 成本与适用范围

- **查询和总用时**。以扫描时间除以索引时间，`medium_10k` 和 `large_100k` 的整批查询分别加速 38.1 倍和 136.9 倍。将建库与整批查询的中位数相加，整体加速分别约 1.90 倍和 3.14 倍。按同一批数据的查询均摊时间估算，索引多花的建库时间约需 103 条和 157 条查询才能收回。这个估算假设后续查询的平均成本与本实验相近。
- **内存成本**。排序索引在构建时展开并排序特征记录，随后将特征和参考 ID 分别保存在两条并行元组中。`large_100k` 的索引建库峰值为 462.539 MiB，查询阶段为 91.713 MiB。前者包含构建时的临时分配，后者包含在整批查询期间一直保留的索引。输入已载入的内存另计。
- **适用范围**。两套课程数据的查询带有预设的目标对象和干扰对象，实测加速比对应这两批查询。高频特征会扩大二分查找后需要遍历的命中区间和候选集合，增加计分与排序开销。参考对象数、每个对象的特征数和查询数也随数据集一起变化，两组实测只能比较这两套负载的表现，无法单独估计其中任一因素的影响。
