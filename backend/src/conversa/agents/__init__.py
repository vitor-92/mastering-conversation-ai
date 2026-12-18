"""Runtime agents: each one owns a versioned prompt, builds its own context
window and validates its own output. They depend only on ``conversa.ports``.

- ``TutorAgent``      streams the in-character conversation reply.
- ``CorrectorAgent``  returns schema-constrained feedback on one learner message.
- ``SummarizerAgent`` writes end-of-session feedback.
"""

from conversa.agents.corrector import CorrectorAgent, CorrectorResult
from conversa.agents.summarizer import SummarizerAgent
from conversa.agents.tutor import TutorAgent

__all__ = ["CorrectorAgent", "CorrectorResult", "SummarizerAgent", "TutorAgent"]
