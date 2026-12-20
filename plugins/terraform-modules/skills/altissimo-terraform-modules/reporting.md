# Reporting a bug or requesting a feature

Each module has its own GitHub repository with issues turned on. Filing an issue there is
the way to report a bug, ask for a feature or ask a question.

| Module (`source =`) | Repository |
| ------------------- | ---------- |
| `altissimo-hq/<name>/google` | `altissimo-hq/terraform-google-<name>` |
| `altissimo-hq/organization/github` | `altissimo-hq/terraform-github-organization` |
| `altissimo-hq/group/google` | Issues are off on the fork. Report it to Google's upstream module, [terraform-google-modules/terraform-google-group](https://github.com/terraform-google-modules/terraform-google-group/issues), unless it's about the fork's `initial_group_config` change |

Problems with this skill itself go to
[altissimo-hq/agent-skills](https://github.com/altissimo-hq/agent-skills/issues).

## Before filing

1. **Upgrade first.** Check the latest version on the registry (see SKILL.md) and
   reproduce on it; the fix may already be released.
2. **Search open and closed issues:**
   `gh issue list -R altissimo-hq/<repo> --state all --search "<keywords>"`.
3. **Make it reproducible.** Reduce the config to the smallest module block that shows the
   problem.
4. **Remove anything private.** Issues are public: replace project IDs, billing account
   IDs, org IDs, domains, emails, tokens and IPs with placeholders before posting. Never
   paste state files or full plan output.

## What to include

- module and version, Terraform version, provider versions (`terraform version`);
- the reduced module block;
- what you expected and what happened: the relevant part of the plan or the exact error;
- for a feature: the use case first, then the input or behavior you'd like.

## Filing it with gh

Show the person the title and body and get their OK before you file it: an issue is
public and is posted under their GitHub account.

```bash
gh issue create -R altissimo-hq/terraform-google-project \
  --title "iam_policy: <short description>" \
  --body-file issue.md
```

If you can fix it, a pull request is welcome too: fork the repository, keep the change
small, run `terraform fmt` and `terraform validate`, and describe the plan impact for
existing users (does upgrading change or replace anything?).
