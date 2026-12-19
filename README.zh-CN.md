<p align="center"><img src="docs/assets/mark.svg" width="84" alt=""></p>

<h1 align="center">rattle-roaringbitmap</h1>

<p align="center">
  <a href="https://github.com/OnlyMyRailgun/rattle-roaringbitmap/actions/workflows/ci.yml"><img src="https://github.com/OnlyMyRailgun/rattle-roaringbitmap/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  · <a href="README.md">English</a>
  · <a href="bench/SIMD.md">性能报告</a>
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
| 稠密容器 SIMD | 输入为两个完整容器时，1,024 个字中的每一位都满足并、交、差对应的布尔语义 | [实现](src/container/dense.rt) · [证明](proofs/Dense.antt) |
| 稀疏容器 SIMD | 八路匹配掩码中的每一位都能正确判断该值是否在对侧数据块中。筛选写入、跨块推进、并集与尾部处理由测试覆盖 | [实现](src/container/sparse.rt) · [证明](proofs/Sparse.antt) |
| 公开 API | 切换时机、计数、外层目录合并、数组查找和混合集合运算由测试覆盖，完整功能正确性仍待证明 | [原生测试](src/main.rt) · [差分测试](tests/differential.rs) |

把并集里的按位或改成按位与，就会丢掉只出现在一边的元素。下图用 8 位示意 AnTT 为什么拒绝这一改动。运行 `make rejection` 可以在临时副本中复现真实的编译检查，还能验证把数组里的每个值都错误写入第 0 位时，转换证明也会失败。

![并集实现从 OR 改为 AND，四个只出现在一侧的位丢失，AnTT 拒绝该实现。](docs/assets/proof.gif)

## 性能实测

在同一个 Xeon Platinum 8592+ 逻辑核上，优化版和 v0.1.0 使用相同输入，轮换测试顺序。下表是 12 轮耗时中位数，单位为微秒，越低越快。

| 数据集 | 操作 | v0.1.0 | Rattle SIMD | 加速比 |
|---|---|---:|---:|---:|
| 稀疏数据 | 并集 | 612.727 | 100.855 | 6.08× |
| 稀疏数据 | 交集 | 601.421 | 49.095 | 12.25× |
| 稀疏数据 | 差集 | 609.556 | 49.620 | 12.28× |
| Census | 并集 | 5.067 | 3.097 | 1.64× |
| Census | 交集 | 5.795 | 2.208 | 2.62× |
| Census | 差集 | 5.856 | 2.202 | 2.66× |

稀疏数据包含 128 对容器，每个容器有 512 个值，两侧重叠 50%。同一轮测试中，CRoaring 和 roaring-rs 求稀疏差集分别耗时 23.434 和 54.967 微秒。元素极少的集合仍可能比旧版慢。详见[对照数据、局限和复现方法](bench/SIMD.md)及[原始样本](bench/simd-samples.csv)。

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
| `make check` | 检查库的证明和类型，执行原生测试、含 2 万次混合操作的原生差分测试，以及两组证明拒绝测试 |
| `make release` | 开启 O3 优化，重新检查证明并运行原生测试 |
| `make bench-smoke` | 用 Python 集合核对 Rattle 基准程序在合成输入上的结果 |
| `make benchmark` | 运行[完整三方基准](bench/README.md#reproduce)，需要额外的 C 和 Rust 构建依赖 |

[Rust 测试程序](tests/differential.rs) 用 `BTreeSet` 生成操作和预期结果。[Rattle 程序](tests/differential.rt) 在通过证明检查的 O3 构建中重放操作，核对返回值、完整成员、顺序、计数以及两类容器的数量。

当前版本仅支持内存中的 32 位集合。游程容器、标准序列化和 64 位键尚未实现。Rattle 仍是未经安全审计的研究预览版，使用前请阅读[信任假设与已知局限](https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL.md)。

## 许可证

可任选 [MIT 许可证](LICENSE-MIT) 或 [Apache 许可证 2.0 版](LICENSE-APACHE)。SPDX 表达式为 `MIT OR Apache-2.0`。
