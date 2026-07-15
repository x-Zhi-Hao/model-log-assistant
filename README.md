# 模型部署日志诊断助手

一个轻量的 Python 后端服务：接收 AI 模型部署报错日志，用**本地、可审计的规则知识库**识别常见问题，并返回排查步骤与安全提示。

本项目不调用大模型、外部 API、数据库或付费服务；诊断结果来自 `app/rules.py` 中的确定性规则匹配。

## 功能

- `GET /health`：服务状态和规则数量。
- `GET /knowledge`：内置故障规则清单。
- `POST /diagnose`：诊断日志，可同时返回多条命中规则。

内置 5 条规则：CUDA 显存不足、服务端口冲突、Python 依赖缺失、上游服务连接被拒绝、模型文件/模型名称/仓库不存在。

## 目录结构

```text
model-log-assistant/
├── app/
│   ├── main.py       # FastAPI 路由
│   ├── rules.py      # 本地规则知识库和匹配逻辑
│   └── schemas.py    # Pydantic 请求/响应模型
├── tests/
│   └── test_api.py   # 接口自动化测试
├── Dockerfile
├── requirements.txt
└── requirements-dev.txt
```

## 本地启动

前提：Python 3.11 或更高版本。

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

服务启动后访问：

- 中文诊断页面：<http://127.0.0.1:8001/docs>
- 健康检查：<http://127.0.0.1:8001/health>

## 接口调用示例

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

响应会包含命中规则、分类、触发信号、可执行排查步骤和安全提示。例如规则 ID 为 `cuda_out_of_memory`，分类为 `GPU 资源`。

### 未知日志

```powershell
curl.exe -X POST http://127.0.0.1:8001/diagnose `
  -H "Content-Type: application/json" `
  -d '{"log":"worker finished with status 17 after an unknown event"}'
```

未命中时，服务返回 `matched: false` 和“资料不足”说明，并提示补充完整堆栈、启动命令及环境信息，不会编造故障原因。

## 运行测试

先按本地启动章节安装开发依赖，再执行：

```powershell
pytest -q
```

测试覆盖健康检查、规则列表、5 类规则命中、未知日志兜底以及空日志校验。

## Docker 启动

在项目根目录执行：

```powershell
docker build -t model-log-assistant .
docker run --rm -p 8000:8000 model-log-assistant
```

随后通过 `http://127.0.0.1:8000/health` 或 `/docs` 验证服务。

## 安全边界

- 提交日志前请脱敏 API Key、Token、密码、Cookie、用户数据和敏感内部地址。
- 诊断建议不应替代生产变更流程；不要因端口或显存问题直接终止未知进程。
- 规则库只覆盖明确的常见故障。未命中时应补充信息，而不是基于不完整日志推测原因。
