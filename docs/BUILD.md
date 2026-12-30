# 构建 / Building

## 插件 / Plugin

需要 Python 3.13+ 和 `arm-none-eabi-gcc`（放在 PATH，或用 `ARM_CC` 指定）。仓库里已有生成好的数据表。

Requires Python 3.13+ and `arm-none-eabi-gcc` on PATH or via `ARM_CC`. The generated tables are included.

```
python plugin/build.py
```

输出 / Output: `build/RiseGreatSword/romfs/nativeNX/plugins/rise_greatsword.nro`

只改插件时，用它替换发布包里的同名文件即可，动作、音效等 ARC 可以沿用发布包。

For plugin changes, replace the same file in the release ZIP and reuse its ARC files.

## 资源 / Assets

`tools/` 中的脚本从自备的《崛起：曙光》和 GU 数据生成动作、判定、音效和界面资源。仓库不含游戏数据、RSZ schema 和参考工程，脚本里的路径是原工作环境的路径，需要自行修改。单独克隆本仓库无法重建全部资源。

The scripts in `tools/` generate motions, hits, audio and menu assets from your own Sunbreak and GU data. Game data, the RSZ schema and the reference projects are not included, and the scripts contain the original workspace paths. A clean clone cannot rebuild every asset.

## 测试 / Tests

`tools/r4/sim_driver.py` 用 unicorn 模拟运行插件，`tools/r4/run_all.py` 运行全部场景。/ `sim_driver.py` runs the plugin in unicorn; `run_all.py` runs every scenario.
