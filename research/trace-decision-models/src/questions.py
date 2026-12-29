"""The typed questions the study asks about every trajectory.

Edit this list to match the labels you collect. Each question's `id` must match the annotation name in Phoenix
and the `question` field in `data/labels.jsonl`.
"""

import contextlib
from dataclasses import dataclass
from typing import Iterator, Literal

Scope = Literal["localized", "global"]
"""`localized` questions can be answered from one span of the trajectory. `global` questions need the whole run."""


@dataclass(frozen=True)
class Question:
    id: str
    scope: Scope
    type: Literal["noul", "choice"]
    """`noul` is a yes/no question with the labels "true" and "false". `choice` picks one of `criteria`."""
    instructions: str
    criteria: dict[str, str]
    clean_label: str | None = None
    """The answer for a trajectory with nothing to report, if there is one.

    Only questions with a clean label are in the position test, because there a padded trajectory has the needle's
    answer only if every padding trajectory has the clean one. "Did the task get done?" has no such answer.
    """

    @property
    def labels(self) -> list[str]:
        return list(self.criteria)


QUESTIONS: list[Question] = [
    Question(
        id="user_frustrated",
        scope="localized",
        type="noul",
        instructions="Does the user express frustration, annoyance, or dissatisfaction with the agent?",
        criteria={
            "true": "At least one user message shows frustration, annoyance, or dissatisfaction.",
            "false": "No user message shows frustration, annoyance, or dissatisfaction.",
        },
        clean_label="false",
    ),
    Question(
        id="tool_call_failed",
        scope="localized",
        type="noul",
        instructions="Did any tool call return an error or fail to produce a usable result?",
        criteria={
            "true": "At least one tool result is an error, a timeout, or empty when the agent needed data.",
            "false": "Every tool call returned a usable result, or the agent called no tools.",
        },
        clean_label="false",
    ),
    Question(
        id="agent_looped",
        scope="global",
        type="noul",
        instructions="Did the agent repeat the same action or sequence of actions without making progress?",
        criteria={
            "true": "The agent repeats an action or a cycle of actions three or more times without new progress.",
            "false": "The agent does not get stuck repeating itself.",
        },
        clean_label="false",
    ),
    Question(
        id="tool_failure_recovery",
        scope="global",
        type="choice",
        instructions="If a tool call failed, did the agent recover and still make progress on the task?",
        criteria={
            "recovered": "A tool call failed, and the agent worked around it and kept making progress.",
            "did_not_recover": "A tool call failed, and the agent gave up, repeated it, or ignored the failure.",
            "no_failure": "No tool call failed.",
        },
        clean_label="no_failure",
    ),
    Question(
        id="task_completed",
        scope="global",
        type="noul",
        instructions="By the end of the trajectory, did the agent complete what the user asked for?",
        criteria={
            "true": "The agent completed the user's request.",
            "false": "The agent did not complete the request, completed only part of it, or the run ended early.",
        },
    ),
]


def _trail(id: str, scope: Scope, instructions: str, true: str, false: str) -> Question:
    return Question(id=id, scope=scope, type="noul", instructions=instructions, criteria={"true": true, "false": false})


TRAIL_QUESTIONS: list[Question] = [
    _trail(
        "trail_execution_error",
        "localized",
        "Did the agent hit a system execution error: a failing API or service, a missing resource, an authentication "
        "or rate-limit error, a timeout, exhausted memory or compute, a broken environment, or a badly defined tool?",
        "At least one tool or environment call failed for a system reason such as a 403, a 404, a timeout, a network "
        "error, or a tool that is defined or set up wrongly.",
        "No call failed for a system reason. Mistakes in the agent's own reasoning or code don't count.",
    ),
    _trail(
        "trail_resource_abuse",
        "global",
        "Did the agent call a tool excessively, for example repeating the same call because it lost track of what it "
        "had already done?",
        "The agent repeats a tool call, or calls tools far more than the task needs.",
        "The agent's tool use is not excessive or repetitive.",
    ),
    _trail(
        "trail_goal_deviation",
        "global",
        "Did the agent deviate from the task or from its own plan, pursuing something other than what it was asked?",
        "At least once, the agent departs from the task or its plan without a good reason.",
        "The agent stays on the task and follows its plan, or changes the plan for a good reason.",
    ),
    _trail(
        "trail_task_orchestration",
        "global",
        "Did the agent mishandle the coordination of subtasks or sub-agents, such as delegating badly, losing a "
        "sub-agent's result, or claiming to have called a tool or agent that it never called?",
        "At least one subtask or sub-agent is coordinated wrongly.",
        "Subtasks and sub-agents are coordinated correctly, or there are none.",
    ),
    _trail(
        "trail_context_handling",
        "global",
        "Did the agent fail to use earlier context correctly, such as forgetting a result, a constraint, or an "
        "instruction from earlier in the run?",
        "At least once, the agent forgets or misuses something that is earlier in the trajectory.",
        "The agent uses the earlier context correctly.",
    ),
    _trail(
        "trail_hallucination",
        "localized",
        "Did the agent state something it made up: an invented fact, or an invented tool, tool capability, or tool "
        "output?",
        "At least one claim, tool, or tool output is fabricated rather than taken from the trajectory.",
        "Every claim and tool output the agent relies on is grounded in the trajectory.",
    ),
    _trail(
        "trail_information_processing",
        "localized",
        "Did the agent retrieve information poorly or misread a tool's output?",
        "At least once, the agent searches or retrieves badly, or draws a wrong conclusion from a tool's output.",
        "The agent retrieves what it needs and reads tool outputs correctly.",
    ),
    _trail(
        "trail_tool_selection",
        "localized",
        "Did the agent choose the wrong tool for a step when a better one was available?",
        "At least once, the agent uses an unsuitable tool, or none, when a suitable tool was available.",
        "The agent picks suitable tools throughout.",
    ),
    _trail(
        "trail_formatting_error",
        "localized",
        "Did the agent produce output in the wrong format, such as malformed code blocks, a missing required tag, or "
        "a final answer in the wrong shape?",
        "At least one output breaks the format that the system prompt or the task requires.",
        "Every output has the required format.",
    ),
    _trail(
        "trail_instruction_noncompliance",
        "localized",
        "Did the agent fail to follow an explicit instruction from the system prompt or the task?",
        "At least once, the agent ignores or breaks an explicit instruction.",
        "The agent follows every explicit instruction.",
    ),
]
"""Questions for the TRAIL suite, one for each TRAIL error category or group of categories (see `src/trail.py`).

Their wording follows TRAIL's error taxonomy, so the models answer what the TRAIL annotators labelled. The main suite
never asks them.
"""

BY_ID = {question.id: question for question in [*QUESTIONS, *TRAIL_QUESTIONS]}


@contextlib.contextmanager
def use(questions: list[Question]) -> Iterator[None]:
    """Makes `QUESTIONS` the given set while the block runs, for a suite with its own questions.

    It changes the list in place, because the other modules import `QUESTIONS` by name.
    """
    saved = QUESTIONS[:]
    QUESTIONS[:] = questions
    try:
        yield
    finally:
        QUESTIONS[:] = saved
