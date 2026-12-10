#!/usr/bin/env python3
"""Asks the game server if it is alive and tells Discord when that changes.

Runs outside the server (a scheduled GitHub Actions job, watch.yml), because a dead server cannot report itself.
Messages go out only on a change: up -> down, down -> up. The state is the run itself: this script exits 1 when something
is wrong, so the result of the previous run says what it was last time.

Environment: DISCORD_WEBHOOK (secret; without it the message is only printed), PREVIOUS ("success" or "failure"),
WATCH_URL (default https://bolttagu.com/ping), WATCH_PAUSE (seconds between tries).
`python watch.py --test` sends one test message.
"""
import json
import os
import sys
import time
import urllib.request

URL = os.environ.get("WATCH_URL") or "https://bolttagu.com/ping"
PAUSE = float(os.environ.get("WATCH_PAUSE") or 20)
TRIES = 3


def check():
    """None when all is well, otherwise one line in Korean saying what is wrong."""
    problem = ""
    for attempt in range(TRIES):
        try:
            request = urllib.request.Request(URL, headers={"User-Agent": "server-watch"})
            with urllib.request.urlopen(request, timeout=15) as response:
                answer = json.load(response)
            if answer.get("ok") is True:
                return None if answer.get("backup") == "ok" else "서버는 켜져 있는데, 백업이 제대로 안 되고 있어요."
            problem = "서버가 이상한 답을 보내요."
        except (OSError, ValueError, AttributeError) as error:
            code = getattr(error, "code", None)
            problem = "게임 서버가 응답하지 않아요" + (f" (HTTP {code})." if code else ".")
        if attempt < TRIES - 1:
            time.sleep(PAUSE)               # one lost packet or a restart during a deploy is not worth a message
    return problem


def tell(text):
    print(text)
    webhook = os.environ.get("DISCORD_WEBHOOK", "").strip()
    if not webhook:
        print("(DISCORD_WEBHOOK 이 없어서 보내지 않았어요)")
        return False
    data = json.dumps({"content": text, "allowed_mentions": {"parse": []}}).encode()
    request = urllib.request.Request(webhook, data=data, headers={"Content-Type": "application/json", "User-Agent": "server-watch"})
    try:
        with urllib.request.urlopen(request, timeout=15):
            return True
    except OSError as error:                # the webhook address must not end up in a public log
        print(f"디스코드로 보내지 못했어요 ({type(error).__name__} {getattr(error, 'code', '')})")
        return False


def main():
    if "--test" in sys.argv:
        sys.exit(0 if tell("🎃 시험 알림이에요. 서버에 문제가 생기면 여기로 알려 드릴게요.") else 1)
    was_down = os.environ.get("PREVIOUS") == "failure"
    problem = check()
    if problem:
        if not was_down:
            tell("🚨 " + problem)
        else:
            print("아직 그대로예요: " + problem)
        sys.exit(1)
    if was_down:
        tell("✅ 게임 서버가 다시 정상이에요.")
    else:
        print("정상")


if __name__ == "__main__":
    main()
