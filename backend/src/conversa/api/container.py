"""Composition root: the one place where concrete adapters meet the core."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from conversa.adapters.content_fs import FileContentStore
from conversa.adapters.llm_claude_code import ClaudeCodeChatModel
from conversa.adapters.llm_fake import DemoChatModel
from conversa.adapters.llm_openai import OpenAICompatibleChatModel
from conversa.adapters.speech_kokoro import KokoroTextToSpeech
from conversa.adapters.speech_whisper import WhisperSpeechToText
from conversa.adapters.sqlite_repo import SqliteRepository
from conversa.agents import CorrectorAgent, SummarizerAgent, TutorAgent
from conversa.application.conversation import ConversationService
from conversa.application.learning import ProgressService, ReviewService
from conversa.application.speech import SpeechService
from conversa.config import LLMProvider, Settings
from conversa.ports import ChatModel, ContentStore, Repository, SpeechToText, TextToSpeech

log = logging.getLogger(__name__)


@dataclass
class Container:
    settings: Settings
    content: ContentStore
    repo: Repository
    chat_model: ChatModel
    corrector: CorrectorAgent
    conversations: ConversationService
    reviews: ReviewService
    progress: ProgressService
    speech: SpeechService
    stt: SpeechToText | None
    tts: TextToSpeech | None
    _owned_models: list[ChatModel]

    async def warm_up_speech(self) -> None:
        """Best effort: fetch and load the voice models before the first request."""
        for engine in (self.tts, self.stt):
            if engine is None:
                continue
            try:
                await engine.warm_up()
                log.info("speech model ready: %s", engine.model_name)
            except Exception as exc:  # surfaced again, with detail, on first use
                log.warning("speech warm-up failed for %s: %s", engine.model_name, exc)

    async def aclose(self) -> None:
        for model in self._owned_models:
            close = getattr(model, "aclose", None)
            if close is not None:
                await close()
        close_repo = getattr(self.repo, "close", None)
        if close_repo is not None:
            close_repo()


def build_container(
    settings: Settings,
    *,
    chat_model: ChatModel | None = None,
    repo: Repository | None = None,
    stt: SpeechToText | None = None,
    tts: TextToSpeech | None = None,
) -> Container:
    content = FileContentStore(settings.content_root)
    repo = repo or SqliteRepository(settings.database_path)

    if settings.speech_enabled:
        stt = stt or WhisperSpeechToText(
            settings.stt_model,
            models_dir=settings.models_dir,
            device=settings.stt_device,
            compute_type=settings.stt_compute_type,
        )
        tts = tts or KokoroTextToSpeech(
            models_dir=settings.models_dir, model_file=settings.tts_model_file
        )
    speech = SpeechService(
        stt, tts, language=content.pair.target_language.code, default_voice=settings.tts_voice
    )

    owned: list[ChatModel] = []

    def model_for(name: str | None) -> ChatModel:
        if chat_model is not None:
            return chat_model
        if settings.llm_provider is LLMProvider.DEMO:
            m: ChatModel = DemoChatModel()
        elif settings.llm_provider is LLMProvider.CLAUDE_CODE:
            m = ClaudeCodeChatModel(
                name or settings.claude_model,
                timeout_s=settings.llm_timeout_s,
                effort=settings.claude_effort,
            )
        else:
            m = OpenAICompatibleChatModel(
                settings.llm_base_url,
                name or settings.llm_model,
                api_key=settings.llm_api_key,
                timeout_s=settings.llm_timeout_s,
                structured_mode=settings.llm_structured_output,
            )
        owned.append(m)
        return m

    main_model = model_for(None)
    corrector_model = (
        model_for(settings.corrector_model) if settings.corrector_model else main_model
    )
    summarizer_model = (
        model_for(settings.summarizer_model) if settings.summarizer_model else main_model
    )

    tutor = TutorAgent(main_model, content.pair, history_window=settings.history_window)
    corrector = CorrectorAgent(
        corrector_model, content.pair, content.taxonomy, few_shot=settings.corrector_few_shot
    )
    summarizer = SummarizerAgent(summarizer_model, content.pair, content.taxonomy)

    return Container(
        settings=settings,
        content=content,
        repo=repo,
        chat_model=main_model,
        corrector=corrector,
        conversations=ConversationService(repo, content, tutor, corrector, summarizer),
        reviews=ReviewService(repo),
        progress=ProgressService(repo, content),
        speech=speech,
        stt=stt,
        tts=tts,
        _owned_models=owned,
    )
