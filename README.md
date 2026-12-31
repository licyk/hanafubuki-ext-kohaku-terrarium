# KohakuTerrarium for Hanafubuki

在 Hanafubuki 中安装、更新和运行 [KohakuTerrarium](https://github.com/Kohaku-Lab/KohakuTerrarium)。每个实例使用独立的 Python 环境，默认 3.12，可在高级选项中选择版本。安装遵循宿主的 uv 和镜像配置。启动后，应用在内嵌 WebView 中打开实际监听地址。

## 安装

1. 在 [Releases](https://github.com/licyk/hanafubuki-ext-kohaku-terrarium/releases/latest) 下载文件名以 `io.github.licyk.kohaku-terrarium-` 开头的 ZIP 扩展包。
2. 在 Hanafubuki 的「设置 → 扩展 → 安装扩展」中选择 ZIP，安装后开启扩展。支持的宿主版本为 `>=0.4.77, <0.5`。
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
python -m pip install -r requirements.txt pytest ruff "hanafubuki-extension==0.4.77" "sd-webui-all-in-one @ git+https://github.com/licyk/sd-webui-all-in-one.git@1ccc0b2fca460a5d6a9f1eded9daaa756806a0c6"
bun install --cwd web --frozen-lockfile
bun run --cwd web test
bun run --cwd web build
python scripts/check_frame_keys.py
ruff check .
ruff format --check .
python -m pytest -q
python scripts/package.py
```

Build the frame before linking a development checkout or testing the archive. Run `python tests/smoke_wheel.py` separately in a clean Python 3.12 environment with `kohakuterrarium` installed. It starts a local server with a temporary home and a deliberately busy port.

Publish the extension ZIP and `latest-0.4.77.json` from `dist/` together on the GitHub release tagged `v<manifest version>`. The ZIP contains the integration. KohakuTerrarium is installed separately from PyPI.

## 启动前检查

启动前依次检查主包和当前版本声明的依赖。缺少主包时可确认按实例记录的精确版本安装主包，随后单独检查依赖。依赖缺失或版本不符时可确认使用宿主包管理器补齐，保留当前 KT 版本。也可以自行处理后选择“重新检查”，或取消启动。缺少有效版本记录时，请恢复 core/requirements.txt 或重新安装实例。

### Updating from 0.1.0 or 0.1.1

Upgrade Hanafubuki to 0.4.77 or a newer 0.4 release first, then install the new ZIP manually once. Subsequent updates use `latest-0.4.77.json`.

从 0.1.0 升级时，先将宿主升级到 0.4.77 或更高的 0.4 系列版本，再手动安装一次新 ZIP。之后可在宿主内检查更新。

When publishing, attach the ZIP and `latest-0.4.77.json`. Keep the original 0.1.0 `latest.json` unchanged alongside them for older clients. Verify that each older feed still points to its compatible archive; never send 0.4.76 clients the new script contract. Older hosts select updates by platform and architecture before reading the ZIP's host requirement.
