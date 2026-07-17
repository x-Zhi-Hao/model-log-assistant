"""模型部署日志诊断助手的 HTTP 入口。"""


#采用from...  import...  #从模块中只引用类，这样就写代码就可以少些点

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, RedirectResponse

from app.rules import RULES, diagnose_log, knowledge_rules
from app.schemas import DiagnoseRequest, DiagnoseResponse, HealthResponse, KnowledgeResponse

######################
#心得：
#get()函数：类似于switch case，不同的链接地址调用不同函数，有的是html显示，有的只是简单输出代码



COMMON_SAFETY_TIPS = [
    "提交日志前请移除 API Key、Token、密码、Cookie、用户数据和敏感内部地址。",
    "生产环境的进程、容器、网络和模型文件变更应先确认影响范围并遵循变更流程。",
]

UI_FILE = Path(__file__).parent / "static" / "index.html"

app = FastAPI(
    title="模型部署日志诊断助手",
    version="1.0.0",
    description="基于本地规则知识库的轻量模型部署日志诊断服务，不调用外部 API 或大模型。",
    docs_url=None,#FastAPI 内置在线接口文档，交互式调试页面，控制文档开关，关掉是为了不让外部人员看见
    redoc_url=None,#FastAPI 内置在线接口文档，静态说明文档，控制文档开关，关掉是为了不让外部人员看见
)



@app.get("/", include_in_schema=False)
@app.get("/docs", include_in_schema=False)#它不是 “关闭文档功能”，只是隐藏当前这一个接口。
def user_interface() -> FileResponse:
    """返回中文日志诊断操作页面。"""
    """说白了，就是返回一个静态页面。"""
    """UI_FILE = Path(__file__).parent / "static" / "index.html就是这项目的app\static\index.html"""
    """搜索根目录，/docs ,就给你跳到这个写好的界面"""
    return FileResponse(UI_FILE, media_type="text/html")




@app.get("/api-docs", include_in_schema=False)
def legacy_api_docs_redirect() -> RedirectResponse:
    """将旧开发者文档入口统一导向中文页面。"""
    return RedirectResponse(url="/docs", status_code=307)


@app.get("/health", response_model=HealthResponse, tags=["服务"], summary="服务健康检查")
def health() -> HealthResponse:
    """返回服务状态和当前内置规则数量。"""
    return HealthResponse(status="ok", rule_count=len(RULES))


@app.get("/knowledge", response_model=KnowledgeResponse, tags=["知识库"], summary="查看内置故障规则")
def knowledge() -> KnowledgeResponse:
    """返回所有内置故障规则的摘要。"""
    #knowledge_rules ()就是返还一个列表，里面写的是规则
    rules = knowledge_rules()
    return KnowledgeResponse(rule_count=len(rules), rules=rules)


@app.post("/diagnose", response_model=DiagnoseResponse, tags=["诊断"], summary="提交日志并诊断")
def diagnose(payload: DiagnoseRequest) -> DiagnoseResponse:
    """根据本地规则库对部署日志做确定性匹配。"""
    """用户提交日志，fastapi会先解析之类的"""
    """然后形成payload，又从payload中提取.log"""
    """最后进行判断"""
    
    diagnoses = diagnose_log(payload.log)
    if not diagnoses:
        return DiagnoseResponse(
            matched=False,
            message="资料不足：当前日志未命中已知规则。请补充完整错误堆栈、启动命令、模型与容器配置、Python/GPU/操作系统环境信息；不要编造原因。",
            diagnoses=[],
            safety_tips=COMMON_SAFETY_TIPS,
        )

    return DiagnoseResponse(
        matched=True,
        message=f"已命中 {len(diagnoses)} 条本地故障规则，请按排查步骤逐项确认。",
        diagnoses=diagnoses,
        safety_tips=COMMON_SAFETY_TIPS,
    )
