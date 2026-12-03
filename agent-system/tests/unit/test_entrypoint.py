"""Health service defaults must work without the retail platform or Core storage."""
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def run_code(code, **env):
    environment = {k: v for k, v in os.environ.items()
                   if k not in {"PYTHONPATH", "DEFAULT_DOMAIN", "AGENT_DOMAIN"}}
    return subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT,
                          env={**environment, **env}, capture_output=True, text=True, timeout=30)


def test_installed_entrypoint_without_pythonpath():
    result = run_code('''
import importlib.abc, sys
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, *args):
        if fullname.split('.')[0] in {'bodywise_core', 'agent_platform', 'persistence', 'auth', 'jobs', 'sqlalchemy', 'psycopg2'}:
            raise AssertionError('Unexpected dependency: ' + fullname)
sys.meta_path.insert(0, Block())
from bodywise_agent.app import app
assert app.title == 'BodyWise Health Agent'
paths = {getattr(route, "path", "") for route in app.routes}
assert '/internal/v1/answer' in paths
assert not any('refund' in path or 'approval' in path for path in paths)
import bodywise_agent.agents.graph
assert 'bodywise_agent' in bodywise_agent.agents.graph.__file__
''')
    assert result.returncode == 0, result.stderr


def test_unknown_domain_cannot_fall_back_to_retail():
    result = run_code("import bodywise_agent.app", AGENT_DOMAIN="retail_store")
    assert result.returncode != 0
    assert "no domain fallback" in result.stderr


def test_unconfigured_key_fails_startup():
    result = run_code('''
from bodywise_agent.app import app
from fastapi.testclient import TestClient
try:
    with TestClient(app):
        raise AssertionError('Startup accepted missing service identity')
except RuntimeError as exc:
    assert 'AGENT_SERVICE_KEY' in str(exc)
''', AGENT_SERVICE_KEY="")
    assert result.returncode == 0, result.stderr


def test_bootstrap_preserves_explicit_model_and_corpus_settings():
    result = run_code('''
import bodywise_agent.app, os
assert os.environ['VECTOR_SIZE'] == '777'
assert os.environ['BM25_SNAPSHOT_PATH'] == 'explicit-snapshot'
assert os.environ['OLLAMA_MODEL'] == 'operator-selected-model'
''', VECTOR_SIZE="777", BM25_SNAPSHOT_PATH="explicit-snapshot",
                      OLLAMA_MODEL="operator-selected-model")
    assert result.returncode == 0, result.stderr


def test_cli_loads_explicit_env_before_importing_provider(tmp_path):
    config = tmp_path / "synthetic.env"
    config.write_text("LLM_PROVIDER=ollama\nOLLAMA_MODEL=explicit-test-model\n", encoding="utf-8")
    result = run_code('''
import importlib, runpy, sys, uvicorn
def run(target, **kwargs):
    module = importlib.import_module(target.split(':')[0])
    from bodywise_agent.llm.client import OLLAMA_MODEL, LLM_PROVIDER
    assert OLLAMA_MODEL == 'explicit-test-model'
    assert LLM_PROVIDER == 'ollama'
    assert kwargs['port'] == 8100 and kwargs['host'] == '127.0.0.1'
uvicorn.run = run
sys.argv = ['bodywise-agent', '--env-file', ''' + repr(str(config)) + ''']
runpy.run_module('bodywise_agent', run_name='__main__')
''', LLM_PROVIDER="none", OLLAMA_MODEL="stale-model")
    assert result.returncode == 0, result.stderr
