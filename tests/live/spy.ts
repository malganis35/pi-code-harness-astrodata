/** Test-only: print what is sent to OpenRouter (URL, model, routing, status). Never headers. */
export default function () {
  const real = globalThis.fetch;
  globalThis.fetch = async (input, init) => {
    const url = String(input instanceof Request ? input.url : input);
    const response = await real(input, init);
    if (url.includes("openrouter.ai") && typeof init?.body === "string") {
      const body = JSON.parse(init.body) as { model?: string; provider?: unknown };
      process.stderr.write(
        `SENT ${url} model=${body.model} provider=${JSON.stringify(body.provider)} status=${response.status}\n`,
      );
    }
    return response;
  };
}
