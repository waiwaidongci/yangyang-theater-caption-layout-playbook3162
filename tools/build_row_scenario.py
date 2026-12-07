"""Generate the four-screen usher-row scenario fixture.

The fixture is a plain ``scenario.Step`` list that the demo runner replays and
verifies. It encodes the operating rule set:

* every screen in the row must receive a complete open/select/confirm path;
* screen 3 lacks the preferred-locale confirm step, so the whole row is served
  in one backup language with no per-screen mixing;
* two full-coverage correction drafts arrive together and only an atomic,
  whole-card edition cutover is allowed (the earlier draft cannot win by order);
* after publication any receipt issued against the old confirmation key is dead;
* an equal-precision step conflict on any screen holds the whole card.
"""
import json
from pathlib import Path

SHELF = "row-a-shelf"
VENUE = "dawn-studio"
CONTROL = "remote"
STAGE = "changing-language"
TRACK = "evening-guide"
PHASE = [20, 45]
SCREENS = ["seat-row-a1", "seat-row-a2", "seat-row-a3", "seat-row-a4"]
STEPS = ["open", "select", "confirm"]

ZH = {
    "open": "按遥控器的字幕键。",
    "select": "用方向键选语言。",
    "confirm": "按中间确认键保存。",
}
EN = {
    "open": "Press the subtitle key on the remote.",
    "select": "Choose a language with the direction pad.",
    "confirm": "Save with the centre confirm key.",
}


def row(document, screen, locale, step, instruction, starts=10, until=100):
    return {
        "operation": "upsert",
        "scope": "published",
        "starts": starts,
        "until": until,
        "document": document,
        "record": {
            "heading": f"{screen}-{locale}-{step}",
            "quotation": instruction,
            "venue": VENUE,
            "screen": screen,
            "control": CONTROL,
            "stage": STAGE,
            "locale": locale,
            "phase": PHASE,
            "step": step,
            "instruction": instruction,
            "track": TRACK,
        },
    }


def query(screen):
    return {
        "words": "字幕 语言 遥控器",
        "venue": VENUE,
        "screen": screen,
        "control": CONTROL,
        "stage": STAGE,
        "locale": "zh-cn",
        "languages": ["en"],
        "firmware": 26,
    }


def playbook(screen, locale, instructions):
    return {
        "state": "self_service_path",
        "issuable": True,
        "locale": locale,
        "track": TRACK,
        "fallback": locale != "zh-cn",
        "instructions": [
            {"step": step, "instruction": instructions[step]} for step in STEPS
        ],
    }


def find_step(screen, expectation):
    return {
        "action": "find-caption-control-playbook",
        "data": {
            "shelf": SHELF,
            "actor": "lead-reader",
            "channel": "audience-help",
            "query": query(screen),
        },
        "expect": {"decision": expectation},
    }


def main():
    steps = [
        {
            "action": "open-evidence-shelf",
            "data": {"shelf": SHELF, "clock": 10},
            "expect": {"clock": 10},
        },
        {
            "action": "register-audience",
            "data": {
                "shelf": SHELF,
                "actor": "lead-reader",
                "expected_epoch": 0,
                "expires": 80,
                "role": "editor",
                "channels": ["audience-help"],
                "scopes": ["published"],
                "sponsor": "none",
            },
            "expect": {"epoch": 1},
        },
    ]

    # Preferred-language sources. Screen 3 deliberately has no confirm step.
    preferred = []
    for index, screen in enumerate(SCREENS, 1):
        available = STEPS[:-1] if screen == "seat-row-a3" else STEPS
        for step in available:
            preferred.append(
                row(f"zh-{index}-{step}", screen, "zh-cn", step, ZH[step])
            )
    # One complete backup-language set per screen.
    backup = []
    for index, screen in enumerate(SCREENS, 1):
        for step in STEPS:
            backup.append(row(f"en-{index}-{step}", screen, "en", step, EN[step]))

    steps.append({
        "action": "stage-caption-guide-layouts",
        "data": {
            "shelf": SHELF,
            "edition": "row-baseline",
            "expected_generation": 0,
            "rows": preferred + backup,
        },
        "expect": {"accepted": len(preferred) + len(backup), "rejected": []},
    })
    steps.append({
        "action": "publish-caption-guide-layouts",
        "data": {
            "shelf": SHELF,
            "edition": "row-baseline",
            "expected_generation": 0,
        },
        "expect": {"generation": 1},
    })

    # Screens 1, 2 and 4 keep the preferred language; screen 3 pulls the whole
    # row onto the single backup language because its preferred confirm step is gone.
    for index, screen in enumerate(SCREENS, 1):
        if screen == "seat-row-a3":
            steps.append(find_step(screen, playbook(screen, "en", EN)))
        else:
            steps.append(find_step(screen, playbook(screen, "zh-cn", ZH)))

    # Open a question file and issue a receipt before the correction arrives.
    steps.append({
        "action": "open-caption-layout-file",
        "data": {
            "shelf": SHELF,
            "actor": "lead-reader",
            "channel": "audience-help",
            "query": query("seat-row-a3"),
            "file": "row-a-question",
        },
        "expect": {"turn": 1, "decision": playbook("seat-row-a3", "en", EN)},
    })
    steps.append({
        "action": "prepare-evidence-copy",
        "data": {
            "file": "row-a-question",
            "actor": "lead-reader",
            "copy": "row-a-receipt",
            "turn": 1,
        },
        "expect": {"status": "pending"},
    })
    steps.append({
        "action": "issue-evidence-copy",
        "data": {
            "file": "row-a-question",
            "actor": "lead-reader",
            "copy": "row-a-receipt",
        },
        "expect": {"status": "issued"},
    })

    # Two full-coverage correction drafts for the obsolete confirmation step.
    # 甲 restates the new screen-side-key wording on every screen. Screens 1, 2 and 4
    # already hold a confirm card, so those sources are replaced in place (same document
    # id); screen 3 gets its missing preferred confirm added. All four cards reprint.
    new_confirm = "使用屏幕侧键确认语言。"
    jia = [
        row(f"zh-{index}-confirm", screen, "zh-cn", "confirm", new_confirm)
        for index, screen in enumerate(SCREENS, 1)
    ]
    # 乙 keeps the older remote-key wording on the three cards already printed and only
    # restores screen 3, which still needs a reprint and re-review.
    yi = [row("zh-3-confirm", "seat-row-a3", "zh-cn", "confirm", ZH["confirm"])]

    steps.append({
        "action": "stage-caption-guide-layouts",
        "data": {
            "shelf": SHELF,
            "edition": "correction-jia",
            "expected_generation": 1,
            "rows": jia,
        },
        "expect": {"accepted": 4, "rejected": []},
    })
    steps.append({
        "action": "stage-caption-guide-layouts",
        "data": {
            "shelf": SHELF,
            "edition": "correction-yi",
            "expected_generation": 1,
            "rows": yi,
        },
        "expect": {"accepted": 1, "rejected": []},
    })

    # While both drafts are only staged, live evidence and the issued receipt stay valid.
    steps.append(find_step("seat-row-a1", playbook("seat-row-a1", "zh-cn", ZH)))
    steps.append({
        "action": "issue-evidence-copy",
        "data": {
            "file": "row-a-question",
            "actor": "lead-reader",
            "copy": "row-a-receipt",
        },
        "expect": {"status": "issued"},
    })

    # Choose 甲: one atomic cutover covering all four cards.
    steps.append({
        "action": "publish-caption-guide-layouts",
        "data": {
            "shelf": SHELF,
            "edition": "correction-jia",
            "expected_generation": 1,
        },
        "expect": {"generation": 2},
    })

    updated = dict(ZH, confirm=new_confirm)
    for screen in SCREENS:
        steps.append(find_step(screen, playbook(screen, "zh-cn", updated)))

    # The old receipt now points at a superseded proof and must be refused.
    steps.append({
        "action": "issue-evidence-copy",
        "data": {
            "file": "row-a-question",
            "actor": "lead-reader",
            "copy": "row-a-receipt",
        },
        "error": 410,
    })

    # 乙 arrived first in the staging queue but publication order is what counts:
    # it was based on generation 1, so after 甲 shipped it is stale and cannot cut over.
    steps.append({
        "action": "publish-caption-guide-layouts",
        "data": {
            "shelf": SHELF,
            "edition": "correction-yi",
            "expected_generation": 1,
        },
        "error": 409,
    })

    steps.extend(build_conflict_hold_shelf())

    target = Path(__file__).resolve().parents[1] / "fixtures" / "row_scenario.json"
    target.write_text(json.dumps(steps, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {target} with {len(steps)} steps")


def build_conflict_hold_shelf():
    """Two equal-precision correction slips for one screen hold the whole card."""
    hold_shelf = "row-b-shelf"
    screen = "seat-row-b1"
    steps = [
        {
            "action": "open-evidence-shelf",
            "data": {"shelf": hold_shelf, "clock": 10},
            "expect": {"clock": 10},
        },
        {
            "action": "register-audience",
            "data": {
                "shelf": hold_shelf,
                "actor": "lead-reader",
                "expected_epoch": 0,
                "expires": 80,
                "role": "editor",
                "channels": ["audience-help"],
                "scopes": ["published"],
                "sponsor": "none",
            },
            "expect": {"epoch": 1},
        },
    ]
    baseline = [
        row("zh-open", screen, "zh-cn", "open", ZH["open"]),
        row("zh-select", screen, "zh-cn", "select", ZH["select"]),
        row("zh-confirm", screen, "zh-cn", "confirm", ZH["confirm"]),
    ]
    steps.append({
        "action": "stage-caption-guide-layouts",
        "data": {
            "shelf": hold_shelf,
            "edition": "row-b-baseline",
            "expected_generation": 0,
            "rows": baseline,
        },
        "expect": {"accepted": 3, "rejected": []},
    })
    steps.append({
        "action": "publish-caption-guide-layouts",
        "data": {
            "shelf": hold_shelf,
            "edition": "row-b-baseline",
            "expected_generation": 0,
        },
        "expect": {"generation": 1},
    })

    question = {
        "shelf": hold_shelf,
        "actor": "lead-reader",
        "channel": "audience-help",
        "query": query(screen),
    }
    steps.append({
        "action": "open-caption-layout-file",
        "data": question | {"file": "row-b-question"},
        "expect": {"turn": 1, "decision": playbook(screen, "zh-cn", ZH)},
    })
    steps.append({
        "action": "prepare-evidence-copy",
        "data": {
            "file": "row-b-question",
            "actor": "lead-reader",
            "copy": "row-b-receipt",
            "turn": 1,
        },
        "expect": {"status": "pending"},
    })
    steps.append({
        "action": "issue-evidence-copy",
        "data": {
            "file": "row-b-question",
            "actor": "lead-reader",
            "copy": "row-b-receipt",
        },
        "expect": {"status": "issued"},
    })

    # Two distinct, equally applicable slips disagree on the confirm step. Neither
    # replaces the other source, so both stay live and the card cannot be issued.
    steps.append({
        "action": "stage-caption-guide-layouts",
        "data": {
            "shelf": hold_shelf,
            "edition": "row-b-conflict",
            "expected_generation": 1,
            "rows": [
                row("slip-side-key", screen, "zh-cn", "confirm", "使用屏幕侧键确认语言。"),
                row("slip-remote-key", screen, "zh-cn", "confirm", "按中间确认键保存。"),
            ],
        },
        "expect": {"accepted": 2, "rejected": []},
    })
    steps.append({
        "action": "publish-caption-guide-layouts",
        "data": {
            "shelf": hold_shelf,
            "edition": "row-b-conflict",
            "expected_generation": 1,
        },
        "expect": {"generation": 2},
    })
    steps.append({
        "action": "find-caption-control-playbook",
        "data": question,
        "expect": {
            "decision": {
                "state": "layout_steps_conflict",
                "issuable": False,
                "locale": "zh-cn",
                "conflicts": ["confirm"],
            }
        },
    })
    # The card is held, so a fresh copy cannot even be prepared against this turn.
    steps.append({
        "action": "prepare-evidence-copy",
        "data": {
            "file": "row-b-question",
            "actor": "lead-reader",
            "copy": "row-b-receipt",
            "turn": 1,
        },
        "error": 409,
    })
    # And the receipt printed before the conflict no longer matches the live edition.
    steps.append({
        "action": "issue-evidence-copy",
        "data": {
            "file": "row-b-question",
            "actor": "lead-reader",
            "copy": "row-b-receipt",
        },
        "error": 410,
    })
    return steps


if __name__ == "__main__":
    main()
