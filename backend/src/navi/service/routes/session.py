"""Session route handlers."""

import asyncio
import json
from typing import List, Optional

from fastapi import (
    APIRouter,
    WebSocket,
    WebSocketDisconnect,
    HTTPException,
    Request,
    Query,
    Form,
    UploadFile,
    File,
    Depends,
)

from ..auth import JWTPayload, require_permission, require_permission_ws
from ..models import CreateSessionResponse, SessionSummaryResponse, ErrorMessage
from ..permissions import Permission
from ..session import SessionAnalysisConfig
from ..audio_source import WebSocketAudioSource
from ...utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter()

ALLOWED_EXTENSIONS = {".txt", ".md"}
MAX_FILE_SIZE_BYTES = 1024 * 1024  # 1MB
MAX_PROMPT_FILE_SIZE_BYTES = 100 * 1024  # 100KB


@router.post("/sessions", response_model=CreateSessionResponse)
async def create_session(
    request: Request,
    context_file: Optional[UploadFile] = File(
        None, description="Context file (TXT or MD)"
    ),
    audio_sample_rate: int = Form(16000, description="Audio sample rate in Hz"),
    context_text: Optional[str] = Form(
        None, description="Context as text (alternative to file)"
    ),
    analysis_enabled: Optional[bool] = Form(
        None, description="Enable/disable LLM analysis"
    ),
    analysis_mode: Optional[str] = Form(
        None, description="Analysis mode: 'standard' or 'advanced'"
    ),
    analysis_model: Optional[str] = Form(
        None, description="LLM model (e.g., gemini-1.5-pro)"
    ),
    analysis_cadence: Optional[float] = Form(
        None, description="Seconds between analyses"
    ),
    utterances_between_analysis: Optional[int] = Form(
        None, description="Utterances between analyses"
    ),
    context_utterances_to_send: Optional[int] = Form(
        None, description="Utterances to include in LLM context"
    ),
    system_prompt_file: Optional[UploadFile] = File(
        None, description="Custom system prompt file (TXT or MD)"
    ),
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_SESSIONS)),
) -> CreateSessionResponse:
    """
    Create a new interview session.

    Optionally upload a context file (TXT/MD) or provide context_text for initial analysis.
    Per-session configuration can override server defaults.
    Returns session ID with WebSocket URL for audio streaming.
    """
    session_manager = request.app.state.session_manager
    analysis_config = request.app.state.config.analysis
    initial_context: Optional[str] = None
    system_prompt: Optional[str] = None

    # Validate per-session config parameters
    if analysis_mode is not None:
        if analysis_mode not in ["standard", "advanced"]:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid analysis_mode '{analysis_mode}'. Allowed: 'standard', 'advanced'",
            )

    if analysis_model is not None:
        if analysis_model not in analysis_config.allowed_models:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid analysis_model '{analysis_model}'. Allowed: {', '.join(analysis_config.allowed_models)}",
            )

    if analysis_cadence is not None:
        if analysis_cadence < analysis_config.min_analysis_cadence_seconds:
            raise HTTPException(
                status_code=400,
                detail=f"analysis_cadence must be >= {analysis_config.min_analysis_cadence_seconds} seconds",
            )

    # Process system prompt file if provided
    if system_prompt_file and system_prompt_file.filename:
        import os

        ext = os.path.splitext(system_prompt_file.filename)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid system prompt file type '{ext}'. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
            )

        try:
            prompt_content = await system_prompt_file.read()

            if len(prompt_content) > MAX_PROMPT_FILE_SIZE_BYTES:
                raise HTTPException(
                    status_code=400,
                    detail=f"System prompt file too large. Maximum size: {MAX_PROMPT_FILE_SIZE_BYTES // 1024}KB",
                )

            system_prompt = prompt_content.decode("utf-8")

            if len(system_prompt) > analysis_config.max_system_prompt_length:
                raise HTTPException(
                    status_code=400,
                    detail=f"System prompt exceeds maximum length of {analysis_config.max_system_prompt_length} characters",
                )

            logger.info(
                f"Loaded system prompt file: {system_prompt_file.filename} ({len(prompt_content)} bytes)"
            )

        except UnicodeDecodeError:
            raise HTTPException(
                status_code=400, detail="System prompt file must be valid UTF-8 text"
            )
        finally:
            await system_prompt_file.close()

    # Process context file if provided
    if context_file and context_file.filename:
        import os

        ext = os.path.splitext(context_file.filename)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid file type '{ext}'. Allowed: {', '.join(ALLOWED_EXTENSIONS)}",
            )

        try:
            content = await context_file.read()

            if len(content) > MAX_FILE_SIZE_BYTES:
                raise HTTPException(
                    status_code=400,
                    detail=f"File too large. Maximum size: {MAX_FILE_SIZE_BYTES // 1024}KB",
                )

            initial_context = content.decode("utf-8")
            logger.info(
                f"Loaded context file: {context_file.filename} ({len(content)} bytes)"
            )

        except UnicodeDecodeError:
            raise HTTPException(status_code=400, detail="File must be valid UTF-8 text")
        finally:
            await context_file.close()

    # Use context_text if no file was provided
    if initial_context is None and context_text is not None:
        initial_context = context_text
        logger.info(f"Using context_text ({len(context_text)} chars)")

    # Build per-session config if any overrides provided
    session_analysis_config: Optional[SessionAnalysisConfig] = None
    has_overrides = any(
        [
            analysis_enabled is not None,
            analysis_mode,
            analysis_model,
            analysis_cadence,
            utterances_between_analysis,
            context_utterances_to_send,
            system_prompt,
        ]
    )
    if has_overrides:
        session_analysis_config = SessionAnalysisConfig(
            analysis_enabled=analysis_enabled,
            analysis_mode=analysis_mode,
            analysis_model=analysis_model,
            analysis_cadence=analysis_cadence,
            utterances_between_analysis=utterances_between_analysis,
            context_utterances_to_send=context_utterances_to_send,
            system_prompt=system_prompt,
        )

    try:
        session = await session_manager.create_session(
            initial_context=initial_context,
            sample_rate=audio_sample_rate,
            session_analysis_config=session_analysis_config,
        )

        # Build WebSocket URL
        base_url = str(request.base_url).rstrip("/")
        ws_url = base_url.replace("http://", "ws://").replace("https://", "wss://")
        websocket_url = f"{ws_url}/sessions/{session.session_id}/audio"

        return CreateSessionResponse(
            session_id=session.session_id,
            websocket_url=websocket_url,
            initial_analysis=session.initial_analysis,
        )

    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error(f"Error creating session: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to create session")


@router.delete("/sessions/{session_id}", response_model=SessionSummaryResponse)
async def complete_session(
    request: Request,
    session_id: str,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_SESSIONS)),
) -> SessionSummaryResponse:
    """
    Complete a session and return final summary.

    This stops transcription/analysis, generates the summary, and cleans up resources.
    """
    session_manager = request.app.state.session_manager

    summary = await session_manager.complete_session(session_id)

    if summary is None:
        raise HTTPException(status_code=404, detail="Session not found")

    return SessionSummaryResponse(**summary)


@router.get("/sessions")
async def list_sessions(
    request: Request,
    status: Optional[str] = Query(
        None, description="Filter by status (active, completed)"
    ),
    limit: int = Query(100, ge=1, le=1000),
    skip: int = Query(0, ge=0),
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_SESSIONS)),
) -> List[dict]:
    """
    List all sessions from the database.

    Requires Supabase to be enabled.
    """
    session_manager = request.app.state.session_manager

    if not session_manager.database or not session_manager.database.enabled:
        raise HTTPException(
            status_code=501, detail="Supabase persistence is not enabled"
        )

    return await session_manager.list_sessions(status, limit, skip)


@router.get("/sessions/{session_id}")
async def get_session(
    request: Request,
    session_id: str,
    include_transcriptions: bool = Query(
        True, description="Include transcription logs"
    ),
    include_analyses: bool = Query(True, description="Include analysis logs"),
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_SESSIONS)),
) -> dict:
    """
    Get full session data including transcriptions and analyses.

    Requires Supabase to be enabled.
    """
    session_manager = request.app.state.session_manager

    if not session_manager.database or not session_manager.database.enabled:
        raise HTTPException(
            status_code=501, detail="Supabase persistence is not enabled"
        )

    session_data = await session_manager.get_session_data(session_id)

    if session_data is None:
        raise HTTPException(status_code=404, detail="Session not found")

    # Optionally exclude transcriptions/analyses
    if not include_transcriptions:
        session_data.pop("transcriptions", None)
    if not include_analyses:
        session_data.pop("analyses", None)

    return session_data


@router.get("/sessions/{session_id}/transcriptions")
async def get_session_transcriptions(
    request: Request,
    session_id: str,
    limit: int = Query(1000, ge=1, le=10000),
    skip: int = Query(0, ge=0),
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_SESSIONS)),
) -> List[dict]:
    """
    Get transcription logs for a session.

    Requires Supabase to be enabled.
    """
    session_manager = request.app.state.session_manager

    if not session_manager.database or not session_manager.database.enabled:
        raise HTTPException(
            status_code=501, detail="Supabase persistence is not enabled"
        )

    return await session_manager.session_repo.get_transcriptions(
        session_id, limit, skip
    )


@router.get("/sessions/{session_id}/analyses")
async def get_session_analyses(
    request: Request,
    session_id: str,
    limit: int = Query(100, ge=1, le=1000),
    skip: int = Query(0, ge=0),
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_SESSIONS)),
) -> List[dict]:
    """
    Get analysis logs for a session.

    Requires Supabase to be enabled.
    """
    session_manager = request.app.state.session_manager

    if not session_manager.database or not session_manager.database.enabled:
        raise HTTPException(
            status_code=501, detail="Supabase persistence is not enabled"
        )

    return await session_manager.session_repo.get_analyses(session_id, limit, skip)


@router.websocket("/sessions/{session_id}/audio")
async def websocket_audio(
    websocket: WebSocket,
    session_id: str,
    token: Optional[str] = Query(None, description="JWT token for WebSocket auth"),
):
    """
    WebSocket endpoint for audio streaming.

    Client sends:
    - Raw PCM int16 bytes for audio
    - JSON message {"type": "finish"} to complete the session

    Server sends JSON transcription/analysis messages.

    Authentication: Pass JWT token via query parameter (e.g., ?token=eyJ...)
    Requires manage_sessions permission.
    """
    from ..auth import _validate_jwt
    from typing import Any, cast

    class _FakeRequest:
        def __init__(self, app: Any):
            self.app = app

    try:
        jwt_payload = _validate_jwt(cast(Request, _FakeRequest(websocket.app)), token)
        if not jwt_payload.has_permission(Permission.MANAGE_SESSIONS):
            await websocket.close(
                code=4003, reason="Permission denied: manage_sessions required"
            )
            return
    except HTTPException as e:
        await websocket.close(code=4001, reason=e.detail)
        return

    session_manager = websocket.app.state.session_manager

    session = await session_manager.get_session(session_id)
    if session is None:
        await websocket.close(code=4004, reason="Session not found")
        return

    await websocket.accept()
    logger.info(f"WebSocket connected for session {session_id}")

    session.websocket = websocket
    session.set_event_loop(asyncio.get_event_loop())

    def transcription_callback(transcription: dict) -> None:
        """Called by transcription engine with results."""
        speaker_id = transcription.get("speaker", 0)

        speaker_label = "Unknown"
        if session.llm_analyzer:
            speaker_label = session.llm_analyzer.get_speaker_label(speaker_id)

        session.queue_message(
            {
                "type": "transcription",
                "text": transcription.get("text", ""),
                "speaker": speaker_id,
                "speaker_label": speaker_label,
                "timestamp": transcription.get("timestamp", 0.0),
                "is_final": transcription.get("is_final", True),
            }
        )

        session._loop.create_task(
            session_manager.save_transcription(session_id, transcription, speaker_label)
        )

        if session.llm_analyzer:
            session.llm_analyzer.process(transcription)

    audio_source = WebSocketAudioSource(
        sample_rate=session.sample_rate,
        callback=lambda audio, source_id: (
            session.transcription_engine.transcribe(audio, source_id)
            if session.transcription_engine
            else None
        ),
    )

    session.start_transcription(output_callback=transcription_callback)

    async def send_messages():
        try:
            while True:
                message = await session.get_next_message()
                await websocket.send_json(message)
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"Error sending message: {e}")

    send_task = session._loop.create_task(send_messages())
    session_completed = False

    try:
        while True:
            message = await websocket.receive()

            if message["type"] == "websocket.receive":
                if "bytes" in message and message["bytes"]:
                    audio_source.process_audio_bytes(message["bytes"])
                elif "text" in message and message["text"]:
                    try:
                        command = json.loads(message["text"])
                        if command.get("type") == "finish":
                            logger.info(
                                f"Received finish command for session {session_id}"
                            )
                            summary = await session_manager.complete_session(session_id)
                            session_completed = True
                            if summary:
                                await websocket.send_json(
                                    {"type": "session_complete", "summary": summary}
                                )
                            await websocket.close(code=1000, reason="Session completed")
                            break
                        elif command.get("type") == "analyze_now":
                            logger.info(
                                f"Received analyze_now command for session {session_id}"
                            )
                            if session.llm_analyzer:
                                triggered = session.llm_analyzer.analyze_now()
                                await websocket.send_json(
                                    {
                                        "type": "analyze_now_ack",
                                        "triggered": triggered,
                                        "message": (
                                            "Analysis triggered"
                                            if triggered
                                            else "Analysis not available"
                                        ),
                                    }
                                )
                            else:
                                await websocket.send_json(
                                    {
                                        "type": "analyze_now_ack",
                                        "triggered": False,
                                        "message": "LLM analysis is not enabled for this session",
                                    }
                                )
                    except json.JSONDecodeError:
                        logger.warning(f"Invalid JSON received: {message['text']}")

            elif message["type"] == "websocket.disconnect":
                break

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for session {session_id}")

    except Exception as e:
        logger.error(f"WebSocket error for session {session_id}: {e}")
        try:
            error_msg = ErrorMessage(error=str(e), code="WEBSOCKET_ERROR")
            await websocket.send_json(error_msg.model_dump())
        except Exception:
            pass

    finally:
        send_task.cancel()
        try:
            await send_task
        except asyncio.CancelledError:
            pass

        if not session_completed:
            session.stop_transcription()
            session.websocket = None
        logger.info(f"WebSocket cleanup complete for session {session_id}")
