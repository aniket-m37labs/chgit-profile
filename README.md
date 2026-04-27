# chgit-profile

A small Python CLI for managing multiple Git identities on the same machine. Three commands: **add a profile (which also generates its SSH key)**, **switch to a profile**, **list profiles**. That's it.

If you maintain more than one GitHub or GitLab account on a single laptop — for example a personal account `aniketmaithani` and a work account `aniket-m37labs` — you have probably hit one of these problems:

- Commits authored under the wrong identity.
- `git push` failing because SSH offered the wrong key.
- A messy `~/.ssh/config` full of host aliases that you have to remember when cloning.
- Forgetting which account is currently "active".

`chgit-profile` solves this:

```bash
chgit-profile add personal --git-name "Aniket Maithani" --email "aniket@example.com" --ssh-key ~/.ssh/id_ed25519_personal
chgit-profile add work     --git-name "Aniket (m37labs)" --email "aniket@m37labs.com" --ssh-key ~/.ssh/id_ed25519_work

chgit-profile use personal      # now every git command uses the personal identity + key
chgit-profile use work          # switch to work
```

---

## Table of contents

1. [How it works](#how-it-works)
2. [Installation](#installation)
3. [Quick start: two GitHub accounts](#quick-start-two-github-accounts)
4. [Commands](#commands)
5. [Configuration file](#configuration-file)
6. [Why not just use `~/.ssh/config`?](#why-not-just-use-sshconfig)
7. [Troubleshooting](#troubleshooting)
8. [Uninstall](#uninstall)
9. [Development](#development)
10. [License](#license)

---

## How it works

When you run `chgit-profile use personal`, three global git settings are written:

```
git config --global user.name        "Aniket Maithani"
git config --global user.email       "aniket@example.com"
git config --global core.sshCommand  "ssh -i /home/aniket/.ssh/id_ed25519_personal -o IdentitiesOnly=yes"
```

The `IdentitiesOnly=yes` flag is the key trick. It tells SSH to use **only** the key you specified, instead of trying every key the agent has loaded. This is the most common reason multi-account setups fail.

Because these are global git settings, they apply to every repository on your machine until you switch again. No per-repo `git config`, no rewritten clone URLs, no SSH host aliases.

When you run `chgit-profile add`, it does two things in one step:

1. Saves the profile (name, email, key path) to `~/.config/chgit-profile/config.json`.
2. Generates a new ed25519 SSH key pair at the path you specified, and prints the public key for you to paste into GitHub.

If a key already exists at that path, generation is skipped — your existing key is left untouched.

## Installation

### Requirements

- Python 3.9+
- Git
- OpenSSH (`ssh-keygen`)
- Linux or macOS (Windows: use WSL)

### Install

```bash
git clone https://github.com/aniketmaithani/chgit-profile.git
cd chgit-profile
pip install .
```

Verify:

```bash
chgit-profile --version
```

## Quick start: two GitHub accounts

Worked example for the exact scenario this tool was built for: managing `aniketmaithani` (personal) and `aniket-m37labs` (work) on the same machine.

### 1. Add the personal profile

```bash
chgit-profile add personal \
  --git-name "Aniket Maithani" \
  --email "aniketmaithani@users.noreply.github.com" \
  --ssh-key ~/.ssh/id_ed25519_personal
```

This generates a brand new SSH key and prints the public key. Copy it, log in to GitHub as `aniketmaithani`, and paste it at https://github.com/settings/ssh/new.

> Tip: GitHub provides a "noreply" email at Settings → Emails. Using it keeps your real address out of public commit history.

### 2. Add the work profile

```bash
chgit-profile add work \
  --git-name "Aniket (m37labs)" \
  --email "aniket@m37labs.com" \
  --ssh-key ~/.ssh/id_ed25519_work
```

Log out, log back in as `aniket-m37labs`, and add this public key the same way.

### 3. Switch and use

```bash
chgit-profile use personal
git clone git@github.com:aniketmaithani/berozgaarcoder.git
git commit -am "blog post"
git push                               # authored & pushed as personal

chgit-profile use work
git clone git@github.com:aniket-m37labs/internal-tool.git
git commit -am "fix bug"
git push                               # authored & pushed as work
```

Notice the URLs are vanilla `git@github.com:...` — no host aliases needed.

### 4. Check what's active

```bash
chgit-profile list
```

Output:

```
Profiles (2):

 * personal
     name  : Aniket Maithani
     email : aniketmaithani@users.noreply.github.com
     key   : /home/aniket/.ssh/id_ed25519_personal
     host  : github.com

   work
     name  : Aniket (m37labs)
     email : aniket@m37labs.com
     key   : /home/aniket/.ssh/id_ed25519_work
     host  : github.com

Active: personal
```

The `*` marks the active profile.

## Commands

### `add` — register a profile and generate its SSH key

```
chgit-profile add <name> \
  --git-name <name> \
  --email <email> \
  --ssh-key <path> \
  [--host <host>] \
  [--no-key] \
  [--force]
```

| Flag | Description |
| --- | --- |
| `name` (positional) | Short label for the profile, e.g. `personal`, `work`. |
| `--git-name` | Value for `git config user.name`. |
| `--email` | Value for `git config user.email`. |
| `--ssh-key` | Path to the private key. `~` is expanded. The key is generated here unless `--no-key` is passed or a file already exists at this path. |
| `--host` | Git host. Defaults to `github.com`. |
| `--no-key` | Register the profile but do not generate a key. Use this if you already have one. |
| `--force` | Overwrite an existing profile of the same name. |

Examples:

```bash
# Generate a fresh key (most common)
chgit-profile add personal \
  --git-name "Aniket Maithani" --email "aniket@example.com" \
  --ssh-key ~/.ssh/id_ed25519_personal

# Reuse an existing key — register the profile only, don't touch the key file
chgit-profile add legacy \
  --git-name "Old Account" --email "old@example.com" \
  --ssh-key ~/.ssh/old_id_rsa --no-key

# GitLab account
chgit-profile add gitlab-work \
  --git-name "Aniket Maithani" --email "aniket@m37labs.com" \
  --ssh-key ~/.ssh/id_ed25519_gitlab --host gitlab.com
```

### `use` — switch to a profile

```
chgit-profile use <name> [--force]
```

Updates global git config (`user.name`, `user.email`, `core.sshCommand`) and marks the profile as active. Refuses to switch if the SSH key file is missing, unless `--force` is given.

### `list` — show all profiles

```
chgit-profile list
```

Prints every registered profile with its identity and key path. The active profile is marked with `*`.

## Configuration file

State lives at `~/.config/chgit-profile/config.json`. The file is created with `0600` permissions (read/write for the owner only).

```json
{
  "active": "personal",
  "profiles": {
    "personal": {
      "name": "Aniket Maithani",
      "email": "aniketmaithani@users.noreply.github.com",
      "ssh_key": "/home/aniket/.ssh/id_ed25519_personal",
      "host": "github.com"
    },
    "work": {
      "name": "Aniket (m37labs)",
      "email": "aniket@m37labs.com",
      "ssh_key": "/home/aniket/.ssh/id_ed25519_work",
      "host": "github.com"
    }
  }
}
```

The CLI is the supported interface, but you can edit this file by hand if needed.

## Why not just use `~/.ssh/config`?

The traditional way to handle multiple GitHub accounts is host aliases:

```
Host github-personal
  HostName github.com
  User git
  IdentityFile ~/.ssh/id_ed25519_personal
  IdentitiesOnly yes

Host github-work
  HostName github.com
  User git
  IdentityFile ~/.ssh/id_ed25519_work
  IdentitiesOnly yes
```

Then you have to clone with the alias:

```bash
git clone git@github-work:aniket-m37labs/repo.git
```

It works, but:

- Every clone URL has to be rewritten manually. URLs copied from GitHub do not carry the alias.
- Existing repos still point at `github.com` and silently use the wrong key.
- `user.name` and `user.email` still need to be set per-repo, which is easy to forget.
- You cannot tell which identity is currently in use without inspecting config files.

`chgit-profile` flips this: a single command sets identity *and* SSH key globally. URLs stay vanilla, and the active profile is always one `chgit-profile list` away.

The two approaches are not mutually exclusive — if you have an existing `~/.ssh/config` workflow, `chgit-profile` will not interfere with it.

## Troubleshooting

### `Permission denied (publickey)` on push

```bash
chgit-profile list
git config --global --get core.sshCommand
ssh -T git@github.com
```

If `core.sshCommand` is unset or points at the wrong key, run `chgit-profile use <name>` again. If `ssh -T` still fails, the public key has not been added to the corresponding GitHub account.

### Commits show up under the wrong username on GitHub

GitHub attributes commits by `user.email`, not the SSH key. Run `chgit-profile list` and verify the active profile's email matches an email registered under that GitHub account (Settings → Emails).

### `ssh -T` says "Hi <wrong-username>"

The SSH agent has multiple keys loaded and is offering the wrong one first. `chgit-profile use` sets `IdentitiesOnly=yes` to prevent this — make sure you actually ran `use` and didn't only edit the config file. You can also clear the agent:

```bash
ssh-add -D
```

### "Profile already exists"

By default `add` refuses to overwrite. Use `--force`:

```bash
chgit-profile add personal --git-name "..." --email "..." --ssh-key "..." --force
```

### "SSH key not found" when switching

The path stored in the profile no longer points to a valid file (key was deleted, drive unmounted, etc.). Either restore the key, re-add the profile with a new path, or use `chgit-profile use <name> --force` to switch anyway.

## Uninstall

```bash
pip uninstall chgit-profile
rm -rf ~/.config/chgit-profile          # remove config
```

To also reset git's global settings that were written:

```bash
git config --global --unset user.name
git config --global --unset user.email
git config --global --unset core.sshCommand
```

The SSH key files themselves are never deleted by uninstall. Remove them by hand if you no longer need them:

```bash
rm ~/.ssh/id_ed25519_personal ~/.ssh/id_ed25519_personal.pub
```

## Development

Project layout:

```
chgit-profile/
├── chgit_profile/
│   ├── __init__.py
│   └── cli.py          # everything: config, key generation, switching
├── tests/
│   └── test_chgit.py
├── pyproject.toml
└── README.md
```

Run tests:

```bash
pip install pytest
pytest -v
```

The suite covers config persistence, file permissions, JSON validation, all three commands, and a real end-to-end `ssh-keygen` invocation.

## License

MIT
