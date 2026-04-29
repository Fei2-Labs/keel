# Skill Creator

Create new Keel skills that extend the assistant's capabilities.

## What is a Skill?

A skill is a folder containing:
- `SKILL.md` — Markdown instructions that get injected into the system prompt when the skill is active
- `tools.json` (optional) — Additional tool schemas the skill provides

Skills live in your data directory under `skills/{skill-name}/`.

## How to Create a Skill

When the user asks to create a skill, follow these steps:

1. **Clarify the purpose**: Ask what the skill should do if not clear
2. **Choose a name**: lowercase, hyphenated (e.g. `weekly-report`, `risk-analyzer`)
3. **Write the SKILL.md**: Clear instructions for the assistant, including:
   - What the skill does (first paragraph = description shown in skill list)
   - When to use it
   - Step-by-step instructions or templates
   - Example outputs if helpful
4. **Define tools** (optional): If the skill needs custom tools, define them in `tools.json`
5. **Save**: Use the `create_skill` tool to save it

## SKILL.md Best Practices

- First non-heading line becomes the skill's description in listings
- Be specific and actionable — the LLM follows these instructions literally
- Include example formats/templates when the skill produces structured output
- Keep it under 2000 words — shorter skills are more reliable
- Use markdown headers to organize sections

## tools.json Format

```json
[
  {
    "type": "function",
    "function": {
      "name": "my_tool_name",
      "description": "What this tool does",
      "parameters": {
        "type": "object",
        "properties": {
          "param1": {"type": "string", "description": "..."}
        },
        "required": ["param1"]
      }
    }
  }
]
```

## Example Skill

A skill called `standup-report` with SKILL.md:

```markdown
# Standup Report Generator

Generate daily standup reports from project data.

## When to Use
When the user asks for a standup, daily update, or "what did we do yesterday".

## Format
For each active project, produce:
- **Yesterday**: Key completions from recent episodes
- **Today**: Top 3 priorities from tasks.md
- **Blockers**: Open risks from raid.md with status "Open"

Keep each section to 2-3 bullet points. Be concise.
```
