# Running an agent harness on jaki

**Status: current (2026-12-05).** One harness, Pi 1.0.2, runs on jaki on the reference machine,
with the settings below; the concurrency figures are from 2026-12-05. No other harness has been tried. The limits, overrides and errors any
client meets are in [`clients.md`](clients.md); read that first.

## What any harness needs

| setting | value |
|---|---|
| provider type | OpenAI-compatible chat completions |
| base URL | `http://<your address>:9090/v1`, the address jaki was installed with; on the machine itself too, because `127.0.0.1` answers nothing |
| API key | any non-empty string |
| model | `qnext` |
| context window | 131,072 tokens |
| reasoning | yes, returned as `reasoning_content`; send `reasoning_effort` `low` or nothing, since `low` is the evaluated setting and the server's default |
| output tokens per turn | at least 4,000, or a tool call can be lost inside the reasoning |
| agents at once | 2; a third waits for one of them to finish |

The small model, `qwen3.5-4b`, can take mechanical sub-tasks, with a 16,384-token window. It
does not reason and its tool use has never been measured, so do not run an agent on it.

A harness that speaks only Anthropic's Messages API, such as Claude Code, cannot use jaki, which
serves no `/v1/messages`.

## Pi

`./jaki client-config pi <address>` prints both files below from `engine/models.toml`, so the
model ids and context windows always match what is served. The provider, in
`~/.pi/agent/models.json`:

```json
{
  "providers": {
    "jaki": {
      "baseUrl": "http://<your address>:9090/v1",
      "api": "openai-completions",
      "apiKey": "none",
      "models": [
        { "id": "qnext", "contextWindow": 131072, "reasoning": true },
        { "id": "qwen3.5-4b", "contextWindow": 16384 }
      ]
    }
  }
}
```

The defaults, thinking level and compaction, in `~/.pi/agent/settings.json`:

```json
{
  "defaultProvider": "jaki",
  "defaultModel": "qnext",
  "defaultThinkingLevel": "low",
  "compaction": {
    "reserveTokens": 16384,
    "keepRecentTokens": 20000,
    "modelOverrides": {
      "jaki/qwen3.5-4b": { "reserveTokens": 3072, "keepRecentTokens": 6000 }
    }
  }
}
```

**Set the thinking level.** For a model marked `reasoning: true`, Pi sends `reasoning_effort` on
every request, `medium` unless told otherwise, and that overrides the server's `low`.
`defaultThinkingLevel` or `--thinking low` makes Pi send `low`. Pi asks for 16,384 output tokens
per turn, which is enough for any tool call.

A run without `--model` uses `defaultProvider` and `defaultModel`; so does Pi started by an
editor over ACP.

**Compaction.** Pi compacts the conversation when it reaches the context window minus
`reserveTokens`, and gives the summary it writes 80 % of the reserve, reasoning included. On
`qnext` the reserve is Pi's default, 16,384: compaction starts near 115k tokens and the summary
gets about 13k. A smaller reserve starves the summary; at 3,072 it got 2,457 tokens, ran out,
and Pi kept no summary, so the next request overflowed the window and ended the run. The small
model needs its own reserve under `modelOverrides`, keyed by provider and model id: 16,384 is
its whole window, so Pi would compact after every turn.

jaki reads earlier turns from cache whether or not the harness sends their reasoning back.

A run without a terminal:

```bash
pi --model jaki/qnext -p "<your question>" < /dev/null
```

Without `< /dev/null`, Pi waits on the open standard input and the run never finishes.

**Sub-agents.** With the `pi-subagents` package, set `globalConcurrencyLimit` to 2 in
`~/.pi/agent/extensions/subagent/config.json`, so no more agents run than jaki answers at once.
After the first child, children that share a system prompt read it from cache, so give parallel
children the same system prompt and put what differs in the task.

## Concurrency and delegation

- **Run at most two agents at once.** The engine reads one prompt at a time, and two answering
  at once share its speed. In a measured run, two children sharing a system prompt finished in
  29.9 s in parallel against 29.1 s one after another, and four in 54.5 s against 54.1 s, so
  running them at once gains nothing.
- **Send mechanical work to the small model by name.** Nothing picks a model for you. A sub-task
  that needs no reasoning names `qwen3.5-4b`, which reads about a quarter faster than `qnext`,
  writes at about the same speed, and leaves `qnext`'s two places free.
