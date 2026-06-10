# Windows 端执行细节

本文档用于交给 Windows 端 Codex 执行。目标是在 Windows 原生 Python 环境中安装、验证并低频试运行 `jobhunt`，再按需接入 Boss 浏览器、LLM 点评和飞书同步。

## 执行原则

- 使用 PowerShell，不使用 CMD 语法。
- 所有命令默认从项目根目录执行。
- 首次真实抓取只跑 `--pages 1`，确认无异常后再扩大页数。
- 不要把 `.env`、真实 Cookie、LLM Key、飞书凭证提交到 Git。
- Boss 相关操作只读抓取，不自动投递、不打招呼。
- 需要人工处理的步骤：安装软件、登录 Boss、提供 LLM/飞书密钥。

## 1. 准备 Windows 环境

确认 Windows 上已安装：

- Python 3.10 或更高版本
- Git
- Google Chrome

在 PowerShell 中验证：

```powershell
python --version
git --version
```

如果 `python` 不可用，先安装 Python 并勾选 `Add python.exe to PATH`。

## 2. 获取项目代码

如果代码已经有远程仓库：

```powershell
cd D:\projects
git clone <job-hunting 仓库地址> job-hunting
cd D:\projects\job-hunting
```

如果没有远程仓库，把 Linux 上的项目目录复制到 Windows 后进入该目录：

```powershell
cd D:\projects\job-hunting
```

确认项目根目录里能看到这些文件：

```powershell
dir
dir jobhunt
dir docs
```

## 3. 创建虚拟环境并安装依赖

```powershell
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install -e .
```

如果安装过程中网络失败，让用户确认 Windows 机器是否能访问 PyPI，或改用可用的 pip 镜像源。

## 4. 基础验收

先跑依赖诊断：

```powershell
python -m jobhunt doctor
```

期望输出类似：

```text
openai: ok
DrissionPage: ok
```

再跑测试：

```powershell
python -m unittest discover -s tests
```

期望结果：

```text
Ran 43 tests ...
OK
```

如果测试数量略有变化，以当前仓库测试为准；关键是结果为 `OK`。

## 5. 创建本地配置文件

复制示例配置：

```powershell
Copy-Item .env.example .env
```

`.env` 会被程序读取，且不应提交。默认重要配置如下：

```text
JOBHUNT_SEARCH_KEYWORDS='["AI", "CV", "具身智能"]'
JOBHUNT_CITIES='["北京", "上海", "深圳", "杭州"]'
JOBHUNT_PAGES_PER_SITE=2
JOBHUNT_MIN_DELAY_SECONDS=3
JOBHUNT_MAX_DELAY_SECONDS=8
JOBHUNT_DATABASE_PATH=data/jobhunt.sqlite
JOBHUNT_PROFILE_PATH=config/profile.md
```

首次试运行建议把页数控制为 1：

```powershell
python -m jobhunt run --pages 1 --skip-sync
```

说明：

- 数据库默认写入 `data/jobhunt.sqlite`。
- 未配置 LLM Key 时，`enrich` 会跳过，不应导致整个流程失败。
- `--skip-sync` 会跳过飞书同步，适合首次 smoke。

## 6. 单站低频试跑

不接 Boss 浏览器前，可以先试 requests/BS4 类站点：

```powershell
python -m jobhunt crawl --site nowcoder --keyword AI --city 上海 --pages 1
python -m jobhunt crawl --site liepin --keyword AI --city 上海 --pages 1
```

然后再跑一键流程：

```powershell
python -m jobhunt run --keyword AI --city 上海 --pages 1 --skip-sync
```

如果某个站点失败，`run` 应记录该步骤错误并继续后续步骤。不要一开始高频或多页抓取。

## 7. 配置 Boss 浏览器接管

Boss live 抓取需要人工登录 Chrome。先启动一个专用 Chrome 用户目录：

```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" `
  --remote-debugging-port=9222 `
  --user-data-dir="$env:TEMP\jobhunt-chrome"
```

如果 Chrome 安装在其他位置，先查找：

```powershell
Get-Command chrome -ErrorAction SilentlyContinue
Get-ChildItem "C:\Program Files\Google\Chrome\Application\chrome.exe" -ErrorAction SilentlyContinue
Get-ChildItem "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" -ErrorAction SilentlyContinue
```

人工操作：

1. 在刚打开的 Chrome 窗口里访问 Boss。
2. 手动登录。
3. 确认能正常搜索岗位。
4. 不要关闭这个 Chrome。

另开一个 PowerShell，进入项目并激活虚拟环境：

```powershell
cd D:\projects\job-hunting
.\.venv\Scripts\Activate.ps1
$env:JOBHUNT_BOSS_BROWSER_ADDRESS="127.0.0.1:9222"
python -m jobhunt crawl --site boss --keyword AI --city 上海 --pages 1
```

如需固定 Chrome 用户数据目录，也可以写入 `.env`：

```text
JOBHUNT_BOSS_BROWSER_ADDRESS=127.0.0.1:9222
JOBHUNT_BOSS_USER_DATA_PATH=C:\Users\<用户名>\AppData\Local\Temp\jobhunt-chrome
```

注意：Boss 成功与否取决于当前账号状态、页面结构、反爬策略和登录态。即使本地测试通过，也不能把 synthetic fixture 测试当作 live Boss 成功。

## 8. 配置 LLM 点评

如果用户提供 OpenAI 兼容服务，把这些值写入 `.env`：

```text
JOBHUNT_LLM_API_KEY=<真实 key>
JOBHUNT_LLM_BASE_URL=<OpenAI 兼容接口地址，例如 https://api.example.com/v1>
JOBHUNT_LLM_MODEL=<模型名，例如 deepseek-chat>
```

或在当前 PowerShell 会话临时设置：

```powershell
$env:JOBHUNT_LLM_API_KEY="<真实 key>"
$env:JOBHUNT_LLM_BASE_URL="<OpenAI 兼容接口地址>"
$env:JOBHUNT_LLM_MODEL="<模型名>"
```

执行：

```powershell
python -m jobhunt enrich --limit 3
```

期望行为：

- 只处理 `ai_comment` 为空的岗位。
- LLM 失败时该条留空，下次可重试。
- 点评格式应包含“亮点”和“风险”。

## 9. 配置飞书同步

飞书是可选项。用户提供凭证后写入 `.env`：

```text
JOBHUNT_FEISHU_APP_ID=<app id>
JOBHUNT_FEISHU_APP_SECRET=<app secret>
JOBHUNT_FEISHU_APP_TOKEN=<bitable app token>
JOBHUNT_FEISHU_TABLE_ID=<table id>
```

先只 push：

```powershell
python -m jobhunt sync push
```

再 pull 回读星标：

```powershell
python -m jobhunt sync pull
```

如果缺凭证，期望行为是静默跳过并提示 missing Feishu credentials，不应中断主流程。

## 10. 导出星标岗位

```powershell
python -m jobhunt export-starred --output starred_jobs.md
```

输出文件默认是当前目录下的 `starred_jobs.md`。

## 11. Windows 定时任务建议

Linux 文档里的 `cron` 不适用于 Windows 原生环境。Windows 可用“任务计划程序”执行 PowerShell 脚本。

建议先创建 `scripts\run-jobhunt.ps1`，内容示例：

```powershell
Set-Location "D:\projects\job-hunting"
.\.venv\Scripts\Activate.ps1
python -m jobhunt run --pages 1 --skip-sync
```

任务计划程序里配置：

- 触发器：每天 09:00 和 18:00。
- 操作程序：`powershell.exe`
- 参数：`-ExecutionPolicy Bypass -File D:\projects\job-hunting\scripts\run-jobhunt.ps1`
- 起始位置：`D:\projects\job-hunting`

确认稳定后再把 `--pages 1` 调整为 `--pages 2`，不要高频运行。

## 12. Codex 执行完成后必须回报

Windows 端 Codex 完成后，请回报以下信息：

```text
python -m jobhunt doctor 输出:
python -m unittest discover -s tests 结果:
python -m jobhunt run --pages 1 --skip-sync 结果:
Boss crawl 是否执行:
LLM enrich 是否执行:
Feishu sync 是否执行:
数据库路径:
未完成/受限项:
```

如果没有真实凭证或没有登录 Boss，请明确标记为 `validation_limited`，不要写成已通过真实外部服务验证。

## 13. 常见问题

PowerShell 禁止激活虚拟环境：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

`python` 指向错误版本：

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
```

Chrome 路径不对：

```powershell
Get-ChildItem "C:\Program Files\Google\Chrome\Application\chrome.exe" -ErrorAction SilentlyContinue
Get-ChildItem "C:\Program Files (x86)\Google\Chrome\Application\chrome.exe" -ErrorAction SilentlyContinue
```

Boss 抓取为空：

- 确认 remote debugging Chrome 没关。
- 确认在该 Chrome 里已登录 Boss。
- 先只跑 `--pages 1`。
- 检查是否被站点风控或页面结构变化影响。

LLM enrich 跳过：

- 检查 `.env` 里的 `JOBHUNT_LLM_API_KEY`。
- 检查 `JOBHUNT_LLM_BASE_URL` 是否是 OpenAI 兼容 `/v1` 地址。
- 先执行 `python -m jobhunt doctor`。

飞书同步跳过：

- 检查四个 `JOBHUNT_FEISHU_*` 配置是否齐全。
- 确认飞书应用有 Bitable 权限。
- 确认表里有项目所需字段，尤其是岗位 ID/星标相关字段。
