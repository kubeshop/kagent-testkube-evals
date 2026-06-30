# kagent ✕ Testkube AI evaluations

Sample [Testkube](https://testkube.io) TestWorkflows that evaluate
[kagent](https://github.com/kagent-dev/kagent) agents over the
**A2A protocol** and publish quality metrics to **Testkube Insights**.

Two evaluation frameworks are included, both targeting the built-in
`k8s-agent`:

| Framework | What it does | Metrics |
| --- | --- | --- |
| [promptfoo](https://www.promptfoo.dev) | Sends a suite of K8s questions to the agent and grades each answer with an LLM rubric (`gpt-4o-mini`). | pass rate, successes/failures, tokens, duration |
| [DeepEval](https://www.deepeval.com) | Sends the same questions, then scores answers with **Answer Relevancy** + **GEval Correctness** (LLM-as-judge, `gpt-4o-mini`). | per-metric mean score, pass/fail counts |

Both pipe their framework output through
[`testkube-ai-metrics-parser`](https://github.com/kubeshop/testkube-ai-metrics-parser),
which converts it to InfluxDB line protocol so Testkube ingests it as
custom metrics and charts the trend over time.

```
question suite ─▶ kagent agent (A2A) ─▶ answer ─▶ judge (gpt-4o-mini)
                                                      │
                                                      ▼
                              framework results ─▶ testkube-ai-metrics-parser ─▶ Insights
```

## Repository layout

```
promptfoo/promptfooconfig.yaml          # promptfoo suite + A2A HTTP provider
deepeval/test_kagent.py                  # DeepEval suite calling the agent
testkube/kagent-promptfoo-k8s-agent.yaml # TestWorkflow (pulls promptfoo/ via git)
testkube/kagent-deepeval-k8s-agent.yaml  # TestWorkflow (pulls deepeval/ via git)
```

The TestWorkflows fetch the config straight from this repo (sparse git
checkout), so editing a question here is enough to change what the next run
evaluates — no workflow edits required.

## How the agent is reached

The agent is invoked in-cluster via the kagent controller's A2A endpoint:

```
http://kagent-controller.<ns>.svc.cluster.local:8083/api/a2a/<namespace>/<agent>/
```

A single JSON-RPC `message/send` call carries the question; the answer is
read from `result.artifacts[0].parts[0].text`.

## Prerequisites

- A Kubernetes cluster running **kagent** with the `k8s-agent` reachable at
  the URL above (adjust the namespace/agent slug if yours differs).
- **Testkube** connected to that cluster, with an `OPENAI_API_KEY`
  [credential](https://docs.testkube.io) configured (used by the LLM judges).

## Running

```bash
# Register the workflows
kubectl testkube create -f testkube/kagent-promptfoo-k8s-agent.yaml
kubectl testkube create -f testkube/kagent-deepeval-k8s-agent.yaml

# Run them
kubectl testkube run tw kagent-promptfoo-k8s-agent -f
kubectl testkube run tw kagent-deepeval-k8s-agent -f
```

Results (`results.json` / `test_run_*.json`) and the generated `.lp`
metrics are saved as execution artifacts, and the metrics appear under the
execution's **Insights** tab.

## Customizing

- **Questions / rubrics** — edit `promptfoo/promptfooconfig.yaml` or the
  `CASES` list in `deepeval/test_kagent.py`.
- **Target a different agent** — the DeepEval workflow takes an `agent`
  config parameter (`kubectl testkube run tw kagent-deepeval-k8s-agent
  --config agent=helm-agent`); for promptfoo, change the agent slug in the
  provider URL inside `promptfooconfig.yaml`.
- **Judge model** — change `gpt-4o-mini` in the promptfoo `defaultTest`
  provider and the `JUDGE_MODEL` env in the DeepEval workflow.
