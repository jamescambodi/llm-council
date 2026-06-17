"""Tests for provider routing and the manual chairman packet.

Covers:
- All council models route to NVIDIA
- Optional OpenAI routing (if OPENAI_MODELS is set)
- Missing API key returns None gracefully
- A mocked NVIDIA call uses the correct URL + auth header
- Manual chairman packet builds and saves correctly

Run with:   uv run pytest backend/test_providers.py
        or: uv run python -m backend.test_providers
"""

import asyncio
import tempfile
from pathlib import Path
from unittest import mock

from . import config
from .providers import resolve_provider, query_model
from .chairman_export import build_packet, save_packet, build_and_save_packet


# ── Provider routing ──────────────────────────────────────────────────────────

def test_all_council_models_route_to_nvidia():
    for model in config.COUNCIL_MODELS:
        provider = resolve_provider(model)
        assert provider.name == "nvidia", f"{model} should route to NVIDIA"
        assert "integrate.api.nvidia.com" in provider.url


def test_nvidia_url_ends_with_chat_completions():
    assert (
        resolve_provider("z-ai/glm-5.1").url
        == "https://integrate.api.nvidia.com/v1/chat/completions"
    )


def test_openai_routing_when_model_in_openai_models():
    with mock.patch.object(config, "OPENAI_MODELS", {"my-openai-model"}):
        p = resolve_provider("my-openai-model")
    assert p.name == "openai"
    assert p.url == "https://api.openai.com/v1/chat/completions"


def test_unknown_model_defaults_to_nvidia():
    with mock.patch.object(config, "OPENAI_MODELS", set()):
        assert resolve_provider("some/new-model").name == "nvidia"


def test_base_url_override_respected():
    with mock.patch.object(config, "NVIDIA_BASE_URL", "http://localhost:9000/v1"):
        assert (
            resolve_provider("z-ai/glm-5.1").url
            == "http://localhost:9000/v1/chat/completions"
        )


# ── Mocked NVIDIA call ────────────────────────────────────────────────────────

def _mock_post_capturing(captured):
    async def fake_post(url, headers=None, json=None):
        captured.update(url=url, headers=headers, json=json)
        response = mock.Mock()
        response.raise_for_status = mock.Mock()
        response.json = mock.Mock(
            return_value={"choices": [{"message": {"content": "hi"}}]}
        )
        return response
    return fake_post


def _run_query(model):
    captured = {}
    fake_client = mock.AsyncMock()
    fake_client.__aenter__.return_value = fake_client
    fake_client.post = _mock_post_capturing(captured)

    with mock.patch("backend.providers.httpx.AsyncClient", return_value=fake_client), \
         mock.patch.object(config, "NVIDIA_API_KEY", "nvapi-test"), \
         mock.patch.object(config, "OPENAI_API_KEY", "sk-test"):
        result = asyncio.run(query_model(model, [{"role": "user", "content": "q"}]))

    return result, captured


def test_query_council_model_calls_nvidia():
    result, captured = _run_query("mistralai/mistral-medium-3.5-128b")
    assert result == {"content": "hi", "reasoning_details": None}
    assert captured["url"] == "https://integrate.api.nvidia.com/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer nvapi-test"
    assert captured["json"]["model"] == "mistralai/mistral-medium-3.5-128b"


def test_missing_nvidia_key_returns_none():
    with mock.patch.object(config, "NVIDIA_API_KEY", None):
        result = asyncio.run(
            query_model("z-ai/glm-5.1", [{"role": "user", "content": "q"}])
        )
    assert result is None


# ── Manual chairman packet ────────────────────────────────────────────────────

SAMPLE_STAGE1 = [
    {"model": "nvidia/nemotron-3-ultra-550b-a55b", "response": "Answer A content."},
    {"model": "deepseek-ai/deepseek-v4-pro",       "response": "Answer B content."},
]

SAMPLE_LABEL_TO_MODEL = {
    "Response A": "nvidia/nemotron-3-ultra-550b-a55b",
    "Response B": "deepseek-ai/deepseek-v4-pro",
}

SAMPLE_STAGE2 = [
    {
        "model": "moonshotai/kimi-k2.6",
        "ranking": "Response A is strong.\n\nFINAL RANKING:\n1. Response A\n2. Response B",
        "parsed_ranking": ["Response A", "Response B"],
    },
    {
        "model": "z-ai/glm-5.1",
        "ranking": "Both good.\n\nFINAL RANKING:\n1. Response B\n2. Response A",
        "parsed_ranking": ["Response B", "Response A"],
    },
]

SAMPLE_AGGREGATE = [
    {"model": "nvidia/nemotron-3-ultra-550b-a55b", "average_rank": 1.5, "rankings_count": 2},
    {"model": "deepseek-ai/deepseek-v4-pro",       "average_rank": 1.5, "rankings_count": 2},
]


def test_build_packet_contains_key_sections():
    packet = build_packet(
        user_query="What is the speed of light?",
        stage1_results=SAMPLE_STAGE1,
        stage2_results=SAMPLE_STAGE2,
        label_to_model=SAMPLE_LABEL_TO_MODEL,
        aggregate_rankings=SAMPLE_AGGREGATE,
    )
    assert "# LLM Council — Chairman Packet" in packet
    assert "What is the speed of light?" in packet
    assert "Stage 1" in packet
    assert "Stage 2" in packet
    assert "Aggregate Rankings" in packet
    assert "Disagreement Summary" in packet
    assert "chairman" in packet.lower()


def test_build_packet_deanonymizes_model_names():
    packet = build_packet(
        user_query="Test?",
        stage1_results=SAMPLE_STAGE1,
        stage2_results=SAMPLE_STAGE2,
        label_to_model=SAMPLE_LABEL_TO_MODEL,
    )
    # Should show real short names in peer reviews
    assert "nemotron-3-ultra-550b-a55b" in packet
    assert "deepseek-v4-pro" in packet


def test_build_packet_disagreement_detects_split():
    packet = build_packet(
        user_query="Split?",
        stage1_results=SAMPLE_STAGE1,
        stage2_results=SAMPLE_STAGE2,
        label_to_model=SAMPLE_LABEL_TO_MODEL,
    )
    # Two reviewers picked different top responses — should NOT say "Full consensus"
    assert "Full consensus" not in packet


def test_save_packet_writes_file():
    content = "# Test packet\n\nHello."
    with tempfile.TemporaryDirectory() as tmp:
        path = save_packet(content, packet_dir=tmp)
        assert path.exists()
        assert path.read_text(encoding="utf-8") == content
        assert path.name.startswith("chairman_packet_")
        assert path.suffix == ".md"


def test_build_and_save_packet_roundtrip():
    with tempfile.TemporaryDirectory() as tmp:
        content, path = build_and_save_packet(
            user_query="Round-trip test?",
            stage1_results=SAMPLE_STAGE1,
            stage2_results=SAMPLE_STAGE2,
            label_to_model=SAMPLE_LABEL_TO_MODEL,
            aggregate_rankings=SAMPLE_AGGREGATE,
            packet_dir=tmp,
        )
        assert path.exists()
        assert path.read_text(encoding="utf-8") == content


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    failed = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {t.__name__}: {e}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    raise SystemExit(1 if failed else 0)
