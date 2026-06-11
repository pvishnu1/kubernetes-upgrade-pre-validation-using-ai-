# k8s-upgrade-analyzer

AI-powered Kubernetes upgrade feasibility and risk assessment CLI. Feeds your
cluster's kubectl output to GPT-4o and gets back an exhaustive, structured
report covering APIs, CRDs, controllers, webhooks, networking, storage,
security, runtime, and more.

---

## Requirements

- Python 3.10+
- `kubectl` configured with a valid kubeconfig (for live collection)
- An OpenAI API key with access to GPT-4o

---

## Quick start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Add your OpenAI key
#    Edit .env and replace the placeholder:
#    OPENAI_API_KEY=sk-your-openai-api-key-here
nano .env

# 3. Run an analysis (auto-collects kubectl data from current context)
python k8s_analyzer.py analyze -s 1.25 -t 1.28
```

---

## Commands

### `analyze` — Full upgrade risk assessment

```
python k8s_analyzer.py analyze [OPTIONS]

Options:
  -s, --source TEXT          Source Kubernetes version  [required]
  -t, --target TEXT          Target Kubernetes version  [required]
  -d, --cluster-data PATH    Pre-collected kubectl output file (skips live collection)
  -o, --output PATH          Save report to this file (default: auto-named .md)
  --no-save                  Print to stdout only, do not save
  --model TEXT               Override OpenAI model (default: env OPENAI_MODEL or gpt-4o)
```

**Examples:**

```bash
# Auto-collect from live cluster, assess 1.25→1.28
python k8s_analyzer.py analyze -s 1.25 -t 1.28

# Use pre-collected dump
python k8s_analyzer.py analyze -s 1.25 -t 1.28 -d cluster_dump.txt

# Save to a named file
python k8s_analyzer.py analyze -s 1.25 -t 1.28 -o my_report.md

# Use GPT-4o-mini to save cost
python k8s_analyzer.py analyze -s 1.25 -t 1.28 --model gpt-4o-mini

# Print only, don't save
python k8s_analyzer.py analyze -s 1.25 -t 1.28 --no-save
```

---

### `dump` — Collect kubectl output for offline analysis

Useful when you want to inspect or redact the cluster data before sending it to
OpenAI, or when running the CLI on a different machine.

```bash
python k8s_analyzer.py dump -o cluster_dump.txt
```

Then analyze offline:

```bash
python k8s_analyzer.py analyze -s 1.25 -t 1.28 -d cluster_dump.txt
```

---

### `version` — Show configuration

```bash
python k8s_analyzer.py version
```

---

## Configuration (`.env`)

| Variable            | Default   | Description                         |
|---------------------|-----------|-------------------------------------|
| `OPENAI_API_KEY`    | —         | Your OpenAI API key (**required**)  |
| `OPENAI_MODEL`      | `gpt-4o`  | OpenAI model to use                 |
| `OPENAI_MAX_TOKENS` | `8000`    | Max tokens in the response          |
| `OPENAI_TIMEOUT`    | `120`     | API request timeout (seconds)       |

---

## Report structure

The generated Markdown report includes:

1. **Upgrade Simulation** — per-area status: PASS / GOOD / WARNING / HIGH RISK / CRITICAL
2. **Failure Scenario Analysis** — explicit YES/NO answers to 10 failure modes
3. **Risk Matrix** — table across APIs, CRDs, Controllers, Webhooks, Networking, Storage, Security, Runtime, Nodes, Control Plane
4. **Readiness Score** — 0–100
5. **Confidence Score** — based on data completeness
6. **Executive Summary** — decision, critical issues, required actions, upgrade order, post-upgrade validations
7. **Incompatibility Details** — for every finding: what breaks, when, impact, severity, remediation

---

## Workflow for air-gapped or production clusters

```bash
# On the cluster machine (kubectl access required):
python k8s_analyzer.py dump -o cluster_dump.txt
# Review / redact cluster_dump.txt as needed

# On any machine with internet access:
python k8s_analyzer.py analyze -s 1.25 -t 1.28 -d cluster_dump.txt
```

---

## Notes

- Kubernetes supports only **N → N+1 minor version** upgrades. The tool warns
  when the skew exceeds one minor version but still produces the full report.
- Confidence score decreases when kubectl commands fail or return empty output.
- Reports are saved as `k8s_upgrade_<src>_to_<tgt>_<timestamp>.md` by default.
