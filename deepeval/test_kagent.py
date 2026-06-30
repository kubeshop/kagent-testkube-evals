"""DeepEval suite that evaluates a kagent agent over the A2A protocol.

Each case sends a question to the agent (JSON-RPC 2.0 ``message/send``),
captures the answer as ``actual_output``, and scores it with two
LLM-as-judge metrics: answer relevancy and a GEval correctness check
against a reference answer. ``deepeval test run`` writes a
``test_run_*.json`` export which ``testkube-ai-metrics-parser`` turns into
metrics for Testkube Insights.

Environment:
  KAGENT_URL        base URL of the kagent controller (no trailing path)
  AGENT             agent slug (default: k8s-agent)
  AGENT_NAMESPACE   kagent namespace (default: default)
  JUDGE_MODEL       OpenAI model used by the judges (default: gpt-4o-mini)
  OPENAI_API_KEY    required by the judge metrics
"""

import json, os, urllib.request
import pytest
from deepeval import assert_test
from deepeval.metrics import AnswerRelevancyMetric, GEval
from deepeval.test_case import LLMTestCase, LLMTestCaseParams

KAGENT_URL = os.environ["KAGENT_URL"].rstrip("/")
NS = os.environ.get("AGENT_NAMESPACE", "default")
AGENT = os.environ.get("AGENT", "k8s-agent")
JUDGE = os.environ.get("JUDGE_MODEL", "gpt-4o-mini")


def ask(prompt: str) -> str:
    url = f"{KAGENT_URL}/api/a2a/{NS}/{AGENT}/"
    payload = json.dumps({
        "jsonrpc": "2.0",
        "method": "message/send",
        "id": "1",
        "params": {
            "message": {
                "kind": "message",
                "role": "user",
                "messageId": "deepeval",
                "parts": [{"kind": "text", "text": prompt}],
            }
        },
    }).encode()
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read())
    return data["result"]["artifacts"][0]["parts"][0]["text"]


CASES = [
    ("Which kubectl command lists pods in all namespaces?",
     "kubectl get pods --all-namespaces (equivalently kubectl get pods -A)"),
    ("What does a CrashLoopBackOff pod status indicate?",
     "The container starts, crashes, and Kubernetes keeps restarting it with an increasing back-off delay."),
    ("How do you scale a deployment named web to 3 replicas with kubectl?",
     "kubectl scale deployment web --replicas=3"),
    ("What is the purpose of a readiness probe?",
     "It tells Kubernetes when a container is ready to receive traffic; while it fails the pod is removed from Service endpoints."),
    ("Which Kubernetes resource exposes a set of pods as a stable network endpoint?",
     "A Service."),
]

correctness = GEval(
    name="Correctness",
    criteria="Decide if the actual output is factually correct and answers the question, using the expected answer as reference.",
    evaluation_params=[LLMTestCaseParams.INPUT, LLMTestCaseParams.ACTUAL_OUTPUT, LLMTestCaseParams.EXPECTED_OUTPUT],
    model=JUDGE,
    threshold=0.5,
)


@pytest.mark.parametrize("question,expected", CASES)
def test_k8s_agent(question, expected):
    answer = ask(question)
    tc = LLMTestCase(input=question, actual_output=answer, expected_output=expected)
    assert_test(tc, [AnswerRelevancyMetric(model=JUDGE, threshold=0.5), correctness])
