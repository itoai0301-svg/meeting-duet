import asyncio
import base64
import json

from google import genai
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve

from gemini_live import check


def test_live_sdk(monkeypatch):
    monkeypatch.setenv("GEMINI_MODEL", "gemini-local-test")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")

    async def server(socket):
        assert socket.request.headers["x-goog-api-key"] == "test-only"
        setup = json.loads(await socket.recv())["setup"]
        assert setup["generationConfig"]["responseModalities"] == ["AUDIO"]
        assert setup["model"] == "models/gemini-local-test"
        await socket.send('{"setupComplete":{}}')
        assert json.loads(await socket.recv())["realtime_input"]["text"]
        audio = {"mimeType": "audio/pcm;rate=24000",
                 "data": base64.b64encode(b"\x00\x10" * 3000).decode()}
        await socket.send(json.dumps({"serverContent": {"modelTurn": {
            "parts": [{"inlineData": audio}]}, "turnComplete": True}}))

    async def run():
        async with serve(server, "127.0.0.1", 0) as service:
            port = service.sockets[0].getsockname()[1]
            def local_connect(uri, additional_headers, **kwargs):
                assert "BidiGenerateContent" in uri
                return connect(f"ws://127.0.0.1:{port}", additional_headers=additional_headers)

            monkeypatch.setattr("google.genai.live.ws_connect", local_connect)
            async with genai.Client(api_key="test-only").aio as client:
                assert await check(client) == 3000

    asyncio.run(run())


def test_model_selection(monkeypatch):
    from types import SimpleNamespace
    from gemini_live import select_model

    async def models():
        yield genai.types.Model(name="models/text", supported_actions=["generateContent"])
        yield genai.types.Model(name="models/gemini-voice", supported_actions=["bidiGenerateContent"])

    async def list_models():
        return models()

    client = SimpleNamespace(models=SimpleNamespace(list=list_models))
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    assert asyncio.run(select_model(client)) == "models/gemini-voice"
    monkeypatch.setenv("GEMINI_MODEL", "custom-live")
    assert asyncio.run(select_model(None)) == "custom-live"
