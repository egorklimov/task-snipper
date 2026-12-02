from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from tasksnipper_api.features.organizations.models import (
    Organization,
    OrganizationCreate,
)
from tasksnipper_api.features.organizations.repository import OrganizationRepository


class OrganizationService:
    def __init__(self, repository: OrganizationRepository) -> None:
        self.repository = repository

    @classmethod
    def from_engine(cls, engine: AsyncEngine) -> OrganizationService:
        return cls(OrganizationRepository(engine))

    async def list_organizations(
        self,
        *,
        page: int,
        page_size: int,
        account_id: int | None = None,
    ) -> tuple[list[Organization], bool]:
        return await self.repository.list(page=page, page_size=page_size, account_id=account_id)

    async def create_organization(
        self,
        data: OrganizationCreate,
        *,
        idempotency_key: UUID | None = None,
        account_id: int | None = None,
        session: AsyncSession | None = None,
    ) -> Organization:
        return await self.repository.create(
            data, idempotency_key=idempotency_key, account_id=account_id, session=session
        )

    async def lock(
        self, organization_id: int, *, session: AsyncSession, for_write: bool = False
    ) -> bool:
        return await self.repository.lock(organization_id, session=session, for_write=for_write)

    async def get_organization(
        self, organization_id: int, *, session: AsyncSession | None = None
    ) -> Organization | None:
        return await self.repository.get(organization_id, session=session)

    async def update_organization(
        self, organization_id: int, data: OrganizationCreate
    ) -> Organization | None:
        return await self.repository.update(organization_id, data)

    async def delete_organization(self, organization_id: int) -> bool:
        return await self.repository.delete(organization_id)
