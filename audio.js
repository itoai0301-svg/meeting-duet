// Run before Meet initializes WebRTC. Never request hardware media.
(() => {
  if (location.origin !== "https://meet.google.com" || window !== top) return;
  const ctx = new AudioContext({sampleRate: 16000});
  const mic = ctx.createMediaStreamDestination();
  const canvas = document.createElement("canvas");
  canvas.getContext("2d").fillRect(0, 0, canvas.width, canvas.height);
  const camera = canvas.captureStream(1);
  const media = navigator.mediaDevices;
  media.getUserMedia = async ({audio, video}) => new MediaStream([
    ...(audio ? [mic.stream.getAudioTracks()[0].clone()] : []),
    ...(video ? [camera.getVideoTracks()[0].clone()] : [])
  ]);

  const mix = ctx.createGain();
  const capture = ctx.createScriptProcessor(1024, 1, 1);
  mix.connect(capture).connect(ctx.destination);
  let active = false;
  capture.onaudioprocess = ({inputBuffer}) => {
    if (!active) return;
    const samples = Int16Array.from(inputBuffer.getChannelData(0),
      x => Math.max(-32768, Math.min(32767, x * 32767)));
    window.sendPCM(btoa(String.fromCharCode(...new Uint8Array(samples.buffer))));
  };
  window.RTCPeerConnection = class extends RTCPeerConnection {
    constructor(...args) {
      super(...args);
      this.addEventListener("track", ({track}) => {
        if (track.kind !== "audio") return;
        const source = ctx.createMediaStreamSource(new MediaStream([track]));
        source.connect(mix);
        track.addEventListener("ended", () => source.disconnect());
      });
    }
  };

  let next = 0;
  const pending = new Set();
  window.duet = {
    async start() { await ctx.resume(); active = true; },
    stop() {
      for (const node of pending) node.stop();
      pending.clear();
      next = 0;
    },
    play(data) {
      const pcm = new Int16Array(Uint8Array.from(atob(data), c => c.charCodeAt(0)).buffer);
      const buffer = ctx.createBuffer(1, pcm.length, 24000);
      buffer.copyToChannel(Float32Array.from(pcm, x => x / 32768), 0);
      const node = ctx.createBufferSource();
      node.buffer = buffer;
      node.connect(mic);
      pending.add(node);
      node.onended = () => pending.delete(node);
      next = Math.max(next, ctx.currentTime);
      node.start(next);
      next += buffer.duration;
    }
  };
})();
