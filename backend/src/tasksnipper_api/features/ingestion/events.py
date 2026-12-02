from datetime import datetime
from uuid import UUID

from tasksnipper_api.event_stream import StreamEvent
from tasksnipper_api.generated.models import (
    IngestionImportCounts,
    IngestionImportPhase,
    IngestionImportStatus,
)

IMPORT_EVENTS_CHANNEL = "ingestion_import_updates"
IMPORT_UPDATED = "ingestion.import.updated"


class ImportEvent(StreamEvent):
    event_id: UUID
    occurred_at: datetime
    import_id: int
    status: IngestionImportStatus
    phase: IngestionImportPhase
    counts: IngestionImportCounts
