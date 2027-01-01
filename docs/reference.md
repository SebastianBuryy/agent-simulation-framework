# Reference

The command line and the provider settings. To get started, see the [README](../README.md).

## Command line

Put `uv run` in front of each command, as in the README.

| Command | Purpose |
| --- | --- |
| `convosim run [SCENARIO_PATH]` | Simulate every strategy of a scenario and print the odds report. |
| `convosim new DESCRIPTION` | Draft a scenario from a description, for you to edit and run. Add `--ask` to answer a few questions first, which makes it far more specific. |
| `convosim templates list` | List the bundled scenario templates. |
| `convosim templates show ID` | Print a template as YAML, ready to copy and edit. |
| `convosim providers list` | List the configured providers. |
| `convosim providers check [NAME]` | Send one tiny completion to confirm a provider is reachable. |

Options for `convosim run`:

| Option | Description |
| --- | --- |
| `--template ID` | Bundled template to run. Omit it when you pass a scenario file. |
| `--runs N` | Conversations to simulate per strategy. Default 10, at most 100. |
| `--provider NAME` | Provider to use. Default `ollama`. |
| `--model NAME` | Override the provider's model. |
| `--judge-model NAME` | Model used to judge finished conversations. |
| `--param key=value` | Override a scenario parameter. Repeatable. |
| `--seed N` | Base seed for reproducible runs. Default 0. |
| `--max-cost USD` | Stop making calls after this estimated cost. Needs token prices for the provider. |
| `--out PATH` | Write the report and every run as JSON. |
| `--config PATH` | Provider config file (TOML). |

`convosim run` exits with 0 on success, 1 when no run could be scored (the report still prints, with the most common error per strategy), 2 for invalid input or an unreachable provider, and 130 when you stop it with Ctrl+C (what finished is still reported and saved). The usage line shows an estimated cost when the provider has token prices, `free (local)` for unpriced local providers and `cost unknown` for unpriced hosted ones.

### Your own scenario file

To write a scenario by hand, save a template, edit it, and pass the file to `convosim run`:

```sh
# bash
uv run convosim templates show salary_negotiation > my_scenario.yaml
```

```powershell
# PowerShell, where > may save a file that convosim cannot read
uv run convosim templates show salary_negotiation | Out-File -Encoding utf8 my_scenario.yaml
```

## Provider configuration

Built-in providers are `ollama`, `groq`, `openrouter` and `fake`. Every real provider is an OpenAI-compatible endpoint. To change a built-in or add your own, create a `convosim.toml` in the working directory, or point to one with `--config` or the `CONVOSIM_CONFIG` environment variable. Each `[providers.<name>]` table is merged over the built-in of the same name.

```toml
[providers.ollama]
model = "llama3.1:8b"

[providers.together]
kind = "hosted"
base_url = "https://api.together.xyz/v1"
model = "meta-llama/Llama-3.1-8B-Instruct-Turbo"
api_key_env = "TOGETHER_API_KEY"
max_concurrency = 8
input_usd_per_mtok = 0.18
output_usd_per_mtok = 0.18
```

The price fields feed the estimated cost shown after a run and the `--max-cost` cap, which is refused for a provider without prices. They default to zero.

`structured_output` controls how the judge asks for JSON. The default, `json_schema`, sends the full schema to the server. Servers that ignore or reject it can use `json_object`, which requests plain JSON mode and describes the shape in the system message instead. Groq defaults to `json_object`, OpenRouter and Ollama to `json_schema`.

`reasoning_effort` (`none`, `low`, `medium` or `high`) is passed to the server when set. The built-in Ollama and OpenRouter providers use `none`, because reasoning models otherwise spend most of their time on hidden reasoning that never reaches the conversation. Leave it unset for servers that reject the field.

`max_output_tokens` is the longest answer to ask for. Hosted servers set credit aside for it, so without a limit a small balance runs out as soon as several requests are open. Groq and OpenRouter use 6000, which leaves room for hidden reasoning. Ollama has no limit.
