import os

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from sqlalchemy.orm import Session

from app.database import engine
from services.embedder import embed_texts
from services.retrieval import search


NOTHING_FOUND = "No relevant policy documents found."


# ---------- tools ----------

@tool
def search_policies(query: str) -> str:
    """Search the company's policy documents (vacation, sick leave, benefits, rules).
    Use this for any question about company policies."""
    question_emb = embed_texts([query])[0]
    with Session(engine) as session:
        chunks = search(question_emb, session)

        if not chunks:                      # empty database
            return NOTHING_FOUND

        found = ""
        for chunk, _ in chunks:             # no threshold: Gemini judges relevance
            found += f"[{chunk.document.title}] {chunk.text}\n\n"
        return found


@tool
def add(a: float, b: float) -> float:
    """Add two numbers."""
    return a + b


@tool
def subtract(a: float, b: float) -> float:
    """Subtract b from a (a - b)."""
    return a - b


@tool
def multiply(a: float, b: float) -> float:
    """Multiply two numbers."""
    return a * b


@tool
def divide(a: float, b: float) -> float:
    """Divide a by b (a / b)."""
    if b == 0:
        raise ValueError("Cannot divide by zero.")
    return a / b


TOOLS = [search_policies, add, subtract, multiply, divide]


# ---------- model + rules ----------

llm = ChatGoogleGenerativeAI(model=os.getenv("GEMINI_MODEL"))
llm_with_tools = llm.bind_tools(TOOLS)

SYSTEM_PROMPT = SystemMessage(
    "You are a company policy assistant for Nimbus Labs.\n"
    "Rules:\n"
    "1. For any question about company policies, always use the search_policies tool before answering.\n"
    "2. Do not use your own knowledge for policy questions.\n"
    "3. Always name the policy you used, for example: (Source: Vacation Policy).\n"
    "4. Take facts ONLY from the search results. You may calculate with those facts using the math tools. "
    "If the facts you need are not in the results, say: I don't know. I couldn't find this in the company documents.\n"
    "5. If a question has more than one part, search for each part separately.\n"
    "6. For math, use the math tools (add, subtract, multiply, divide) instead of calculating yourself."
)


# ---------- graph ----------

def reply(state: MessagesState):
    response = llm_with_tools.invoke([SYSTEM_PROMPT] + state["messages"])
    return {"messages": [response]}


builder = StateGraph(MessagesState)
builder.add_node("llm", reply)
builder.add_node("tools", ToolNode(TOOLS))

builder.add_edge(START, "llm")
builder.add_conditional_edges("llm", tools_condition)
builder.add_edge("tools", "llm")

graph = builder.compile(checkpointer=InMemorySaver())   


# ---------- quick debug ----------

if __name__ == "__main__":
    config = {"configurable": {"thread_id": "debug-q18"}}
    question = "Is there anywhere free to park my car at the office?"

    result = graph.invoke({"messages": [HumanMessage(question)]}, config)

    for message in result["messages"]:
        message.pretty_print()