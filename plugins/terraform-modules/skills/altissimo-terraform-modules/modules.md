# Module details

What each module is for, what it needs and what can surprise you. Inputs and versions are
on the registry (see SKILL.md); this file covers behavior.

## project

`altissimo-hq/project/google`: creates one GCP project, enables its APIs, creates its
service accounts and sets its IAM policy.

```hcl
module "project" {
  source          = "altissimo-hq/project/google"
  version         = "<latest>"
  project_id      = "example-prod"
  billing_account = "000000-000000-000000"
  folder_id       = "123456789012"   # or org_id, exactly one of the two
  deletion_policy = "PREVENT"
  gcloud_command  = "gcloud"         # optional: reports drift, see below

  services = ["run.googleapis.com", "secretmanager.googleapis.com"]

  service_accounts = {
    app = { display_name = "App runtime", roles = ["roles/secretmanager.secretAccessor"] }
  }

  # optional; leave it out to leave the project's IAM alone
  iam_policy = {
    "roles/owner" = ["group:admins@example.com"]
    "roles/run.serviceAgent" = [
      "serviceAccount:service-PROJECT_NUMBER@serverless-robot-prod.iam.gserviceaccount.com",
    ]
  }
}
```

- **`iam_policy` is optional, and authoritative when set.** Since 2.0.0 it defaults to
  `null`: the module leaves the project's IAM policy alone and grants each service
  account's `roles` one binding at a time (`google_project_iam_member`). When you set it,
  even to `{}`, the module sets the project's whole IAM policy from `iam_policy` plus the
  service accounts' `roles`, and any binding not in your config, including ones Google
  adds for service agents when you enable an API, is removed on the next apply.
- **Upgrading from 1.x:** 1.x defaulted to `{}` (authoritative). A config that left
  `iam_policy` out now plans to **destroy** `google_project_iam_policy`. Never apply that
  plan: destroying it sets an empty IAM policy on the project, removing every binding and
  locking out anyone without organization-level access. Before the first 2.0 apply, set
  `iam_policy = {}` to keep managing it, or run
  `terraform state rm 'module.<name>.google_project_iam_policy.project[0]'` to stop
  managing it and leave the live policy as it is. A `removed` block doesn't work here,
  because the module still declares the resource (with `count = 0`).
- `PROJECT_NUMBER` and `PROJECT_ID` in member strings are replaced with the project's
  values, so service agent bindings can be written before the project exists.
- When a plan wants to remove a service agent binding from an authoritative policy, the
  usual fix is to add that binding to `iam_policy`, not to drop the module's management
  of IAM. Since 2.0.4, `google_project_iam_policy` waits for `google_project_service.services`
  to finish enabling so API-created service agents already exist on the first apply. Some
  agents (Artifact Registry and Firestore, for example) are created only on first use;
  create those with `google_project_service_identity`, setting
  `project = module.<name>.services["<api>"].project` so each waits for its API, and list
  its `member` in `iam_policy`.
- **Removing an API from `services` disables it**, along with the APIs that depend on it
  (`disable_on_destroy` and `disable_dependent_services` are on). Check what depends on an
  API before taking it out.
- `gcloud_command` (a path to `gcloud`) turns on the `unmanaged_project_services` and
  `unmanaged_service_accounts` outputs: what exists in the project but isn't in your
  config. It runs `gcloud` through `bash` at plan time, so the machine running Terraform
  needs both. Google enables some APIs on its own (for example
  `containeranalysis.googleapis.com` and `oslogin.googleapis.com` with Compute); add them
  to `services` to keep these outputs empty.
- `deletion_policy`: `PREVENT`, `ABANDON` or `DELETE`. Since 3.0.0 it defaults directly to
  `ABANDON` (Terraform forgets the project but doesn't delete it), and the deprecated
  `skip_delete` input and `project_number` output have been removed (use `deletion_policy`
  and `number`).
- `auto_create_network` defaults to `true` (since 3.0.0), deferring to the organization
  policy. Altissimo recommends enforcing `constraints/compute.skipDefaultNetworkCreation`
  on the org so GCP never creates a default network and Terraform does not enable the
  Compute API (`compute.googleapis.com`) to delete a network that does not exist. In orgs
  without that policy, set `auto_create_network = false` if you do not want a default VPC
  network. (Before 3.0.0 it defaulted to `false`.)
- **Upgrading from 2.x (3.0.0):** configs that left `auto_create_network` unset plan an
  in-place `auto_create_network = false -> true` update on existing projects; the Google
  provider ignores this field on update, so it is state-only and does not replace the
  project. Replace `skip_delete = true`/`false` with `deletion_policy = "ABANDON"`/`"DELETE"`,
  and replace `project_number` with `number`.
- When `billing_account` is set, the module adds a `billing` label with the billing
  account ID in lowercase, merged with your `labels`. Before 2.0.3, leaving
  `billing_account` out failed the plan.
- Use the `iam_policy_etag` output, not `project_iam_policy`, to make another resource
  wait until the policy has been applied (with `iam_policy` set). Since 2.0.5, both
  `iam_policy_etag` and `project_iam_policy` are `null` when `iam_policy = null`.

## folders

`altissimo-hq/folders/google`: creates folders under one parent and sets each folder's
IAM policy.

```hcl
module "folders" {
  source  = "altissimo-hq/folders/google"
  version = "<latest>"
  parent  = "organizations/123456789012"   # or folders/<id>

  folders = {
    "Production" = { "group:prod-admins@example.com" = ["roles/resourcemanager.folderAdmin"] }
    "Sandbox"    = {}                                  # no bindings: IAM left alone
  }
}
```

- The map key is the folder's **display name**. Renaming a key replaces the folder, and
  `deletion_protection` (on by default) blocks that. Rename with a `moved` block for
  `google_folder.folders` (the display name then updates in place) **and** one for
  `google_folder_iam_policy.folders` if the folder has bindings; without the second, the
  old key's policy is destroyed and the folder's IAM emptied.
- A folder with bindings gets an **authoritative** IAM policy: bindings not listed are
  removed. A folder with an empty map gets no policy resource, so its IAM is untouched.
- **Removing a folder's last role empties its IAM.** "Untouched" holds only for a folder
  that never had roles. Changing a folder from roles to `{}` plans to destroy its
  `google_folder_iam_policy`, and destroying it sets an empty policy, removing every
  binding. To stop managing it and keep the live bindings, run
  `terraform state rm 'module.<name>.google_folder_iam_policy.folders["<folder>"]'` first.
- A principal with an empty role list (`{ "group:x@example.com" = [] }`) is dropped, and
  a folder left with no principals gets no policy. Before 1.1.1, that case set an empty
  authoritative policy and wiped the folder's IAM, so use 1.1.1 or later.
- Folders are created under a single `parent`. Use one module call per parent for nested
  folders, passing `module.<first>.folders["<name>"].name` (`folders/<id>`) as `parent`.

## billing-account

`altissimo-hq/billing-account/google`: manages an **existing** billing account (it
doesn't create one): its IAM policy and budgets.

- Find the account by `billing_account_id` or by `billing_account_name` (display name);
  give exactly one.
```hcl
# With user credentials, the Billing and Budgets APIs need a quota project.
# Use an aliased provider so the rest of the config isn't billed to it.
provider "google" {
  alias                 = "billing"
  billing_project       = "example-billing"   # has both APIs enabled
  user_project_override = true
}

module "billing_account" {
  source    = "altissimo-hq/billing-account/google"
  version   = "<latest>"
  providers = { google = google.billing }

  billing_account_id = "000000-000000-000000"
  budgets = {
    "Monthly" = { amount = 500 }
  }
}
```

- **`iam_policy` vs `iam_members` (mutually exclusive).**
  - `iam_policy` is **authoritative** (defaults to `null` since 2.0.0, leaving IAM alone):
    when set, it replaces every role on the account, so list every billing admin and user to
    keep, and read the plan.
  - `iam_members` (since 3.0.0) is **additive**: creates one
    `google_billing_account_iam_member` per role/member pair without touching other members
    on the account. Use this when another party also manages IAM on the billing account.
- **Provider settings come from the caller** (since 2.0.0; 1.x had its own provider
  block). With user credentials, pass a provider with `billing_project` and
  `user_project_override = true`. Make it an alias: on the default provider every API call
  in the config is billed to that project, which then needs every API the config uses.
  `count`, `for_each` and `depends_on` work on the module.
- `budgets` is a map of budget display name to settings; since 3.0.0 each is built directly
  with `google_billing_budget` (removing the `project-factory` submodule and its
  `google < 9` ceiling). `amount` is in the account's currency; `projects` takes project
  IDs (resolved to project numbers automatically; empty: the whole account); `services`
  takes service IDs **without** the `services/` prefix. Use `threshold_rules` (since 3.0.0)
  to mix `CURRENT_SPEND` and `FORECASTED_SPEND` rules in one budget, or
  `alert_spent_percents` + `alert_spend_basis` for a uniform list (defaults to 50%, 70% and
  100% of `CURRENT_SPEND`, counting all credits). Alerts go to `alert_pubsub_topic` and
  `monitoring_notification_channels`; set `disable_default_iam_recipients = true` (with at
  least one Pub/Sub topic or notification channel) to suppress default billing-admin/user
  emails. The `budgets` output has each managed budget's resource name.
- **Upgrading from 2.x (3.0.0):** moving from the `project-factory` budget submodule to
  native `google_billing_budget` changes each budget's resource address from
  `module.budget["<name>"].google_billing_budget.budget[0]` to
  `google_billing_budget.budget["<name>"]`. Run `terraform state mv` for each budget before
  applying to upgrade in place without recreating them.
- **Upgrading from 1.x with `iam_policy` left out:** 1.x defaulted it to `{}`, so the plan
  shows the policy resource destroyed. Read the plan; to keep the live policy, run
  `terraform state rm 'module.<name>.google_billing_account_iam_policy.billing_account'`
  before applying.
- `gcloud_command` (optional) lists every budget on the account (`budget_names`) and,
  since 2.2.0, budgets that exist on the account but aren't in your config
  (`unmanaged_budgets`). Only this needs `billing_project_id`, as the gcloud quota project.

## billing-export-views

`altissimo-hq/billing-export-views/google`: sets up the **consumer side** of BigQuery
Authorized Datasets and Authorized Views over a centralized or reseller-hosted GCP Cloud
Billing export, inside an **existing** GCP project (it does not create the project; pair
with `altissimo-hq/project/google` if you also need to create one).

```hcl
module "billing_export_views" {
  source  = "altissimo-hq/billing-export-views/google"
  version = "<latest>"

  project_id = "team-billing-views"

  export_sources = [
    {
      project_id         = "central-billing-exports"
      dataset_id         = "team_billing_export"
      billing_account_id = "012345-6789AB-CDEF01"
    },
  ]

  dataset_owners  = ["group:finops-admins@example.com"]
  dataset_readers = ["group:engineering@example.com"]

  # Day-0 bootstrap: apply with create_views = false first, hand the
  # authorized_dataset output to the payer/reseller admin, then flip to true.
  create_views = true
}
```

- **Two-phase Day-0 bootstrap (`create_views = false`):** BigQuery validates view SQL on
  creation, so a brand-new consumer dataset must exist and be authorized on the source
  export dataset (`target_types = ["VIEWS"]`) — and initial Cloud Billing export rows must
  have materialized the source tables — before views can be created. Apply first with
  `create_views = false`, hand the `authorized_dataset` output
  (`{ project_id, dataset_id }`) to the central FinOps or reseller admin, and flip
  `create_views = true` on the second apply.
- **`location` must match the source export dataset.** Defaults to `"US"` and must match
  every dataset in `export_sources` (for example, `"US"` or `"EU"`), otherwise BigQuery
  rejects cross-location queries and authorized views.
- **Multi-source `UNION ALL` for billing-account migrations:** pass multiple entries in
  `export_sources` to union historical and current billing exports behind stable
  `standard_usage` and `detailed_usage` view names. Table IDs default from
  `billing_account_id` (`gcp_billing_export_v1_<SUFFIX>` and
  `gcp_billing_export_resource_v1_<SUFFIX>` with hyphens replaced by underscores), and can
  be overridden per source with `standard_table_id` / `detailed_table_id`.
- **Optional project filtering (`filter_projects`):** appends
  `WHERE project.id IN (...)` to every source `SELECT` (each entry is validated against
  the GCP project ID regex) so product teams get isolated views inside their own project.
- **Authoritative project IAM (`grant_job_user = false`):** by default,
  `grant_job_user = true` creates additive `google_project_iam_member` bindings granting
  `roles/bigquery.jobUser` on `project_id` to `dataset_readers` and the created reader
  service account. If `project_id` uses an authoritative `google_project_iam_policy` (such
  as `altissimo-hq/project/google` with `iam_policy` set), set `grant_job_user = false`
  and wire the `job_user_members` output into that policy instead.
- **Dataset access & reader service account:** `dataset_owners` and `dataset_readers` take
  `user:`, `group:`, or `serviceAccount:` principals and split `group_by_email` vs
  `user_by_email` automatically; `special_group = "projectOwners"` is always kept as
  `OWNER` so project owners cannot be locked out. By default
  (`create_reader_service_account = true`), a dedicated `billing-reader` service account is
  created with `READER` access on the dataset; pass `reader_service_account_impersonators`
  to grant `roles/iam.serviceAccountTokenCreator` for keyless Looker Studio or analytics
  impersonation.
- **Prerequisites:** `project_id` must already exist with `bigquery.googleapis.com` enabled
  (and `iam.googleapis.com` when `create_reader_service_account = true`).

## organization

`altissimo-hq/organization/google` (v5+): composable, opt-in day-2 governance for an
existing Google Cloud organization — org IAM and audit logging, folders (up to two levels)
with per-folder IAM and tag bindings, Org Policy v2 constraints (live and dry-run) with
per-project/folder overrides, Essential Contacts, Cloud Session Controls, Resource Manager
tags and tag IAM, and organization log sinks. Requires Terraform `>= 1.7` and
`hashicorp/google >= 6.45`.

- **Everything is opt-in by default.** Passing only `domain` (or `org_id` when the caller
  lacks org search permission or the org has multiple domains) creates zero resources.
- **Authoritative vs. additive IAM (and never set an applied `iam_policy` back to
  `null`):**
  - `iam_policy` (`null` by default) is authoritative (`google_organization_iam_policy`):
    any map replaces **every** binding and **every** audit config on the org. A lockout
    guard requires at least one member in `roles/resourcemanager.organizationAdmin` unless
    `allow_empty_org_admin = true`. Memberless roles are filtered out automatically.
  - Changing an already-applied `iam_policy` (on the org, a folder, a subfolder, or a tag)
    back to `null` destroys the `*_iam_policy` resource and writes an **empty** policy on
    GCP. Run `terraform state rm` on that policy resource first to stop managing it safely.
  - `iam_members` (`{}` by default) is additive (`google_organization_iam_member`) and
    mutually exclusive with `iam_policy`; member strings must be known at plan time.
- **Audit logging gotcha:** When `iam_policy` is `null`, `audit_configs = []` leaves
  existing org audit configs untouched and non-empty entries create standalone
  `google_organization_iam_audit_config` resources. **When `iam_policy` is set**,
  `audit_configs` is embedded inside the authoritative IAM policy, so `audit_configs = []`
  **removes any existing org audit configs**. Inspect live audit configs first
  (`gcloud organizations get-iam-policy <ORG_ID> --format=json | jq .auditConfigs`).
- **Folders:** `folders` manages up to two levels (`children`) directly under the org,
  with `folder_deletion_protection` defaulting to `true`, per-folder authoritative
  `iam_policy` or additive `iam_members`, and `tag_bindings` (`tagValues/<id>` or
  `tag:<key>/<value>`). For deeper hierarchies, compose `altissimo-hq/folders/google`
  under a folder created here. Outputs include `folders`, `subfolders`, `folder_ids`
  (`folders/<id>`), and `folder_numbers` (numeric IDs).
- **Org policies (`org_policies`):** Keyed by constraint name without the `constraints/`
  prefix. Supports shorthand rules (`enforce`, `allow_all`, `deny_all`, `allowed_values`,
  `denied_values`, `parameters`), multi/conditional `rules`, `reset`, and `dry_run`
  (`dry_run_spec`, with or without a live `spec`). Per-project and per-folder exceptions
  go under `overrides` (`projects/<id>`, `folders/<id>`, or `folder:<key>`). Overrides do
  not depend on org-level policy creation, so project exceptions can land in parallel or
  first. Existing live policies (for example Google Secure-by-Default constraints) should
  be imported with `import` blocks rather than recreated.
- **Placeholders:** Literal substring replacement applies for `DOMAIN` (IAM members,
  `essential_contacts` keys, `session_control_bindings` keys, `org_policies` values),
  `ORG_ID` (IAM members, `org_policies` values), and `CUSTOMER_ID` (`org_policies`
  values, e.g. `is:CUSTOMER_ID`).
- **Provider quota project & required APIs:** With user credentials (ADC), set
  `billing_project` and `user_project_override = true` on the `google` provider (or
  impersonate a service account) with the APIs for enabled features (`cloudresourcemanager`,
  `orgpolicy`, `essentialcontacts`, `cloudidentity` + `accesscontextmanager`, `logging`).
  Wait ~60–120s after enabling `orgpolicy.googleapis.com` for the first time before
  planning if GCP returns transient `SERVICE_DISABLED` errors.
- **Data-only presets submodule (`altissimo-hq/organization/google//modules/presets`):**
  Zero providers, zero resources, zero state. Outputs ready-to-compose maps:
  `org_policies_baseline`, `org_policies_baseline_dry_run`, `org_policies_strict`,
  `org_policies_strict_dry_run` (with `allowed_contact_domains`,
  `allowed_policy_member_domains` defaulting to `[]` so public Cloud Run/GCS and external
  collaborators aren't blocked unexpectedly, `exclude_org_policies`, and
  `org_policy_overrides`), `iam_policy_gcp_groups` (with role-level union merge via
  `extra_iam_policy`, `exclude_gcp_groups`, `include_domain_project_creator`),
  `audit_configs_all_services`, `audit_configs_admin_read`, `tags_environment`, and
  `session_control_exempt`.
- **Upgrading from v4.x:** v5.0.0 is a greenfield breaking redesign. Cloud Identity group
  creation (`groups`), shared project creation (`projects`), and the Terraform bootstrap
  project (`create_terraform_project`) were removed — manage groups with
  `altissimo-hq/group/google` and projects with `altissimo-hq/project/google`. Existing
  v4.x configs should stay pinned to `~> 4.0` unless migrating with `moved` / `removed` /
  `import` blocks.

## dns-zone

`altissimo-hq/dns-zone/google`: one Cloud DNS managed zone and its records.

```hcl
module "example_com" {
  source       = "altissimo-hq/dns-zone/google"
  version      = "<latest>"
  project_id   = "example-dns"
  dns_name     = "example.com."        # trailing dot
  dnssec_state = "on"

  mx_records    = { "@" = { rrdatas = ["1 smtp.google.com."] } }
  cname_records = { "www" = { rrdatas = ["example.web.app."] } }
  txt_records = {
    "@" = { rrdatas = ["\"v=spf1 include:_spf.google.com ~all\""] }
  }
}
```

- Record keys are relative names; `"@"` is the zone apex. Each value takes `rrdatas`
  and an optional `ttl` (default `default_ttl`, 300).
- **TXT values need their own quotes** inside the string (`"\"v=spf1 ...\""`), and a
  value longer than 255 characters must be split into several quoted strings.
- Targets of `ALIAS`, `CNAME`, `MX`, `NS`, `PTR`, and `SRV` records need the trailing dot.
- The zone's name defaults to `dns_name` with dots replaced by dashes
  (`example-com`). Set `zone_name` when importing a zone that was named differently, or
  the plan will replace the zone.
- Outputs: `name_servers` (to set at your registrar) and, with DNSSEC on, `ds_records`
  (the DS record to give your registrar). Turn DNSSEC on at the registrar only after the
  zone is serving.
- Records the module doesn't manage are left alone; `force_destroy = true` deletes them
  when the zone is destroyed.
- `ns_records` is for delegating subdomains; don't add `"@"`, since Cloud DNS creates the
  apex `NS` and `SOA` records itself (which is why `SOA` has no input). Since 1.2.0, all
  19 user-creatable Cloud DNS record types are supported via per-type maps (`a`, `aaaa`,
  `alias`, `caa`, `cname`, `dnskey`, `ds`, `https`, `ipseckey`, `mx`, `naptr`, `ns`,
  `ptr`, `spf`, `srv`, `sshfp`, `svcb`, `tlsa`, `txt` + `_records`). `alias_records` is
  supported in public zones only (enforced by a precondition); prefer `txt_records` over
  deprecated `spf_records`.
- **Private zones** (since 1.1.0): set `zone_visibility = "private"` and list the VPC
  networks that can resolve it in `private_networks`
  (`projects/<project>/global/networks/<name>`); the plan fails without one. DNSSEC
  applies to public zones only. Before 1.1.0, `zone_visibility` was ignored and every zone
  was public.

## secrets

`altissimo-hq/secrets/google`: manages a project's Secret Manager secrets, per-secret IAM,
optional versions (standard, write-only, or auto-generated passwords) and optional
unmanaged-secret drift detection.

```hcl
module "secrets" {
  source  = "altissimo-hq/secrets/google"
  version = "<latest>"
  project = module.project.services["secretmanager.googleapis.com"].project

  default_labels    = { env = var.env }
  default_accessors = [module.project.service_accounts["app"].member]

  secrets = {
    "stripe-api-key" = {
      labels    = { service = "stripe", type = "api-key" }
      accessors = [module.project.service_accounts["billing"].member]
    }
    "django-secret-key" = {
      generate_password = { length = 50, special = true, wo_version = 1 }
    }
    "sa-key" = {
      is_base64  = true
      wo_version = 1
    }
  }

  secret_values_wo = {
    "sa-key" = google_service_account_key.worker.private_key
  }
}
```

- **Higher version floor than the rest of the suite:** requires Terraform `>= 1.11`,
  `hashicorp/google >= 7.0`, and `hashicorp/random >= 3.7.1` so write-only secret versions
  (`secret_data_wo`) and ephemeral generated passwords work natively.
- **Container-only by default.** Leaving out `generate_password`, `wo_version`, and
  `secret_values` creates only the `google_secret_manager_secret` container so third-party
  credentials stay out of Terraform state and are populated out-of-band with
  `gcloud secrets versions add`.
- **Keep payloads out of state with write-only versions.** Set `generate_password.wo_version`
  for an ephemeral `random_password` (never stored in state) or set `wo_version` on the
  secret alongside `secret_values_wo[secret_id]` (an `ephemeral = true` input). Increment
  `wo_version` to rotate. Omitting `generate_password.wo_version` creates a standard
  `random_password` exposed in the sensitive `generated_passwords` output when another
  Terraform resource (such as `google_sql_user`) needs to read it.
- **IAM is authoritative per `(secret, role)` by default (`authoritative_iam = true`).**
  Each managed `(secret, role)` pair uses `google_secret_manager_secret_iam_binding`,
  removing console-added members on that role. Set `authoritative_iam = false` for
  additive `google_secret_manager_secret_iam_member` grants. `accessors` and
  `default_accessors` merge into `roles/secretmanager.secretAccessor`; use `iam` for
  additional roles (`viewer`, `admin`, `secretVersionAdder`, etc.).
- **Zero-downtime rotation:** managed `google_secret_manager_secret_version` resources use
  `lifecycle { create_before_destroy = true }`.
- **Unmanaged secret drift is opt-in.** Set `list_unmanaged_secrets = true` (and
  optionally `unmanaged_secrets_filter`) to populate `output.unmanaged_secrets` via the
  native `data.google_secret_manager_secrets` data source (no `gcloud` required). Leave it
  `false` on first apply when `secretmanager.googleapis.com` is being enabled in the same
  plan.
- **Migrating existing secrets without losing versions:** move containers to
  `module.<name>.google_secret_manager_secret.this["<secret_id>"]` and bindings to
  `module.<name>.google_secret_manager_secret_iam_binding.this["<secret_id>:<role>"]`.

## group

`altissimo-hq/group/google`: Cloud Identity groups and their owners, managers and members.
It's a fork of Google's
[terraform-google-modules/group/google](https://registry.terraform.io/modules/terraform-google-modules/group/google),
kept in sync with it, with one change: it ignores changes to `initial_group_config`. Its
version line is its own (1.x here, 0.x upstream), and it requires the Google provider
`>= 6.0, < 9`.

- **Why it exists: to manage groups Terraform didn't create.** On upstream, importing an
  existing group makes the next plan replace it
  (`initial_group_config = "EMPTY" # forces replacement`): the value is never read back
  from Google, so it's null in state, and the provider treats any change as replace-only.
- **Which to use:** if Terraform creates all your groups, upstream works the same, and
  switching is a `source` and `version` change. Use the fork if you import groups or
  already have imported groups in state; moving those to upstream would plan a
  replacement.
- Import into the module with
  `import { id = "groups/<group id>" to = module.<name>.google_cloud_identity_group.group }`.
- With user credentials (ADC), the Cloud Identity API needs a quota project:
  set `user_project_override = true` and `billing_project` on the provider.
- The module manages **groups and membership only, not group settings** (who can post,
  who can join, moderation). Groups created through the Cloud Identity API get
  "only people in the domain can post", so a group that should receive mail from outside
  the domain needs its posting setting changed in the Admin console, Google Groups or with
  the Groups Settings API. Terraform won't change it back.
- Each membership is its own resource: removing someone from `owners`, `managers` or
  `members` removes them from the group, while members added outside Terraform are left
  alone (and not reported).

## cloudbuildv2-connection

`altissimo-hq/cloudbuildv2-connection/google`: a Cloud Build (2nd gen) connection to
GitHub, plus a linked repository resource for each repository you list.

- **Maintained, alongside `developer-connect`** (deprecated in 1.0.x, not since 1.1.0).
  Google supports both Cloud Build repositories (2nd gen) and Developer Connect; only 1st
  gen is legacy. Use this module when a trigger on a connected repository has to be
  manual, Pub/Sub or webhook, which Developer Connect repositories don't support. Use
  `developer-connect` for Firebase App Hosting, or by default for new setups (Altissimo's
  choice). Both modules connect GitHub only; Cloud Build 2nd gen supports GitLab and
  Bitbucket too, so that isn't a reason to pick one. The inputs are nearly the same (`connection_id`
  replaces `github_connection_name`), but the two use different GitHub Apps, so moving
  needs the Developer Connect app installed and its own installation ID.

- Needs the [Google Cloud Build](https://github.com/apps/google-cloud-build) GitHub App
  installed on the GitHub account or org, once, in the browser. Its installation ID
  (`github_app_installation_id`) is the number at the end of the app's
  **Configure** URL under `https://github.com/settings/installations` or
  `https://github.com/organizations/<org>/settings/installations`.
- Needs a **classic** personal access token in Secret Manager (`repo` and `read:user`,
  plus `read:org` for an org install). Fine-grained tokens aren't supported.
- `create_secret = true` creates the secret and grants the Cloud Build service agent
  access to it, but **you add the token as a secret version yourself**. The connection
  points at that version (`latest` by default), so the first apply fails until it exists.
- With an existing secret (`create_secret = false`), grant
  `roles/secretmanager.secretAccessor` on it to
  `service-<PROJECT_NUMBER>@gcp-sa-cloudbuild.iam.gserviceaccount.com` yourself.
- Without the app install and the token, the connection waits at `PENDING_INSTALL_APP` or
  `PENDING_USER_OAUTH`, and finishing it in the console makes Google create its own token
  secret in the project. Set both up first and no browser step is needed per project.
- `region` defaults to the provider's region (since 1.1.0; before, it defaulted to `""`).
  If neither is set, the plan fails with a precondition asking for one. Triggers must be in
  the connection's region.
- `repositories` are repository names under `github_login`. A trigger refers to one with
  `repository_event_config { repository = module.<name>.repository_ids["<repo>"] }`.
- Outputs (1.2.0): `connection_id`, `connection_name`, `service_agent_email`,
  `repository_ids` and `oauth_token_secret_version`. Optional `secret_labels` (1.2.0)
  merges onto the default labels when `create_secret = true`.
- Uses the GA `google` provider (since 1.2.0; 1.1.x used `google-beta`) and requires
  Terraform `>= 1.3` and `google >= 6.0`. Configs created with 1.1.x (`google-beta`)
  should be planned after upgrading to confirm provider references update cleanly.
- 1.1.0 removed a data source that read the token secret: on 1.0.x with
  `create_secret = true`, it failed the first apply before the token existed, and later
  copied the token into Terraform state. Upgrade to 1.1.0.

## developer-connect

`altissimo-hq/developer-connect/google`: the same idea through Developer Connect, whose
connections Firebase App Hosting can use as well as Cloud Build. GitHub only. Altissimo uses
it for new setups.

- **One manual step, once per GitHub account or org:** install the Developer Connect
  GitHub App. Apply without `github_app_installation_id`, open the
  `installation_state.action_uri` output in a browser and install the app, then take the
  installation ID from the app's **Configure** URL (under
  `https://github.com/settings/installations` or
  `https://github.com/organizations/<org>/settings/installations`) and pass it as
  `github_app_installation_id`. After that every project is pure Terraform. Without the ID
  the connection waits at `PENDING_INSTALL_APP`.
- This is a different app from the Cloud Build one `cloudbuildv2-connection` uses;
  installing one doesn't install the other.
- `github_app` defaults to `DEVELOPER_CONNECT` (since 2.0.0; 1.x defaulted to `FIREBASE`).
  Only `DEVELOPER_CONNECT` and `FIREBASE` are accepted. A 1.x caller that relied on the
  old default must set `github_app = "FIREBASE"` when upgrading.
- Needs a **classic** personal access token in Secret Manager (`repo` and `read:user`,
  plus `read:org` for an org install; `repo`, `user` and `read:org` is tested).
  Prefer a **dedicated machine user's** token: the connection acts as the token's owner
  and breaks when that person leaves or loses admin access.
  `create_secret = true` creates the secret and grants the Developer Connect service agent
  access, but the token version is yours to add. With `create_secret = false`, grant
  `roles/secretmanager.secretAccessor` on your existing secret to the service agent
  yourself.
- Creates the Developer Connect service identity
  (`service-<PROJECT_NUMBER>@gcp-sa-devconnect.iam.gserviceaccount.com`) and waits for it
  and the secret grant before creating the connection.
- If the project's IAM is authoritative (the `project` module's `iam_policy`, or any
  `google_project_iam_policy`), list `roles/developerconnect.serviceAgent` for that
  service agent, or the next apply strips it.
- **Cloud Build triggers:** point `google_cloudbuild_trigger` at a repository link with
  `developer_connect_event_config { git_repository_link = ... }`, and give the trigger's
  service account `roles/developerconnect.readTokenAccessor` so builds can fetch the code.
- Outputs: `connection_id`, `connection_name`, `installation_state` (with `stage` and
  `action_uri`), `service_agent_email`, `repository_ids` and `oauth_token_secret_version`.
  Optional `secret_labels` (2.1.0) merges onto the default labels when `create_secret = true`.
- `region` defaults to the provider's region; with neither set, the plan fails with a
  precondition saying so (2.0.1). `repositories` are names under `github_login`.
- Uses the GA `google` provider and needs `google` and `google-beta` `>= 6.16.0`.
  Configs created with 1.x (`google-beta`) should be planned after upgrading to confirm
  there are no changes.

## cloudbuild-notifier

`altissimo-hq/cloudbuild-notifier/google`: deploys Google's Cloud Build Slack notifier to
Cloud Run v2, fed by the `cloud-builds` Pub/Sub topic through a push subscription.

Since 3.0.0, the module creates the topic and hardened config bucket by default
(`create_pubsub_topic`, `create_bucket`, with `uniform_bucket_level_access = true` and
`public_access_prevention = "enforced"`), dedicated runtime (`cloud-build-notifier`) and
invoker (`cloud-build-notifier-invoker`) service accounts (overridable via optional
`runtime_service_account` and `service_account`), `roles/storage.objectViewer` on the
config bucket, `roles/secretmanager.secretAccessor` on the webhook secret, the config and
template objects, the Cloud Run v2 service, and the invoker's `roles/run.invoker`. You
provide (see the README's "Before you apply"):

- the Slack webhook URL in a Secret Manager secret (added by hand, so it stays out of
  state);
- Cloud Run, Pub/Sub, Cloud Build, Secret Manager, and IAM APIs enabled (the Compute
  Engine API is no longer needed since 3.0.0);
- if `create_bucket = false`, `roles/storage.objectViewer` on the existing bucket for the
  `runtime_service_account` output;
- only where Pub/Sub was enabled on or before 2021-04-08: `roles/iam.serviceAccountTokenCreator`
  for the Pub/Sub service agent.

- `filter` is a CEL expression choosing which builds notify (by default success, failure
  and timeout).
- The built-in template assumes **GitHub triggers** (`REPO_FULL_NAME`, `BRANCH_NAME`,
  `COMMIT_SHA`). Its trigger link uses `trigger_region` (default `region`; `global` for
  global triggers); before 2.1.0 it was hard-coded to `us-central1`.
- **Changing the config or template replaces the Cloud Run service** (and its invoker
  grant; `deletion_protection` is `false` so Terraform can replace it): expect a short
  gap in notifications.
- **The image is pinned to a `sha256` digest by default** (since 3.0.0), tracked via
  Renovate so image bumps are explicit releases and plans rather than silent changes on
  the next unrelated deploy.
- One notifier per project by default; to run a second one, set `subscription_name` and
  `service_name` and pass `runtime_service_account` and `service_account` (since the
  default service account IDs are fixed).
- **Provider settings come from the caller** (since 2.0.0; 1.x had its own provider
  block and always used Application Default Credentials), and the minimum `google`
  provider version is `>= 6.0` (since 3.0.0). Resources set `project = var.project_id`,
  and `count`, `for_each` and `depends_on` work on the module.
- **Upgrading from 2.x (3.0.0):** `google_cloud_run_service` is replaced by
  `google_cloud_run_v2_service` (brief gap in notifications), a dedicated runtime SA
  takes over bucket/secret access (remove the old manual secret grant on the Compute
  Engine default SA afterward), and configs already passing `service_account` keep using
  their existing invoker SA.

## github-organization

`altissimo-hq/organization/github`: manages one GitHub organization: settings, admins and
members, teams, repositories (with default branches, Pages, collaborators and
vulnerability alerts).

- **Configure the `github` provider yourself** (since 2.0.0; there's no `token` input):
  set `owner` to the organization and use a token with admin rights on it. The plan fails
  if the provider's owner isn't `organization`. `count`, `for_each` and `depends_on`
  work on the module.

  ```hcl
  provider "github" {
    owner = "example-org"
    token = var.github_token
  }
  ```
- Repositories default to **private** with issues on; set `visibility = "public"`
  explicitly.
- **Omitted fields in `settings` keep their live values (since 3.0.0).** With
  `settings = null` (the default) the org's settings are left alone. Once set, every
  field you leave out—including `billing_email`, profile fields, and security flags—falls
  back to the org's current live value on GitHub (read via `GET /orgs/{org}`). Set a
  field explicitly whenever you want Terraform to enforce it; Terraform does not correct
  drift on fields you leave out. (On 2.x, `billing_email` was required and every omitted
  field was forced to a hardcoded module default; upgrading an applied 2.x config to
  3.0.0 should plan with no changes.)
- Each team's `maintainers` and `members` lists are authoritative: people added to the
  team by hand are removed. The keys of a repository's `teams` map must also be keys of
  `teams`.
- `admins` and `members` are authoritative for the people listed: removing someone from
  the list removes them from the org. People in the org but not in the lists aren't
  removed; they show up in the `unmanaged_members` output. `unmanaged_repositories`,
  `unmanaged_teams` and `unmanaged_outside_collaborators` work the same way, which makes
  them a good drift report.
- The repository key is the repository's name. Changing a key on its own plans a new
  repository plus the removal of the old one. To rename, add a `moved` block from the old
  key to the new one, so the plan shows an in-place rename.
- Removing a repository from the map **archives** it rather than deleting it
  (`archive_on_destroy` defaults to `true`). `archived = true` archives a repository that
  stays in the map.
