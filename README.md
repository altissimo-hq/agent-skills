# Altissimo agent skills

Public [agent skills](https://agentskills.io) for Altissimo's open-source projects, packaged
as plugins for Claude Code, OpenAI Codex and Google Antigravity. Install one and your
coding agent knows how to use our modules well: which one fits a job, how they work
together, what can surprise you, and how to report a problem.

| Plugin | What it gives an agent |
| ------ | ---------------------- |
| [`terraform-modules`](plugins/terraform-modules/skills/altissimo-terraform-modules/SKILL.md) | Altissimo's Terraform modules for Google Cloud and GitHub ([`altissimo-hq` on the Terraform Registry](https://registry.terraform.io/namespaces/altissimo-hq)): a catalog, usage rules, the behaviors to watch for (authoritative IAM policies, APIs disabled on removal) and how to file issues |

The skills point agents at the registry and each module's repository for versions and
inputs, rather than copying them, so they stay correct as the modules change.

## Install

### Claude Code

```
/plugin marketplace add altissimo-hq/agent-skills
/plugin install terraform-modules@altissimo-skills
```

### OpenAI Codex

```
codex plugin marketplace add https://github.com/altissimo-hq/agent-skills.git
codex plugin add terraform-modules@altissimo-skills
```

Update later with `codex plugin marketplace upgrade`.

### Google Antigravity

Clone this repository and install the plugin:

```
agy plugin install ./plugins/terraform-modules
```

### Any other agent

Each skill is a plain `SKILL.md` folder following the open Agent Skills format. Copy
`plugins/terraform-modules/skills/altissimo-terraform-modules/` into your agent's skills
directory (for example `~/.claude/skills/` or `~/.agents/skills/`).

## Layout

```
.claude-plugin/marketplace.json          # Claude Code marketplace catalog
.agents/plugins/marketplace.json         # OpenAI Codex marketplace catalog
plugins/<name>/
  .claude-plugin/plugin.json             # Claude Code plugin manifest
  .codex-plugin/plugin.json              # OpenAI Codex plugin manifest
  .antigravity-plugin/plugin.json        # Antigravity plugin manifest
  skills/<skill>/SKILL.md                # the skill, plus any files it links to
scripts/check_plugins.py                 # checks the three manifests and catalogs agree
```

## Issues and contributions

Found a mistake in a skill, or want one for another Altissimo project? Open an issue in
[this repository](https://github.com/altissimo-hq/agent-skills/issues). Problems with a
module itself go to that module's repository; the `terraform-modules` skill explains where.

Pull requests are welcome. Bump the plugin's `version` in all three `plugin.json` files
with each change. Before opening the PR, run `claude plugin validate .` and
`python3 scripts/check_plugins.py`; CI runs both on every pull request.

## License

[Apache-2.0](LICENSE)
