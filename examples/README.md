[中文](README.md) · [English](README.en.md)

# 示例行情

`sample_bars.csv` 是一条合成出来的收盘价，专门用来试「用自己的 CSV」这条路径。它有 260 根交易日，表头是 `date,close`，从 2018-01-02 排到 2018-12-31。价格由固定种子的随机冲击生成，不是任何交易所的历史行情，也不能拿来对照真实市场。

至少 252 根、两列日期和收盘价，这是 `load_csv` 的最低要求。这份文件刚好站在这条线上面，所以它也是测试用的合法样本。

## 跑一次

在仓库根目录：

```bash
python -m neon_desk run --csv examples/sample_bars.csv --symbol SAMPLE
python -m neon_desk dashboard
```

看板会标成「本地研究」，因为数据来自 CSV，而不是内置的 `--demo`。这个标记的意思是「你给了文件」，不是「这是实盘」。有没有幸存者取决于这一条序列和默认网格，一条都不通过很常见。

内置演示仍然用：

```bash
python -m neon_desk run --demo
```

那一次才会在看板上标「演示」。两条路径都只是研究回测。
