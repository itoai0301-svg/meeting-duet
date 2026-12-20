"""Offline transport test. Run inside the Meeting Duet image with stdin."""
import asyncio
import base64
import math
import struct
import app


async def check():
    heard = asyncio.Event()
    def capture(encoded):
        samples = struct.unpack("<1024h", base64.b64decode(encoded))
        if max(samples) > 500:
            heard.set()

    async with app.async_playwright() as driver:
        browser = await app.launch(driver)
        try:
            tab = await browser.new_page(permissions=["microphone", "camera"])
            await tab.route("**/*", lambda route: route.fulfill(
                content_type="text/html", body="<title>Offline RTC test</title>"))
            await tab.expose_function("sendPCM", capture)
            await tab.add_init_script(path="audio.js")
            await tab.goto("https://meet.google.com/")
            await tab.evaluate("""async () => {
              const stream = await navigator.mediaDevices.getUserMedia({audio:true});
              window.pc = new RTCPeerConnection();
              window.peer = new RTCPeerConnection();
              peer.ontrack = e => {
                window.player = new Audio();
                player.srcObject = new MediaStream([e.track]);
                player.play();
              };
              pc.onicecandidate = e => e.candidate && peer.addIceCandidate(e.candidate);
              peer.onicecandidate = e => e.candidate && pc.addIceCandidate(e.candidate);
              pc.addTrack(stream.getAudioTracks()[0],stream);
              await pc.setLocalDescription(await pc.createOffer());
              await peer.setRemoteDescription(pc.localDescription);
              await peer.setLocalDescription(await peer.createAnswer());
              await pc.setRemoteDescription(peer.localDescription);
              await duet.start();
            }""")
            await tab.wait_for_function(
                "[pc,peer].every(p => p.connectionState === 'connected')", timeout=8000)
            await asyncio.sleep(.35)
            assert not heard.is_set(), "Unexpected signal before playback"
            tone = struct.pack("<24000h", *(int(10000*math.sin(i/10)) for i in range(24000)))
            await tab.evaluate("s => duet.play(s)", base64.b64encode(tone).decode())
            await asyncio.wait_for(heard.wait(), 4)
            await asyncio.sleep(.3)
            stats = await tab.evaluate("""async () => {
              const inbound = [...(await peer.getStats()).values()]
                .find(s => s.type === 'inbound-rtp');
              return [inbound.packetsReceived, inbound.totalAudioEnergy];
            }""")
            assert all(x > 0 for x in stats), stats
            print("Connected, received packets and audio energy", stats)
        finally:
            await browser.close()


if __name__ == "__main__":
    asyncio.run(check())
