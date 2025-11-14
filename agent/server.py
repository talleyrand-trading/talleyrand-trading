import os
import uvicorn
from fastapi import FastAPI

from dotenv import load_dotenv

load_dotenv()

os.environ["LANGGRAPH_FAST_API"] = "true"

from ag_ui_langgraph import LangGraphAgent, add_langgraph_fastapi_endpoint
from agentic_chat.agent import graph as agentic_chat_graph
from intelligence_analysis.agent import graph as intelligence_analysis_graph

app = FastAPI(title="Talleyrand Trading Agent Server")

agents = {
    # Register the LangGraph agent using the LangGraphAgent class
    "agentic_chat": LangGraphAgent(
        name="agentic_chat",
        description="An example for an agentic chat flow using LangGraph.",
        graph=agentic_chat_graph,
    ),
    "intelligence_analysis": LangGraphAgent(
        name="intelligence_analysis",
        description="Talleyrand Trading Agent using LangGraph.",
        graph=intelligence_analysis_graph,
    )
}

add_langgraph_fastapi_endpoint(
    app=app, agent=agents["agentic_chat"], path="/agent/agentic_chat"
)

add_langgraph_fastapi_endpoint(
    app=app, agent=agents["intelligence_analysis"], path="/agent/intelligence_analysis"
)

@app.get("/healthz")
def health():
    """Health check."""
    return {"status": "ok"}

def main():
    """Run the uvicorn server."""
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("agent.server:app", host="0.0.0.0", port=port, reload=True)