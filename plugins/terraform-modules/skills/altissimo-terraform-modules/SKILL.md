---
name: altissimo-terraform-modules
description: "Use Altissimo's open-source Terraform modules (registry namespace altissimo-hq) correctly: which module fits a job, how to wire them together, the behaviors that can surprise you (authoritative IAM policies, APIs disabled on removal, quota projects with user credentials, importing existing groups, write-only secrets, two-phase BigQuery billing export views, choosing between Cloud Build connection modules), and how to report a bug or request a feature. Use when a Terraform config uses or might use an altissimo-hq module (project, folders, billing-account, billing-export-views, organization, dns-zone, group, secrets, cloudbuildv2-connection, developer-connect, cloudbuild-notifier, github organization), when writing or reviewing a source = \"altissimo-hq/...\" block, when a plan from one of these modules shows unexpected changes, or when someone wants to file an issue against one."
---

# Altissimo Terraform modules

Altissimo publishes Terraform modules for Google Cloud and GitHub on the public Terraform
Registry under the `altissimo-hq` namespace. Each module is a small, opinionated wrapper
around one job, used in production for Altissimo's own infrastructure and its clients'.

## Never trust a copied version or input list

This skill describes what each module is for and how it behaves. It deliberately does not
list versions or every input, because those change. Before you write or change a module
block, read the current facts:

```bash
# every module in the namespace, with its latest version
curl -s "https://registry.terraform.io/v1/modules?namespace=altissimo-hq&limit=50" \
  | jq -r '.modules[] | "\(.namespace)/\(.name)/\(.provider)  \(.version)  \(.source)"'

# one module: all versions, and its inputs and outputs for the latest
curl -s https://registry.terraform.io/v1/modules/altissimo-hq/project/google/versions
curl -s https://registry.terraform.io/v1/modules/altissimo-hq/project/google | jq '.root.inputs, .root.outputs'
```

The source repo is `github.com/altissimo-hq/terraform-<provider>-<name>`; its `README.md`
and `variables.tf` are the reference for inputs. The registry web page can lag behind the
API after a release; trust the API.

## The catalog

| Module (`source =`) | Use it to | Details |
| ------------------- | --------- | ------- |
| `altissimo-hq/project/google` | Create a GCP project with its APIs, service accounts and, optionally, an authoritative project IAM policy | [modules.md#project](modules.md#project) |
| `altissimo-hq/folders/google` | Create folders under an org or folder, each with an authoritative IAM policy | [modules.md#folders](modules.md#folders) |
| `altissimo-hq/billing-account/google` | Manage an existing billing account's budgets and, optionally, its IAM policy | [modules.md#billing-account](modules.md#billing-account) |
| `altissimo-hq/billing-export-views/google` | Set up consumer-side BigQuery Authorized Datasets and Authorized Views over centralized or reseller-hosted Cloud Billing exports | [modules.md#billing-export-views](modules.md#billing-export-views) |
| `altissimo-hq/organization/google` | Manage an existing GCP organization: IAM, audit logs, folders (up to 2 levels), Org Policy v2 (live/dry-run + overrides), Essential Contacts, Cloud Session Controls, Resource Manager tags, and org log sinks — plus data-only `modules/presets` | [modules.md#organization](modules.md#organization) |
| `altissimo-hq/dns-zone/google` | Create a public or private Cloud DNS zone and manage all user-creatable Cloud DNS record types | [modules.md#dns-zone](modules.md#dns-zone) |
| `altissimo-hq/secrets/google` | Manage a project's Secret Manager secrets, per-secret IAM, optional versions (standard, write-only, or generated passwords) and unmanaged-secret drift | [modules.md#secrets](modules.md#secrets) |
| `altissimo-hq/group/google` | Manage Cloud Identity groups and memberships, including groups imported from outside Terraform (a fork of Google's group module) | [modules.md#group](modules.md#group) |
| `altissimo-hq/cloudbuildv2-connection/google` | Connect GitHub repositories to Cloud Build (2nd gen); needed for manual, Pub/Sub or webhook triggers on a connected repository | [modules.md#cloudbuildv2-connection](modules.md#cloudbuildv2-connection) |
| `altissimo-hq/developer-connect/google` | Connect GitHub repositories to Cloud Build or Firebase App Hosting through Developer Connect; what Altissimo uses for new setups | [modules.md#developer-connect](modules.md#developer-connect) |
| `altissimo-hq/cloudbuild-notifier/google` | Send Cloud Build results to Slack with Google's Cloud Build notifier on Cloud Run | [modules.md#cloudbuild-notifier](modules.md#cloudbuild-notifier) |
| `altissimo-hq/organization/github` | Manage a whole GitHub organization: settings, members, teams, repositories, Pages | [modules.md#github-organization](modules.md#github-organization) |

How they fit together: `organization/google` (v5+) manages organization-level governance
(IAM, audit configs, up to 2 levels of folders, org policies, Essential Contacts, Cloud
Session Controls, tags, and org log sinks), optionally paired with its data-only
`modules/presets` submodule for standard baselines. Use `folders` when you need deeper
folder hierarchies, `project` once per project (one Terraform config per project works
well), `secrets` for a project's Secret Manager secrets and per-secret IAM,
`billing-account` for the billing account, `billing-export-views` for consumer-side
BigQuery billing views over a central or reseller export, `group` for the Cloud Identity
groups you grant roles to, and `dns-zone` per domain. `developer-connect` or
`cloudbuildv2-connection` and `cloudbuild-notifier` go in the project that runs your
builds.

## Rules that apply to every module

1. **Pin an exact version** (`version = "1.0.17"`, not `~> 1.0`) and let Renovate or
   Dependabot propose upgrades. Read the release notes on GitHub before bumping, then plan.
   The module READMEs show `~> X.Y` in their examples only to illustrate; pin exactly in
   real configs.
2. **Plan before you apply, and read the plan.** Several modules set *authoritative* IAM
   policies: anything not in your config is removed. Say how many resources are added,
   changed and destroyed, and call out every destroy and every IAM binding removed.
3. **Adopting existing resources:** `import` them (an `import` block or
   `terraform import`) and use `moved` blocks or `terraform state mv` when you rename or
   restructure. Never let a plan destroy and recreate a project, folder, zone or group to
   get it under Terraform.
4. **The modules use your providers.** None declares its own `provider` block, so pass
   credentials, impersonation and quota-project settings on your provider (an aliased one
   with `providers = { ... }` when only one module needs them). Several 2.0.0 releases
   made this change; read their release notes when upgrading from 1.x.
5. **Read the module's code when behavior surprises you.** These modules are small, so
   the source answers most questions faster than guessing.

## Reporting a bug or asking for a feature

Issues are welcome on each module's GitHub repo. See [reporting.md](reporting.md) for
where to file, what to include and how to file it with `gh`. Before filing, check you're
on the latest version and search the existing issues.
