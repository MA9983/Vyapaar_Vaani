"""Talk to the agent by typing.   python3 -m agent.chat R004   |   python3 -m agent.chat --list"""
import json
import sys

from . import data, logic
from .gemini import ModelError
from .llm import Agent
from .records import Records
from .session import CallSession


def main(argv: list[str]) -> None:
    records = Records()
    store = records.apply(data.load())
    if not argv or argv[0] == "--list":
        print("Retailers due for a call, highest priority first:")
        for p in logic.call_list(store)[:20]:
            print(f"  {p['retailer_id']}  {p['name']:<26} {p['language']:<10} {p['window']}  score {p['score']}")
        return
    try:
        session = CallSession(store, records, argv[0].upper())
        agent = Agent(session)
        print("Type as the retailer. /unclear <text> simulates bad audio; /quit ends.\n")
        print("Vaani:", agent.start())
        while not session.outcome:
            text = input("\nYou:   ").strip()
            if text == "/quit":
                break
            if not text:
                continue
            unclear = text.startswith("/unclear ")
            answer = agent.reply(text.removeprefix("/unclear "), 0.3 if unclear else 1.0)
            for t in agent.trace:
                print(f"       · {t['tool']}({json.dumps(t['input'], ensure_ascii=False)})"
                      + (f"  -> {t['result']['error']}" if "error" in t["result"] else ""))
            print("Vaani:", answer)
    except PermissionError as exc:
        sys.exit(str(exc))
    except KeyError:
        sys.exit(f"Unknown retailer id {argv[0]}")
    except ModelError as exc:
        sys.exit(str(exc))
    except Exception as exc:   # Claude SDK errors, if that provider is used
        if not type(exc).__module__.startswith("anthropic"):
            raise
        sys.exit(f"Claude API error: {exc}")
    except (EOFError, KeyboardInterrupt):
        print()
    if session.order:
        print("\nStructured order:\n" + json.dumps(session.order, indent=2, ensure_ascii=False))
    print("\nCall events:", [e["type"] for e in session.events] or "none")


if __name__ == "__main__":
    main(sys.argv[1:])
