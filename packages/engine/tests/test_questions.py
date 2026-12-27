import json
from typing import Any

import pytest
from convosim.builder import Answered, find_questions
from convosim.builder.account import MAX_DESCRIPTION, Account
from convosim.providers.fake import FakeProvider

DESCRIPTION = "Tom owes me 340 euro. He says the bills were too high. I could live with half."


def missing(**words: str) -> str:
    """The model's reply, with the words it says already tell each thing."""
    needs = ("reason", "case", "person", "worry", "least")
    return json.dumps(
        {need: {"words": words.get(need), "question": f"What about the {need}?"} for need in needs}
    )


def replying(*replies: str) -> FakeProvider:
    queue = list(replies)
    return FakeProvider(lambda *_: queue.pop(0))


async def ask(reply: str) -> list[str]:
    questions, _ = await find_questions(DESCRIPTION, replying(reply))
    return questions


async def test_asks_about_everything_the_description_does_not_say() -> None:
    assert await ask(missing()) == [
        "What about the reason?",
        "What about the case?",
        "What about the person?",
        "What about the worry?",
        "What about the least?",
    ]


async def test_does_not_ask_for_what_the_user_already_said() -> None:
    questions = await ask(missing(reason="the bills were too high", least="live with half"))
    assert "What about the reason?" not in questions
    assert "What about the least?" not in questions


async def test_still_asks_when_the_words_are_not_the_users_own() -> None:
    assert "What about the reason?" in await ask(missing(reason="he has no money"))


async def test_always_asks_what_else_speaks_for_the_user() -> None:
    assert "What about the case?" in await ask(missing(case="Tom owes me 340 euro"))


async def test_leaves_out_a_question_that_was_written_twice() -> None:
    reply: dict[str, Any] = json.loads(missing())
    reply["worry"]["question"] = "What about the reason? "
    assert len(await ask(json.dumps(reply))) == 4


async def test_goes_on_without_questions_when_no_reply_is_usable() -> None:
    provider = replying("no", "no", "no")
    questions, usage = await find_questions(DESCRIPTION, provider)
    assert questions == []
    assert usage.calls == 3


@pytest.mark.parametrize("description", ["  ", "a" * (MAX_DESCRIPTION + 1)])
async def test_refuses_a_description_that_cannot_be_drafted_from(description: str) -> None:
    with pytest.raises(ValueError, match=r"description|describe"):
        await find_questions(description, replying())


def test_an_account_without_answers_is_just_the_description() -> None:
    account = Account(" Tom owes me money ", [Answered(question="Since when?", answer=" ")])
    assert account.told == account.said == "Tom owes me money"


def test_an_account_tells_the_answers_with_their_questions() -> None:
    account = Account("Tom owes me money", [Answered(question="Since when?", answer="Autumn")])
    assert "Since when?" in account.told
    assert "Autumn" in account.told


def test_a_question_is_not_something_the_user_said() -> None:
    account = Account("Tom owes me money", [Answered(question="Would 100 euro do?", answer="No")])
    assert "100" not in account.said
    assert "No" in account.said
