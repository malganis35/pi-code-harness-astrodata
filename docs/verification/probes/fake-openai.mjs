// Fake OpenAI-compatible server: replays a scripted list of tool calls, then answers "done".

import fs from "node:fs";
import http from "node:http";

const script = JSON.parse(fs.readFileSync(process.env.FAKE_SCRIPT, "utf8"));
let i = 0;
const send = (res, delta, finish) =>
  res.write(
    `data: ${JSON.stringify({ id: "c" + i, object: "chat.completion.chunk", created: 0, model: "fake", choices: [{ index: 0, delta, finish_reason: finish }] })}\n\n`,
  );
http
  .createServer((req, res) => {
    let body = "";
    req.on("data", (d) => (body += d));
    req.on("end", () => {
      if (!req.url.endsWith("/chat/completions")) {
        res.writeHead(404).end();
        return;
      }
      res.writeHead(200, { "content-type": "text/event-stream" });
      const step = script[i++];
      if (step) {
        send(
          res,
          {
            role: "assistant",
            tool_calls: [
              {
                index: 0,
                id: `call_${i}`,
                type: "function",
                function: { name: step.tool, arguments: JSON.stringify(step.args) },
              },
            ],
          },
          null,
        );
        send(res, {}, "tool_calls");
      } else {
        send(res, { role: "assistant", content: "done" }, null);
        send(res, {}, "stop");
      }
      res.write(
        `data: ${JSON.stringify({ id: "u", object: "chat.completion.chunk", created: 0, model: "fake", choices: [], usage: { prompt_tokens: 1, completion_tokens: 1, total_tokens: 2 } })}\n\n`,
      );
      res.end("data: [DONE]\n\n");
    });
  })
  .listen(Number(process.env.PORT || 18765), "127.0.0.1", () => console.log("ready"));
