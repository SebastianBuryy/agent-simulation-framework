import pytest
from convosim.conversation.cleaning import CleanReply, clean_reply
from convosim.conversation.speaker import SpeakerState, next_speaker

PARTICIPANTS = ["Alex", "Dana", "Priya"]


def _next(
    state: SpeakerState,
    last_speaker: str | None,
    last_text: str = "",
    counterparts: tuple[str, ...] = ("Dana", "Priya"),
) -> str:
    return next_speaker(
        state,
        protagonist="Alex",
        active_counterparts=counterparts,
        last_speaker=last_speaker,
        last_text=last_text,
    )


def test_first_speaker_is_protagonist() -> None:
    assert _next(SpeakerState(), None) == "Alex"


def test_alternates_with_single_counterpart() -> None:
    state = SpeakerState()
    assert _next(state, "Alex", counterparts=("Dana",)) == "Dana"
    assert _next(state, "Dana", counterparts=("Dana",)) == "Alex"
    assert _next(state, "Alex", counterparts=("Dana",)) == "Dana"


def test_rotates_counterparts() -> None:
    state = SpeakerState()
    assert _next(state, "Alex") == "Dana"
    assert _next(state, "Alex") == "Priya"
    assert _next(state, "Alex") == "Dana"


def test_addressed_counterpart_speaks_next() -> None:
    assert _next(SpeakerState(), "Dana", "Priya, can you weigh in?") == "Priya"


def test_earliest_addressed_wins() -> None:
    state = SpeakerState()
    assert _next(state, "Alex", "Priya, then Dana, your view?") == "Priya"
    assert _next(state, "Alex", "Dana, then Priya, your view?") == "Dana"


@pytest.mark.parametrize(
    "text",
    [
        "Dana, I hear you. Priya, what is holding you back?",
        "Dana, I hear you. Priya, you have not said much. What is holding you back?",
        "Thank you, Dana. Priya, I need a yes from you too.",
        "Dana, that helps, and I won't push. So Priya, I'll ask you plainly: will you agree?",
    ],
)
def test_whoever_is_asked_last_answers(text: str) -> None:
    assert _next(SpeakerState(), "Alex", text) == "Priya"


def test_a_question_without_a_name_goes_to_whoever_was_named_before_it() -> None:
    text = "Priya has a point. Dana, you run the budget. Is there room?"
    assert _next(SpeakerState(), "Alex", text) == "Dana"


def test_self_mention_ignored() -> None:
    assert _next(SpeakerState(), "Dana", "As Dana, I disagree.") == "Alex"


def test_name_inside_word_not_matched() -> None:
    assert _next(SpeakerState(), "Priya", "Danae said so.") == "Alex"


def test_protagonist_name_not_used_for_addressing() -> None:
    assert _next(SpeakerState(), "Dana", "Alex, what do you think?") == "Alex"
    assert _next(SpeakerState(), "Priya", "Alex agrees.") == "Alex"


def test_clean_strips_own_prefix() -> None:
    assert clean_reply("Dana: Sure.", speaker="Dana", participants=PARTICIPANTS).text == "Sure."


def test_clean_strips_surrounding_quotes() -> None:
    assert clean_reply('"Sure."', speaker="Dana", participants=PARTICIPANTS).text == "Sure."


def test_clean_cuts_other_speaker_lines() -> None:
    reply = clean_reply("Sure.\nAlex: Great!", speaker="Dana", participants=PARTICIPANTS)
    assert reply == CleanReply(text="Sure.", ended=False)


def test_clean_bold_prefix() -> None:
    reply = clean_reply(
        "**Dana**: Sure.\n**Alex**: Great!", speaker="Dana", participants=PARTICIPANTS
    )
    assert reply.text == "Sure."


def test_clean_end_marker() -> None:
    reply = clean_reply("Deal. [CONVERSATION OVER]", speaker="Dana", participants=PARTICIPANTS)
    assert reply == CleanReply(text="Deal.", ended=True)


def test_clean_only_end_marker() -> None:
    assert clean_reply(
        "[CONVERSATION OVER]", speaker="Dana", participants=PARTICIPANTS
    ) == CleanReply("", True)


def test_clean_collapses_blank_lines() -> None:
    reply = clean_reply("One.\n\n\n\nTwo.", speaker="Dana", participants=PARTICIPANTS)
    assert reply.text == "One.\n\nTwo."


def test_clean_keeps_trailing_apostrophe() -> None:
    reply = clean_reply("We spoke to the clients'", speaker="Dana", participants=PARTICIPANTS)
    assert reply.text == "We spoke to the clients'"


def test_clean_keeps_leading_apostrophe() -> None:
    reply = clean_reply("'Tis fair.", speaker="Dana", participants=PARTICIPANTS)
    assert reply.text == "'Tis fair."


@pytest.mark.parametrize("wrapped", ["'Sure.'", "\u201cSure.\u201d", "\u2018Sure.\u2019"])
def test_clean_strips_matching_quote_pairs(wrapped: str) -> None:
    assert clean_reply(wrapped, speaker="Dana", participants=PARTICIPANTS).text == "Sure."


def test_clean_removes_think_block() -> None:
    raw = "<think>Weigh the offer.</think>\nSure."
    assert clean_reply(raw, speaker="Dana", participants=PARTICIPANTS).text == "Sure."


def test_clean_removes_multiline_think_block_case_insensitively() -> None:
    raw = "<THINK>Line one.\nLine two.</THINK>Sure."
    assert clean_reply(raw, speaker="Dana", participants=PARTICIPANTS).text == "Sure."


def test_clean_drops_unterminated_think_block() -> None:
    raw = "<think>Still reasoning and never finished"
    assert clean_reply(raw, speaker="Dana", participants=PARTICIPANTS).text == ""


def test_a_name_that_is_also_a_word_is_not_heard_in_the_word() -> None:
    counterparts = ("Dana", "Will")
    assert _next(SpeakerState(), "Dana", "I will check.", counterparts) == "Alex"
    assert _next(SpeakerState(), "Dana", "Will, can you check?", counterparts) == "Will"


def test_a_name_written_in_lower_case_matches_any_case() -> None:
    assert _next(SpeakerState(), "Dana", "Mum, what do you say?", ("Dana", "mum")) == "mum"


def test_clean_drops_reasoning_whose_opening_tag_was_left_out() -> None:
    # Some servers put the opening tag in the prompt, so only the closing one comes back.
    reply = clean_reply("My limit is 8%.</think>\nSure.", speaker="Dana", participants=PARTICIPANTS)
    assert reply.text == "Sure."
