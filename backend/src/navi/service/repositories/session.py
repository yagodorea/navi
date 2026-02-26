"""Session repository for database operations."""

import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional

from supabase import AsyncClient

from ...utils.logger import get_logger

logger = get_logger(__name__)


class SessionRepository:
    """Repository for session CRUD operations."""

    def __init__(self, client: Optional[AsyncClient]):
        """
        Initialize session repository.

        Args:
            client: Supabase async client (can be None if Supabase is disabled)
        """
        self.client = client

    @property
    def enabled(self) -> bool:
        """Check if database is available."""
        return self.client is not None

    def _parse_timestamp(self, ts: str) -> float:
        """Parse ISO timestamp to Unix timestamp."""
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()

    async def _get_internal_session_id(self, session_id: str) -> Optional[str]:
        """Get the internal UUID for a session by its string session_id."""
        if self.client is None:
            return None

        result = await self.client.table("sessions").select("id").eq("session_id", session_id).execute()

        if result.data and len(result.data) > 0:
            return result.data[0]["id"]
        return None

    async def create(
        self,
        session_id: str,
        sample_rate: int,
        initial_analysis: Optional[Dict] = None
    ) -> None:
        """
        Create a new session record.

        Args:
            session_id: Unique session identifier
            sample_rate: Audio sample rate
            initial_analysis: Optional initial context analysis
        """
        if self.client is None:
            return

        internal_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        session_doc = {
            "id": internal_id,
            "session_id": session_id,
            "created_at": now.isoformat(),
            "status": "active",
            "sample_rate": sample_rate,
            "initial_analysis": initial_analysis,
            "final_summary": None,
            "completed_at": None,
            "transcription_count": 0,
            "analysis_count": 0,
            "final_transcription": ""
        }

        await self.client.table("sessions").insert(session_doc).execute()
        logger.info(f"Session {session_id} saved to Supabase")

    async def get(self, session_id: str) -> Optional[Dict]:
        """
        Get session metadata by ID (excludes transcriptions and analyses).

        Args:
            session_id: Session identifier

        Returns:
            Session document or None
        """
        if self.client is None:
            return None

        result = await self.client.table("sessions").select("*").eq("session_id", session_id).execute()

        if not result.data or len(result.data) == 0:
            return None

        doc = result.data[0]
        return {
            "session_id": doc["session_id"],
            "created_at": self._parse_timestamp(doc["created_at"]),
            "created_at_iso": doc["created_at"],
            "status": doc["status"],
            "sample_rate": doc["sample_rate"],
            "initial_analysis": doc.get("initial_analysis"),
            "final_summary": doc.get("final_summary"),
            "completed_at": self._parse_timestamp(doc["completed_at"]) if doc.get("completed_at") else None,
            "completed_at_iso": doc.get("completed_at"),
            "transcription_count": doc.get("transcription_count", 0),
            "analysis_count": doc.get("analysis_count", 0),
            "final_transcription": doc.get("final_transcription", ""),
        }

    async def get_full(self, session_id: str) -> Optional[Dict]:
        """
        Get complete session data including transcriptions and analyses.

        Args:
            session_id: Session identifier

        Returns:
            Full session data or None
        """
        if self.client is None:
            return None

        # Get session
        session = await self.get(session_id)
        if session is None:
            return None

        # Get internal ID for foreign key lookups
        internal_id = await self._get_internal_session_id(session_id)
        if internal_id is None:
            return None

        # Get transcriptions
        transcriptions = await self._get_transcriptions_by_internal_id(internal_id)

        # Get analyses
        analyses = await self._get_analyses_by_internal_id(internal_id)

        session["transcriptions"] = transcriptions
        session["analyses"] = analyses

        return session

    async def list(
        self,
        status: Optional[str] = None,
        limit: int = 100,
        skip: int = 0
    ) -> List[Dict]:
        """
        List sessions with optional filtering.

        Args:
            status: Filter by status (active, completed)
            limit: Maximum number of sessions to return
            skip: Number of sessions to skip

        Returns:
            List of session documents
        """
        if self.client is None:
            return []

        query = self.client.table("sessions").select("*")

        if status:
            query = query.eq("status", status)

        result = (
            await query
            .order("created_at", desc=True)
            .range(skip, skip + limit - 1)
            .execute()
        )

        sessions = []
        for doc in result.data or []:
            sessions.append({
                "session_id": doc["session_id"],
                "created_at": self._parse_timestamp(doc["created_at"]),
                "created_at_iso": doc["created_at"],
                "status": doc["status"],
                "sample_rate": doc["sample_rate"],
                "initial_analysis": doc.get("initial_analysis"),
                "final_summary": doc.get("final_summary"),
                "completed_at": self._parse_timestamp(doc["completed_at"]) if doc.get("completed_at") else None,
                "completed_at_iso": doc.get("completed_at"),
                "transcription_count": doc.get("transcription_count", 0),
                "analysis_count": doc.get("analysis_count", 0),
                "final_transcription": doc.get("final_transcription", ""),
            })
        return sessions

    async def complete(
        self,
        session_id: str,
        final_summary: Dict
    ) -> None:
        """
        Mark session as completed and save final summary.

        Args:
            session_id: Session identifier
            final_summary: Final interview summary
        """
        if self.client is None:
            return

        now = datetime.now(timezone.utc)

        await self.client.table("sessions").update({
            "status": "completed",
            "final_summary": final_summary,
            "completed_at": now.isoformat(),
        }).eq("session_id", session_id).execute()

        logger.info(f"Session {session_id} marked as completed")

    async def save_transcription(
        self,
        session_id: str,
        transcription: Dict,
        speaker_label: str = "Unknown"
    ) -> None:
        """
        Save a transcription record to the transcriptions table.

        Args:
            session_id: Session identifier
            transcription: Transcription data
            speaker_label: Human-readable speaker label
        """
        if self.client is None:
            return

        # Get internal session ID
        internal_id = await self._get_internal_session_id(session_id)
        if internal_id is None:
            logger.warning(f"Session {session_id} not found, cannot save transcription")
            return

        timestamp = transcription.get("timestamp", datetime.now(timezone.utc).timestamp())
        timestamp_dt = datetime.fromtimestamp(timestamp, tz=timezone.utc)
        text = transcription.get("text", "")

        # Create transcription record
        transcription_doc = {
            "id": str(uuid.uuid4()),
            "session_id": internal_id,
            "timestamp": timestamp_dt.isoformat(),
            "text": text,
            "speaker": transcription.get("speaker", 0),
            "speaker_label": speaker_label,
            "is_final": transcription.get("is_final", True),
            "words": transcription.get("words", []),
        }

        # Insert transcription
        await self.client.table("transcriptions").insert(transcription_doc).execute()

        # Update session counts and final_transcription
        short_timestamp = timestamp_dt.strftime("%Y-%m-%dT%H:%M:%S")
        transcript_line = f'{short_timestamp} [{speaker_label}] - {text}\n'

        # Get current session data
        session_result = await self.client.table("sessions").select("transcription_count, final_transcription").eq("id", internal_id).execute()

        if session_result.data and len(session_result.data) > 0:
            current = session_result.data[0]
            new_count = current.get("transcription_count", 0) + 1
            new_transcript = (current.get("final_transcription") or "") + transcript_line

            await self.client.table("sessions").update({
                "transcription_count": new_count,
                "final_transcription": new_transcript,
            }).eq("id", internal_id).execute()

    async def _get_transcriptions_by_internal_id(
        self,
        internal_id: str,
        limit: int = 10000,
        skip: int = 0
    ) -> List[Dict]:
        """Get transcriptions by internal session ID."""
        result = (
            await self.client.table("transcriptions")
            .select("*")
            .eq("session_id", internal_id)
            .order("timestamp")
            .range(skip, skip + limit - 1)
            .execute()
        )

        transcriptions = []
        for doc in result.data or []:
            transcriptions.append({
                "timestamp": self._parse_timestamp(doc["timestamp"]),
                "timestamp_iso": doc["timestamp"],
                "text": doc["text"],
                "speaker": doc["speaker"],
                "speaker_label": doc["speaker_label"],
                "is_final": doc["is_final"],
                "words": doc.get("words", []),
            })
        return transcriptions

    async def get_transcriptions(
        self,
        session_id: str,
        limit: int = 1000,
        skip: int = 0
    ) -> List[Dict]:
        """
        Get transcriptions for a session.

        Args:
            session_id: Session identifier
            limit: Maximum records to return
            skip: Records to skip

        Returns:
            List of transcription documents
        """
        if self.client is None:
            return []

        # Get internal session ID
        internal_id = await self._get_internal_session_id(session_id)
        if internal_id is None:
            return []

        return await self._get_transcriptions_by_internal_id(internal_id, limit, skip)

    async def save_analysis(
        self,
        session_id: str,
        analysis: Dict
    ) -> None:
        """
        Save an analysis record to the analyses table.

        Args:
            session_id: Session identifier
            analysis: Analysis data
        """
        if self.client is None:
            return

        # Get internal session ID
        internal_id = await self._get_internal_session_id(session_id)
        if internal_id is None:
            logger.warning(f"Session {session_id} not found, cannot save analysis")
            return

        is_advanced = analysis.get("mode") == "advanced"
        timestamp = analysis.get("timestamp", datetime.now(timezone.utc).timestamp())
        timestamp_dt = datetime.fromtimestamp(timestamp, tz=timezone.utc)

        if is_advanced:
            topic_analysis = analysis.get("topic_analysis", {})
            analysis_doc = {
                "id": str(uuid.uuid4()),
                "session_id": internal_id,
                "timestamp": timestamp_dt.isoformat(),
                "analysis_type": "advanced",
                "mode": "advanced",
                "current_theme": topic_analysis.get("current_theme", ""),
                "topics": topic_analysis.get("topics", []),
                "signals": analysis.get("signals", {}),
                "inconsistencies": analysis.get("inconsistencies", []),
                "suggested_questions": analysis.get("suggested_questions", []),
                "triggered_by": analysis.get("triggered_by"),
                "processing_time": None,
                "utterance_count": None,
            }
        else:
            analysis_doc = {
                "id": str(uuid.uuid4()),
                "session_id": internal_id,
                "timestamp": timestamp_dt.isoformat(),
                "analysis_type": analysis.get("analysis_type", "conversation"),
                "mode": "standard",
                "current_theme": analysis.get("current_theme", ""),
                "topics": analysis.get("topics", []),
                "signals": analysis.get("signals", {}),
                "inconsistencies": analysis.get("signals", {}).get("inconsistencies", []),
                "suggested_questions": analysis.get("suggested_questions", []),
                "triggered_by": None,
                "processing_time": analysis.get("processing_time"),
                "utterance_count": analysis.get("utterance_count"),
            }

        # Insert analysis
        await self.client.table("analyses").insert(analysis_doc).execute()

        # Update session analysis count
        session_result = await self.client.table("sessions").select("analysis_count").eq("id", internal_id).execute()

        if session_result.data and len(session_result.data) > 0:
            current = session_result.data[0]
            new_count = current.get("analysis_count", 0) + 1

            await self.client.table("sessions").update({
                "analysis_count": new_count,
            }).eq("id", internal_id).execute()

    async def _get_analyses_by_internal_id(
        self,
        internal_id: str,
        limit: int = 1000,
        skip: int = 0
    ) -> List[Dict]:
        """Get analyses by internal session ID."""
        result = (
            await self.client.table("analyses")
            .select("*")
            .eq("session_id", internal_id)
            .order("timestamp")
            .range(skip, skip + limit - 1)
            .execute()
        )

        analyses = []
        for doc in result.data or []:
            analyses.append({
                "timestamp": self._parse_timestamp(doc["timestamp"]),
                "timestamp_iso": doc["timestamp"],
                "analysis_type": doc["analysis_type"],
                "mode": doc["mode"],
                "current_theme": doc.get("current_theme"),
                "topics": doc.get("topics", []),
                "signals": doc.get("signals", {}),
                "inconsistencies": doc.get("inconsistencies", []),
                "suggested_questions": doc.get("suggested_questions", []),
                "triggered_by": doc.get("triggered_by"),
                "processing_time": doc.get("processing_time"),
                "utterance_count": doc.get("utterance_count"),
            })
        return analyses

    async def get_analyses(
        self,
        session_id: str,
        limit: int = 100,
        skip: int = 0
    ) -> List[Dict]:
        """
        Get analyses for a session.

        Args:
            session_id: Session identifier
            limit: Maximum records to return
            skip: Records to skip

        Returns:
            List of analysis documents
        """
        if self.client is None:
            return []

        # Get internal session ID
        internal_id = await self._get_internal_session_id(session_id)
        if internal_id is None:
            return []

        return await self._get_analyses_by_internal_id(internal_id, limit, skip)
