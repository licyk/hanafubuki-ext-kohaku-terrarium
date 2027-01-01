# KohakuTerrarium for Hanafubuki

在 Hanafubuki 中安装、更新和运行 [KohakuTerrarium](https://github.com/Kohaku-Lab/KohakuTerrarium)。每个实例使用独立的 Python 环境，默认 3.12，可在高级选项中选择版本。安装遵循宿主的 uv 和镜像配置。启动后，应用在内嵌 WebView 中打开实际监听地址。

## 安装

1. 在 [Releases](https://github.com/licyk/hanafubuki-ext-kohaku-terrarium/releases/latest) 下载文件名以 `io.github.licyk.kohaku-terrarium-` 开头的 ZIP 扩展包。
2. 在 Hanafubuki 的「设置 → 扩展 → 安装扩展」中选择 ZIP，安装后开启扩展。支持的宿主版本为 `>=0.5.3`。
3. 添加 KohakuTerrarium 实例。默认安装最新兼容正式版，也可选择具体版本。首次安装需要网络访问 PyPI 和 pip 软件包源。
4. 启动实例，在 Web 界面中配置模型。服务仅监听本机回环地址。

在「实例管理 → 版本」查看当前和最新版本。停止实例后可切换版本或升级。版本目录包含预发布版。3.0.0rc1 之前的版本缺少所需的监听回调，无法选择。软件包源同步可能晚于 PyPI，下载失败时请检查 pip 源并重试。

在「设置 → KohakuTerrarium」的侧栏入口可切换“使用每个实例独立的配置和会话目录”。默认开启，分别设置 `KT_CONFIG_DIR` 为实例根目录下的 `kt-home`、`KT_SESSION_DIR` 为 `kt-home/sessions`。关闭后扩展不再指定这两个变量，继承系统环境，未设置时由 KohakuTerrarium 使用其默认值；实例管理 → 启动中的自定义环境变量仍优先。设置对所有 KT 实例生效，重启实例并重新打开终端后应用，切换不会移动或删除文件。普通更新和切换版本保留原目录；降级前请备份配置及会话目录。pip 安装失败后请检查任务日志和实际安装版本，原地更新不保证自动回滚。

![KohakuTerrarium Web UI](images/preview.png)

## English

Install the extension ZIP from [Releases](https://github.com/licyk/hanafubuki-ext-kohaku-terrarium/releases/latest) in **Settings → Extensions**, enable it and create a KohakuTerrarium instance. Python defaults to 3.12 and can be changed in advanced options. Installation follows the host’s uv and mirror settings. Start the instance to open its local Web UI and configure a model.

Stop the instance before switching releases in **Instance Management → Versions**. Updates target stable releases by default. **Settings → KohakuTerrarium** has an independent sidebar entry with an isolation switch, on by default. It sets `KT_CONFIG_DIR` to the instance’s `kt-home` and `KT_SESSION_DIR` to `kt-home/sessions`. Turning it off leaves both variables inherited from the system or at KohakuTerrarium defaults. Custom instance launch environment variables take precedence. The setting applies to all KT instances; restart them and reopen terminals. Switching does not move or delete files. Back up the configuration and session directories before downgrading. If pip fails, check the installed version and task log before retrying.

## Development

Use Python 3.11+, Bun and Node.js. The test dependency is pinned to AIO dev commit `1ccc0b2fca460a5d6a9f1eded9daaa756806a0c6` (core 2.6.33), matching the host's bundled source. The backend plans supervised instance scripts. Each script reads effective host preferences, isolates its temporary pip/uv configuration and selects its business package source; AIO still selects its own tool-upgrade source independently. The host launcher supervises the instance process and sends its listening URL to the desktop broker. The instance imports `kohakuterrarium.serving.web.run_web_server` directly. The version frame uses the host UI kit and follows [DeepSeek Harness](https://github.com/licyk/hanafubuki-ext-deepseek-harness).

```sh
python -m pip install -r requirements.txt pytest ruff "hanafubuki-extension==0.5.3" "sd-webui-all-in-one @ git+https://github.com/licyk/sd-webui-all-in-one.git@1ccc0b2fca460a5d6a9f1eded9daaa756806a0c6"
bun install --cwd web --frozen-lockfile
bun run --cwd web test
bun run --cwd web build
bun run --cwd web test:bundle
ruff check .
ruff format --check .
python -m pytest -q
python scripts/package.py
```

Build the frame before linking a development checkout or testing the archive. Run `python tests/smoke_wheel.py` separately in a clean Python 3.12 environment with `kohakuterrarium` installed. It starts a local server with a temporary home and a deliberately busy port.

## Release / 自动发布

Update `version` in `extension.json`, commit the change, then push a matching stable version tag (`vX.Y.Z`). For example, when the manifest version is `0.2.0`:

```sh
git tag -a v0.2.0 -m "Release 0.2.0"
git push origin v0.2.0
```

The Release extension workflow runs the reusable Check extension workflow against the tagged commit, builds the ZIP on GitHub Actions, verifies its manifest and SHA-256 against the standard `latest.json` feed, and attaches those exact verified artifacts to a new GitHub release. The tag must match the manifest; older or duplicate versions are rejected. The workflow never overwrites an existing release. Run it manually through Actions for a build-and-verify dry run only (no release is published).

修改 `extension.json` 中的 `version` 并提交，然后创建、推送同名 `vX.Y.Z` Git 标签即可触发自动发布。普通分支推送或 PR 只有检查，不会发布。发布 CI 复用独立测试，上传 CI 实际构建并校验的 ZIP、标准 `latest.json`；标签与清单版本不符、版本较旧或重复时拒绝发布。Actions 页面手动运行 Release extension 只验证构建和更新源，不会创建 Release。ZIP 仅包含扩展，KohakuTerrarium 本体仍从 PyPI 安装。

## 启动前检查

启动前依次检查主包和当前版本声明的依赖。缺少主包时可确认按实例记录的精确版本安装主包，随后单独检查依赖。依赖缺失或版本不符时可确认使用宿主包管理器补齐，保留当前 KT 版本。也可以自行处理后选择“重新检查”，或取消启动。缺少有效版本记录时，请恢复 core/requirements.txt 或重新安装实例。

### Updating from 0.1.0 or 0.1.1

For the current v2 archive, upgrade Hanafubuki to 0.5.3 or later first, then install the new ZIP manually once. From 0.1.4 onwards, the manifest uses the standard `latest.json` feed. The old `latest-0.4.77.json` feed is retired; existing 0.1.2/0.1.3 installs must install the new extension ZIP once to migrate to the standard source.

从旧版本升级至当前 v2 扩展时，先将宿主升级到 0.5.3 或更高版本，再手动安装一次新 ZIP。自 0.1.4 起，新版本使用标准 `latest.json` 更新源，旧 `latest-0.4.77.json` 停用。已安装的 0.1.2/0.1.3 需手动安装一次新 ZIP 才能切换到标准源。

The release workflow publishes only the ZIP and the standard `latest.json`. Older release tags and their attached assets remain unchanged; the old latest-download URL is intentionally discontinued. The v2 archive requires Hanafubuki >=0.5.3; older hosts may see the update offer but cannot install the incompatible package, so upgrade the host first.

### Extension v2

Hanafubuki 0.5.3 or later is required. This is a breaking replacement of the v1
manifest and frame protocol; the existing type and extension IDs remain
unchanged. The native Vue entry contributes a version section, overview and
extension settings. The backend registers the declarative descriptor through
Host Bridge and serves the host's HTTP lifecycle hooks at a private random
loopback capability path. The current host sends no provider Authorization
header: the path is isolated, native-only JSON access is enforced and all
management RPCs separately require the Host Bridge bearer. No install or
launch commands are executed by the HTTP provider itself.

The settings switch re-registers the descriptor with or without the two
KT directory defaults (and reconciles external settings changes), so host
operations keep the instance's explicit environment overrides. The existing
install and package/dependency repair scripts are unchanged. The version
manager uses the real host revision/identity-checked update operation and
waits for its completion. AIO's own pip/uv upgrade source selection is intact.

v2 使用宿主原生 Vue 页面、HTTP Provider 和标准安装任务；不再使用 iframe
及标准输入输出协议。保留原实例类型 ID 和隔离设置、安装/修复脚本及更新源。
使用 0.5.3 的宿主资源准备与隔离 Python SDK；运行时的 AIO 资源由宿主验证并准备。
扩展不自行安装另一份 AIO；主包与依赖检查仍为两个独立的启动前检查。
