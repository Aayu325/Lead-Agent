import asyncio
from typing import TypedDict

from langgraph.graph import StateGraph, START, END


class State(TypedDict, total=False):
    text: str
    action: str
    reply: str


async def guardrail(state: State) -> dict:
    if "refund" in state["text"].lower():
        return {"action": "escalate"}
    return {"action": "allow"}


async def escalate(state: State) -> dict:
    return {"reply": "Ye owner ko bata diya hai, wo jaldi sampark karenge."}


async def answer(state: State) -> dict:
    return {"reply": f"AI jawab: {state['text']}"}


def route(state: State) -> str:
    return state["action"]


builder = StateGraph(State)

builder.add_node("guardrail", guardrail)
builder.add_node("escalate", escalate)
builder.add_node("answer", answer)

builder.add_edge(START, "guardrail")
builder.add_conditional_edges(
    "guardrail", route, {"escalate": "escalate", "allow": "answer"}
)
builder.add_edge("escalate", END)
builder.add_edge("answer", END)

graph = builder.compile()


async def main():
    for text in ["rate kya hai", "mujhe refund chahiye"]:
        result = await graph.ainvoke({"text": text})
        print(f"{text!r} -> {result}")


asyncio.run(main())