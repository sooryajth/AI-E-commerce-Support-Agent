"""LangGraph workflow with a dependency-free local execution fallback."""

from backend.agent.nodes import (
    check_stock,
    clarify,
    classify_intent,
    compose_response,
    evaluate_refund_request,
    retrieve_policy,
    track_order,
    unsupported,
)
from backend.agent.prompts import IntentClassifier


class LocalGraph:
    def __init__(self, repository, retriever, classifier):
        self.repository = repository
        self.retriever = retriever
        self.classifier = classifier

    def invoke(self, state: dict) -> dict:
        result = {
            **state,
            **classify_intent(state, self.classifier, self.repository),
        }
        handlers = {
            "track_order": lambda: track_order(result, self.repository),
            "product_availability": lambda: check_stock(result, self.repository),
            "return_policy": lambda: retrieve_policy(result, self.retriever),
            "refund_request": lambda: evaluate_refund_request(
                result, self.repository, self.retriever
            ),
            "clarification": lambda: clarify(
                result, self.repository, self.retriever
            ),
            "unsupported": lambda: unsupported(
                result, self.repository, self.retriever, self.classifier
            ),
        }
        result.update(handlers[result["intent"]]())
        result.update(compose_response(result, self.repository, self.classifier))
        return result


def build_graph(repository, retriever, classifier=None):
    classifier = classifier or IntentClassifier()
    try:
        from langgraph.graph import END, START, StateGraph
        from backend.agent.state import AgentState
    except ImportError:
        return LocalGraph(repository, retriever, classifier)

    workflow = StateGraph(AgentState)
    workflow.add_node(
        "classify_intent",
        lambda state: classify_intent(state, classifier, repository),
    )
    workflow.add_node("track_order", lambda state: track_order(state, repository))
    workflow.add_node("check_stock", lambda state: check_stock(state, repository))
    workflow.add_node("retrieve_policy", lambda state: retrieve_policy(state, retriever))
    workflow.add_node(
        "evaluate_refund",
        lambda state: evaluate_refund_request(state, repository, retriever),
    )
    workflow.add_node(
        "clarify", lambda state: clarify(state, repository, retriever)
    )
    workflow.add_node(
        "unsupported",
        lambda state: unsupported(state, repository, retriever, classifier),
    )
    workflow.add_node(
        "compose_response",
        lambda state: compose_response(state, repository, classifier),
    )
    workflow.add_edge(START, "classify_intent")
    workflow.add_conditional_edges(
        "classify_intent",
        lambda state: state["intent"],
        {
            "track_order": "track_order",
            "product_availability": "check_stock",
            "return_policy": "retrieve_policy",
            "refund_request": "evaluate_refund",
            "clarification": "clarify",
            "unsupported": "unsupported",
        },
    )
    for node in (
        "track_order",
        "check_stock",
        "retrieve_policy",
        "evaluate_refund",
        "clarify",
    ):
        workflow.add_edge(node, "compose_response")
    workflow.add_edge("compose_response", END)
    workflow.add_edge("unsupported", END)
    return workflow.compile()
