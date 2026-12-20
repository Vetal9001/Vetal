# FOX MEDIA — Project Continuity and Decision Log

**Status:** owner-approved operating rule  
**Purpose:** preserve project decisions and implementation state in GitHub so work can resume without reconstructing context from chat history.

## Source of truth

GitHub is the durable source of truth for FOX MEDIA project work. Chat is the working interface; it is not the only record of decisions. Before continuing an existing task, consult the relevant project documents, current branch and open pull requests rather than relying only on conversational recollection.

## What must be recorded

For every material project discussion or decision, update the relevant project documentation in the same working session whenever practical. Record:
- the decision or requirement in clear, reusable language;
- its rationale when that affects future choices;
- constraints, approvals and explicit non-approvals;
- status: proposed, approved, implemented, blocked, superseded or pending owner input;
- affected files, branch, commit or pull request when implementation occurs;
- unresolved questions and the next required input.

This includes character design and behaviour, visual direction, story and editorial rules, production standards, tool and architecture choices, quality gates, publishing permissions, budgets, privacy boundaries and workflow changes.

## What not to store by default

Do not copy entire chat transcripts. Store the durable project knowledge, not conversational filler. Do not place unrelated personal conversation, credentials, access tokens, private account identifiers or sensitive personal information in the repository. Owner-supplied media should not be committed unless the owner explicitly approves that specific upload. Summarize only the project-relevant observations from approved reference media.

## Update workflow

1. Identify the relevant source-of-truth document before making a change.
2. Check the current branch and fetch the latest file version before editing.
3. Add the decision to the most relevant document; avoid creating duplicate competing specifications.
4. Update this log or a focused decision record when the change affects multiple workstreams or future operating rules.
5. Record the resulting commit SHA and PR link/status in the chat response. Never claim a change, test, CI run, merge or publication unless verified.
6. If a conversation produces a material project decision but no repository write is possible, explicitly mark it **not yet recorded in GitHub** and carry it forward as a pending documentation task.
7. At the end of a substantial work session, leave a concise handoff: completed work, exact repository locations, current branch/PR, verification state, open issues and next action.

## Approval and safety boundaries

Documentation of a request is not authorization to execute unrelated actions. Preserve all existing owner-approval gates. In particular, do not merge, deploy, publish, connect accounts, upload private media, spend money, enable paid services or change access permissions without the required explicit approval. The standing project budget remains 0 EUR unless the owner changes it explicitly.

## Continuity rule for assistants and agents

At the start of work, read this document and the relevant design, character, production and decision records. At the end, write back every new durable project decision and implementation result. If context is incomplete, report the gap rather than inventing prior decisions. Keep documents concise, internally consistent and actionable.
