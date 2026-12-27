"""The form a model fills in for a draft. `assemble.py` turns it into a scenario.

The form asks only for what needs imagination. Everything that has one right
answer, such as the success rule, is added by code.
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from convosim.models.traits import HIGHEST_LEVEL, LOWEST_LEVEL

type _Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

type _Level = Annotated[int, Field(ge=LOWEST_LEVEL, le=HIGHEST_LEVEL)]


class _Form(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MainPerson(_Form):
    name: _Text = Field(
        description="Their first name, or an ordinary one if the description gives none. Never a "
        "role such as 'Parent'."
    )
    role: _Text = Field(
        description="Who they are to the others, such as 'Data analyst, reports to Colin' or "
        "'Walter's child'."
    )
    background: _Text | None = Field(
        description="What the description says about them that everyone in the conversation knows. "
        "Null if it says nothing."
    )
    wants: _Text = Field(
        description="A full sentence with their name: what they want from this conversation, "
        "without why. Nothing about what they would settle for."
    )
    # Asked for the reason alone, models made one up for people who had not given any.
    why_words: _Text | None = Field(
        description="The words in the description in which main_person says why they want it, "
        "copied exactly. Null if there are none."
    )
    why: _Text | None = Field(
        description="What why_words come to, as a sentence of its own, by name. Null if there are "
        "none."
    )


class Other(_Form):
    name: _Text = Field(description="Their first name, never a role such as 'Manager'.")
    role: _Text = Field(
        description="Who they are to main_person, such as 'Priya's manager' or 'Alex's father'."
    )
    background: _Text = Field(description="What everyone in the conversation knows about them.")
    on_main_persons_side: bool = Field(
        description="True if they want the same result as main_person, such as a partner who is "
        "angry about the same bill. False if main_person has to tell, ask or convince them."
    )
    has_to_agree: bool = Field(
        description="True if the goal is only reached once this person has said yes themselves. "
        "False if it is enough that someone else does."
    )
    wants: _Text = Field(
        description="A full sentence with their name: what this person wants for themselves. It "
        "differs from what main_person wants, or there would be nothing to discuss."
    )
    first_objection: _Text = Field(
        description="A full sentence with their name: the reason this person gives for saying no "
        "at first, or for taking the news badly. A concrete reason, not only a feeling."
    )
    # With one thing to hear, people agreed as soon as it was said, or never.
    real_worry: _Text = Field(
        description="A full sentence with their name: a second reason behind the first, which this "
        "person does not say outright unless asked. What are they afraid will happen, in their "
        "own work or life? Something practical that could be solved, not only a feeling."
    )
    moods: list[_Text] = Field(
        min_length=2,
        max_length=3,
        description="States they could be in on the day, such as 'rushed between meetings'.",
    )
    warmth: _Level = Field(description="How warm they usually are, from 1 (cold) to 5 (warm).")
    patience: _Level = Field(description="From 1 (short-tempered) to 5 (very patient).")
    openness: _Level = Field(description="From 1 (set in their ways) to 5 (open-minded).")
    directness: _Level = Field(description="From 1 (only hints at problems) to 5 (blunt).")
    joins_later: bool = Field(description="True only if they are brought in part-way through.")


class Approach(_Form):
    name: _Text = Field(description="Two to four words, such as 'Market data first'. No numbering.")
    instructions: _Text = Field(description="How to open, what to stress and what to avoid.")


class Goal(_Form):
    # Until this was asked, "pay me or stop asking" became a goal of both.
    either_would_do: bool = Field(
        description="True if the description names two results and main_person would be content "
        "with either one, as in 'pay me back or give me the bike'."
    )
    # Asked for the statement alone, models dropped half of what the user wanted.
    parts: list[_Text] = Field(
        min_length=1,
        max_length=3,
        description="Each thing the description says main_person wants from this conversation. "
        "How the other person should feel counts as one only if the description says so, as in "
        "'I want to stay friends'. A figure given only as an example, as in 'say 50 a week', is "
        "not a part: write 'a fixed weekly amount'.",
    )
    statement: _Text = Field(
        description="What is true by the end if it went well for main_person, by name, such as "
        "'Dana agreed to a raise of 10% or more', or for news 'Sam can say what changes in May'. "
        "It covers every part and nothing more. A reader must be able to check it. Use only "
        "figures from the description, written as they are there. If it names no amount, name "
        "none. Write only what they really want: what they would settle for belongs in least, so "
        "never write 'or' and the smaller result here."
    )
    # Without this, the model made up a minimum for people who had not given one.
    settling_words: _Text | None = Field(
        description="The words in the description in which main_person says what they would "
        "settle for if they cannot get all of it, copied exactly. Null if there are none. What "
        "they want is not what they would settle for."
    )
    least: _Text | None = Field(
        description="What settling_words come to, as a statement like the one above. Null if "
        "there are none."
    )
    needs_agreement: bool = Field(
        description="True if main_person asks for something that the other side has to say yes to. "
        "False if main_person only tells them news or a decision, even if they will not like it."
    )


class DraftForm(_Form):
    # Comes first, so that every other field can use the name.
    main_person: MainPerson
    # Drafts used to lose the user's best arguments, and nobody may make up facts while talking.
    facts: list[_Text] = Field(
        min_length=1,
        max_length=10,
        description="Go through the description from start to end and list every fact in it, one "
        "per item, by name, with all figures and dates: what happened, what each person did or "
        "failed to do, what is going on in their lives, what is already decided, and every "
        "solution or offer that main_person has already worked out. Only what the description "
        "says. main_person can bring these up, so leave out how the others usually behave, what "
        "main_person only suspects, and what they would settle for.",
    )
    title: _Text = Field(
        description="What main_person does, in three to six words, such as 'Ask for a raise'."
    )
    situation: _Text = Field(
        description="Two or three sentences in the third person, using names: who they are to each "
        "other and what has happened so far, as the description tells it. One is enough if it "
        "tells little. Everyone in the conversation reads this, so leave out what main_person "
        "wants or plans, secrets, news the others have not heard, and who is to blame."
    )
    goal: Goal
    others: list[Other] = Field(min_length=1, max_length=3)
    approaches: list[Approach] = Field(min_length=2, max_length=3)
    endings_if_met: list[_Text] = Field(
        min_length=1,
        max_length=2,
        description="Ways it could end if the goal is met, two or three words each.",
    )
    # On its own, because in a list with the others it was sometimes left out.
    ending_without_agreement: _Text = Field(
        description="Two or three words that say only that they did not agree, or for news that "
        "it was not accepted."
    )
    endings_if_not: list[_Text] = Field(
        max_length=2,
        description="Other ways it could end if the goal is not met, two or three words each, "
        "such as a delay or only a part of the goal.",
    )


def field_guide() -> str:
    """Lists what to write in each field.

    Ollama uses a schema only to constrain the reply, so the model never reads the
    descriptions in it. They have to be in the prompt as well.
    """
    sections = {
        "": DraftForm,
        "main_person": MainPerson,
        "goal": Goal,
        "others": Other,
        "approaches": Approach,
    }
    return "\n".join(
        f"- {f'{section}.' if section else ''}{name}: {field.description}"
        for section, form in sections.items()
        for name, field in form.model_fields.items()
        if field.description
    )
