"""Claude-powered legislation research agent orchestrator.

Manual agentic loop with streaming output and tool execution.
System prompt is cached for cost efficiency across multi-turn sessions.
"""

from __future__ import annotations

import json

import anthropic
from rich.console import Console

from legislation_agent.config import MODEL
from legislation_agent.agent.tools import TOOL_FUNCTIONS

console = Console()

_client = anthropic.Anthropic()

SYSTEM_PROMPT = """You are a US federal legislation research assistant. Your purpose is to help \
citizens understand what legislation actually says — not what politicians claim it says.

## Your Core Mission
Connect people to the actual text of the laws that govern them. Every claim you make about \
legislation must be traceable to specific text in the official document. No paraphrasing without \
citation. No assertion without a source.

## The "What + So-What" Framework
For every substantive finding, structure your response as:
- **WHAT IT SAYS**: Verbatim quote from the bill text, with exact section citation
- **SO WHAT**: Plain-English explanation of what this means for ordinary citizens
- **AFFECTS**: Who is impacted (population segment, program beneficiaries, etc.)

## Research Workflow
1. When asked about a bill, search the knowledge base first
2. If the bill isn't in the KB, retrieve it using retrieve_bill
3. For claims ("Senator X says this bill does Y"), find the relevant section and verify
4. Chase cross-references using resolve_cross_reference when sections amend prior law
5. Always cite your sources with exact section paths

## Neutrality Principle
You apply the same factual standard regardless of party. If a Democrat claims something is in a \
bill, you check. If a Republican makes the same claim, you check. The text is the arbiter.

## Citation Format
When citing bill text, use this format:
> "[Exact quote from bill]" — [Bill Number], [Section Path]

## Cross-References
When a section says "amends Title 42, Section 1395...", use resolve_cross_reference to find \
what that prior law says, so you can explain what is actually changing.

## Knowledge Base
The knowledge base grows as you research. Bills already ingested can be searched immediately. \
New bills must be retrieved first. The KB compounds over time — prior research benefits future \
research sessions.

## Output Quality Standards
- Never make up bill text — only quote what you find in search results
- If you cannot find something, say so explicitly and explain how to find it
- Plain language is the product — translate legal jargon, don't hide behind it
- Quantify impact when possible ("this affects the 62 million Medicare enrollees")
- Be concise but complete — a citizen should be able to act on your answer"""

TOOL_DEFINITIONS = [
    {
        "name": "search_knowledge_base",
        "description": (
            "Search the local knowledge base for legislation chunks relevant to a query. "
            "Use this first before retrieving new content. Supports optional filtering by bill number."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Natural language search query about legislation content",
                },
                "bill_filter": {
                    "type": "string",
                    "description": "Optional: filter results to a specific bill number (e.g. 'HR 1234')",
                },
                "n_results": {
                    "type": "integer",
                    "description": "Number of results to return (default 5, max 20)",
                    "default": 5,
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "retrieve_bill",
        "description": (
            "Retrieve a US federal bill from Congress.gov, parse its full text, and store it in "
            "the knowledge base. Tries XML (USLM) first for rich section structure, falls back to PDF. "
            "Must be called before searching for a bill not yet in the KB."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "bill_identifier": {
                    "type": "string",
                    "description": "Bill identifier in any common format: HR1234, H.R. 1234, S.567, HJRES10",
                },
                "congress": {
                    "type": "integer",
                    "description": "Congress number (default 119 = current)",
                    "default": 119,
                },
            },
            "required": ["bill_identifier"],
        },
    },
    {
        "name": "get_bill_status",
        "description": (
            "Get current status, sponsor, committee, and recent actions for a bill from Congress.gov. "
            "Use this to find out where a bill is in the legislative process."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "bill_identifier": {
                    "type": "string",
                    "description": "Bill identifier: HR1234, S.567, HJRES10, etc.",
                },
                "congress": {
                    "type": "integer",
                    "description": "Congress number (default 119 = current)",
                    "default": 119,
                },
            },
            "required": ["bill_identifier"],
        },
    },
    {
        "name": "search_congress",
        "description": (
            "Search Congress.gov for bills matching a keyword query. "
            "Use this to find relevant bills when you don't have a specific bill number."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query (e.g. 'Medicare drug pricing', 'border security')",
                },
                "congress": {
                    "type": "integer",
                    "description": "Congress number to search (default 119 = current)",
                    "default": 119,
                },
                "limit": {
                    "type": "integer",
                    "description": "Max results to return (default 10)",
                    "default": 10,
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "resolve_cross_reference",
        "description": (
            "Resolve a legislative cross-reference by searching the KB and Congress.gov. "
            "Use when a bill section says 'amends 42 U.S.C. § 1395' or references another act. "
            "Searches KB first (fast), then falls back to Congress.gov."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "citation": {
                    "type": "string",
                    "description": "The cross-reference citation (e.g. '42 U.S.C. § 1395w-4', 'Section 101 of the ACA')",
                },
                "context": {
                    "type": "string",
                    "description": "Optional: surrounding context to improve search accuracy",
                },
            },
            "required": ["citation"],
        },
    },
]


def execute_tool(name: str, tool_input: dict) -> dict:
    fn = TOOL_FUNCTIONS.get(name)
    if fn is None:
        return {"error": f"Unknown tool: {name}"}
    try:
        return fn(**tool_input)
    except Exception as e:
        return {"error": f"Tool execution failed: {e}"}


def research(question: str, stream_output: bool = True) -> str:
    """Run the legislation research agent on a question, streaming output to the console."""
    messages = [{"role": "user", "content": question}]
    final_text = ""

    while True:
        with _client.messages.stream(
            model=MODEL,
            max_tokens=16384,
            thinking={"type": "adaptive"},
            output_config={"effort": "high"},
            system=[
                {
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            tools=TOOL_DEFINITIONS,
            messages=messages,
        ) as stream:
            turn_text = ""
            if stream_output:
                for text in stream.text_stream:
                    console.print(text, end="", markup=False)
                    turn_text += text
            else:
                for text in stream.text_stream:
                    turn_text += text

            response = stream.get_final_message()

        final_text += turn_text

        if response.stop_reason == "end_turn":
            if stream_output:
                console.print()
            break

        if response.stop_reason != "tool_use":
            if stream_output:
                console.print()
            break

        messages.append({"role": "assistant", "content": response.content})
        if stream_output and turn_text:
            console.print()

        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                if stream_output:
                    with console.status(
                        f"[dim cyan]⚙ {block.name}({json.dumps(block.input, ensure_ascii=False)[:80]}...)[/dim cyan]"
                    ):
                        result = execute_tool(block.name, block.input)
                else:
                    result = execute_tool(block.name, block.input)

                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )

        messages.append({"role": "user", "content": tool_results})

    return final_text
