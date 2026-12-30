"""Local optional practice. The estimates are session heuristics, never hiring scores."""
import math
from collections import deque
from pydantic import BaseModel, Field, StrictInt, ConfigDict

SOURCE = "https://docs.python.org/3/tutorial/datastructures.html"
TOPICS = ("Stack", "Queue")


class Attempt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    choice: StrictInt = Field(ge=1, le=9)


class Session(BaseModel):
    model_config = ConfigDict(extra="forbid")
    attempts: list[Attempt] = Field(default_factory=list, max_length=12)


def probability(theta, difficulty, discrimination=1.0):
    z = max(-60, min(60, discrimination * (theta - difficulty)))
    return 1 / (1 + math.exp(-z))


def update(mastery, correct, learn=.15, guess=.25, slip=.1):
    a, b = (1-slip, guess) if correct else (slip, 1-guess)
    posterior = mastery*a / (mastery*a + (1-mastery)*b)
    return posterior + (1-posterior)*learn


def practice(session):
    mastery = dict.fromkeys(TOPICS, .3)
    theta = 0.
    feedback = ""
    previous = None
    missed = False
    seen = set()
    for i in range(len(session.attempts)+1):
        topic = previous if missed else min(TOPICS, key=lambda t: (mastery[t], t == previous))
        level = min((-1, 0, 1), key=lambda b: abs(probability(theta, b)-.7))
        # Deterministic replay, no generated labels. Execute only our own deque operations.
        for offset in range(81):
            numbers = [1+(i*5+offset+2*j)%9 for j in range(3+level)]
            if offset >= 9:
                numbers.reverse()
            if (topic,tuple(numbers)) not in seen:
                break
        seen.add((topic,tuple(numbers)))
        q = deque(numbers)
        remove = q.pop if topic == "Stack" else q.popleft
        extra = level == 1
        if extra:
            remove()
        key = remove()
        if i == len(session.attempts):
            question = f"{topic}: insert {', '.join(map(str,numbers))} in order into an empty {topic.lower()}. "
            question += "Remove one item. " if extra else ""
            return dict(question=question+"Which number comes out next?" if i < 12 else "",
                        feedback=feedback, source=SOURCE, completed=i,
                        mastery={t:round(v,3) for t,v in mastery.items()}, level=level)
        choice = session.attempts[i].choice
        missed = choice != key
        rule = "last in, first out (pop)" if topic=="Stack" else "first in, first out (popleft)"
        feedback = ("Correct. " if not missed else f"Expected {key}. ") + f"{topic} uses {rule}."
        if missed and choice == (q[0] if topic=="Stack" else q[-1]):
            feedback += " Check whether you removed from the opposite end."
        mastery[topic] = update(mastery[topic], not missed)
        theta += .5*(int(not missed)-probability(theta, level))
        previous = topic


DIMENSIONS = {"correctness","completeness","relevance","clarity","application"}


def hybrid(rubric, similarity, concepts, covered, errors, weights=(.60,.15,.25)):
    """Offline experiment only. Caller supplies independently reviewed concept IDs and errors."""
    if set(rubric)!=DIMENSIONS or not concepts or not set(covered)<=set(concepts):
        raise ValueError("Incomplete rubric or unknown concept")
    if len(weights)!=3 or not math.isclose(sum(weights),1):
        raise ValueError("Invalid weights")
    for value in (*rubric.values(), similarity, *weights):
        if type(value) not in (float,int) or not 0<=value<=1:
            raise ValueError("Expected a normalized input")
    missing=sorted(set(concepts)-set(covered))
    parts=(sum(rubric.values())/5, similarity, len(set(covered))/len(set(concepts)))
    score=sum(w*x for w,x in zip(weights,parts))
    return dict(score=min(score,.4) if errors else score, correct=sorted(set(covered)),
                missing=missing, critical_errors=errors, review=bool(errors),
                feedback="Resolve critical errors first" if errors else "Review missing concepts",
                recommended_topics=missing)


def rerank(hits, weakness, quality):
    """Only use with verified title-level quality and bucket-level weakness."""
    def score(hit):
        parts=(hit["score"],weakness[hit["bucket"]],quality[hit["title"]])
        if not all(0<=v<=1 for v in parts):
            raise ValueError("Expected normalized components")
        return sum(w*x for w,x in zip((.6,.25,.15),parts))
    return sorted(hits,key=score,reverse=True)

