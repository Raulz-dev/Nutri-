"""Authenticated invalidation events; message content stays behind the HTTP API."""

import json
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, WebSocket
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.security.jwt import JWTService
from app.security.rate_limit import limit_sensitive_requests
from app.uazapi.models import UazapiConnection
from app.uazapi.router import Actor, Db, OwnedConnection
from app.users.presentation.dependencies import bearer_scheme, get_jwt_service
from app.whatsapp.realtime import create_ticket, serve_realtime

router = APIRouter(prefix="/whatsapp/uazapi", tags=["WhatsApp UazAPI"])


@router.post("/realtime-ticket", dependencies=[Depends(limit_sensitive_requests)])
async def issue_ticket(
    actor: Actor,
    connection: OwnedConnection,
    db: Db,
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer_scheme)],
    jwt_service: Annotated[JWTService, Depends(get_jwt_service)],
):
    return await create_ticket(actor, db, credentials, jwt_service)


@router.websocket("/realtime")
async def realtime(socket: WebSocket):
    await serve_realtime(socket, uazapi=True)


async def notify_connection_changed(db: AsyncSession, connection_id: UUID) -> None:
    user_id = await db.scalar(
        select(UazapiConnection.user_id).where(UazapiConnection.id == connection_id)
    )
    if user_id is not None:
        # PostgreSQL publishes only after commit, so HTTP readers see the new message.
        await db.execute(
            text("SELECT pg_notify('nutri_uazapi_changes', :payload)"),
            {"payload": json.dumps({"nutritionist_id": str(user_id)})},
        )
