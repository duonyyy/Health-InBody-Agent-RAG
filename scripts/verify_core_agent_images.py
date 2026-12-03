"""Non-destructive HTTP smoke for two built images on an isolated Docker network.

Uses synthetic identity, no volumes, no real credentials or business database.
Always removes the containers/network it created. Never restarts existing services.
"""
import argparse
import json
from pathlib import Path
import subprocess
import time
import uuid
import requests


def docker(*args):
    result = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise RuntimeError("Docker command failed: " + result.stderr[-1200:])
    return result.stdout.strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--core-image", default="bodywise-core:split-20261125")
    parser.add_argument("--agent-image", default="bodywise-health-agent:split-20261125")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    suffix = uuid.uuid4().hex[:10]
    network, agent, core = ["bodywise-split-" + name + "-" + suffix for name in ("network", "agent", "core")]
    key = "synthetic-smoke-only-key-" + suffix + "-1234567890"
    created = []
    evidence = {"environment": "isolated Docker; no volumes; synthetic data; SQLite without schema; LLM none",
                "images": {}, "checks": []}
    session = requests.Session()
    session.trust_env = False
    try:
        # A dedicated bridge permits loopback-published HTTP probes; it has no
        # connection to the deployment's internal-network or persistent volumes.
        docker("network", "create", "--driver", "bridge", network)
        created.append(("network", network))
        for name, image, port, env, aliases in (
            (agent, args.agent_image, 8100, {"AGENT_SERVICE_KEY": key, "LLM_PROVIDER": "none",
                "CUSTOM_EMBEDDING_ENABLED": "false", "REDIS_HOST": "127.0.0.1"}, ["--network-alias", "health-agent"]),
            (core, args.core_image, 8000, {"AGENT_SERVICE_KEY": key, "AGENT_SERVICE_URL": "http://health-agent:8100",
                "DATABASE_URL": "sqlite://", "AUTH_MODE": "development", "ENABLE_CORPUS_ADMIN_API": "true",
                "REDIS_HOST": "127.0.0.1"}, []),
        ):
            evidence["images"]["agent" if name == agent else "core"] = json.loads(docker("image", "inspect", image))[0]["Id"]
            command = ["run", "-d", "--name", name, "--network", network, *aliases,
                       "--read-only", "--tmpfs", "/tmp", "-p", "127.0.0.1::" + str(port)]
            for field, value in env.items():
                command += ["-e", field + "=" + value]
            docker(*command, image)
            created.append(("container", name))
        urls = {}
        for name, port in ((agent, 8100), (core, 8000)):
            endpoint = docker("port", name, str(port)).splitlines()[0]
            urls[name] = "http://" + endpoint
            deadline = time.monotonic() + 30
            while True:
                try:
                    if session.get(urls[name] + "/health", timeout=2).status_code == 200:
                        break
                except requests.RequestException:
                    pass
                if time.monotonic() >= deadline:
                    raise RuntimeError("Container startup timeout: " + name)
                time.sleep(0.2)

        headers = {"X-Dev-User-Id": "synthetic-smoke-user"}
        checks = [
            ("core_health", core, "GET", "/health", None, {}, 200, None),
            ("agent_health", agent, "GET", "/health", None, {}, 200, None),
            ("greeting", core, "POST", "/agent/answer", {"question": "Xin chào"}, headers, 200, "general_chat"),
            ("bmi_chat", core, "POST", "/agent/answer", {"question": "BMI 72kg 170cm"}, headers, 200, "inbody_tools"),
            ("urgent", core, "POST", "/agent/answer", {"question": "Tôi đau ngực và khó thở"}, headers, 200, "urgent_safety"),
            ("bmi_tool", core, "POST", "/tools/bmi", {"weight_kg": 72, "height_cm": 170}, {}, 200, None),
            ("negative_bmi", core, "POST", "/tools/bmi", {"weight_kg": -72, "height_cm": 170}, {}, 422, None),
            ("core_missing_identity", core, "POST", "/agent/answer", {"question": "Xin chào"}, {}, 401, None),
            ("agent_missing_key", agent, "POST", "/internal/v1/tools/bmi", {"weight_kg":72,"height_cm":170}, {}, 401, None),
            ("search_without_dependencies", core, "POST", "/search", {"query":"BMI là gì?", "use_rerank":False}, headers, 503, None),
            ("summary_without_llm", core, "POST", "/summarize", {"text":"BMI là chỉ số khối cơ thể dùng để tham khảo."}, headers, 200, None),
            ("corpus_rejects_nonadmin", core, "POST", "/documents/index", {"collection_name":"synthetic-staging", "documents":[{"content":"Kiến thức chung."}]}, headers, 403, None),
            ("agent_rejects_private_corpus_before_qdrant", agent, "POST", "/internal/v1/documents/index", {"collection_name":"synthetic-staging", "documents":[{"content":"Dữ liệu riêng.", "metadata":{"user_id":"synthetic-user"}}]}, {"X-Agent-Service-Key":key}, 422, None),
            ("agent_not_ready_without_corpus", agent, "GET", "/internal/v1/ready", None, {"X-Agent-Service-Key": key}, 503, None),
            ("core_not_ready_without_database", core, "GET", "/health/ready", None, {}, 503, None),
        ]
        for label, target, method, route, payload, auth, expected, fast_path in checks:
            started = time.perf_counter()
            response = session.request(method, urls[target] + route, json=payload, headers=auth, timeout=10)
            item = {"name": label, "http_status": response.status_code,
                    "latency_ms": round((time.perf_counter() - started) * 1000, 2)}
            assert response.status_code == expected, label + ": unexpected status " + str(response.status_code)
            if fast_path:
                body = response.json()
                assert body["fast_path"] == fast_path, label + ": wrong fast path"
                item["fast_path"] = fast_path
                if label == "bmi_chat":
                    assert body["tool_results"][0]["result"]["bmi"] == 24.91
            if label == "bmi_tool":
                assert response.json()["bmi"] == 24.91
            evidence["checks"].append(item)
        evidence["status"] = "passed"
    finally:
        session.close()
        for kind, name in reversed(created):
            docker(*(["rm", "-f", name] if kind == "container" else ["network", "rm", name]))
        output = Path(args.output).resolve()
        workspace = Path(__file__).resolve().parents[1]
        if not output.is_relative_to(workspace):
            raise ValueError("Output must remain inside workspace")
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(evidence, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
