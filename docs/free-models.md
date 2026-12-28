# /free-models

Free OpenRouter models are often saturated, down, or excluded by your privacy settings. `/free-models` tests them and lets you switch to one that answers **now**.

## Use

- `/free-models`: test up to 8 free models, then choose one.
- `/free-models qwen`: only models whose id contains `qwen`.

It needs an OpenRouter key (`/login` or `OPENROUTER_API_KEY`). The choice applies to the current session; to change the default, set it in `/model`.

## How it works

1. It asks OpenRouter for the model list with your key. According to OpenRouter's settings page, that list only holds models the key may use.
2. It keeps free models that can call tools and that your version of Pi knows.
3. It sends each one a very small request ("Say OK"), following the `data_collection` choice of your `models.json`, `"deny"` when there is none; none is sent when Pi rejects that file. No file or conversation is sent.

## Limits

- **Each test counts** towards OpenRouter's free limit (20 a minute; 50 a day, or 1,000 once 10 credits have been bought). One run uses up to 8.
- "yes" means it answered one small request. It can still be saturated on the next one, and says nothing about its quality.
- **With the default `"deny"`, most free models do not answer.** To use them, [allow collection](openrouter-privacy.md#allow-collection-to-use-free-models).
- With free models that train on inputs, what you then send in the session may be kept ([openrouter-privacy.md](openrouter-privacy.md)).
- `pi -p "/free-models"` prints the results and changes nothing.

## Tests

`tests/ts/free-models.test.ts` and `tests/integration/free_models.py` (real Pi, fake OpenRouter). **Never run against the real OpenRouter.**
