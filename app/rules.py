"""本地、可审计的模型部署故障规则库。"""

from dataclasses import dataclass
import re

from app.schemas import Diagnosis, KnowledgeRule


@dataclass(frozen=True) #frozen 表示这个类不可变对象
class DeploymentRule:
    """一条部署故障规则及其排查建议。"""

    id: str
    name: str
    category: str
    description: str
    
    #tuple 表示元组不可修改
    patterns: tuple[str, ...]#任意长度的str元组
    troubleshooting_steps: tuple[str, ...]
    safety_tips: tuple[str, ...]

    def diagnose(self, log: str) -> Diagnosis | None:
        """在日志中匹配该规则，并返回触发信号。"""
        
        #从self.patterns搜索匹配
        signals = [pattern for pattern in self.patterns if re.search(pattern, log, re.IGNORECASE)]

        
        
        if not signals:
            return None

        return Diagnosis(
            rule_id=self.id,
            rule_name=self.name,
            category=self.category,
            matched_signals=signals,
            troubleshooting_steps=list(self.troubleshooting_steps),
            safety_tips=list(self.safety_tips),
        )
#这是一个转换器方法：
# 把内部完整的 DeploymentRule 对象，转
# 换成对外知识库接口用的 KnowledgeRule 对象。

    def to_knowledge_item(self) -> KnowledgeRule:
        return KnowledgeRule(
            id=self.id,
            name=self.name,
            category=self.category,
            description=self.description,
        )

#大写默认常量
RULES: tuple[DeploymentRule, ...] = (
    DeploymentRule(
        id="cuda_out_of_memory",
        name="CUDA 显存不足",
        category="GPU 资源",
        description="GPU 显存分配失败，常见于批次过大、模型过大或显存被其他任务占用。",
        patterns=(
            r"cuda\s+out\s+of\s+memory",
            r"torch\.cuda\.outofmemoryerror",
            r"cudnn_status_alloc_failed",
            r"cuda\s+error:\s+out\s+of\s+memory",
        ),
        troubleshooting_steps=(
            "执行 nvidia-smi，确认目标 GPU 的显存占用和正在运行的进程。",
            "降低 batch size、上下文长度或并发数后重试。",
            "确认模型精度和量化配置；在可接受精度范围内考虑 FP16、BF16 或量化版本。",
            "确认服务是否错误地将多个实例或多个模型加载到同一张 GPU。",
        ),
        safety_tips=(
            "不要直接终止不明 GPU 进程；先确认进程归属、业务影响和变更窗口。",
            "排查日志前请脱敏 Token、API Key、用户输入和内部路径。",
        ),
    ),
    DeploymentRule(
        id="port_conflict",
        name="服务端口冲突",
        category="网络与容器",
        description="应用或容器尝试绑定的端口已被本机或其他容器占用。",
        patterns=(
            r"address already in use",
            r"eaddrinuse",
            r"port is already allocated",
            r"bind\(\).*?(?:failed|error)",
        ),
        troubleshooting_steps=(
            "确认报错中的端口号，并查看占用者：Windows 可用 Get-NetTCPConnection -LocalPort <端口>。",
            "若使用 Docker，执行 docker ps 检查是否已有容器映射了该宿主机端口。",
            "确认占用者可安全停止后再处理，或将当前服务改为未占用的宿主机端口。",
            "检查编排文件、反向代理和环境变量中的端口配置是否一致。",
        ),
        safety_tips=(
            "不要为了释放端口而结束未知或生产进程；先核对服务所有者和影响范围。",
            "不要在公开工单中暴露完整内网地址、访问凭据或容器环境变量。",
        ),
    ),
    DeploymentRule(
        id="missing_python_dependency",
        name="Python 依赖缺失",
        category="运行环境",
        description="Python 运行环境中缺少所需模块，或当前解释器与安装依赖的环境不一致。",
        patterns=(
            r"modulenotfounderror:\s*no module named",
            r"importerror:\s*no module named",
            r"no module named ['\"]",
            r"distributionnotfound",
        ),
        troubleshooting_steps=(
            "记录报错中缺少的模块名，并确认启动服务使用的 Python 解释器或虚拟环境。",
            "使用同一解释器执行 python -m pip show <包名>，确认依赖是否安装在当前环境。",
            "按 requirements.txt 或锁定文件安装依赖；安装后重新启动服务。",
            "若模块名与 PyPI 包名不同，请查阅项目依赖清单后再安装，避免盲目升级关键库。",
        ),
        safety_tips=(
            "不要在生产环境无约束地执行 pip install -U；版本升级可能破坏已验证的依赖组合。",
            "安装私有源依赖时不要把索引凭据、Token 或 .pypirc 内容写入日志。",
        ),
    ),
    DeploymentRule(
        id="upstream_connection_refused",
        name="上游服务连接被拒绝",
        category="服务连通性",
        description="调用模型推理、向量、数据库或其他上游服务时，对端拒绝了 TCP 连接。",
        patterns=(
            r"connectionrefusederror",
            r"connection refused",
            r"econnrefused",
            r"failed to establish a new connection",
        ),
        troubleshooting_steps=(
            "确认上游服务进程或容器处于运行状态，并核对其健康检查结果。",
            "核对调用方的主机名、端口、协议和环境变量配置。",
            "从调用方网络命名空间测试目标地址连通性，并检查容器网络、服务发现和防火墙规则。",
            "若上游刚启动，检查其监听地址是否为 0.0.0.0 或正确的容器服务地址。",
        ),
        safety_tips=(
            "连通性测试不要使用生产密钥或把带鉴权的完整请求写入日志。",
            "修改防火墙、网络策略或负载均衡配置前，应遵循现有变更流程。",
        ),
    ),
    DeploymentRule(
        id="model_or_repository_not_found",
        name="模型文件、模型名称或仓库不存在",
        category="模型资源",
        description="模型路径、模型标识或远程仓库引用不存在，或当前账号无权访问该资源。",
        patterns=(
            r"repositorynotfounderror",
            r"repository not found",
            r"model not found",
            r"model file not found",
            r"does not appear to have a file named",
            r"can't load (?:the )?model",
        ),
        troubleshooting_steps=(
            "核对模型名称、版本号、仓库命名空间和本地路径的拼写与大小写。",
            "确认部署配置指向的模型文件实际存在，并检查挂载目录是否已正确传入容器。",
            "对于私有仓库，确认服务账号具备读取权限，并检查鉴权配置是否已加载。",
            "检查镜像或启动脚本是否下载了预期模型版本；必要时重新拉取已确认的版本。",
        ),
        safety_tips=(
            "不要把 Hugging Face Token、云存储密钥或私有仓库 URL 原样写入日志和工单。",
            "下载或替换模型前应校验来源、版本和磁盘空间，避免覆盖正在使用的模型文件。",
        ),
    ),
)


def diagnose_log(log: str) -> list[Diagnosis]:
    """返回所有命中规则，允许一段日志反映多个独立问题。"""
    return [diagnosis for rule in RULES if (diagnosis := rule.diagnose(log)) is not None]


def knowledge_rules() -> list[KnowledgeRule]:
    """返回稳定顺序的对外规则清单。"""
    return [rule.to_knowledge_item() for rule in RULES]
