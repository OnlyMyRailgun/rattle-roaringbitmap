<p align="center"><img src="docs/assets/mark.svg" width="84" alt=""></p>

<h1 align="center">rattle-roaringbitmap</h1>

<p align="center">
  <a href="https://github.com/OnlyMyRailgun/rattle-roaringbitmap/actions/workflows/ci.yml"><img src="https://github.com/OnlyMyRailgun/rattle-roaringbitmap/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  · <a href="README.md">English</a>
  · <a href="bench/README.md">性能报告</a>
  · <a href="proofs/Lib.antt">证明</a>
  · <a href="https://github.com/OnlyMyRailgun/rattle-roaringbitmap/releases">版本发布</a>
</p>

用 [Rattle](https://github.com/anthropics/rattle) 编写的 32 位 [Roaring 位图](https://roaringbitmap.org/)。**AnTT 已经证明，数组和位图双向转换时，集合里的元素不会丢失或凭空增加。** 证明覆盖了库中实际执行的两段转换循环。

## 加入第 4,097 个元素时会发生什么？

整数的高 16 位决定它属于哪个容器。一个容器里的 4,096 个低位值用有序数组存储，数据占 8 KiB，恰好与 1,024 个 64 位字组成的位图相同。再插入一个新值就会切换到位图，删回 4,096 个值时又会转回数组。

![在 42 号容器中插入 3 后，数组切换为位图。删除 3 后切回数组。两次转换都保留了元素 5。](docs/assets/containers.svg)

## 用法

```rust
use rattle_roaringbitmap::RoaringBitmap;

let mut a = RoaringBitmap::new();
a.insert(42);
a.insert(65_536);
assert!(!a.insert(42));

let mut b = RoaringBitmap::new();
b.insert(42);
b.insert(u32::MAX);

assert_eq!(a.intersection(&b).to_vec(), vec![42u32]);
assert_eq!(a.difference(&b).to_vec(), vec![65_536u32]);
assert_eq!(a.union(&b).len(), 3);
```

`insert` 和 `remove` 返回集合是否发生变化。`contains` 查询成员，`len` 返回 64 位计数，`is_empty` 判断是否为空。`container_counts()` 依次返回数组和位图容器数量。集合运算返回新集合，`to_vec()` 将所有元素按升序写入新数组。

## 证明覆盖到哪里？

| 范围 | 已检查的性质 | 依据 |
|---|---|---|
| 键和稠密位图 | 键拆分和重组、索引、掩码、单个机器字的集合运算，以及修改一位时其余位保持不变 | [契约](src/word.rt) · [证明](proofs/Lib.antt) |
| 数组转位图 | `pack` 生成 1,024 个字，即使输入乱序或重复，也保留相同的集合 | [循环不变量](proofs/Invariants.antt) |
| 位图转数组 | 对完整的位图容器，`unpack` 输出所有成员，严格递增且无重复 | [排序引理](specs/Lib.antt) · [循环证明](proofs/Lib.antt) |
| 公开 API | 切换时机、计数、外层目录合并、数组查找和混合集合运算由测试覆盖，完整功能正确性仍待证明 | [原生测试](src/main.rt) · [差分测试](tests/differential.rs) |

把并集里的按位或改成按位与，就会丢掉只出现在一边的元素。下图用 8 位示意 AnTT 为什么拒绝这一改动。运行 `make rejection` 可以在临时副本中复现真实的编译检查，还能验证把数组里的每个值都错误写入第 0 位时，转换证明也会失败。

![并集实现从 OR 改为 AND，四个只出现在一侧的位丢失，AnTT 拒绝该实现。](docs/assets/proof.gif)

## 性能实测

下表是单个 Xeon Platinum 8592+ 逻辑核上九轮测量的中位数。单位为微秒，越低越快。三个实现读取相同的输入。

| 工作负载 | Rattle | roaring-rs 0.12.0 | CRoaring 5.7.0 |
|---|---:|---:|---:|
| Census · 插入 101,212 个有序值 | 588.50 | 649.40 | 437.47 |
| Census · 查询 100,000 次 | 956.56 | 290.00 | 816.66 |
| Census · 求交集 | 5.75 | 1.85 | 1.22 |
| 稀疏数据 · 求差集 | 606.89 | 54.84 | 23.44 |

这组稀疏差集的耗时约为 CRoaring 的 26 倍，下一步值得分析有序数组合并的开销。详见[五项操作、进程峰值内存和复现方法](bench/README.md)及[原始测量数据](bench/samples.csv)。

## 本地运行

在支持 AVX2 的 x86-64 Linux 上准备 Bash、Make、Python 3 和 rustc。将 [rattleup 的社区预编译包](https://github.com/mikamika06/rattleup/releases/tag/rattle-3237c1496) 解压到项目同级目录。仅在信任发布者时使用该工具链，具体版本及 SHA-256 见[英文文档](README.md#run-the-checks)。

```sh
export RATTLE_HOME="$(realpath ../rattle-x86_64-linux)"
export PATH="$RATTLE_HOME/bin:$PATH"
make check
make release
make bench-smoke
```

[GitHub Actions](.github/workflows/ci.yml) 在每次推送到 `main` 或提交、更新 PR 时依次运行以上三条 Make 命令。两个原生构建共用输出目录，应按顺序运行。

| 命令 | 用途 |
|---|---|
| `make check` | 检查库的证明和类型，执行原生测试、含 2 万次混合操作的五组差分测试，以及两组证明拒绝测试 |
| `make release` | 开启 O3 优化，重新检查证明并运行原生测试 |
| `make bench-smoke` | 用 Python 集合核对 Rattle 基准程序在合成输入上的结果 |
| `make benchmark` | 运行[完整三方基准](bench/README.md#reproduce)，需要额外的 C 和 Rust 构建依赖 |

[差分测试脚本](scripts/differential.sh) 在临时副本中移除证明标注，用 rustc 编译兼容部分，对照 Rust 的 `BTreeSet`。库、原生测试和 Rattle 基准程序均直接用 Rattle 编译。

当前版本仅支持内存中的 32 位集合。游程容器、标准序列化、64 位键和显式 SIMD 尚未实现。Rattle 仍是未经安全审计的研究预览版，使用前请阅读[信任假设与已知局限](https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL.md)。

## 许可证

可任选 [MIT 许可证](LICENSE-MIT) 或 [Apache 许可证 2.0 版](LICENSE-APACHE)。SPDX 表达式为 `MIT OR Apache-2.0`。
