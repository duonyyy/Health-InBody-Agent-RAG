"""Process isolation guards: Core never imports Agent execution code."""
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[3]


def test_core_import_and_urgent_work_without_agent_packages():
    code = '''
import importlib.abc, sys
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, *args):
        if fullname.split('.')[0] in {'agents', 'llm', 'rag', 'harness', 'health',
                                    'integrations', 'pipelines', 'agent_core',
                                    'bodywise_agent', 'langgraph', 'qdrant_client', 'openai'}:
            raise AssertionError('Core imported Agent execution: ' + fullname)
sys.meta_path.insert(0, Block())
from bodywise_core.api.app import app
from bodywise_core.memory.chat import run_chat
result = run_chat('Tôi đau ngực và khó thở', 'synthetic-user')
assert result['fast_path'] == 'urgent_safety'
assert result['memory_status'] == 'skipped_urgent'
'''
    env = {**os.environ, 'DATABASE_URL': 'sqlite://',
           'PYTHONPATH': os.pathsep.join(map(str, [ROOT / 'api-core/src', ROOT / 'shared/src']))}
    result = subprocess.run([sys.executable, '-B', '-c', code], cwd=ROOT,
                            env=env, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr


def test_agent_docker_does_not_copy_backend_source():
    source = (ROOT / 'agent-system/Dockerfile').read_text(encoding='utf-8')
    assert 'COPY backend/' not in source
    assert 'backend/src' not in source
    assert 'COPY api-core/' not in source
    assert 'api-core/src' not in source


def test_backend_has_no_local_agent_implementation():
    assert (ROOT / 'api-core/src/bodywise_core/api/app.py').is_file()
    for name in ('agents', 'llm', 'rag', 'harness', 'health', 'integrations', 'pipelines'):
        assert not list((ROOT / 'api-core/src/bodywise_core' / name).rglob('*.py')), name
