from typing import Any, Dict, List, Optional
from uuid import UUID

from app.infra.postgres.crud.base import CRUDBase, paginate
from app.infra.postgres.models.action import Action
from app.schemas.action import ActionCreate, ActionUpdate


class CRUDAction(CRUDBase[Action, ActionCreate, ActionUpdate]):
    async def get_all(
        self, *, skip: int = 0, limit: Optional[int] = None, filters: Optional[Dict[str, Any]] = None, prefetch_fields: Optional[List[str]] = None, order_by: Optional[List[str]] = None
    ) -> List[Action]:
        query = self.model.all()
        if prefetch_fields:
            query = query.prefetch_related(*prefetch_fields)
        if filters:
            query = query.filter(**filters)

        # Apply ordering
        if order_by:
            query = query.order_by(*order_by)
        elif hasattr(self.model, "created_at"):
            query = query.order_by("-created_at")
        elif hasattr(self.model, "initial_date"):
            query = query.order_by("-initial_date")

        return await paginate(query, skip, limit)

    async def get_latest_by_target(
        self,
        *,
        device_id: Optional[UUID] = None,
        television_id: Optional[UUID] = None,
        prefetch_fields: Optional[List[str]] = None,
    ) -> List[Action]:
        """
        Estado actual de cada dispositivo o televisor sin cargar el historial completo:
        la última acción de bloqueo (block/unblock/unenroll), la última de SIM y la
        última de cada uno de los demás tipos.
        """
        # UUID() garantiza que solo se interpolan identificadores válidos
        conditions = [
            f"{column} = '{UUID(str(value))}'"
            for column, value in (("device_id", device_id), ("television_id", television_id))
            if value
        ]
        where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        actions = await Action.raw(
            f"""
            SELECT * FROM (
                SELECT DISTINCT ON (device_id, television_id, kind) *
                FROM (
                    SELECT *, CASE
                        WHEN action::text IN ('block', 'unblock', 'unenroll') THEN 'lock'
                        WHEN action::text IN ('block_sim', 'unblock_s') THEN 'sim'
                        ELSE action::text
                    END AS kind
                    FROM "action" {where}
                ) typed
                ORDER BY device_id, television_id, kind, created_at DESC
            ) latest
            ORDER BY created_at DESC
            """
        )
        if actions and prefetch_fields:
            await Action.fetch_for_list(actions, *prefetch_fields)
        return actions


crud_action = CRUDAction(model=Action)
