# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Talleyrand Trading is a hybrid application consisting of:
- **Next.js 16 frontend** (React 19, TypeScript, Tailwind CSS v4)
- **Python FastAPI backend** for LangGraph-based AI agents

The architecture follows a dual-stack pattern where the Next.js app serves as the user interface while Python agents handle AI-powered trading logic and conversational interactions.

## Development Commands

### Frontend (Next.js)
```bash
pnpm dev             # Start development server on localhost:3000
pnpm build           # Production build
pnpm start           # Start production server
pnpm lint            # Run Biome linter
pnpm format          # Format code with Biome
```

**Package Management**: Use `pnpm` for all package management operations (not npm or yarn).

### Backend (Python Agents)
```bash
# From the project root directory
uv run python -m agent.server    # Start FastAPI server (default port 8000)
```

Environment variables:
- `PORT`: Agent server port (default: 8000)
- `OPENAI_API_KEY`: Required for LangGraph agents using ChatOpenAI
- `LANGGRAPH_FAST_API`: Set to "true" when running the FastAPI server

## Architecture

### Frontend Structure
- Uses Next.js App Router (app directory)
- TypeScript with path alias `@/*` pointing to root
- Tailwind CSS v4 with PostCSS
- Geist font family (sans and mono variants)

### Backend Structure
The Python backend (`agent/`) is a LangGraph-based agent system:

**agent/server.py**: FastAPI application that registers and exposes LangGraph agents
- Uses `ag-ui-langgraph` to create FastAPI endpoints from LangGraph graphs
- Agents are registered in the `agents` dictionary and mounted at `/agent/{agent_name}`
- Currently exposes one agent: `agentic_chat` at `/agent/agentic_chat`

**agent/agentic_chat/agent.py**: Implements a ReAct-pattern conversational agent
- Uses LangGraph StateGraph with a single `chat_node`
- State management via `AgentState` (extends `MessagesState`)
- Conditional checkpointer setup:
  - FastAPI mode (`LANGGRAPH_FAST_API=true`): Uses `MemorySaver` for conversation persistence
  - LangGraph API/dev mode: No custom checkpointer (managed by LangGraph platform)
- Model: OpenAI GPT-4o via `ChatOpenAI`
- Tool binding architecture allows dynamic tool registration through state
- Parallel tool calls disabled by default to avoid race conditions

### Key Architectural Patterns

**LangGraph Agent Pattern**:
- State-based graph execution with typed state classes
- Nodes return `Command` objects to control flow (goto END, update state)
- Explicit edge definitions between START, nodes, and END
- Tools bound to model at runtime, allowing dynamic tool composition

**Dual Environment Support**:
- The agent graph detects whether it's running in FastAPI or LangGraph dev mode
- This affects checkpointer initialization (MemorySaver vs. platform-managed)
- Controlled via `LANGGRAPH_FAST_API` environment variable

## Code Quality

The project uses Biome (not ESLint/Prettier) for JavaScript/TypeScript:
- Enabled for Next.js and React with recommended rules
- Auto-organizes imports
- 2-space indentation
- Ignores unknown at-rules in CSS

## Python Environment

- Requires Python 3.12+
- Dependencies managed via `pyproject.toml` in `agent/` directory
- Key dependencies:
  - `ag-ui-langgraph`: Bridge between LangGraph and FastAPI
  - `langchain-openai`: OpenAI LLM integration
  - `langgraph`: Graph-based agent orchestration
  - `fastapi` + `uvicorn`: HTTP server

## Important Notes

- The frontend is currently a vanilla Next.js template and needs integration with the agent backend
- Agent responses are async (using `ainvoke`)
- The system message in the chat agent is minimal ("You are a helpful assistant") - customize for trading domain
- Tool registration happens through the `state["tools"]` list in the agent state
- The project name "Talleyrand" likely references the French diplomat, suggesting negotiation/strategic trading capabilities
