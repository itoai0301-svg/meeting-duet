import asyncio
import math
import struct

from fastapi.testclient import TestClient

import app


data = dict(name="Ito", instructions="Ask about timing", consent=True,
            meeting_url="https://meet.google.com/abc-defg-hij")


def test_controls(monkeypatch):
    monkeypatch.setenv("DUET_TOKEN", "test")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with TestClient(app.app) as client:
        assert client.get("/status").status_code == 401
        client.headers["Authorization"] = "Bearer test"
        assert client.post("/join", json=data).status_code == 503
        for change in [dict(consent=False), dict(meeting_url="https://example.org")]:
            assert client.post("/join", json=data | change).status_code == 422
        assert client.post("/mute?enabled=true").json()["muted"]
        assert not client.post("/mute?enabled=false").json()["muted"]


class FakeLive:
    heard = False

    async def send_realtime_input(self, audio=None, text=None):
        if audio and max(struct.unpack("<1024h", audio.data)) > 500:
            self.heard = True

    async def receive(self):
        tone = struct.pack("<24000h", *(int(10000*math.sin(i/10)) for i in range(24000)))
        yield app.types.LiveServerMessage(server_content=dict(
            input_transcription=dict(text="Hello"),
            model_turn=dict(parts=[dict(inline_data=dict(data=tone, mime_type="audio/pcm"))])))
        await asyncio.sleep(10)


async def loopback():
    async with app.async_playwright() as driver:
        browser = await app.launch(driver)
        tab = await browser.new_page()
        await tab.route("**/*", lambda route: route.fulfill(content_type="text/html", body="""
            <input placeholder="Your name">
            <button onclick="document.querySelector('#end').hidden=false">Ask to join</button>
            <button hidden id="end" aria-label="Leave call"></button>"""))
        queue = asyncio.Queue()
        await tab.expose_function("sendPCM", lambda s: queue.put_nowait(app.base64.b64decode(s)))
        await tab.add_init_script(path="audio.js")
        hangup = await app.admit(tab, app.Meeting(**data))
        assert await tab.locator("input").input_value() == "Ito (AI assistant)"
        await tab.evaluate("""async () => {
          const stream = await navigator.mediaDevices.getUserMedia({audio:true});
          window.pc = new RTCPeerConnection();
          const event = new Event('track');
          event.track = stream.getAudioTracks()[0];
          pc.dispatchEvent(event);
        }""")
        live = FakeLive()
        job = asyncio.create_task(app.converse(tab, live, queue, hangup))
        for _ in range(40):
            if live.heard or job.done():
                break
            await asyncio.sleep(.1)
        await tab.evaluate("document.querySelector('#end').remove()")
        await asyncio.wait_for(job, 3)
        assert live.heard
        assert app.state["transcript"][-1]["text"] == "Hello"
        await browser.close()


def test_loopback():
    asyncio.run(loopback())
