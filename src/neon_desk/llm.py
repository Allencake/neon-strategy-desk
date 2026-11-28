"""Optional OpenAI-compatible chat client.

The model may only suggest parameter objects. Those objects still go through
``validate_params`` and the same backtest as the built-in grid. Demo mode never
calls this module.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from neon_desk.agents import AgentSpec, model_schema_hint
from neon_desk.signals import ParamError, validate_params


class ModelError(RuntimeError):
    """The model was requested and could not be used. The message never includes the key."""


_SYSTEM = (
    "你是量化研究助手，只输出一个 JSON 对象，不要输出其它文字。"
    "不要给买卖建议，不要承诺收益，不要输出代码、仓位序列或密钥。"
    "你只能建议参数。外部引擎会检查范围并独立回测，你看不到样本外数据。"
)


def load_dotenv(path: Path | None = None) -> None:
    """Load KEY=VALUE lines into the environment without overriding existing values."""
    file_path = path or (Path.cwd() / ".env")
    if not file_path.is_file():
        return
    for raw in file_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def chat_url(base_url: str) -> str:
    url = base_url.strip().rstrip("/")
    if not (url.startswith("https://") or url.startswith("http://")):
        raise ModelError("模型地址必须以 http:// 或 https:// 开头")
    if url.endswith("/chat/completions"):
        return url
    return url + "/chat/completions"


def extract_json_object(text: str) -> dict:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise ModelError("模型没有返回 JSON 对象")
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        raise ModelError("模型返回的 JSON 无法解析") from None
    if not isinstance(data, dict):
        raise ModelError("JSON 根必须是对象")
    return data


def parse_proposals(family: str, text: str) -> tuple[list[dict], list[str]]:
    """Return at most three validated parameter sets. Injected fields are ignored."""
    data = extract_json_object(text)
    rows = data.get("proposals")
    if not isinstance(rows, list):
        raise ModelError("JSON 里缺少 proposals 数组")
    kept: list[dict] = []
    notes: list[str] = []
    if len(rows) > 3:
        notes.append("模型给出的参数超过 3 组，多出来的已忽略")
    for row in rows[:3]:
        try:
            kept.append(validate_params(family, row))
        except ParamError as exc:
            notes.append(str(exc))
    return kept, notes


def _message_text(message: dict) -> str:
    content = message.get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                text = item.get("text") or item.get("content") or ""
                parts.append(str(text))
        return "\n".join(parts)
    raise ModelError("模型响应里没有文本内容")


class ModelClient:
    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 30.0) -> None:
        if not api_key.strip():
            raise ModelError("模型密钥是空的")
        if not model.strip():
            raise ModelError("模型名是空的")
        self.base_url = chat_url(base_url)
        self.api_key = api_key.strip()
        self.model = model.strip()
        self.timeout = float(timeout)

    def __repr__(self) -> str:
        return f"ModelClient(model={self.model!r})"

    def chat(self, system: str, user: str) -> str:
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        request = urllib.request.Request(
            self.base_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read(1_000_001)
        except urllib.error.HTTPError as exc:
            _ = exc.read(2000).decode("utf-8", "replace").replace(self.api_key, "***")
            raise ModelError(f"模型接口返回 HTTP {exc.code}") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise ModelError("无法连接模型接口，或连接超时") from None
        if len(raw) > 1_000_000:
            raise ModelError("模型响应过大")
        try:
            body = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            raise ModelError("模型接口没有返回 JSON") from None
        try:
            message = body["choices"][0]["message"]
        except (KeyError, IndexError, TypeError):
            raise ModelError("模型响应缺少 choices[0].message") from None
        return _message_text(message)

    def propose(self, agent: AgentSpec) -> tuple[list[dict], list[str]]:
        if agent.family == "evolver":
            raise ModelError("自我进化在本地突变规则，不向模型要仓位")
        user = (
            f"智能体：{agent.name} / {agent.english}\n"
            f"策略族：{agent.family}\n"
            f"参数格式：{model_schema_hint(agent)}\n"
            "请给出最多 3 组参数，交给外部回测。"
            '只返回 {"proposals": [...]} 。'
        )
        return parse_proposals(agent.family, self.chat(_SYSTEM, user))


def client_from_env(env_file: Path | None = None) -> ModelClient:
    load_dotenv(env_file)
    key = os.environ.get("NEON_MODEL_API_KEY", "").strip()
    if not key:
        raise ModelError(
            "没有设置 NEON_MODEL_API_KEY。演示周期不需要密钥；"
            "要用模型时，把密钥写进 .env 或当前环境。"
        )
    base = os.environ.get("NEON_MODEL_BASE_URL", "https://api.openai.com/v1").strip()
    name = os.environ.get("NEON_MODEL_NAME", "").strip()
    if not name:
        raise ModelError("没有设置 NEON_MODEL_NAME。请填写你的接口里真实存在的模型名。")
    return ModelClient(base, key, name)
