---
name: refactor-docs
description: Refactors project documentation files into a minimal root file plus topic-specific follow-up docs using progressive disclosure. Use when cleaning up, splitting, or reviewing guidance docs — or when a file has grown into a "ball of mud" with contradictions, bloat, and stale instructions.
version: 1.0.0
license: MIT-0
metadata:
  category: "developer-tools"
  author: "Feifei Kosonen"
  tags:
    - documentation
    - refactoring
    - progressive-disclosure
    - ai-config
---

<objective>
Refactor project documentation so the root file stays small, stable, and broadly useful while detailed guidance moves into focused follow-up docs. The skill helps identify contradictions, separate essentials from bloat, and produce a clearer instruction hierarchy that is easier for agents to follow.
</objective>

<quick_start>
1. Identify whether the user wants a review, a rewrite proposal, or an in-repo refactor.
2. Read the current doc content and classify each instruction as root-essential, topic-specific, conflicting, redundant, vague, or stale.
3. Keep only universal instructions in the root file, move the rest into topic docs, and surface any contradictions before editing.
</quick_start>

<essential_principles>
<principle name="keep-root-minimal">
The root doc should contain only what applies to every task: a one-line project description, package manager expectations if non-default, non-standard build or typecheck commands, and truly universal constraints.
</principle>

<principle name="resolve-conflicts-first">
If two instructions disagree, do not silently merge them. Surface the conflict, explain the tradeoff briefly, and ask the user which version to keep before rewriting.
</principle>

<principle name="group-by-purpose">
Move remaining guidance into separate files grouped by topic or behavior, not by author, chronology, or file location.
</principle>

<principle name="delete-bloat">
Flag redundant, vague, self-evident, or outdated instructions for deletion instead of preserving them in a new location.
</principle>

<principle name="prefer_progressive_disclosure">
Keep the root file as a router into narrower guidance. Detail belongs in follow-up docs that are only read when relevant.
</principle>
</essential_principles>

<intake>
Ask the user which mode they want:
1. Review only
2. Propose a rewrite
3. Apply the refactor in the repo

If the user already gave enough context, skip extra questions and go straight to the matching workflow.
</intake>

<routing>
<mode name="review-only">workflows/audit-docs.md</mode>
<mode name="propose-rewrite">workflows/audit-docs.md</mode>
<mode name="apply-refactor">workflows/refactor-docs.md</mode>
</routing>

<reference_index>
All shared guidance lives in references/:

**Principles and heuristics:** references/principles.md
</reference_index>

<workflows_index>
<workflow name="audit-docs.md">Review a documentation file, classify instructions, and propose a minimal split.</workflow>
<workflow name="refactor-docs.md">Inspect the repo and rewrite documentation files in place.</workflow>
</workflows_index>

<success_criteria>
The skill is complete when it can consistently:
- identify contradictions before rewriting
- keep root doc content minimal
- split topic-specific guidance into separate docs
- flag redundant, vague, and stale instructions for deletion
- produce a clear proposed file structure or apply it in the repo
</success_criteria>

<automated_behavior>
This skill also runs automatically post-session (after crystallize) on files in
`projects/*/docs/` and `memory/L3_sops/` that exceed 150 lines. The automated
mode splits at `##` boundaries, creates a same-name subdirectory, and rewrites
the original as a router file. Notifications are logged to `memory/notifications.md`.
</automated_behavior>
