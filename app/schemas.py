"""FastAPI 接口使用的请求与响应模型。"""

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    """服务健康状态。"""

    status: str
    rule_count: int = Field(ge=0)


class KnowledgeRule(BaseModel):
    """对外展示的规则摘要，不暴露内部匹配表达式。"""

    id: str
    name: str
    category: str
    description: str


class KnowledgeResponse(BaseModel):
    """规则知识库清单。"""

    rule_count: int = Field(ge=0)
    rules: list[KnowledgeRule]


class DiagnoseRequest(BaseModel):
    """用户提交的部署日志。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    log: str = Field(
        min_length=1,
        max_length=200_000,
        description="待诊断的错误日志文本；提交前请先移除密钥和密码。",
    )


class Diagnosis(BaseModel):
    """单条命中规则的诊断说明。"""

    rule_id: str
    rule_name: str
    category: str
    matched_signals: list[str]
    troubleshooting_steps: list[str]
    safety_tips: list[str]


class DiagnoseResponse(BaseModel):
    """日志诊断结果。"""

    matched: bool
    message: str
    diagnoses: list[Diagnosis]
    safety_tips: list[str]
