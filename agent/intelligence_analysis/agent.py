"""
Intelligence Analysis Agent using LangGraph for CopilotKit integration.
"""

import asyncio
from typing import List, Any, Optional, Dict
import os
import json
import base64
import re
from datetime import datetime
from pathlib import Path

# LangGraph imports
from langchain_core.runnables import RunnableConfig
from langchain_core.callbacks.manager import adispatch_custom_event
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_anthropic import ChatAnthropic
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_ollama import ChatOllama
from langgraph.graph import StateGraph, END, START
from langgraph.types import Command
from langgraph.graph import MessagesState
from pydantic import BaseModel, Field
from langsmith import traceable


class IntelligenceAnalysisState(MessagesState):
    """
    State for the Intelligence Analysis workflow (Manifest-Driven).
    """
    # --- Input Fields ---
    manifest_path: str = Field(default="intelligence_analysis/sig_int/intelligence_briefing_manifest.json")
    analysis_name: str  # Which analysis to run (e.g., "htf_recon")

    # --- Loaded Data ---
    # A dictionary to hold the loaded content, keyed by the 'name' from the manifest.
    # e.g., loaded_data['htf_profile_image'] = {"content": "base64_string...", "description": "...", "type": "image"}
    loaded_data: Dict[str, Dict[str, Any]]

    # --- Prompt & Output ---
    system_prompt: Optional[str]
    user_prompt: Optional[str]
    analysis_summary: Optional[str]

    # --- Metadata ---
    errors: List[str]
    tools: List[Any]


def get_llm():
    """Get the appropriate LLM based on environment configuration."""
    provider = os.getenv("MODEL_PROVIDER", "anthropic").lower()

    if provider == "anthropic":
        model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-sonnet-20241022")
        return ChatAnthropic(
            model=model,
            api_key=os.getenv("ANTHROPIC_API_KEY"),
            max_tokens=4096
        )
    elif provider == "google":
        model = os.getenv("GOOGLE_MODEL", "gemini-2.5-pro")
        return ChatGoogleGenerativeAI(
            model=model,
            api_key=os.getenv("GOOGLE_API_KEY"),
            max_tokens=8192
        )
    elif provider == "ollama":
        model = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        return ChatOllama(
            model=model,
            base_url=base_url
        )
    else:
        raise ValueError(f"Unsupported MODEL_PROVIDER: {provider}")


async def start_node(state: IntelligenceAnalysisState, config: RunnableConfig):
    """
    Entry point for the intelligence analysis flow.
    Determines which analysis to run based on the last user message if not already set.
    """
    if "loaded_data" not in state:
        state["loaded_data"] = {}

    if "errors" not in state:
        state["errors"] = []

    # Ensure manifest_path is set (should come from default or input)
    if not state.get("manifest_path"):
        state["manifest_path"] = "intelligence_analysis/sig_int/intelligence_briefing_manifest.json"

    print(f"[DEBUG] Manifest path: {state['manifest_path']}")

    # Determine analysis_name from last message if not already set
    if not state.get("analysis_name"):
        messages = state.get("messages", [])
        if messages:
            last_message = messages[-1]
            message_content = last_message.content.lower() if hasattr(last_message, 'content') else str(last_message).lower()

            print(f"[DEBUG] Last message content: {message_content[:100]}...")

            # Map keywords to analysis names
            if "htf" in message_content or "higher time frame" in message_content or "strategic terrain" in message_content or "recon" in message_content:
                state["analysis_name"] = "htf_recon"
            elif "tpo" in message_content or "daily campaign" in message_content or "campaign" in message_content:
                state["analysis_name"] = "tpo_daily_campaign"
            elif "execution" in message_content or "frontline" in message_content:
                state["analysis_name"] = "execution_frontline"
            else:
                # Default to htf_recon if no match
                state["analysis_name"] = "htf_recon"
                state["errors"].append(f"Could not determine analysis type from message. Defaulting to 'htf_recon'.")
        else:
            # No messages, default to htf_recon
            state["analysis_name"] = "htf_recon"
            state["errors"].append("No messages provided. Defaulting to 'htf_recon'.")

    print(f"[DEBUG] Analysis name resolved to: {state['analysis_name']}")

    return Command(
        goto="load_prompts_node",
        update={
            "messages": state.get("messages", []),
            "loaded_data": state["loaded_data"],
            "errors": state["errors"],
            "analysis_name": state["analysis_name"],
            "manifest_path": state["manifest_path"]
        }
    )


@traceable(name="load_intelligence_prompts")
async def load_prompts_node(state: IntelligenceAnalysisState, config: Optional[RunnableConfig] = None):
    """Loads the system prompt and user prompt from paths specified in the manifest."""
    try:
        print(f"[DEBUG] load_prompts_node - state keys: {list(state.keys())}")
        print(f"[DEBUG] load_prompts_node - manifest_path from state: {state.get('manifest_path', 'NOT FOUND')}")
        print(f"[DEBUG] load_prompts_node - analysis_name from state: {state.get('analysis_name', 'NOT FOUND')}")

        # Load the manifest to get prompt paths
        # Resolve to absolute path from current working directory
        manifest_path = Path(state["manifest_path"]).resolve()
        print(f"[DEBUG] Resolved manifest path: {manifest_path}")
        print(f"[DEBUG] Manifest exists: {manifest_path.exists()}")
        print(f"[DEBUG] Current working directory: {Path.cwd()}")

        if not manifest_path.exists():
            state["errors"].append(f"Manifest file not found: {manifest_path}")
            return Command(goto=END, update={"errors": state["errors"]})

        with open(manifest_path, 'r', encoding='utf-8') as f:
            manifest = json.load(f)

        # Find the specified analysis
        analysis = None
        for item in manifest.get('intelligence_analyses', []):
            if item['name'] == state['analysis_name']:
                analysis = item
                break

        if not analysis:
            state["errors"].append(f"Analysis '{state['analysis_name']}' not found in manifest")
            return Command(goto=END, update={"errors": state["errors"]})

        # Get the base directory (parent of 'backend' folder)
        manifest_dir = manifest_path.parent.parent.parent
        print(f"[DEBUG] Manifest dir (3 levels up): {manifest_dir}")

        # Load system prompt
        system_prompt_relative = analysis['system_prompt_path']
        system_prompt_path = manifest_dir / system_prompt_relative
        print(f"[DEBUG] System prompt path: {system_prompt_path}")
        if not system_prompt_path.exists():
            state["errors"].append(f"System prompt file not found: {system_prompt_path}")
            return Command(goto=END, update={"errors": state["errors"]})

        with open(system_prompt_path, 'r', encoding='utf-8') as f:
            state["system_prompt"] = f.read()

        print(f"[OK] Loaded system prompt ({len(state['system_prompt'])} chars)")

        # Load user prompt
        user_prompt_relative = analysis['user_prompt_path']
        user_prompt_path = manifest_dir / user_prompt_relative
        print(f"[DEBUG] User prompt path: {user_prompt_path}")
        if not user_prompt_path.exists():
            state["errors"].append(f"User prompt file not found: {user_prompt_path}")
            return Command(goto=END, update={"errors": state["errors"]})

        with open(user_prompt_path, 'r', encoding='utf-8') as f:
            state["user_prompt"] = f.read()

        print(f"[OK] Loaded user prompt ({len(state['user_prompt'])} chars)")

        return Command(
            goto="load_data_node",
            update={
                "system_prompt": state["system_prompt"],
                "user_prompt": state["user_prompt"],
                "errors": state["errors"],
                "manifest_path": state["manifest_path"],
                "analysis_name": state["analysis_name"]
            }
        )

    except Exception as e:
        error_msg = f"Error loading prompts: {str(e)}"
        print(f"[ERROR] {error_msg}")
        import traceback
        traceback.print_exc()
        state["errors"].append(error_msg)
        return Command(goto=END, update={"errors": state["errors"]})


@traceable(name="load_intelligence_data")
async def load_data_node(state: IntelligenceAnalysisState, config: Optional[RunnableConfig] = None):
    """Loads all data specified in the intelligence_items for the specified analysis."""
    try:
        # Initialize loaded_data
        state['loaded_data'] = {}

        # Load the manifest
        # Resolve to absolute path from current working directory
        manifest_path = Path(state["manifest_path"]).resolve()

        if not manifest_path.exists():
            state["errors"].append(f"Manifest file not found: {manifest_path}")
            return Command(goto=END, update={"errors": state["errors"]})

        with open(manifest_path, 'r', encoding='utf-8') as f:
            manifest = json.load(f)

        # Find the specified analysis
        analysis = None
        for item in manifest.get('intelligence_analyses', []):
            if item['name'] == state['analysis_name']:
                analysis = item
                break

        if not analysis:
            state["errors"].append(f"Analysis '{state['analysis_name']}' not found in manifest")
            return Command(goto=END, update={"errors": state["errors"]})

        # Get the intelligence_items for this analysis
        intelligence_items = analysis.get('intelligence_items', [])

        # Get the base directory
        manifest_dir = manifest_path.parent.parent.parent

        # Process each file
        for file_info in intelligence_items:
            file_path_relative = file_info['path']
            file_path = manifest_dir / file_path_relative
            file_name = file_info['name']
            file_type = file_info['type']
            file_description = file_info.get('description', '')

            try:
                # Create metadata dict for this file
                file_data = {
                    'type': file_type,
                    'description': file_description,
                    'path': file_info['path']
                }

                if file_type == 'image':
                    # Read image and base64 encode it
                    with open(file_path, 'rb') as img_file:
                        img_data = img_file.read()
                        file_data['content'] = base64.b64encode(img_data).decode('utf-8')
                        state['loaded_data'][file_name] = file_data
                        print(f"  [OK] Loaded image: {file_name}")

                elif file_type == 'csv':
                    # Read CSV as text
                    with open(file_path, 'r', encoding='utf-8') as csv_file:
                        file_data['content'] = csv_file.read()
                        state['loaded_data'][file_name] = file_data
                        print(f"  [OK] Loaded CSV: {file_name}")

                elif file_type == 'json':
                    # Read JSON, parse it, then stringify it
                    with open(file_path, 'r', encoding='utf-8') as json_file:
                        json_data = json.load(json_file)
                        file_data['content'] = json.dumps(json_data, indent=2)
                        state['loaded_data'][file_name] = file_data
                        print(f"  [OK] Loaded JSON: {file_name}")

                elif file_type == 'md' or file_type == 'markdown':
                    # Read markdown as text
                    with open(file_path, 'r', encoding='utf-8') as md_file:
                        file_data['content'] = md_file.read()
                        state['loaded_data'][file_name] = file_data
                        print(f"  [OK] Loaded Markdown: {file_name}")

                else:
                    state["errors"].append(f"Unknown file type '{file_type}' for {file_name}")

            except FileNotFoundError:
                state["errors"].append(f"File not found: {file_path}")
            except json.JSONDecodeError as e:
                state["errors"].append(f"JSON parse error in {file_path}: {str(e)}")
            except Exception as e:
                state["errors"].append(f"Error loading {file_name}: {str(e)}")

        print(f"[OK] Successfully loaded {len(state['loaded_data'])} files from manifest")

        return Command(
            goto="analyze_node",
            update={
                "loaded_data": state["loaded_data"],
                "errors": state["errors"],
                "manifest_path": state["manifest_path"],
                "analysis_name": state["analysis_name"]
            }
        )

    except json.JSONDecodeError as e:
        error_msg = f"Error parsing manifest JSON: {str(e)}"
        print(f"[ERROR] {error_msg}")
        state["errors"].append(error_msg)
        return Command(goto=END, update={"errors": state["errors"]})
    except Exception as e:
        error_msg = f"Error in load_data_node: {str(e)}"
        print(f"[ERROR] {error_msg}")
        import traceback
        traceback.print_exc()
        state["errors"].append(error_msg)
        return Command(goto=END, update={"errors": state["errors"]})


@traceable(name="analyze_intelligence")
async def analyze_node(state: IntelligenceAnalysisState, config: Optional[RunnableConfig] = None):
    """Calls a multimodal LLM to perform the intelligence analysis using manifest-loaded data."""
    try:
        if not state.get("system_prompt"):
            state["errors"].append("System prompt not loaded")
            return Command(goto=END, update={"errors": state["errors"]})

        if not state.get("user_prompt"):
            state["errors"].append("User prompt not loaded")
            return Command(goto=END, update={"errors": state["errors"]})

        # Get the LLM
        llm = get_llm()

        # Build the intelligence dossier dynamically from loaded_data
        dossier_lines = []
        image_contents = []

        for name, data in state['loaded_data'].items():
            file_type = data.get('type', 'unknown')
            description = data.get('description', 'No description available')

            # Add description to dossier
            dossier_lines.append(f"- **{name}**: {description}")

            # Add content based on type
            if file_type == 'csv':
                dossier_lines.append(f"\n**{name} Content:**")
                dossier_lines.append("```csv")
                dossier_lines.append(data['content'])
                dossier_lines.append("```")
            elif file_type == 'json':
                dossier_lines.append(f"\n**{name} Content:**")
                dossier_lines.append("```json")
                dossier_lines.append(data['content'])
                dossier_lines.append("```")
            elif file_type in ['md', 'markdown']:
                dossier_lines.append(f"\n**{name} Content:**")
                dossier_lines.append(data['content'])
            elif file_type == 'image':
                # Store image data for later inclusion in message
                image_contents.append({
                    "name": name,
                    "content": data['content']
                })
                dossier_lines.append(f"  *(Image data will be provided visually)*")

            dossier_lines.append("")  # Add blank line between items

        # Replace the placeholder in the prompt with the dossier content
        intelligence_dossier = "\n".join(dossier_lines)
        message_content = state["user_prompt"].replace(
            "{{INTELLIGENCE_DOSSIER_PLACEHOLDER}}",
            intelligence_dossier
        )

        # Build the message content blocks
        content_blocks = [{"type": "text", "text": message_content}]

        # Add image blocks for each image in the dossier with text labels
        for img in image_contents:
            # Add text label before the image
            content_blocks.append({
                "type": "text",
                "text": f"\n[Image: {img['name']}]\n"
            })
            # Add the image itself
            content_blocks.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{img['content']}"
                }
            })

        # System message contains the role and procedure
        system_message = SystemMessage(content=state["system_prompt"])

        # Human message contains the mission directive and dossier
        human_message = HumanMessage(content=content_blocks)

        print("[OK] Sending multimodal data to LLM for strategic analysis...")
        response = await llm.ainvoke([system_message, human_message])

        # Extract the markdown block from response
        response_text = response.content

        # Look for markdown block in response
        md_pattern = r'```markdown\n(.*?)\n```'
        md_matches = re.findall(md_pattern, response_text, re.DOTALL)

        if md_matches:
            state["analysis_summary"] = md_matches[0]
        else:
            # If no markdown block, use the entire response
            state["analysis_summary"] = response_text

        print(f"[OK] Intelligence analysis complete ({len(state['analysis_summary'])} chars)")

        # Load the manifest to get output configuration
        manifest_path = Path(state["manifest_path"]).resolve()
        manifest_dir = manifest_path.parent.parent.parent

        with open(manifest_path, 'r', encoding='utf-8') as f:
            manifest = json.load(f)

        # Find the specified analysis to get output config
        analysis = None
        for item in manifest.get('intelligence_analyses', []):
            if item['name'] == state['analysis_name']:
                analysis = item
                break

        if analysis and 'output' in analysis:
            output_config = analysis['output']
            output_path_base = manifest_dir / output_config['path']
            filename = output_config['filename']
            file_type = output_config['type']

            # Create directories if they don't exist
            output_path_base.mkdir(parents=True, exist_ok=True)
            historical_path = output_path_base / 'historical'
            historical_path.mkdir(parents=True, exist_ok=True)

            # Save main output file
            main_output_file = output_path_base / f"{filename}.{file_type}"
            with open(main_output_file, 'w', encoding='utf-8') as f:
                f.write(state["analysis_summary"])
            print(f"[OK] Saved intelligence analysis to: {main_output_file}")

            # Save timestamped historical version
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            historical_file = historical_path / f"{filename}_{timestamp}.{file_type}"
            with open(historical_file, 'w', encoding='utf-8') as f:
                f.write(state["analysis_summary"])
            print(f"[OK] Saved historical copy to: {historical_file}")
        else:
            # Fallback to old behavior if no output config
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            analysis_name = state.get('analysis_name', 'unknown')
            output_path = Path(f"data/outputs/{analysis_name}_analysis_{timestamp}.md")
            output_path.parent.mkdir(parents=True, exist_ok=True)

            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(state["analysis_summary"])

            print(f"[OK] Saved intelligence analysis to: {output_path}")

        return Command(
            goto=END,
            update={
                "analysis_summary": state["analysis_summary"],
                "messages": state.get("messages", []) + [response],
                "errors": state["errors"]
            }
        )

    except Exception as e:
        error_msg = f"Error in intelligence analysis: {str(e)}"
        print(f"[ERROR] {error_msg}")
        import traceback
        traceback.print_exc()
        state["errors"].append(error_msg)
        return Command(goto=END, update={"errors": state["errors"]})


# Define the graph
workflow = StateGraph(IntelligenceAnalysisState)

# Add nodes
workflow.add_node("start_node", start_node)
workflow.add_node("load_prompts_node", load_prompts_node)
workflow.add_node("load_data_node", load_data_node)
workflow.add_node("analyze_node", analyze_node)

# Add edges
workflow.set_entry_point("start_node")
workflow.add_edge(START, "start_node")
workflow.add_edge("start_node", "load_prompts_node")
workflow.add_edge("load_prompts_node", "load_data_node")
workflow.add_edge("load_data_node", "analyze_node")
workflow.add_edge("analyze_node", END)

# Conditionally use a checkpointer based on the environment
# Check for multiple indicators that we're running in LangGraph dev/API mode
is_fast_api = os.environ.get("LANGGRAPH_FAST_API", "false").lower() == "true"

# Compile the graph
if is_fast_api:
    # For CopilotKit and other contexts, use MemorySaver
    from langgraph.checkpoint.memory import MemorySaver
    memory = MemorySaver()
    graph = workflow.compile(checkpointer=memory)
else:
    # When running in LangGraph API/dev, don't use a custom checkpointer
    graph = workflow.compile()
