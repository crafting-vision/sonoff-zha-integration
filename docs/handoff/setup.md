# setup.md：环境怎么搭

照这份文件从零搭出两套开发环境 + 一个验收用的 Home Assistant。这份文件我们
自己在临时目录里从克隆开始完整走过（2026-12-17）：两套环境各自的 uv 和 pip
两条装法都走过，每遍都以 362 个测试全绿收尾，走不通的地方改了文档再走。你
机器上如果走不通，大概率是版本或权限差异，先看第 7 节的坑，
解决不了找项目负责人。

## 0. 需要什么

- **电脑**：本流程在 macOS 上实测（本机是 Apple Silicon）。Windows / Linux 没有
  实测过，装法同理，遇到差异以实际报错为准。
- **Python 两个版本**：
  - Python **3.13**（第一套开发环境用；仓库要求 ≥ 3.13）；
  - Python **3.14.2 或更高**（第二套环境用；Home Assistant 2026.11.3 官方要求
    Python ≥ 3.14.2）。

  最省事的装法是用 uv（下一节的工具，它能自动下载对应的 Python，不用你先装）：
  macOS 上 `brew install uv`，或 `curl -LsSf https://astral.sh/uv/install.sh | sh`。
  不想装 uv 就自己备好两个 Python（macOS：`brew install python@3.13 python@3.14`；
  或用 pyenv），下文每个 uv 命令都附了普通 pip 的等价命令。
- **Git**。仓库是公开的（2026-12-17 起），克隆不需要权限。
- **网络**：装依赖要从 PyPI 下载。

**为什么要两套环境？** 测试要跑在两组库版本上：第一套锁死当前开发版本
（zigpy 2.5.2、zha 2.5.2、zha-quirks 2.5.1——"zha"是 ZHA 功能的库，"zha-quirks"
是官方适配脚本库，"zigpy" 是它们下面的 Zigbee 协议库）；第二套严格按
Home Assistant 2026.11.3 自己的锁定来装（zha 2.4.3、zha-quirks 2.4.1，以及
它们带出来的 zigpy 2.4.1）。适配脚本必须在"用户实际在用的 HA"上工作，不是
只在最新开发版上工作，所以两套都要绿。zigpy 是新旧两版都测的（测试两个版本
都能跑，2026-12-17 各 362 个全绿）。

## 1. 克隆仓库

```sh
git clone https://github.com/crafting-vision/sonoff-zha-integration.git
cd sonoff-zha-integration
```

克隆不下来 → 先检查网络；仓库是公开的，不需要权限。

## 2. 第一套环境（固定版本的开发栈，目录 `.venv`）

项目实际用的命令（uv 0.7.17）：

```sh
uv venv --python 3.13 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
```

没有 uv 的等价命令：

```sh
python3.13 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

装的是 `pyproject.toml` 里锁定的版本：zigpy 2.5.2、zha 2.5.2、zha-quirks 2.5.1、
pytest（测试框架）、pytest-asyncio、pyyaml、ruff（代码检查工具）。

## 3. 第二套环境（Home Assistant 2026.11.3 自带的依赖，目录 `.venv-ha`）

这套环境的意义就是"真实用户的 HA 上是什么版本，我们就在什么版本上测"，所以
ZHA 相关的库**一个都不要自己挑版本**，全部照 HA 自己的锁定装。

```sh
uv venv --python 3.14 .venv-ha
uv pip install --python .venv-ha/bin/python "homeassistant==2026.11.3" pytest pytest-asyncio pyyaml
```

`homeassistant` 这个包本身不带 ZHA 的库；HA 锁定的 zha / zha-quirks 版本写在
HA 包里 zha 组件的 `manifest.json` 里。装完 homeassistant 后用下面这条把它查
出来照抄（以后换 HA 版本时重跑这条就行，不用靠文档里写死的数字）：

```sh
.venv-ha/bin/python -c "import json, pathlib, homeassistant; \
  print(' '.join(json.load(open(pathlib.Path(homeassistant.__file__).parent \
  / 'components' / 'zha' / 'manifest.json'))['requirements']))"
# 2026.11.3 时输出：zha==2.4.3 zha-quirks==2.4.1
# 2026.12.3 时输出：zha==2.5.2 zha-quirks==2.5.1（2026-12-22 实测；Python 要求不变，仍是 ≥ 3.14.2）
```

把查出来的装进去（zha 会按它自己的锁定带出 zigpy，2026.11.3 下是 zigpy 2.4.1）：

```sh
uv pip install --python .venv-ha/bin/python "zha==2.4.3" "zha-quirks==2.4.1"
```

没有 uv 的等价命令（两步同样；zha / zha-quirks 的版本号以你查出来的为准）：

```sh
python3.14 -m venv .venv-ha
.venv-ha/bin/pip install "homeassistant==2026.11.3" pytest pytest-asyncio pyyaml
.venv-ha/bin/pip install "zha==2.4.3" "zha-quirks==2.4.1"
```

装完确认版本（这套环境要能真的跑起一个 Home Assistant，第 5 节用它）：

```sh
.venv-ha/bin/hass --version    # 应输出 2026.11.3
.venv-ha/bin/python -c "import importlib.metadata as md; \
  print('zha', md.version('zha'), '| zha-quirks', md.version('zha-quirks'), \
  '| zigpy', md.version('zigpy'))"
# 全新装好后应输出：zha 2.4.3 | zha-quirks 2.4.1 | zigpy 2.4.1
# （在这套环境里启动过一次 HA 之后 zigpy 会变版本，属正常，见第 7 节）
```

## 4. 跑测试和代码检查（两套都要跑）

```sh
.venv/bin/pytest -q       # 第一套：362 个测试
.venv-ha/bin/pytest -q     # 第二套：362 个测试
.venv/bin/ruff check .     # 代码检查（ruff 只装在第一套里）
```

两套都应该 362 个测试全绿，ruff 输出 "All checks passed!"。（2026-12-22 另外照第 3 节
的命令建过第三套——HA 2026.12.3 锁定的版本——同样 362 个全绿；第三套是可选的，
不建不影响下面的流程。）测试不启动 HA、
不需要 Zigbee 硬件，但用的是真实的 zha / zha-quirks / zigpy 机制：把包里每个
适配脚本注册进真实的适配库，用合成设备（伪造的设备数据，不是真机抓包）解析到
它们，并核对发往设备的字节和知识库原件一致。全绿说明：注册、实体生成、字节
一致性、蓝图安装逻辑、冷启动兜底逻辑都成立——但它代替不了真机，见 `status.md`。

## 5. 验收用的 Home Assistant（真机验证的主环境）

### 5.1 建配置目录（放在仓库外面！）

```sh
mkdir /路径自选/sonoff-zha-acceptance    # 位置随意，唯一要求：在仓库外面
cd /路径自选/sonoff-zha-acceptance
```

**不要放进仓库里**——HA 的配置目录里有数据库、日志、本机密钥，仓库的
`.gitignore` 没法预知你建在哪（见第 7 节）。开发时我们在本机建过一个
`.hass-demo/` 目录做启动测试夹具；它被 `.gitignore` 盖住、**不进仓库**，你克隆
下来没有这个目录，验收环境照这一节从零建。

### 5.2 先把"只监听本机"配好（重要，HA 2026.11 的坑）

这个 HA 只应该监听 127.0.0.1（**本机回环地址**——只有你这台电脑自己能访问，
局域网里的其他设备访问不到），端口 8123。

**不要**用 `configuration.yaml` 里的 `http:` 段来配！HA 2026.11 会把 YAML 里的
`http:` 段迁移成存储里的"试用配置"，**5 分钟内不在界面上点确认就自动回滚并重启
HA**——你的实例会定时死掉，日志还看不出明显死因。（我们第一次就栽在这上面。）

正确做法：在**第一次启动之前**，把网络配置直接写进 HA 的存储文件
`.storage/http`（这一步等于替你把配置"确认"掉，启动即生效、没有 5 分钟定时器）：

```sh
mkdir .storage
cat > .storage/http <<'EOF'
{
  "version": 3,
  "minor_version": 1,
  "key": "http",
  "data": {
    "stable": {
      "server_port": 8123,
      "server_host": [
        "127.0.0.1"
      ],
      "cors_allowed_origins": [
        "https://cast.home-assistant.io"
      ],
      "login_attempts_threshold": -1,
      "ip_ban_enabled": true,
      "ssl_profile": "intermediate_v6",
      "use_x_frame_options": true,
      "created_at": "2026-12-17T00:00:00.000000+00:00",
      "error": null,
      "error_message": null
    },
    "pending": null,
    "yaml_migration_done": true
  }
}
EOF
```

如果 `.storage/http` 已经存在（起过一次）：核对它的 `stable` 段里 `server_host`
是不是 `["127.0.0.1"]`、`pending` 是不是 `null`；改完要重启才生效。（HA 2026.12
第一次读到上面这种 3.1 格式的文件时，会自己把它改写成 `"minor_version": 2`，多出
一项 `"ssl_peer_certificate_remote": false`；监听地址不变，属正常。）

**启动之前，先用 JSON 解析器校验这个文件。** 任何一个解析器都行，比如：

```sh
python3 -m json.tool .storage/http      # 或 <仓库目录>/.venv-ha/bin/python -m json.tool .storage/http
```

能原样打印出来就是合法的；报错就是写坏了，先改好再往下走。同时核对打印出来的
`server_host` 是 `["127.0.0.1"]`、`pending` 是 `null`。

**为什么必须校验**：这个文件坏掉时，HA **不会停下来报错**，而是把它改名成
`http.corrupt.<时间>` 存档，然后按默认网络配置继续启动——默认配置监听**全部
网卡**，局域网里的其他设备都能访问你的 HA。HA 会在日志里打一条 ERROR（`Unrecoverable
error decoding storage http …`），但不会因此停下；它还会按默认配置（不含
`server_host`）**重新生成一份 `.storage/http`**，所以下次启动照样监听全部地址。
2026-12-22 出过一次：文件是手工抄的，抄漏了最后一个 `}`，那个临时实例就这样在
全部网卡上监听了大约 2 分钟。

**启动之后马上核对监听地址**（端口一打开就查，不要等）：

```sh
lsof -nP -iTCP:8123 -sTCP:LISTEN
```

必须看到 `127.0.0.1:8123 (LISTEN)`。如果看到的是 `*:8123`，说明 HA 正在监听全部
地址——**立刻停掉它**（命令见 5.5 的"停止"），回到上面按那段内容**重写**
`.storage/http`（直接覆盖 HA 重新生成的那份；`.storage/` 里多出来的
`http.corrupt.*` 就是写坏的原件，拿它和上面那段对比能看出错在哪），重新校验通过
后再启动。

万一走了 YAML 的路（比如把 `.storage/` 整个删了重来）：启动后 **5 分钟内**打开
http://127.0.0.1:8123 登录，进 设置 → 系统 → 网络 点确认；或者按上面的方法
重写存储文件。

### 5.3 写 configuration.yaml

```yaml
default_config:
```

一行就够（`default_config` 是 HA 的常用默认功能全家桶，包含 ZHA、自动化编辑器等）。
注意里面**没有** `http:` 段，原因见 5.2。

### 5.4 把集成拷进配置目录

```sh
cd <仓库目录>
cp -R custom_components/sonoff_zha /路径自选/sonoff-zha-acceptance/custom_components/
```

（目标 `custom_components/` 子目录如果不存在，先 `mkdir -p` 建出来。）

**拷贝，不要软链。** 这是刻意的：验收时 HA 读到的一定是仓库里提交过的内容，
不会是工作区里未提交的改动。

### 5.5 启动

前台（第一次建议前台，看得到日志；要停就 Ctrl-C）：

```sh
<仓库目录>/.venv-ha/bin/hass --config /路径自选/sonoff-zha-acceptance
```

后台（nohup 方式；5.2 已经把 5 分钟定时器避掉了，后台也安全）：

```sh
nohup <仓库目录>/.venv-ha/bin/hass --config /路径自选/sonoff-zha-acceptance > hass-stdout.log 2>&1 &
```

停止：

```sh
pkill -f "hass --config /路径自选/sonoff-zha-acceptance"
```

每次启动之后的第一件事：按 5.2 核对监听地址（`lsof -nP -iTCP:8123 -sTCP:LISTEN`
必须看到 `127.0.0.1:8123`）。

### 5.6 首次进入（onboarding，一次就好）

浏览器打开 **http://127.0.0.1:8123**，按提示走四步：

1. 语言选"简体中文"。
2. 创建管理员账号（姓名、用户名、密码——只存在你本机，自己记牢）。
3. 位置名称随便填（比如"验证"）；"检测"按钮不用点。
4. 后面的"发现设备""匿名统计"直接跳过。

### 5.7 添加集成

设置 → 设备与服务 → 右下角**添加集成** → 搜 SONOFF → 点 **SONOFF ZHA
Support**（中文界面显示 **SONOFF ZHA 支持**）。应该一步完成、不弹任何配置项——
这个集成没有可配置的东西。

### 5.8 自查一遍装对了没有

- **蓝图**：设置 → 自动化与场景 → 蓝图，应该看到 3 个：
  Sync Remote Sensor to SNZB-02DR2、Sync Remote Sources to SNZB-02UL、
  Weather Response → SNZB-02UL。文件落在
  `<配置目录>/blueprints/automation/sonoff_zha/`。
- **动作**：设置 → 工具（或"开发者工具"）→ **动作** → 搜 `sonoff_zha` → 点
  "列出本包支持的设备" → 执行。应该返回 `count: 24`，每行一个型号，每行只有
  这几项：`model`、`manufacturer`、`name`（产品名）、`blueprints`、
  `real_device_verification`、`documentation`（使用说明的完整链接，能直接点开）、
  `registered`。适配模块名、知识库来源文件和下载包、上游 PR 状态这些是内部记录，
  不在返回里，要查就去 `custom_components/sonoff_zha/device_catalog.py`。
  `registered: true` 表示该型号的适配此刻已生效。每个型号的
  `real_device_verification` 是它的真机验证标注，顶层同名的
  那一句统计已验证的型号个数——一台都没登记时，每个型号都是
  "未验证 / not verified"，顶层是"24 个型号里 0 个已真机验证 /
  0 of 24 models verified on real hardware"。登记过真机验证的型号写在
  `device_catalog.py` 的 `REAL_DEVICE_VERIFIED_MODELS` 那一行（登记一个
  型号就是改这一行），登记后这两处跟着变。
  （24 = 21 个设备型号 + 水阀额外认的 3 个旧型号名，见
  [samples.md](samples.md) 的说明。）
- **版本**：怎么确认装的是哪个版本——看
  `<配置目录>/custom_components/sonoff_zha/manifest.json` 里的 `version` 字段，
  和拷贝时的 git 提交号对上。每次拷贝顺手记一行：

  ```sh
  cd <仓库目录> && git log -1 --oneline
  ```

### 5.9 更新到新代码后怎么生效

`custom_components` 是拷贝，所以更新代码后要重新拷一次再重启：

```sh
cd <仓库目录>
git pull        # 或 git checkout <要验的提交>
cp -R custom_components/sonoff_zha/. /路径自选/sonoff-zha-acceptance/custom_components/sonoff_zha/
pkill -f "hass --config /路径自选/sonoff-zha-acceptance"; sleep 2
nohup <仓库目录>/.venv-ha/bin/hass --config /路径自选/sonoff-zha-acceptance > hass-stdout.log 2>&1 &
```

重申第一版规则：真机验证期间你不应该改适配脚本——改了，验证结果就不算数。
这个流程是给"更新到项目负责人给的新提交"用的；真要动代码，先问项目负责人。

### 5.10 一条可能吓到你的日志（不是事故）

冷启动时 ZHA 比 SONOFF 集成先初始化（后者声明了依赖前者），已配对的设备会先
"裸"着起来（没有适配出来的实体）。SONOFF 集成启动后检测到这种情况，会**自动
重载一次 ZHA**（每个 HA 会话最多一次），日志里出现一条 warning，结尾是
"reloading ZHA once to apply them"。这是集成自带的兜底逻辑，不是出错。验证时
如果看到设备实体突然集体刷新一次，多半就是它。

## 6. 真机验证需要什么硬件

- **协调器**：SONOFF **ZBDongle-E**（Silicon Labs 芯片）或 **ZBDongle-P**
  （德州仪器芯片）任一款，**插在跑 Home Assistant 的那台电脑上**。
- **样机**：见 [samples.md](samples.md)（P0/P1/P2 三档，共 21 个设备型号）。
- **添加 ZHA**（装好协调器后）：设置 → 设备与服务 → 添加集成 → 搜 Zigbee →
  **Zigbee Home Automation** → 选协调器的串口（macOS 上形如
  `/dev/tty.usbserial-…`）。具体界面选项以实际为准（我们还没有在真机上走过这
  一步，见 `status.md`）。
- 每台样机的固件要求写在对应验收清单的开头（例如 02DR2 要 ≥ 1.0.5）。

## 7. 常见坑

- **虚拟环境不要提交进仓库。** `.gitignore` 已盖住 `.venv*/`；正常 `git status`
  里看不到它们，看到了就说明有东西不对。
- **Home Assistant 的配置目录不要放进仓库**（见 5.1 的原因）。
- **`http:` YAML 的 5 分钟坑**（见 5.2）——这是最隐蔽的一个，出问题的样子是
  "HA 起来 5 分钟整就死，nohup 后台没人拉它"。
- **`.storage/http` 写坏了，HA 不会停，而是直接监听全部地址**（见 5.2）——这是
  后果最重的一个：HA 只把这个坏文件改名存档（日志里一条 ERROR：`Unrecoverable
  error decoding storage http … The corrupt file has been saved as …`，界面的
  Repairs 里一条 CRITICAL 修复项），再按默认配置重新生成一份，然后照常启动。
  所以写完必须先用 JSON 解析器校验，启动后马上用 `lsof` 核对监听地址。
- **测试要两套都跑**，只跑一套不算数：用户实际用的 HA 随附的是第二套那组版本。
- **在 `.venv-ha` 里启动过一次 Home Assistant 之后，它的 zigpy 版本会变**（2026-12-17
  实测：2.4.1 → 2.5.2），不是你装错了。原因：HA 启动时逐个安装缺的组件依赖、
  而且带 `--upgrade`；装到 `universal-silabs-flasher`（HA 自带
  homeassistant_hardware 组件的依赖）时，它对 zigpy 只有下限要求（≥1.3.0）、
  HA 的约束文件也不锁 zigpy，zigpy 就被顶到当时的最新版。测试在 zigpy 新旧
  两个版本上都能跑（本轮已验证），所以不用重建环境，核对版本时别被吓到。
- **改了服务描述文件后**（`custom_components/sonoff_zha/` 下的 `services.yaml`、
  `translations/*.json`）：两套测试不会碰它们（测试不启动 HA），
  但 GitHub 上的 hassfest 检查会。本地先跑同款检查：

  ```sh
  # 和 GitHub CI 完全相同的镜像（需要 Docker；本机是 Apple Silicon 时加 --platform）：
  docker run --rm --platform linux/amd64 -v "$PWD":/github/workspace ghcr.io/home-assistant/hassfest:latest

  # 用 HA 自己的加载器验证 services.yaml（.venv-ha 里跑）：
  .venv-ha/bin/python -c "
  from homeassistant.helpers import service
  from homeassistant.util.yaml import load_yaml_dict
  print(service._SERVICES_SCHEMA(load_yaml_dict('custom_components/sonoff_zha/services.yaml')))
  "
  ```

  背景：响应式服务（会返回结果的动作）的"返回什么"由 Python 注册代码决定，
  `services.yaml` / 翻译文件里只写动作的名称和描述，不写 `response:` 段——
  2026-12-17 修掉的那次 CI 失败就是多写了它（`custom_components/sonoff_zha/`
  下 `services.yaml` 开头的注释里也记着这件事）。
- **两个 Python 版本别装混**：`.venv` 必须是 3.13，`.venv-ha` 必须是 3.14.2+。
  用 uv 的话 `uv venv --python 3.13 .venv` 这样的命令会自动找/下载对应版本，
  不会混。
