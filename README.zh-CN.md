<p align="center"><img src="docs/assets/mark.svg" width="84" alt=""></p>

<h1 align="center">rattle-roaringbitmap</h1>

<p align="center">
  <a href="https://github.com/OnlyMyRailgun/rattle-roaringbitmap/actions/workflows/ci.yml"><img src="https://github.com/OnlyMyRailgun/rattle-roaringbitmap/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI"></a>
  · <a href="README.md">English</a>
  · <a href="https://onlymyrailgun.github.io/rattle-roaringbitmap/zh.html">项目官网</a>
  · <a href="https://onlymyrailgun.github.io/rattle-roaringbitmap/article.zh.html">技术文章</a>
  · <a href="#性能实测">性能实测</a>
  · <a href="#用法">用法</a>
  · <a href="#便携存储">便携存储</a>
  · <a href="#证明范围">证明范围</a>
  · <a href="#本地运行">本地运行</a>
  · <a href="https://github.com/OnlyMyRailgun/rattle-roaringbitmap/releases">版本发布</a>
</p>

用 [Rattle](https://github.com/anthropics/rattle) 编写的 32 位无符号整数集合。它用 [Roaring 位图](https://roaringbitmap.org/) 存储疏密不同的数据，用 AVX2 加速并集、交集和差集。

**数组和位图相互转换时，集合成员保持不变。** [AnTT](https://github.com/anthropics/rattle/tree/main/antt) 已在库的两段转换循环上检查了这条性质，还验证了[部分 SIMD 操作](#证明范围)。

这是面向 **x86-64 Linux（支持 AVX2）** 的研究项目。**v0.3.0 开发分支**新增[标准序列化和游程容器](docs/portable.md)，目前支持 32 位键。

## 性能实测

在这组稀疏数据上，**Rattle v0.2.0 的并集、交集和差集都略快于 Rust 的 [roaring-rs 0.12.0](https://github.com/RoaringBitmap/roaring-rs/tree/v0.12.0)**。C 语言库 [CRoaring 5.7.0](https://github.com/RoaringBitmap/CRoaring/releases/tag/v5.7.0) 在两个数据集的三项集合运算中都最快。两组查询测试则由 Rust 版领先。

四个程序在同一个 Xeon Platinum 8592+ 逻辑核上使用相同输入，轮换执行顺序。表中为 **12 轮耗时中位数，单位为微秒**，越低越快。每行最快的成绩以粗体标出。加速比只比较 Rattle 的两个版本（v0.1.0 耗时 ÷ v0.2.0 耗时）。

| 数据集 · 操作 | Rattle v0.2.0 | Rust | C | Rattle v0.1.0 | 加速比 |
|---|---:|---:|---:|---:|---:|
| 稀疏 · 并集 | 100.855 | 105.177 | **85.600** | 612.727 | 6.08× |
| 稀疏 · 交集 | 49.095 | 51.994 | **27.392** | 601.421 | 12.25× |
| 稀疏 · 差集 | 49.620 | 54.967 | **23.434** | 609.556 | 12.28× |
| 稀疏 · 插入 | 956.959 | 1,250.285 | **380.718** | 955.954 | 1.00× |
| 稀疏 · 查询 | 4,020.900 | **2,376.776** | 2,681.230 | 4,015.960 | 1.00× |
| Census · 并集 | 3.097 | 2.643 | **1.644** | 5.067 | 1.64× |
| Census · 交集 | 2.208 | 1.846 | **1.199** | 5.795 | 2.62× |
| Census · 差集 | 2.202 | 1.863 | **1.090** | 5.856 | 2.66× |
| Census · 插入 | 598.463 | 664.727 | **439.242** | 570.043 | 0.95× |
| Census · 查询 | 951.191 | **289.443** | 815.355 | 953.539 | 1.00× |

- **稀疏数据**包含 128 对容器，每个容器有 512 个值，两侧重叠 50%。**Census** 取自 [Census Income 真实数据集](bench/README.md#inputs)中的两个集合。
- 插入测试从空集合开始，稀疏数据和 Census 分别按升序插入 65,536 和 101,212 个值。查询测试包含 10 万次操作，命中率为 50%。并集、交集和差集均计入生成并释放结果的时间。差集按 A 减 B 计算。
- 稀疏差集从 609.556 微秒降至 49.620 微秒，**提速 12.28 倍**。Census 插入耗时增加约 5%。另一次按集合大小分组的测试发现，只有一两个元素时，部分操作比旧版慢。

[复现 12 轮对照测试](bench/SIMD.md#reproduce) · [480 条原始测量记录](bench/simd-samples.csv) · [内存占用与测试局限](bench/SIMD.md#measurements)

## 用法

下例是用 Rattle 的 Rust 方言编写的 `.rt` 程序。在本仓库的 Bazel 工作区中，将 [`//:rattle_roaringbitmap`](BUILD.bazel) 加入调用方目标的 `deps`。[MODULE.bazel](MODULE.bazel) 约定 Rattle 上游仓库位于 `../rattle`。

使用预编译工具链时，可按[本地运行](#本地运行)配置环境，再运行 `make native` 体验[仓库自带的示例](src/main.rt)。

```rust
#![dialect(Rust)]
use rattle_roaringbitmap::RoaringBitmap;

fn main() {
    let mut a = RoaringBitmap::new();
    a.insert(42);
    a.insert(65_536);
    assert!(!a.insert(42));

    let mut b = RoaringBitmap::new();
    b.insert(42);
    b.insert(u32::MAX);

    assert_eq!(a.intersection(&b).to_vec(), vec![42u32]);
    assert_eq!(a.difference(&b).to_vec(), vec![65_536u32]);
    assert_eq!(a.union(&b).to_vec(), vec![42u32, 65_536, u32::MAX]);
}
```

`insert` 和 `remove` 返回集合是否发生变化。`contains` 查询成员，`is_empty` 判断是否为空。`len` 使用 `u64` 计数，能表示整个 32 位值域的大小。集合运算返回新位图，`to_vec()` 将所有成员按升序写入新数组。

## 加入第 4,097 个元素时会发生什么？

高 16 位决定容器，低 16 位标识容器内的成员。默认插入策略使用数组和位图两种容器。一个容器有 4,096 个值时，数组的数据占 8 KiB，恰好等于 1,024 个 64 位字组成的位图。再插入一个新值，容器就会切换为位图。删回 4,096 个值时，它又会转回数组。`container_counts()` 依次返回数组和位图容器的数量。

![在 42 号容器中插入 3 后，数组切换为位图。删除 3 后切回数组。两次转换都保留了元素 5。](docs/assets/containers.svg)

## 便携存储

调用 `run_optimize()` 可以把连续的值压缩成游程，再用 `serialize()` 写出标准 Roaring 记录。单个容器内连续 65,536 个值的编码从 8,208 字节缩小到 15 字节。若只保留偶数，编码仍为 8,208 字节。`container_counts()` 仍只统计数组和位图容器，游程容器数量由 `run_container_count()` 返回。

```rust
let mut ids = RoaringBitmap::new();
for x in 0u32..65_536 {
    ids.insert(x);
}
assert!(ids.run_optimize());
let bytes = ids.serialize();
assert_eq!(bytes.len(), 15);
let restored = RoaringBitmap::deserialize(&bytes).unwrap();
assert_eq!(restored.len(), 65_536);
```

连续存放多条记录时，使用 `deserialize_prefix` 读取第一条并获取已消耗的字节数。详见[格式和 API 文档](docs/portable.md)及[与 C、Rust、Java 的互操作测试](tests/interop/check.py)。

## 证明范围

| 代码 | AnTT 已检查的性质 | 依据 |
|---|---|---|
| 键与机器字 | 键的拆分和重组、索引、掩码，以及更新一位时其余位保持不变 | [契约](src/word.rt) · [证明](proofs/Lib.antt) |
| 数组转位图 | `pack` 生成 1,024 个字，即使输入乱序或重复，也保留相同的集合 | [循环不变量](proofs/Invariants.antt) |
| 位图转数组 | `unpack` 从 1,024 个字中读出所有成员，结果严格递增且无重复 | [排序引理](specs/Lib.antt) · [循环证明](proofs/Lib.antt) |
| 稠密容器 SIMD | 两个输入容器有效时，输出的 65,536 位都满足相应集合运算的语义 | [实现](src/container/dense.rt) · [证明](proofs/Dense.antt) |
| 稀疏容器 SIMD | 八路匹配掩码中的每一位都能正确判断对应值是否出现在对侧数据块中 | [实现](src/container/sparse.rt) · [证明](proofs/Sparse.antt) |
| 稀疏输出 | 重排按原顺序保留选中值，写入时消除相邻重复。八路归并网络合并有序输入后保持排序及每个值的出现次数 | [重排](proofs/Compact.antt) · [归并](proofs/Merge.antt) |
| 游程和便携格式 | 游程转位图的成员关系、偏移表规则、头部长度和小端整数读取 | [游程](proofs/Runs.antt) · [读取](proofs/Portable.antt) |

完整公开 API 的功能正确性仍待证明。切换时机、计数、目录合并、跨块推进、尾部处理、混合容器运算、游程编辑和完整编解码过程由[原生测试](src/main.rt)与[差分测试](tests/differential.rt)覆盖。Rattle 是未经安全审计的研究预览版，使用前请阅读[信任假设与已知局限](https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL.md)。

**试着让证明失败。** 运行 `make rejection`，脚本会在临时副本中把并集的按位或改成按位与，检查 AnTT 是否拒绝错误实现。另一个测试把数组里的每个值都写入第 0 位，检查转换证明能否发现错误。

![把按位或改为按位与会丢掉只在一侧出现的成员，因此并集证明失败。](docs/assets/proof.gif)

## 本地运行

在支持 AVX2 的 x86-64 Linux 上准备 Bash、Make 和 Python 3。差分测试还需要 rustc，已测试版本为 1.93.1。[CI](.github/workflows/ci.yml) 使用对应 [Rattle 3237c1496](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56) 的 [rattleup 社区预编译包](https://github.com/mikamika06/rattleup/releases/tag/rattle-3237c1496)。仅在信任发布者时使用。

<details>
<summary>校验并解压预编译工具链</summary>

将上方发布页中的 `rattle-x86_64-linux.tar.gz` 下载到本仓库的上一级目录，在该目录中执行以下命令。

```sh
echo 'fd8940895869c128ae6f43b01366ef292168f139a247633582601b729179fcca  rattle-x86_64-linux.tar.gz' | sha256sum -c - &&
  tar -xzf rattle-x86_64-linux.tar.gz
```

</details>

解压后的 `rattle-x86_64-linux` 目录应与本仓库同级。进入本仓库根目录，依次运行以下命令。

```sh
export RATTLE_HOME="$(realpath ../rattle-x86_64-linux)"
export PATH="$RATTLE_HOME/bin:$PATH"
make check
make release
make bench-smoke
```

| 命令 | 用途 |
|---|---|
| `make native` | 开启证明检查，编译并运行[原生测试](src/main.rt) |
| `make check` | 检查库的证明和类型，运行原生测试、含 2 万次混合操作的差分测试，以及五组证明拒绝测试 |
| `make release` | 开启 O3 优化，重新检查证明并运行原生测试 |
| `make bench-smoke` | 在合成稀疏数据上，用 Python 集合核对 Rattle 基准程序的累计元素数和查询命中数 |
| `make interop` | 用 C、Rust 和 Java 三个实现[双向读写便携格式](docs/portable.md#reproduce-the-checks)，并核对官方样本 |
| `make benchmark` | 默认运行 9 轮 Rattle、Rust 和 C 三方对比，另需安装[基准测试依赖](bench/SIMD.md#reproduce) |

[Rust 测试程序](tests/differential.rs) 用 `BTreeSet` 生成预期结果。[Rattle 程序](tests/differential.rt) 在通过证明检查的优化构建中重放操作，逐项核对成员、顺序、数量和返回值。

要复现本页表格，请在包含 `v0.1.0` 标签的 Git 仓库中检出 `v0.2.0`，按[四个程序的对照步骤](bench/SIMD.md#reproduce)运行。

## 许可证

可任选 [MIT 许可证](LICENSE-MIT) 或 [Apache 许可证 2.0 版](LICENSE-APACHE)。SPDX 表达式为 `MIT OR Apache-2.0`。
