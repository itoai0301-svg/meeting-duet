"""Model selection and voice check shared with the meeting worker."""
import asyncio
import os
from google import genai
from google.genai import types


async def select_model(client):
    configured = os.getenv("GEMINI_MODEL")
    if configured:
        return configured
    async with asyncio.timeout(20):
        async for model in await client.models.list():
            if ("bidiGenerateContent" in (model.supported_actions or [])
                    and model.name and "gemini" in model.name.lower()):
                return model.name
    raise RuntimeError("No Live model advertised. Set GEMINI_MODEL explicitly.")


def audio_config(instructions):
    return types.LiveConnectConfig(
        response_modalities=["AUDIO"], input_audio_transcription={},
        output_audio_transcription={}, system_instruction=instructions)


async def check(client):
    model = await select_model(client)
    config = audio_config("Respond briefly in English.")
    async with asyncio.timeout(30):
        async with client.live.connect(model=model, config=config) as live:
            await live.send_realtime_input(text="Say 'Meeting Duet audio check' once.")
            samples = 0
            async for message in live.receive():
                content = message.server_content
                if not content or not content.model_turn:
                    continue
                for part in content.model_turn.parts or []:
                    blob = part.inline_data
                    if blob and (blob.mime_type or "").startswith("audio/pcm") and blob.data:
                        samples += len(memoryview(blob.data).cast("h"))
                        if samples >= 2400 and any(blob.data):
                            return samples
    raise ValueError("No usable PCM response")


async def main():
    if not os.getenv("GEMINI_API_KEY"):
        raise SystemExit("GEMINI_API_KEY is unavailable")
    try:
        async with genai.Client(api_key=os.environ["GEMINI_API_KEY"]).aio as client:
            count = await check(client)
    except Exception as exc:
        # Provider errors can contain credentials and request details.
        raise SystemExit(f"Live check failed during {type(exc).__name__}") from None
    print(f"Gemini Live returned {count} PCM samples")


if __name__ == "__main__":
    asyncio.run(main())
