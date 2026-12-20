# Meeting Duet

Single-user Google Meet guest bot prototype. Playwright opens an isolated Chromium session. Web Audio mixes remote WebRTC tracks into 16 kHz mono PCM for Gemini Live and routes 24 kHz replies into a synthetic microphone. No physical microphone or camera is needed.

## Run locally

Use Python 3.12 on Linux. From this repository:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install --with-deps chromium
# Alternatively export CHROMIUM_PATH=/usr/bin/chromium for installed Chromium.
export DUET_TOKEN="$(openssl rand -hex 32)"
read -rsp 'Gemini API key: ' GEMINI_API_KEY
export GEMINI_API_KEY
python gemini_live.py
uvicorn app:app --host 127.0.0.1 --port 8000 &
```

The voice check sends a short text prompt to Google and requires a PCM audio reply within 30 seconds of starting the connection. It does not join Meet. Gemini usage may incur charges. The app selects the first Gemini model advertising bidiGenerateContent. Set GEMINI_MODEL to an available native audio model to override discovery or if model listing is unavailable.

Alternatively, with DUET_TOKEN and GEMINI_API_KEY exported, run:

```bash
docker build -t meeting-duet .
docker run --rm --init --shm-size=1g -p 127.0.0.1:8000:8000 \
  -e DUET_TOKEN -e GEMINI_MODEL -e GEMINI_API_KEY meeting-duet
```

## Private test call

Use only permitted meetings. Get everyone’s consent for AI participation, sending audio to Google and transcription **before** joining. Keep the API private. In the same shell replace the example URL with a guest-enabled Meet link. Have a host ready to admit the labeled AI participant.

```bash
api() { curl -sS -H "Authorization: Bearer $DUET_TOKEN" "http://127.0.0.1:8000/$1" "${@:2}"; }
api join --json '{
  "meeting_url":"https://meet.google.com/abc-defg-hij",
  "name":"Ito",
  "instructions":"Ask about the project timeline. Refer pricing to Ito.",
  "consent":true
}'
api status
api 'mute?enabled=true' -X POST
api 'mute?enabled=false' -X POST
api leave -X POST
```

Join returns 202. Poll status for joining, waiting, live, ended or failed. Verify the introduction is audible, ask a question and check both sides of the transcript. Mute stops outgoing audio only. Leave closes Chromium. Transcript fragments are held in memory until the next join or process restart. Agent fragments may include muted or interrupted speech.

## Limits and tests

One worker, one meeting. No sign-in, admission bypass, speaker identification, session renewal or persistent storage. English Meet controls and WebRTC hooks can change. A removed leave button or Live disconnect ends the session. Monitor calls and leave manually when done. Prompt instructions cannot guarantee confidentiality or enforce business limits. Avoid sensitive briefings and binding decisions.

Run `pip install pytest httpx` then `pytest -q` with Chromium installed. Tests use a simulated Meet page, synthetic track event and fake Gemini session with real browser audio processing. They do not validate live provider access.

## Dashboard and Cloudflare

Open the running server's root path, or download public/index.html and open it directly for a scripted browser-only demo. Demo uses your display name and a fixed script, ignores briefing text, and uses browser speech synthesis when available.

The Cloudflare deployment serves the dashboard as a static asset and runs FastAPI and Chromium in one Cloudflare Container behind a Worker. Requires a Workers Paid account with Containers, Docker, and Node 22+.

```bash
npm ci
npx wrangler login
npm run deploy
npx wrangler secret put DUET_TOKEN
npx wrangler secret put GEMINI_API_KEY
# Optional override: npx wrangler secret put GEMINI_MODEL
```

Use a unique random token, for example from `openssl rand -hex 32`. Enter only that token in the Google Meet tab. The other values stay server-side. Use the URL printed by Wrangler. End calls explicitly. Keep the dashboard open for polling, since the container sleeps after 15 minutes without requests and loses in-memory state. Anyone with the token can access the active session and transcript. Cloudflare and Gemini charges may apply. Live Meet admission and WebRTC connectivity from Containers require a real test.

## Offline WebRTC check

After building the current image with `docker build -t meeting-duet .`, run
`sh check_rtc.sh`. The script creates a temporary internal Docker network
with no external route. Chromium needs a network interface to gather ICE
candidates. The test connects two local peers, plays a synthetic tone through
the virtual microphone and checks received packets, audio energy and the
captured PCM signal. The page is intercepted locally. No account, Gemini
key or real meeting is used.
