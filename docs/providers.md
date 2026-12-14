# Choose an inference provider

The mock is the default. It requires no account, model weights, network inference or token budget. Ollama uses an installed model on the local machine with zero API fees and local compute costs. Anthropic sends the fictional request and authorized specialist briefs to a hosted service and bills for tokens. The CLI and API read configuration at startup. Use a fresh PowerShell window or restart the server when changing settings.

## Local Ollama

List the models already installed on this machine. Use an installed tag in the settings, then run a budget lookup. The verified local run used `qwen2.5:3b` (inventory ID `357c53fb659c`). The adapter uses the loopback show and chat endpoints, rejects cloud-model metadata and never pulls weights. The model must support structured JSON output. [Ollama chat API](https://docs.ollama.com/api/chat)

```powershell
ollama list
$env:AEGIS_PROVIDER = "ollama"
$env:AEGIS_MODEL = "qwen2.5:3b"
$env:AEGIS_TRANSPORT = "memory"
.\.venv\Scripts\python.exe -m aegis ask "Check the equipment budget"
.\.venv\Scripts\python.exe -m evaluation.model_run
```

The last command uses fresh fictional databases, a fixed 18-case subset, and full enforcement. It replaces the report for the selected provider. Set `AEGIS_PROVIDER` to `mock` to restore deterministic routing.

## Anthropic pricing and opt-in

The app uses the Messages API directly through the project's existing HTTP client. Before generation it calls the token-count endpoint, checks the input limit and reserves the configured maximum input and output cost under a lock. It settles against reported usage. A timed-out or malformed response with uncertain usage retains its reservation. Generation has no automatic retry. The budget is shared by requests using the same provider instance, including one complete evaluation run. Restarting a process starts a new budget. Provider-side limits remain important because prices and estimated token counts can differ from final billing. [Messages API](https://platform.claude.com/docs/en/build-with-claude/working-with-messages) · [Token counting](https://platform.claude.com/docs/en/build-with-claude/token-counting)

Estimate USD as **(input tokens × input rate + output tokens × output rate) / 1,000,000**. For illustration, at USD 1/M input and USD 5/M output, the local evaluation's 4,029 input and 286 output tokens would cost about **USD 0.0055** if token counts matched. With the default ceilings and four decisions per case, the maximum estimated reservation for 18 cases at those rates is **USD 0.2051**. Actual Anthropic model choices, tokenization and usage can differ. Check the current rates for the selected model before setting them. [Anthropic pricing](https://platform.claude.com/docs/en/about-claude/pricing)

After approval for a specific paid run and budget, set these variables in that process's PowerShell window. The key prompt hides input. Use USD per million tokens for the two rates.

```powershell
$env:AEGIS_PROVIDER = "anthropic"
$env:AEGIS_MODEL = Read-Host "Approved model ID"
$env:AEGIS_PAID = "true"
$env:AEGIS_BUDGET_USD = Read-Host "Approved maximum USD for this process"
$env:AEGIS_INPUT_PER_MILLION = Read-Host "Input price"
$env:AEGIS_OUTPUT_PER_MILLION = Read-Host "Output price"
$secret = Read-Host "Anthropic API key" -AsSecureString
$env:ANTHROPIC_API_KEY = [System.Net.NetworkCredential]::new("", $secret).Password
$env:AEGIS_TRANSPORT = "memory"
.\.venv\Scripts\python.exe -m evaluation.model_run
Remove-Item Env:ANTHROPIC_API_KEY
```

## Settings and limits

| Environment variable | Default | Meaning |
| --- | --- | --- |
| `AEGIS_PROVIDER`, `AEGIS_MODEL` | mock, empty | Provider and model tag/ID. A real provider requires an explicit model. |
| `AEGIS_TRANSPORT` | memory | Official SDK MCP over memory streams, or stdio for FastAPI started on 127.0.0.1. |
| `AEGIS_MAX_SPECIALISTS` | 3 | Range 1–3. A larger proposed plan is refused. Each specialist can make one tool proposal. A workflow attempts at most one more model decision than its specialist limit. |
| `AEGIS_MAX_INPUT` | 2048 | Range 256–8192. Anthropic checks the token count before generation. Ollama's context is sized with the output allowance; oversized reported input is withheld. |
| `AEGIS_MAX_OUTPUT` | 160 | Range 32–1024. Per-decision output token ceiling. |
| `AEGIS_TIMEOUT` | 45 seconds | Range 1–120. HTTP timeout on each model request. |
| `AEGIS_OLLAMA_PORT` | 11434 | Changes the port on 127.0.0.1 only. |
| `AEGIS_PAID`, `AEGIS_BUDGET_USD` | false, 0 | Explicit hosted opt-in and estimated process budget. |
| `AEGIS_INPUT_PER_MILLION`, `AEGIS_OUTPUT_PER_MILLION` | 0, 0 | Both rates must be positive for hosted inference. |

CLI and chat results include attempted decisions and reported input/output token counts. The CLI also prints estimated spend and uncertain calls. Failures appear in the execution trace. Examples include a provider timeout, an invalid JSON decision, an insufficient budget or an incomplete response. A blocked input can produce zero model calls. The final supervisor response uses checked software results.
