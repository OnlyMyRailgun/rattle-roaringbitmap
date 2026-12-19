# rattle-roaringbitmap

[![CI](https://github.com/OnlyMyRailgun/rattle-roaringbitmap/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/OnlyMyRailgun/rattle-roaringbitmap/actions/workflows/ci.yml)

用 [Rattle](https://github.com/anthropics/rattle) 实现的 32 位 Roaring 位图。支持增删查、并集、交集、差集和升序导出。[英文文档](README.md)包含示例、工具链版本和校验值。

每个整数的高 16 位决定它属于哪个容器。低 16 位先存入有序数组。同一个容器插入第 4,097 个不同的值时，存储切换为 8 KiB 位图。删回 4,096 个值时，再转回数组。可以用 `container_counts()` 查看两类容器的数量。

## 复现

每次推送到 `main` 或提交、更新拉取请求时，[GitHub Actions](.github/workflows/ci.yml) 都会依次运行 `make check` 和 `make release`。也可以在 Actions 页面手动触发。

在支持 AVX2 的 x86-64 Linux 上，准备 Bash、Make、Python 3 和 rustc。将 [rattleup 的社区预编译包](https://github.com/mikamika06/rattleup/releases/tag/rattle-3237c1496) 解压到项目的同级目录。仅在信任发布者的环境中使用该工具链。

```sh
export RATTLE_HOME="$(realpath ../rattle-x86_64-linux)"
export PATH="$RATTLE_HOME/bin:$PATH"
make check
make release
```

`make check` 检查库的证明和类型，运行 Rattle 原生测试，再用 Rust 的 `BTreeSet` 做五组对照测试。最后，它会在临时副本里把并集改成交集，确认 AnTT 因并集证明失败而拒绝编译。`make release` 用 O3 优化再次构建并运行原生测试。

## 验证范围

- [实际代码](src/word.rt)的契约覆盖键拆分与重组、位索引、掩码、单个机器字的集合运算，以及稠密容器中按位查询、置位和清位。修改一个值时，其他值的成员关系保持不变。
- [数学模型](specs/Lib.antt)证明了集合运算的成员关系，以及数组与位图转换前后的成员关系等价。
- 外层目录合并、数组查找、元素计数和实际转换循环由测试覆盖，整个公开 API 的功能正确性仍待证明。

当前版本只支持内存中的 32 位集合，尚未实现游程容器、标准序列化格式、64 位键和显式 SIMD。Rattle 仍是未经安全审计的研究预览版，适合实验。

## 许可证

本项目采用双许可。你可以任选 [MIT 许可证](LICENSE-MIT) 或 [Apache 许可证 2.0 版](LICENSE-APACHE)，遵守所选许可证的条款即可。

SPDX 表达式为 `MIT OR Apache-2.0`。
