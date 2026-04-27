"""chgit-profile CLI.

A single-file CLI to manage Git profiles. Three things only:
  add       register a profile (and generate its SSH key in the same step)
  use       switch to a profile (sets git user.name, user.email, core.sshCommand)
  list      show all profiles and which one is active

Config lives at ~/.config/chgit-profile/config.json with 0600 permissions.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional

from . import __version__

CONFIG_DIR = Path.home() / ".config" / "chgit-profile"
CONFIG_FILE = CONFIG_DIR / "config.json"


# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------

def load_config() -> Dict:
    if not CONFIG_FILE.exists():
        return {"active": None, "profiles": {}}
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        sys.exit(f"Error: config file at {CONFIG_FILE} is not valid JSON ({e}).")
    data.setdefault("active", None)
    data.setdefault("profiles", {})
    return data


def save_config(data: Dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.chmod(CONFIG_FILE, 0o600)


# ---------------------------------------------------------------------------
# Subprocess wrappers
# ---------------------------------------------------------------------------

def run(cmd: List[str], check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=check, capture_output=True, text=True)


def set_git_global(profile: Dict) -> None:
    """Apply a profile's identity and SSH key to global git config."""
    run(["git", "config", "--global", "user.name", profile["name"]])
    run(["git", "config", "--global", "user.email", profile["email"]])
    ssh_cmd = f"ssh -i {profile['ssh_key']} -o IdentitiesOnly=yes"
    run(["git", "config", "--global", "core.sshCommand", ssh_cmd])


def generate_ssh_key(key_path: str, email: str) -> Optional[str]:
    """Generate an ed25519 key pair. Returns the public key text on success.

    Returns None if a key already exists at the path (caller decides what to do).
    """
    expanded = os.path.expanduser(key_path)
    key_file = Path(expanded)

    if key_file.exists():
        return None

    key_file.parent.mkdir(parents=True, exist_ok=True)
    try:
        run(["ssh-keygen", "-t", "ed25519", "-C", email, "-f", expanded, "-N", ""])
    except FileNotFoundError:
        sys.exit("Error: ssh-keygen not found. Please install OpenSSH.")
    except subprocess.CalledProcessError as e:
        sys.exit(f"Error: ssh-keygen failed: {e.stderr}")

    os.chmod(expanded, 0o600)
    pub_path = Path(expanded + ".pub")
    if pub_path.exists():
        os.chmod(pub_path, 0o644)
    return pub_path.read_text(encoding="utf-8").strip()


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def cmd_add(args: argparse.Namespace) -> int:
    """Register a profile and generate its SSH key in one step."""
    cfg = load_config()
    if args.name in cfg["profiles"] and not args.force:
        print(f"Profile '{args.name}' already exists. Use --force to overwrite.")
        return 1

    key_path = os.path.expanduser(args.ssh_key)
    profile = {
        "name": args.git_name,
        "email": args.email,
        "ssh_key": key_path,
        "host": args.host,
    }
    cfg["profiles"][args.name] = profile
    save_config(cfg)
    print(f"Saved profile '{args.name}'")
    print(f"  name  : {profile['name']}")
    print(f"  email : {profile['email']}")
    print(f"  key   : {profile['ssh_key']}")
    print(f"  host  : {profile['host']}")

    # Auto-generate the key unless told not to.
    if args.no_key:
        return 0

    pub = generate_ssh_key(key_path, args.email)
    if pub is None:
        print(f"\nNote: a key already exists at {key_path}. Skipping generation.")
        print("To see the matching public key, run:")
        print(f"  cat {key_path}.pub")
        return 0

    print(f"\nGenerated new SSH key at {key_path}")
    print("\nAdd this public key to your Git host (GitHub: https://github.com/settings/ssh/new):")
    print("-" * 64)
    print(pub)
    print("-" * 64)
    return 0


def cmd_use(args: argparse.Namespace) -> int:
    """Switch the active profile."""
    cfg = load_config()
    profile = cfg["profiles"].get(args.name)
    if profile is None:
        print(f"Profile '{args.name}' not found. Run `chgit-profile list`.")
        return 1

    if not Path(profile["ssh_key"]).is_file() and not args.force:
        print(f"SSH key not found at {profile['ssh_key']}. Use --force to switch anyway.")
        return 1

    set_git_global(profile)
    cfg["active"] = args.name
    save_config(cfg)

    print(f"Switched to '{args.name}'")
    print(f"  user.name       = {profile['name']}")
    print(f"  user.email      = {profile['email']}")
    print(f"  core.sshCommand = ssh -i {profile['ssh_key']} -o IdentitiesOnly=yes")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    """Show all profiles."""
    cfg = load_config()
    profiles = cfg["profiles"]
    if not profiles:
        print("No profiles configured. Add one with `chgit-profile add`.")
        return 0

    active = cfg.get("active")
    print(f"Profiles ({len(profiles)}):\n")
    for name, p in profiles.items():
        marker = "*" if name == active else " "
        print(f" {marker} {name}")
        print(f"     name  : {p['name']}")
        print(f"     email : {p['email']}")
        print(f"     key   : {p['ssh_key']}")
        print(f"     host  : {p.get('host', 'github.com')}")
        print()
    if active:
        print(f"Active: {active}")
    else:
        print("Active: (none)")
    return 0


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="chgit-profile",
        description="Switch between Git profiles (identity + SSH key) with one command.",
    )
    parser.add_argument("--version", action="version", version=f"chgit-profile {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", help="Register a profile and generate its SSH key")
    p_add.add_argument("name", help="Short label, e.g. 'personal' or 'work'")
    p_add.add_argument("--git-name", required=True, help="Value for git user.name")
    p_add.add_argument("--email", required=True, help="Value for git user.email")
    p_add.add_argument(
        "--ssh-key",
        required=True,
        help="Path for the SSH private key, e.g. ~/.ssh/id_ed25519_personal",
    )
    p_add.add_argument("--host", default="github.com", help="Git host (default: github.com)")
    p_add.add_argument("--no-key", action="store_true", help="Skip SSH key generation")
    p_add.add_argument("--force", action="store_true", help="Overwrite existing profile")
    p_add.set_defaults(func=cmd_add)

    p_use = sub.add_parser("use", help="Switch to a profile")
    p_use.add_argument("name", help="Profile to activate")
    p_use.add_argument("--force", action="store_true", help="Switch even if SSH key is missing")
    p_use.set_defaults(func=cmd_use)

    p_list = sub.add_parser("list", help="List all profiles")
    p_list.set_defaults(func=cmd_list)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\nAborted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
