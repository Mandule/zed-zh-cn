# Zed 简体中文 · macOS Apple Silicon

从 [Zed 官方稳定版](https://github.com/zed-industries/zed/releases) 构建的非官方简体中文版。GitHub Actions 在云端生成 ARM64 安装包。本仓库维护翻译数据、校验工具和发布流程，不包含编辑器的独立分支。

## 下载与更新

1. 在仓库的 **Releases** 页面打开最新构建，下载名称以 `-zh-CN-macos-arm64.dmg` 结尾的文件。首次构建期间可在 **Actions** 查看进度。
2. 如需校验，下载同一版本的 `SHA256SUMS`，在下载目录运行 `shasum -a 256 -c SHA256SUMS --ignore-missing`。
3. 该版本使用官方构建脚本提供的临时签名，未经 Apple 公证。macOS 可能会阻止打开，通用链接等依赖官方签名的功能可能受限。

**请保留官方版备份。** 应用名称仍为 `Zed.app`，标识仍为 `dev.zed.Zed`，默认使用官方的设置和数据目录。试用时可把它放进另一个文件夹，退出已运行的 Zed 后用下列命令单独指定数据目录。请将第一段路径改为实际位置。

```sh
"/path/to/Zed.app/Contents/MacOS/zed" --user-data-dir "$HOME/Library/Application Support/Zed-zh-CN-test"
```

应用内更新仍由官方逻辑处理。安装官方更新可能恢复英文。想继续使用中文时请从本仓库下载新的 DMG。此项目不会安装后台服务、修改系统安全设置或切换更新源。

## 实际改动

| 区域 | 处理方式 |
| --- | --- |
| 菜单、按钮、面板、设置、提示 | 只在已登记的 Rust 字符串位置替换显示文案 |
| 命令说明和设置说明 | 仅翻译生成界面说明的 Rust 文档注释 |
| 设置键、枚举值、命令标识、快捷键 | 保留原文，不新增 `ui_locale` 等配置 |
| 应用标识、更新、网络、AI 和 Git | 不添加第三方逻辑，不替换官方服务，不修改 Cargo 依赖和官方打包脚本 |

基准版本为 [v1.33.0](https://github.com/zed-industries/zed/commit/3b41dc26161f439597e42a189131869c46775d8c)。词典含 6,580 条译文，对应 329 个文件中的 8,071 处文本。这个数字只统计纳入白名单的位置。动态生成的命令名、部分下拉项和新版本新增的文案可能保留英文。译文包含机器翻译，欢迎按具体界面纠错。

部分英文参与程序判断，需保留原文。弹窗中的 [Cancel 和 OK](https://github.com/zed-industries/gpui/blob/72729192efec27c9f1072f5fba3c272dc38ee2fa/crates/gpui/src/platform.rs#L3233-L3241) 决定按钮角色，因此只翻译普通控件上的同名文字。其他例子包括 [GPUI 的窗口菜单](https://github.com/zed-industries/gpui/blob/72729192efec27c9f1072f5fba3c272dc38ee2fa/crates/gpui_macos/src/platform.rs#L299) 和 [LLM Providers 设置页](https://github.com/zed-industries/zed/blob/v1.33.0/crates/settings_ui/src/settings_ui.rs#L3882)。

## 自动构建

- 首次推送到 `main`，或修改工作流、脚本、测试和翻译数据时触发。每周一北京时间 11:27（UTC 03:27）检查官方最新稳定版，已发布的版本跳过。GitHub 的定时任务可能延迟。
- 在 **Actions → Zed 简体中文 · macOS ARM64 → Run workflow** 可手动运行。标签留空表示最新稳定版，也可指定 `v1.33.0` 及以后的正式版本。仅接受官方 GitHub Releases 中已发布的稳定版本。
- Ubuntu 校验上游版本，生成补丁和完整对应源码。每处修改需要原文、文件路径、相邻行指纹唯一匹配。基础版本必须全部匹配。后续版本的失配项跳过并写入报告，关键菜单失配或总体失配超过 15% 时停止构建。
- 另用 Tree-sitter 对比修改前后的 Rust 语法，逐一核验译文及其余字节。macOS 虚拟机重新检出官方提交，应用补丁并核对 Git 源码树，然后执行原版 `bash script/bundle-mac aarch64-apple-darwin`。
- 在发布前检查 DMG、应用标识、版本、ARM64 架构和签名完整性。只有发布任务拥有仓库内容写权限，构建任务不接触发布凭据。无需配置个人令牌或 Apple 证书。
- 发布附件包含 DMG、`zh-CN.patch`、匹配报告、源码树标识、来源记录、`SHA256SUMS` 和 `-source.tar.gz`。后者包含已应用翻译的完整 Zed 源码。GitHub 自动附加的 Source code 压缩包只含本仓库文件。

## 维护翻译

在 [locales/zh-CN.json](locales/zh-CN.json) 修改译文。保留格式占位符、代码片段及链接。[locales/sites.json](locales/sites.json) 按文件保存基准行号、字符列、三行上下文指纹、分类和英文原文。禁止对所有文件做全局替换。

仅做文本预检时，提供一份干净的官方源码即可。以下操作不会编译 Zed。

```sh
python3 scripts/localize.py /path/to/zed --report report.json
```

如需运行全部测试，请使用 Python 3.12。解析器锁定了 Linux x86_64 和 macOS arm64 的预编译包。

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python3 -m pip install --only-binary=:all: --require-hashes -r scripts/audit-requirements.txt
python3 -m unittest discover -s tests -v
```

维护者更新基准词典时，可用 `python3 scripts/catalog.py /path/to/zed /path/to/zed-i18n` 从版本一致的原始数据重新生成两个 JSON 文件。这会覆盖当前词典，提交前请审阅差异。日常构建只读仓库内的词典，完全不执行社区版脚本。

## 来源与许可

本项目与 Zed Industries 无隶属关系。Zed 名称和标识归原权利人所有。保留上游各组件许可。本项目脚本与翻译数据按 [GPL-3.0-or-later](LICENSE) 分发。

词典与位置索引基于 [LI-NA/zed-i18n v1.33.0-i18n.1](https://github.com/LI-NA/zed-i18n/tree/f84c5144994205c94a666ec4d86df77f00ba0255) 的简体中文译文和 UI 字符串清单，经筛选、校正并补充 macOS 菜单文案。详情见 [NOTICE](NOTICE)。
