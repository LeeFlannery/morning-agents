# Keys and Secrets

morning-agents reads three environment variables. It does not read `.env` or any other file by itself, so they have to be in the environment before it starts. Every method on this page does only that.

| Variable | Used by | Needed for |
|---|---|---|
| `ANTHROPIC_API_KEY` | Brewmaster, DevEnv, PR Queue, the eval judge | Every run |
| `GITHUB_TOKEN` | `github-mcp-server` | PR Queue |
| `GITHUB_USERNAME` | PR Queue | Finding your pull requests and review requests |

---

## Get the keys

### Anthropic API key

1. Sign in to the [Claude Console](https://platform.claude.com/).
2. Open [API keys](https://platform.claude.com/keys/api-keys) and click **Create key**. Scope it to one workspace.
3. Copy the key. The Console shows it once.
4. Optional: set a monthly cap under [Spend limits](https://platform.claude.com/spending/spend-limits), in **Workspace limits**.

API use is billed to the Console account. It is separate from a Claude subscription. A briefing makes up to three model calls, so one run costs cents.

### GitHub token

Create a classic personal access token at [github.com/settings/tokens](https://github.com/settings/tokens) with the `repo` and `read:org` scopes. morning-agents starts `github-mcp-server` in read-only mode with only the pull request and notification toolsets, so it never writes to GitHub.

`GITHUB_USERNAME` is your GitHub login, for example `octocat`.

---

## Option 1: a `.env` file

```bash
cp .env.example .env
# edit .env and fill in the three values
uv run --env-file .env morning-agents
```

`.env` is gitignored. `uv run --env-file` loads it for that one command.

If you installed the CLI globally with `uv tool install .`, load the file into your shell instead:

```bash
set -a; source .env; set +a
morning-agents
```

---

## Option 2: 1Password

Keep the keys in 1Password and store only references to them on disk. Create `op.env` in the repo folder (it is gitignored):

```bash
ANTHROPIC_API_KEY="op://Private/Anthropic API key/credential"
GITHUB_TOKEN="op://Private/GitHub token/token"
GITHUB_USERNAME="your-github-username"
```

Each reference reads `op://vault/item/field`. Use your own vault, item and field names. To read from a different vault, change the first part, for example `op://Work/Anthropic API key/credential`.

Then run through the [1Password CLI](https://developer.1password.com/docs/cli/secrets-environment-variables):

```bash
op run --env-file=op.env -- uv run morning-agents
```

1Password asks you to approve access, then starts the command with the real values.

---

## Other secret managers

Name the secrets `ANTHROPIC_API_KEY`, `GITHUB_TOKEN` and `GITHUB_USERNAME` in your tool, then start morning-agents through it.

### Bitwarden Secrets Manager

[`bws run`](https://bitwarden.com/help/secrets-manager-cli/) sets each secret as an environment variable named after the secret. It needs a machine account token in `BWS_ACCESS_TOKEN`.

```bash
bws run --project-id <your-project-id> -- 'uv run morning-agents'
```

### Doppler

Run `doppler login` and `doppler setup` once in the repo folder, then use [`doppler run`](https://docs.doppler.com/docs/accessing-secrets):

```bash
doppler run -- uv run morning-agents
```

### HashiCorp Vault

Vault has no run wrapper, so read each field with [`vault kv get`](https://developer.hashicorp.com/vault/docs/commands/kv/get). This example assumes a KV secret named `morning-agents` on the `secret` mount:

```bash
export ANTHROPIC_API_KEY="$(vault kv get -mount=secret -field=ANTHROPIC_API_KEY morning-agents)"
export GITHUB_TOKEN="$(vault kv get -mount=secret -field=GITHUB_TOKEN morning-agents)"
export GITHUB_USERNAME="$(vault kv get -mount=secret -field=GITHUB_USERNAME morning-agents)"
uv run morning-agents
```

### macOS Keychain

Store each secret once. `security` prompts for the value, so it stays out of your shell history:

```bash
security add-generic-password -a "$USER" -s ANTHROPIC_API_KEY -w
security add-generic-password -a "$USER" -s GITHUB_TOKEN -w
```

To replace a key later, add `-U`, which updates the existing item instead of failing:

```bash
security add-generic-password -U -a "$USER" -s ANTHROPIC_API_KEY -w
```

Read them back when you run:

```bash
export ANTHROPIC_API_KEY="$(security find-generic-password -a "$USER" -s ANTHROPIC_API_KEY -w)"
export GITHUB_TOKEN="$(security find-generic-password -a "$USER" -s GITHUB_TOKEN -w)"
export GITHUB_USERNAME="your-github-username"
uv run morning-agents
```

---

## When a key is rejected

| What you see | What it means | Fix |
|---|---|---|
| `AuthenticationError 401 invalid x-api-key` on DevEnv and Brewmaster | Anthropic did not accept `ANTHROPIC_API_KEY`. It is missing, mistyped, revoked or expired. | Create a new key and update it where your run reads it from. |
| `Could not resolve authentication method` | `ANTHROPIC_API_KEY` is not set at all. | Check that you started morning-agents through one of the methods above. |
| PR Queue fails with a GitHub error such as `Bad credentials` | GitHub did not accept `GITHUB_TOKEN`. | Create a new token with `repo` and `read:org`. |
| Cross-Reference says `Skipped: dependencies failed` | An agent it depends on failed. | Fix the agents above it. |

With a secret manager, check that the reference points at the item you updated. A new key saved under a different item or field name is the usual cause of a 401 right after rotating a key.

---

## In GitHub Actions

The `golden-evals` check needs `ANTHROPIC_API_KEY` as a repository secret, under **Settings > Secrets and variables > Actions**, and again under **Dependabot** so Dependabot pull requests can run it. See [Evals](evals.md).
