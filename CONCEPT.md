# Legislation Agent — Concept & Requirements Document

## Purpose

> *Purpose provides meaning.*

In the 1790s, the legislators who wrote the laws of the United States also read them. The Federalist Papers — Hamilton, Madison, Jay — were a public education campaign written to help ordinary citizens understand what was being built in their name. That tradition of civic transparency has eroded dramatically.

Today, the US Senate incumbent reelection rate hovers around 96%. Citizens express distrust of Congress consistently across polling, yet the same legislators return, cycle after cycle. Bills run to hundreds or thousands of pages. Lobbyists — representing narrow interests — frequently draft the language that becomes law. Legislators vote on bills they have not read. The population is governed by legislation that nobody — not even the people who passed it — fully understands.

This project exists to close that gap. Not to advocate for a political position, but to restore something that was once assumed: that a citizen could know what their government was doing to them, and why.

**The goal is simple: connect people to the actual text of the laws that govern them.**

---

## The Problem

When a major piece of legislation passes or is debated, the public conversation fractures along predictable lines. Politicians on both sides make claims about what a bill says, what it does, and who it affects. Those claims are often:

- Selectively quoted from the actual text
- Referencing summaries written by partisan staff
- Contradicting each other in ways the public cannot adjudicate
- Based on amendments that may have changed the original text

The average citizen has no practical way to:

1. Find the actual bill text
2. Navigate its structure (a 1,000-page bill is not human-readable as a raw document)
3. Resolve cross-references to prior law ("this section amends Title 42, Section 1395...")
4. Understand the plain-language meaning of legal and bureaucratic language
5. Assess what the provision actually means for their daily life

Until very recently, this was simply an unsolved civic problem. AI and modern retrieval pipelines make it tractable for the first time.

---

## Vision & Endstate

A personal AI-powered research tool that enables a single person to:

1. Identify a piece of active or pending US federal legislation worth examining
2. Retrieve the full official text of that legislation
3. Navigate and understand its structure — section by section
4. Resolve references to prior law that the bill modifies or extends
5. Ask natural-language questions and receive answers grounded in exact cited text
6. Produce a clear "What + So-What" analysis:
   - **What** — what the bill actually says, with verbatim citation
   - **So-What** — what that means for an ordinary citizen, in plain English

The output of that research process becomes the basis for short-form video content delivered to a general audience through YouTube, using a pseudonym and avatar — focused entirely on informing citizens, without editorializing or advocacy.

---

## Core Principles

**Text is primary.** Every claim about legislation must be traceable to specific text in the official document. No paraphrasing without citation. No assertion without a source.

**Both sides get the same test.** When a politician claims something is — or is not — in a bill, the tool answers the same question regardless of party. The text is the arbiter.

**Plain language is the product.** Legal and legislative language is deliberately complex. The tool's job is to translate, not simplify to the point of distortion.

**Purpose over scale.** This is a research instrument for one person, designed to produce content that informs many. It does not need to be a hosted product, an app, or a service. It needs to work reliably and produce accurate, citable output.

**The knowledge base compounds.** Every bill researched, every prior law retrieved, every cross-reference resolved — these go into a growing institutional memory. Future research benefits from past research.

---

## Scope

### In Scope
- US federal legislation only
- Active and pending bills (introduced, in committee, on the floor, passed one chamber)
- Referenced and cross-cited prior law (retrieved lazily, as needed during research)
- Plain-English summarization and Q&A
- Provenance tracking — every answer cites its source section

### Out of Scope (for now)
- State legislation (50 different publishing formats; a separate project)
- Historical legislation not referenced by current bills
- Social media monitoring or claim-ingestion from external sources
- Real-time alerts or monitoring pipelines
- Public hosting or multi-user access

---

## The Research Workflow

```
1. IDENTIFY    A bill is in the news, a claim surfaces, curiosity is triggered
                ↓
2. RETRIEVE    Pull the official bill text from Congress.gov / GovInfo.gov
                ↓
3. PARSE       Structure the document: Titles → Subtitles → Sections → Paragraphs
                ↓
4. EMBED       Chunk with metadata, embed, store in local vector DB
                ↓
5. CHASE       Identify cross-references to prior law; retrieve and embed those too
                ↓
6. RESEARCH    Ask questions, verify claims, build section-level understanding
                ↓
7. SYNTHESIZE  Produce What + So-What research brief
                ↓
8. PUBLISH     Brief becomes script/outline for YouTube video
```

---

## The Knowledge Base Architecture (WikiRAG Pattern)

Inspired by Andrej Karpathy's WikiRAG concept: rather than attempting to pre-index all legislation, the knowledge base grows **on demand** as research is conducted.

### How it works

- Pull a bill → parse → embed → store
- During parsing, identify all cross-references to prior law
- Retrieve referenced sections **lazily** (only when needed)
- Each retrieved document goes into the same KB
- Over time, the KB reflects the actual legislative ecosystem around the bills you've researched

### The Metadata Sidecar

Every chunk stored in the vector DB carries a structured metadata record alongside the text:

```json
{
  "source_type": "bill | us_code | prior_act | amendment",
  "bill_number": "H.R. 1234",
  "congress": "119th",
  "title": "Section 4 — Medicare Reimbursement Rates",
  "section_path": "Title II > Subtitle A > Section 4(b)(2)",
  "introduced_date": "2025-01-15",
  "sponsor": "Rep. Jane Smith (D-CA)",
  "status": "Passed House / Pending Senate",
  "amends": "42 U.S.C. § 1395w-4",
  "retrieved_date": "2025-04-21",
  "chunk_index": 3
}
```

This sidecar is what enables:
- Precise citation in answers ("Section 4(b)(2), page 47...")
- Cross-reference resolution ("this amends the 2003 Medicare Modernization Act, Section 101...")
- Retrieval accuracy (filtering by bill, by section, by type of document)
- On-camera credibility ("here is the exact text, here is where to find it")

---

## Primary Data Sources

| Source | What it provides | Format |
|--------|-----------------|--------|
| Congress.gov API | Bill metadata, status, sponsor, summaries, text links | JSON / XML |
| GovInfo.gov API | Official full-text bills, US Code, Federal Register | XML (USLM), PDF |
| US Code (uscode.house.gov) | Base law that bills amend | XML |

All sources are official US government publications. All are free with API key registration.

---

## Technical Architecture (Draft)

```
┌─────────────────────────────────────────────┐
│                 CLI Interface                │
│         (query, research, summarize)         │
└────────────────────┬────────────────────────┘
                     │
┌────────────────────▼────────────────────────┐
│              Agent Orchestrator              │
│   (Claude — plans, retrieves, synthesizes)   │
└──────┬──────────────────────────┬───────────┘
       │                          │
┌──────▼──────┐           ┌───────▼──────────┐
│  Retrieval  │           │   Vector Store   │
│   Layer     │           │  + Metadata DB   │
│ Congress.gov│           │   (ChromaDB)     │
│ GovInfo.gov │           └──────────────────┘
│  US Code    │
└──────┬──────┘
       │
┌──────▼──────┐
│   Parser    │
│  (USLM XML  │
│   → chunks  │
│   + sidecar)│
└─────────────┘
```

### Key Components

- **Retrieval Layer** — API clients for Congress.gov and GovInfo.gov; handles pagination, authentication, and lazy cross-reference fetching
- **Parser** — USLM XML → structured section tree → chunks with metadata sidecars; PDF fallback for documents not available in XML
- **Vector Store** — ChromaDB (local); stores chunks with full metadata for filtered retrieval
- **Agent Orchestrator** — Claude (claude-sonnet-4-6); given tools to search the KB, retrieve new documents, and synthesize answers
- **CLI Interface** — command-line entry point for research sessions

---

## Output Format

### Research Brief (per bill)

```
BILL: H.R. XXXX — [Short Title]
STATUS: [Current status]
SPONSOR: [Name, Party, State]
INTRODUCED: [Date]

PLAIN SUMMARY
[2-3 sentence plain English overview]

KEY SECTIONS
Section X: [Title]
  WHAT IT SAYS: "[Verbatim quote]" — Section X(a)(1)
  SO WHAT: [Plain-language explanation of impact]
  AFFECTS: [Population segment, if determinable]

CROSS-REFERENCES RESOLVED
  [Prior law section] — retrieved and summarized

CLAIMS CHECKED (if applicable)
  Claim: "[Quote]" — [Source]
  Verdict: [Supported / Contradicted / Partially supported]
  Evidence: "[Exact bill text]" — Section X(b)
```

---

## Future Possibilities

These are not current requirements. They are recorded here so they are not lost.

- **Claim ingestion** — paste a quote from a press conference or hearing; the tool checks it against the bill text
- **YouTube transcript analysis** — pull transcripts from political commentary channels; identify claims about legislation; cross-check against KB
- **Amendment tracking** — as a bill moves through Congress and is amended, track what changed between versions
- **Impact estimation** — for provisions affecting named programs (Medicare, SNAP, VA), pull enrollment/coverage data to quantify "who is affected"
- **Multi-bill comparison** — compare two versions of a bill, or a House vs Senate version
- **Public hosting** — if resources and interest warrant, a hosted version of this tool for general public use

---

## What This Is Not

This project is not advocacy. It does not have a political position. It does not argue that legislation is good or bad. It argues that citizens deserve to know what is actually in the laws that govern them — and that with modern tools, there is no longer any excuse for that information to be inaccessible.

The measure of success is simple: a person who watches a video produced with this tool should be able to say, with confidence, *"I know what that bill actually says."*

---

*Document version: 0.1 — Initial concept*
*Last updated: 2026-04-21*
