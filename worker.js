import { Container, getContainer } from "@cloudflare/containers";

export class Duet extends Container {
  defaultPort = 8000;
  sleepAfter = "15m";
  envVars = {
    DUET_TOKEN: this.env.DUET_TOKEN,
    GEMINI_API_KEY: this.env.GEMINI_API_KEY,
    GEMINI_MODEL: this.env.GEMINI_MODEL,
  };
}

export default {
  async fetch(request, env) {
    if (
      !["/join", "/leave", "/status", "/mute"].includes(
        new URL(request.url).pathname,
      )
    )
      return new Response("Missing route", { status: 404 });
    if (!env.DUET_TOKEN || !env.GEMINI_API_KEY || !env.GEMINI_MODEL)
      return new Response("Missing configuration", { status: 503 });
    if (request.headers.get("Authorization") !== "Bearer " + env.DUET_TOKEN)
      return new Response("Unauthorized", { status: 401 });
    return getContainer(env.BOT, "studio").fetch(request);
  },
};
