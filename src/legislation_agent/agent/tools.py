"""Tool implementations for the legislation research agent."""

from __future__ import annotations

import json
from datetime import date

from legislation_agent.api.congress import CongressClient
from legislation_agent.api.govinfo import GovInfoClient
from legislation_agent.config import CURRENT_CONGRESS
from legislation_agent.parser.uslm import parse_bill_pdf, parse_bill_xml
from legislation_agent.store.knowledge_base import KnowledgeBase

congress_client = CongressClient()
govinfo_client = GovInfoClient()
kb = KnowledgeBase()


def search_knowledge_base(
    query: str,
    bill_filter: str | None = None,
    n_results: int = 5,
) -> dict:
    """Search the local knowledge base for relevant legislation chunks."""
    results = kb.search(query, n_results=n_results, bill_filter=bill_filter)
    if not results:
        return {
            "found": False,
            "message": "No results found in the knowledge base. Try retrieving the bill first.",
            "results": [],
        }
    return {"found": True, "count": len(results), "results": results}


def retrieve_bill(bill_identifier: str, congress: int = CURRENT_CONGRESS) -> dict:
    """Retrieve a bill from Congress.gov, parse it, and store it in the knowledge base.

    Tries XML (USLM) first for rich structure; falls back to PDF.
    """
    try:
        bill_type, bill_number = congress_client.parse_bill_id(bill_identifier)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    bill_number_display = f"{bill_type.upper()} {bill_number}"

    try:
        bill_data = congress_client.get_bill(congress, bill_type, bill_number)
    except Exception as e:
        return {"success": False, "error": f"Failed to fetch bill metadata: {e}"}

    sponsor_info = ""
    sponsors = bill_data.get("sponsors", [])
    if sponsors:
        s = sponsors[0]
        sponsor_info = (
            f"{s.get('fullName', '')} ({s.get('party', '')}-{s.get('state', '')})"
        )

    latest_action = bill_data.get("latestAction", {})
    status = latest_action.get("text", "")

    bill_meta = {
        "source_type": "bill",
        "bill_number_display": bill_number_display,
        "bill_type": bill_type,
        "bill_number": bill_number,
        "congress": congress,
        "introduced_date": bill_data.get("introducedDate", ""),
        "sponsor": sponsor_info,
        "status": status,
        "amends": "",
        "retrieved_date": date.today().isoformat(),
    }

    xml_url = congress_client.get_best_xml_url(congress, bill_type, bill_number)
    chunks = []
    parse_method = "none"

    if xml_url:
        try:
            xml_content = govinfo_client.download_url(xml_url)
            chunks = parse_bill_xml(xml_content, bill_meta)
            parse_method = "xml"
        except Exception:
            xml_url = None

    if not chunks:
        pdf_url = congress_client.get_best_pdf_url(congress, bill_type, bill_number)
        if pdf_url:
            try:
                pdf_content = govinfo_client.download_url(pdf_url)
                chunks = parse_bill_pdf(pdf_content, bill_meta)
                parse_method = "pdf"
            except Exception as e:
                return {
                    "success": False,
                    "error": f"Could not retrieve bill text (XML or PDF): {e}",
                }

    if not chunks:
        return {
            "success": False,
            "error": "No text versions available for this bill.",
        }

    added = kb.add_chunks(chunks)
    title = bill_data.get("title", "")
    short_title = bill_data.get("shortTitle", [{}])[0].get("title", "") if bill_data.get("shortTitle") else ""

    return {
        "success": True,
        "bill_number": bill_number_display,
        "title": short_title or title,
        "sponsor": sponsor_info,
        "status": status,
        "introduced_date": bill_meta["introduced_date"],
        "chunks_added": added,
        "total_chunks": len(chunks),
        "parse_method": parse_method,
    }


def get_bill_status(bill_identifier: str, congress: int = CURRENT_CONGRESS) -> dict:
    """Get current status, sponsor, and recent actions for a bill."""
    try:
        bill_type, bill_number = congress_client.parse_bill_id(bill_identifier)
    except ValueError as e:
        return {"success": False, "error": str(e)}

    try:
        bill_data = congress_client.get_bill(congress, bill_type, bill_number)
        actions = congress_client.get_bill_actions(congress, bill_type, bill_number)
    except Exception as e:
        return {"success": False, "error": str(e)}

    sponsors = bill_data.get("sponsors", [])
    sponsor_info = ""
    if sponsors:
        s = sponsors[0]
        sponsor_info = (
            f"{s.get('fullName', '')} ({s.get('party', '')}-{s.get('state', '')})"
        )

    title = bill_data.get("title", "")
    short_titles = bill_data.get("shortTitle", [])
    short_title = short_titles[0].get("title", "") if short_titles else ""

    latest_action = bill_data.get("latestAction", {})
    recent_actions = [
        {"date": a.get("actionDate", ""), "text": a.get("text", "")}
        for a in actions[:5]
    ]

    return {
        "success": True,
        "bill_number": f"{bill_type.upper()} {bill_number}",
        "title": short_title or title,
        "congress": congress,
        "introduced_date": bill_data.get("introducedDate", ""),
        "sponsor": sponsor_info,
        "latest_action": latest_action.get("text", ""),
        "latest_action_date": latest_action.get("actionDate", ""),
        "recent_actions": recent_actions,
        "policy_area": bill_data.get("policyArea", {}).get("name", ""),
        "subjects": [s.get("name", "") for s in bill_data.get("subjects", {}).get("legislativeSubjects", [])[:10]],
    }


def search_congress(
    query: str,
    congress: int = CURRENT_CONGRESS,
    limit: int = 10,
) -> dict:
    """Search Congress.gov for bills matching a query."""
    try:
        bills = congress_client.search_bills(query, congress=congress, limit=limit)
    except Exception as e:
        return {"success": False, "error": str(e)}

    results = []
    for b in bills:
        latest = b.get("latestAction", {})
        results.append({
            "bill_number": f"{b.get('type', '')} {b.get('number', '')}",
            "title": b.get("title", ""),
            "introduced_date": b.get("introducedDate", ""),
            "latest_action": latest.get("text", ""),
            "latest_action_date": latest.get("actionDate", ""),
            "url": b.get("url", ""),
        })

    return {
        "success": True,
        "query": query,
        "congress": congress,
        "count": len(results),
        "results": results,
    }


def resolve_cross_reference(citation: str, context: str = "") -> dict:
    """Resolve a legislative cross-reference by searching the KB, then Congress.gov.

    Citation examples: '42 U.S.C. § 1395w-4', 'Section 101 of the ACA', 'H.R. 3590'
    """
    # Search KB first
    search_query = f"{citation} {context}".strip()
    kb_results = kb.search(search_query, n_results=3)

    if kb_results:
        return {
            "found_in_kb": True,
            "citation": citation,
            "results": kb_results,
            "message": "Found in local knowledge base.",
        }

    # Try Congress.gov search as fallback
    try:
        bills = congress_client.search_bills(citation, limit=5)
        if bills:
            return {
                "found_in_kb": False,
                "citation": citation,
                "congress_results": [
                    {
                        "bill_number": f"{b.get('type', '')} {b.get('number', '')}",
                        "title": b.get("title", ""),
                        "introduced_date": b.get("introducedDate", ""),
                    }
                    for b in bills
                ],
                "message": (
                    "Not in KB. Found potential matches on Congress.gov. "
                    "Use retrieve_bill to ingest the relevant bill."
                ),
            }
    except Exception:
        pass

    return {
        "found_in_kb": False,
        "citation": citation,
        "results": [],
        "message": (
            "Reference not found in KB or Congress.gov. "
            "This may be a US Code citation requiring manual lookup at uscode.house.gov."
        ),
    }


TOOL_FUNCTIONS = {
    "search_knowledge_base": search_knowledge_base,
    "retrieve_bill": retrieve_bill,
    "get_bill_status": get_bill_status,
    "search_congress": search_congress,
    "resolve_cross_reference": resolve_cross_reference,
}
