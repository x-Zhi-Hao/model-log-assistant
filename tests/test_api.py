from fastapi.testclient import TestClient
import pytest

from app.main import app


client = TestClient(app)


def test_chinese_user_interface_is_available() -> None:
    response = client.get("/docs")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "模型部署日志诊断助手" in response.text
    assert "开始诊断" in response.text


def test_old_developer_docs_redirect_to_chinese_interface() -> None:
    response = client.get("/api-docs")

    assert response.status_code == 200
    assert response.url.path == "/docs"
    assert "开始诊断" in response.text
    assert "Try it out" not in response.text
    assert "Parameters" not in response.text


def test_health_reports_status_and_rule_count() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "rule_count": 5}


def test_knowledge_returns_five_builtin_rules() -> None:
    response = client.get("/knowledge")

    assert response.status_code == 200
    body = response.json()
    assert body["rule_count"] == 5
    assert len(body["rules"]) == 5
    assert {rule["id"] for rule in body["rules"]} == {
        "cuda_out_of_memory",
        "port_conflict",
        "missing_python_dependency",
        "upstream_connection_refused",
        "model_or_repository_not_found",
    }


def test_diagnose_cuda_oom_returns_actionable_guidance() -> None:
    response = client.post(
        "/diagnose",
        json={"log": "torch.cuda.OutOfMemoryError: CUDA out of memory. Tried to allocate 2.00 GiB"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["matched"] is True
    assert body["diagnoses"][0]["rule_id"] == "cuda_out_of_memory"
    assert body["diagnoses"][0]["category"] == "GPU 资源"
    assert body["diagnoses"][0]["troubleshooting_steps"]
    assert body["safety_tips"]


@pytest.mark.parametrize(
    ("log", "expected_rule_id"),
    [
        ("ERROR: [Errno 98] Address already in use", "port_conflict"),
        ("ModuleNotFoundError: No module named 'transformers'", "missing_python_dependency"),
        ("requests.exceptions.ConnectionError: Connection refused", "upstream_connection_refused"),
        ("huggingface_hub.errors.RepositoryNotFoundError: Repository Not Found", "model_or_repository_not_found"),
    ],
)
def test_diagnose_other_builtin_rule_types(log: str, expected_rule_id: str) -> None:
    response = client.post("/diagnose", json={"log": log})

    assert response.status_code == 200
    body = response.json()
    assert body["matched"] is True
    assert expected_rule_id in {item["rule_id"] for item in body["diagnoses"]}


def test_unknown_log_returns_insufficient_information_without_guessing() -> None:
    response = client.post("/diagnose", json={"log": "worker finished with status 17 after an unknown event"})

    assert response.status_code == 200
    body = response.json()
    assert body["matched"] is False
    assert body["diagnoses"] == []
    assert "资料不足" in body["message"]
    assert "不要编造原因" in body["message"]


def test_diagnose_rejects_empty_log() -> None:
    response = client.post("/diagnose", json={"log": "   "})

    assert response.status_code == 422
