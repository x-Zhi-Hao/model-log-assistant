# 模型部署日志诊断助手

一个轻量、可审计的 Python 日志诊断服务：用户粘贴 AI 模型部署报错日志，系统使用本地规则识别常见问题，并返回排查步骤与安全提示。

> 这个项目不会调用大模型、外部 API、数据库或付费服务。它更像一份“可以自动检索的故障排查手册”：输入日志，逐条检查本地规则，命中后给出预先审核过的建议。

## 30 秒理解这个项目

整个项目只做三件事：

1. **接收日志**：网页把用户输入的日志发送给 FastAPI。
2. **匹配规则**：后端使用正则表达式检查日志是否包含已知报错信号。
3. **返回建议**：命中规则就返回排查步骤；没有命中就明确说明“资料不足”，不猜测原因。

当前内置 5 类常见故障：

- CUDA 显存不足；
- 服务端口冲突；
- Python 依赖缺失；
- 上游服务连接被拒绝；
- 模型文件、模型名称或仓库不存在。

## 总体框架

![模型部署日志诊断助手整体架构](docs/images/model-log-assistant-architecture.png)

<p align="center"><sub>图 1：确定性规则诊断流程。绿色表示命中已知规则，黄色表示信息不足时的保守兜底。</sub></p>

可以把上图理解成一条流水线：

```text
用户日志
  → 中文网页
  → POST /diagnose
  → Pydantic 校验
  → 遍历本地规则并匹配正则表达式
  → 命中：返回诊断；未命中：请求补充信息
  → 网页展示结构化结果和安全提示
```

## 每一步在做什么，为什么这样做

下面的编号与图 1 完全对应。每一步都分成“发生了什么”和“为什么需要它”，方便第一次接触后端项目的读者理解。

### 第 0 步：提交前先给日志脱敏

**发生了什么：** 用户在粘贴日志前，需要删除 API Key、Token、密码、Cookie、用户数据和敏感内部地址。

**为什么：** 日志经常包含环境变量、请求头和内部路径。即使本项目不会把日志发送给外部服务，也不应该让秘密信息进入截图、工单或 Git 历史。

### 第 1 步：用户提供完整错误日志（USER LOG）

**发生了什么：** 用户把报错日志粘贴到页面的输入框中。前端最多允许输入 200,000 个字符。

**为什么：** 只复制最后一行通常不够。异常类型、调用栈和报错前后的上下文，可能共同决定真正命中的规则。保留较完整的日志，可以减少误判和漏判。

**对应代码：** `app/static/index.html` 中的 `textarea`。

### 第 2 步：网页收集输入并展示服务状态（WEB UI）

**发生了什么：** 页面启动时会请求：

- `GET /health`，确认后端是否正常；
- `GET /knowledge`，读取当前规则数量和规则名称。

用户点击“开始诊断”后，网页再把日志交给后端。

**为什么：** 网页只负责交互和展示，诊断逻辑统一放在后端。这样以后即使更换页面，也不会影响规则库；其他程序也能直接调用同一套接口。

**对应代码：** `app/static/index.html` 中的 `loadServiceInfo()` 和 `diagnose()`。

### 第 3 步：通过 HTTP 接口提交日志（POST /diagnose）

**发生了什么：** 浏览器发送一个 JSON 请求：

```json
{
  "log": "torch.cuda.OutOfMemoryError: CUDA out of memory"
}
```

FastAPI 的 `/diagnose` 路由接收这个请求。

**为什么：** 使用明确的接口边界后，输入格式、输出格式和错误状态都可以测试。网页、脚本或其他服务只要遵守相同格式，就能复用诊断能力。

**对应代码：** `app/main.py` 中的 `diagnose()` 路由。

### 第 4 步：先校验输入，再进入诊断（VALIDATE）

**发生了什么：** Pydantic 会自动检查请求：

- 必须包含 `log` 字段；
- 去掉字符串首尾的空白；
- 空日志会被拒绝；
- 超过 200,000 个字符会被拒绝；
- 多传未定义字段也会被拒绝。

**为什么：** 规则引擎应该只处理合法、边界明确的数据。把校验放在入口处，可以避免每条规则重复判断空值和异常格式，也能防止意外的大请求占用过多资源。

**对应代码：** `app/schemas.py` 中的 `DiagnoseRequest`。

### 第 5 步：遍历全部本地规则（RULE ENGINE）

**发生了什么：** `diagnose_log()` 会按稳定顺序遍历 `RULES`。每条规则包含：

- 唯一 ID；
- 名称和故障分类；
- 一组正则表达式；
- 排查步骤；
- 针对该故障的安全提示。

每条正则表达式都会使用忽略大小写的方式搜索日志。只要某条规则至少命中一个信号，就生成一条诊断结果。

可以把核心逻辑简化理解为：

```python
诊断结果 = []

for 规则 in 全部规则:
    命中信号 = 在日志中能找到的正则表达式
    if 命中信号不为空:
        诊断结果.append(规则对应的排查建议)
```

**为什么要遍历全部规则，而不是命中第一条就停止：** 一段部署日志可能同时出现端口冲突和上游连接失败等多个问题。返回全部命中项，更接近真实排障场景。

**为什么使用本地规则：** 结果可复现、可审查、速度快，而且不需要网络。但它只能识别已经写入知识库的模式，不具备大模型那样的语义推理能力。

**对应代码：** `app/rules.py` 中的 `DeploymentRule.diagnose()`、`RULES` 和 `diagnose_log()`。

### 第 6A 步：命中规则，返回诊断（DIAGNOSIS）

**发生了什么：** 如果至少命中一条规则，响应中的 `matched` 为 `true`，并返回：

- 命中的规则 ID、名称和分类；
- 实际触发的正则信号；
- 按顺序执行的排查步骤；
- 本规则安全提示和通用安全提示。

**为什么返回“触发信号”：** 使用者可以看到系统是根据什么得出结论的，方便人工复核，而不是只得到一个无法解释的答案。

### 第 6B 步：没有命中，不编造原因（NEED MORE DATA）

**发生了什么：** 如果所有规则都没有命中，响应中的 `matched` 为 `false`，`diagnoses` 为空，并提示补充完整堆栈、启动命令和环境信息。

**为什么：** “不知道”比一个听起来合理但没有证据的结论更安全。未命中不代表系统正常，只代表当前知识库和当前日志不足以确定原因。

### 第 7 步：返回稳定、安全的结构化结果（SAFE OUTPUT）

**发生了什么：** FastAPI 按 `DiagnoseResponse` 的结构返回 JSON，网页把排查步骤显示为有序列表，把安全提示单独突出显示。

**为什么：** 稳定的响应结构既方便人阅读，也方便其他程序二次处理。安全提示和诊断建议分开，可以提醒使用者：排障命令不等于可以直接修改生产环境。

**对应代码：** `app/schemas.py` 中的 `Diagnosis`、`DiagnoseResponse`，以及 `app/static/index.html` 中的 `renderDiagnosis()`。

## 一个完整例子：CUDA 显存不足如何流过系统

假设输入日志是：

```text
torch.cuda.OutOfMemoryError: CUDA out of memory. Tried to allocate 2.00 GiB
```

系统会这样处理：

1. 网页把日志包装为 `{"log": "..."}`。
2. `/diagnose` 接收请求，Pydantic 确认日志非空且长度合法。
3. 规则引擎依次检查 5 条规则。
4. `cuda_out_of_memory` 规则中的 `torch\.cuda\.outofmemoryerror` 和 `cuda\s+out\s+of\s+memory` 都能匹配。
5. 后端返回“GPU 资源”分类、两个触发信号、4 个排查步骤和安全提示。
6. 网页显示“已发现可能的问题”，并提醒不要直接终止不明 GPU 进程。

这个例子也说明了两个关键点：一条规则可以有多个触发表达式；系统会把实际命中的表达式保留下来，便于审计。

## 重要设计思路

| 思路 | 项目里的做法 | 带来的好处 |
| --- | --- | --- |
| 确定性 | 固定规则 + 正则匹配 | 同一输入得到同一结果，容易复现 |
| 可审计 | 规则、步骤和提示都在 `app/rules.py` | 可以代码审查，也能解释为什么命中 |
| 职责分离 | 路由、数据模型、规则、网页分别存放 | 修改某一层时不容易影响其他层 |
| 支持多问题 | 遍历所有规则并收集全部结果 | 一段日志可以同时报告多个故障 |
| 保守兜底 | 未命中时明确说“资料不足” | 避免基于不完整信息编造原因 |
| 安全优先 | 每条规则和全局响应都有安全提示 | 减少误杀进程、泄露密钥等风险 |

## 目录结构

```text
model-log-assistant/
├── app/
│   ├── main.py                 # FastAPI 入口、页面和接口路由
│   ├── rules.py                # 本地规则知识库和匹配逻辑
│   ├── schemas.py              # 请求与响应的数据结构和校验条件
│   └── static/
│       └── index.html          # 中文操作页面（HTML、CSS、JavaScript）
├── docs/
│   └── images/
│       └── model-log-assistant-architecture.png
├── tests/
│   └── test_api.py             # 接口自动化测试
├── Dockerfile                  # 容器构建和启动方式
├── requirements.txt            # 运行依赖
└── requirements-dev.txt        # 运行依赖 + 测试依赖
```

对于小白，可以先记住这四个文件：

- 想改接口：看 `app/main.py`；
- 想加故障类型：看 `app/rules.py`；
- 想改输入输出格式：看 `app/schemas.py`；
- 想改页面：看 `app/static/index.html`。

## 本地启动：每条命令的目的

前提：Windows PowerShell 和 Python 3.11 或更高版本。

### 1. 创建独立的 Python 环境

```powershell
py -3 -m venv .venv
```

**思路：** `.venv` 像项目自己的工具箱。依赖只安装到这里，不污染电脑上的其他 Python 项目。

### 2. 激活环境

```powershell
.\.venv\Scripts\Activate.ps1
```

**思路：** 激活后，终端里的 `python` 和 `pip` 会优先使用 `.venv`。如果 PowerShell 不允许执行激活脚本，也可以在后续命令中直接使用 `.\.venv\Scripts\python.exe`。

### 3. 安装运行和测试依赖

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

**思路：** 使用 `python -m pip` 可以确保依赖安装给当前这个 Python。开发依赖文件会同时安装 FastAPI、Uvicorn、Pydantic、HTTP 测试客户端和 Pytest。

### 4. 启动服务

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

这条命令可以拆开理解：

- `uvicorn`：负责运行 Web 服务；
- `app.main`：加载 `app/main.py`；
- `:app`：使用文件里的 FastAPI 对象；
- `127.0.0.1`：只允许本机访问；
- `8001`：本地服务端口。

### 5. 打开页面验证

访问 <http://127.0.0.1:8001/docs>。看到“服务运行正常”和“5 条内置故障规则”，说明网页、接口和规则库已经连通。

也可以访问健康检查：<http://127.0.0.1:8001/health>。

## 接口说明与调用示例

| 方法 | 地址 | 用途 |
| --- | --- | --- |
| `GET` | `/` 或 `/docs` | 打开中文诊断页面 |
| `GET` | `/health` | 查看服务状态和规则数量 |
| `GET` | `/knowledge` | 查看可公开的规则摘要 |
| `POST` | `/diagnose` | 提交日志并获取诊断结果 |

### 健康检查

```powershell
curl.exe http://127.0.0.1:8001/health
```

预期响应：

```json
{"status":"ok","rule_count":5}
```

### 查看规则

```powershell
curl.exe http://127.0.0.1:8001/knowledge
```

### 诊断 CUDA 显存不足

```powershell
curl.exe -X POST http://127.0.0.1:8001/diagnose `
  -H "Content-Type: application/json" `
  -d '{"log":"torch.cuda.OutOfMemoryError: CUDA out of memory. Tried to allocate 2.00 GiB"}'
```

### 提交未知日志

```powershell
curl.exe -X POST http://127.0.0.1:8001/diagnose `
  -H "Content-Type: application/json" `
  -d '{"log":"worker finished with status 17 after an unknown event"}'
```

未命中时会返回 `matched: false` 和“资料不足”说明，不会虚构故障原因。

## 如何新增一条故障规则

新增规则时，不需要改路由。基本流程如下：

1. 打开 `app/rules.py`。
2. 在 `RULES` 元组中新增一个 `DeploymentRule(...)`。
3. 设置唯一、稳定的 `id`，以及对人友好的名称和分类。
4. 为同类报错准备多个尽量具体的正则表达式。
5. 编写从低风险检查到高影响操作的排查步骤。
6. 补充密钥保护、生产变更或进程操作方面的安全提示。
7. 在 `tests/test_api.py` 中加入一条能命中新规则的测试，再运行全部测试。

规则的最小结构如下：

```python
DeploymentRule(
    id="unique_rule_id",
    name="用户能看懂的故障名称",
    category="故障分类",
    description="这类问题通常表示什么",
    patterns=(
        r"第一个明确的报错信号",
        r"同类报错的另一种写法",
    ),
    troubleshooting_steps=(
        "先执行低风险的信息收集。",
        "确认原因后再修改配置。",
    ),
    safety_tips=(
        "说明哪些操作不能直接在生产环境执行。",
    ),
)
```

写规则时最重要的不是“匹配得越多越好”，而是避免把无关日志误判成已知故障。优先选择错误类型、固定异常短语等明确特征，不要只匹配 `error`、`failed` 这类过于宽泛的单词。

## 运行测试

```powershell
pytest -q
```

测试覆盖：

- 中文页面是否能够打开；
- 旧文档地址是否跳转到中文页面；
- 健康检查和规则数量；
- 5 类内置规则是否能正确命中；
- 未知日志是否使用保守兜底；
- 空日志是否被输入校验拒绝。

**思路：** 测试不仅证明当前功能可用，也是在保护规则库。以后新增或修改规则时，如果意外破坏旧行为，测试会尽早提醒。

## Docker 启动

在项目根目录执行：

```powershell
docker build -t model-log-assistant .
docker run --rm -p 8000:8000 model-log-assistant
```

随后访问 <http://127.0.0.1:8000/docs> 或 <http://127.0.0.1:8000/health>。

Docker 的作用是把 Python 版本、依赖和启动命令一起装进镜像，让不同电脑上的运行环境更一致。`-p 8000:8000` 表示把本机 8000 端口连接到容器内的 8000 端口。

## 能力边界与安全原则

- 提交日志前必须脱敏 API Key、Token、密码、Cookie、用户数据和敏感内部地址。
- 规则匹配只是排障线索，不等于已经证明根因；执行变更前仍需人工确认。
- 不要因为端口或显存问题直接终止未知进程，应先确认归属、影响范围和变更窗口。
- 本项目不理解任意自然语言，只能识别 `app/rules.py` 中已有的信号，因此可能出现漏判或误判。
- 未命中表示“现有证据不足”，不表示服务一定正常。
- 如果要覆盖更多故障，优先扩充可测试、可审核的规则和测试用例，而不是让兜底逻辑猜测答案。
