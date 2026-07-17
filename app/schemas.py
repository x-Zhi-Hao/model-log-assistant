"""FastAPI 接口使用的请求与响应模型。"""

from pydantic import BaseModel, ConfigDict, Field

#这里就是确定参数
#定义所有接口的「输入参数格式」和「输出结果格式」的强制标准，
# 相当于整个项目前后端、各模块之间的官方「数据契约」。


class HealthResponse(BaseModel):


    status: str
    #Field字段配置工具，专门用来给单个字段加数值约束、文字说明、默认值等配置。
    #ge=0：是 Field 的数值约束参数，ge 是 greater than or equal 的缩写，中文意思是「大于等于」。
    rule_count: int = Field(ge=0)


class KnowledgeRule(BaseModel):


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

    #extra：全称 extra fields，意思是多余字段处理规则，这里设为「禁止」。
    #str_strip_whitespace：自动帮用户清理字符串首尾的空格、换行、制表符。
    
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
