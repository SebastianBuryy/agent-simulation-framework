"""What the user told us about their conversation."""

from collections.abc import Sequence
from dataclasses import dataclass

from pydantic import BaseModel, Field

MAX_DESCRIPTION = 4000
_MAX_QUESTION = 500
_MAX_ANSWER = 1000


class Answered(BaseModel):
    """One of our questions with its answer, which is blank when the user skipped it."""

    question: str = Field(max_length=_MAX_QUESTION)
    answer: str = Field(max_length=_MAX_ANSWER)


@dataclass(frozen=True)
class Account:
    """A description, with the answers to any questions about it.

    Raises `ValueError` when the description is empty or too long.
    """

    description: str
    answers: Sequence[Answered] = ()

    def __post_init__(self) -> None:
        if not self.description.strip():
            raise ValueError("describe the conversation first")
        if len(self.description.strip()) > MAX_DESCRIPTION:
            raise ValueError(f"the description is longer than {MAX_DESCRIPTION:,} characters")

    @property
    def said(self) -> str:
        """Only the user's own words. A question can hold figures and offers they never gave."""
        return "\n".join([self.description.strip(), *(a.answer.strip() for a in self._answered)])

    @property
    def told(self) -> str:
        """Everything, with the questions that the answers belong to."""
        description = self.description.strip()
        if not self._answered:
            return description
        return "\n".join(
            [
                f"{description}\n",
                "They were then asked some questions, in which 'you' is the person who wrote this:",
                *(f"- {a.question.strip()}\n  {a.answer.strip()}" for a in self._answered),
            ]
        )

    @property
    def _answered(self) -> list[Answered]:
        return [answer for answer in self.answers if answer.answer.strip()]
