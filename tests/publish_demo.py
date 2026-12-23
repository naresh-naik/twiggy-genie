"""Resume the existing Twiggy Codespace and publish only its demo port."""

import argparse
import asyncio
import json
import re
import subprocess
import time

from check_remote import verify


def gh(*args, timeout=45):
    return subprocess.run(
        ["gh", *args], check=True, text=True, stdout=subprocess.PIPE, timeout=timeout
    ).stdout.strip()


def resume(name):
    endpoint = f"/user/codespaces/{name}"
    requested = False
    for _ in range(90):
        data = json.loads(gh("api", endpoint))
        if data["repository"]["full_name"] != "naresh-naik/twiggy-genie":
            raise SystemExit("Refusing to publish another repository.")
        state = data["state"]
        print(state, flush=True)
        if state == "Available":
            return
        if state in {"Deleted", "Failed", "Unavailable"}:
            raise SystemExit("Inspect this Codespace in GitHub before retrying.")
        if state == "Shutdown" and not requested:
            gh("api", "--method", "POST", endpoint + "/start")
            requested = True
        time.sleep(5)
    raise SystemExit("GitHub did not finish starting the Codespace.")


def publish(name):
    resume(name)
    check = (
        "cd /workspaces/twiggy-genie && "
        "(curl -fsS http://127.0.0.1:8000/health || "
        f"CODESPACE_NAME={name} bash .devcontainer/start.sh >/dev/null) && "
        "curl -fsS http://127.0.0.1:8000/health"
    )
    gh("codespace", "ssh", "-c", name, "--", check, timeout=420)
    gh("codespace", "ports", "visibility", "8000:public", "-c", name)
    origin = f"https://{name}-8000.app.github.dev"
    for attempt in range(4):
        try:
            asyncio.run(verify(origin))
            print(origin + "/mcp")
            return
        except SystemExit:
            if attempt == 3:
                raise
            time.sleep(4)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    name = parser.parse_args().name
    if not re.fullmatch("[a-z0-9-]+", name):
        parser.error("Use the Codespace name, not its URL.")
    try:
        publish(name)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(
            f"GitHub CLI failed during {exc.cmd[1]}. Check the connection and port visibility before retrying."
        ) from None
