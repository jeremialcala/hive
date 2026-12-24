# -*- coding: utf8 -*-
"""
    The registry of clients and of their signing keys, as the API sees it. Only public keys come in and go out:
    a client's private key never reaches the gateway.
"""
import logging
import time
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from fastapi.concurrency import run_in_threadpool

from auth.access_tokens import LIFETIME as ACCESS_LIFETIME
from auth.client_keys import public_signing_key
from shared.auth.key_proof import verify_key_proof
from auth.principal import Principal
from shared.auth.tokens import CLOCK_SKEW, InvalidToken
from shared.auth.gateway_keys import GatewayKeys
from classes import Client, ClientRequest, OwnedKeyRequest, ResponseData, ServiceKeyRequest, Settings, SigningKeyRequest
from enums import Status, Worker
from repository import (Conflict, NotFound, RegisterUnavailable, add_service_key, add_signing_key, delete_client,
                        get_client, list_clients, register_client, remember_token, remove_service_key,
                        remove_signing_key)

from .erasure_notices import CLIENT, announce

__all__ = ["ctr_register_client", "ctr_list_clients", "ctr_get_client", "ctr_add_signing_key",
           "ctr_add_own_signing_key", "ctr_remove_signing_key", "ctr_gateway_keys", "ctr_delete_client", "ctr_add_service_key",
           "ctr_remove_service_key", "ctr_own_client"]

settings = Settings()
log = logging.getLogger(settings.environment)

CONFLICTS = {
    "name taken": "CLIENT_NAME_TAKEN",
    "key already registered": "KEY_ALREADY_REGISTERED",
    "too many keys": "TOO_MANY_KEYS",
    "last key": "LAST_KEY",
    "operator": "OPERATOR_CLIENT",
}


def client_info(client: Client) -> dict:
    return {
        "uuid": str(client.uuid),
        "name": client.name,
        "role": client.role,
        "status": Status(client.status).name,
        "keys": [key.get("kid") for key in client.signingKeys],
        # The keys of the response engine for this client, and which worker signs with each: that is what they
        # reach. The client sees them too: it is whose chatbots they read. A key without a worker is from before
        # keys had one (ADR-0016), and reaches every route of the engine until it is taken out.
        "serviceKeys": [{"kid": key.get("kid"), "worker": key.get("worker")} for key in client.serviceKeys],
    }


def gateway_info(gateway_keys: GatewayKeys) -> dict:
    """What a client needs to build a token for this gateway. All of it is public."""
    return {"audience": settings.gateway_audience, "keys": gateway_keys.public_set()["keys"]}


def _validated(request: SigningKeyRequest) -> dict:
    try:
        return public_signing_key(request.signingKey)
    except ValueError as e:
        # The texts are written in auth.client_keys: none of them repeats what was sent.
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e)) from None


def _conflict(e: Conflict) -> HTTPException:
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=CONFLICTS.get(str(e), "CONFLICT"))


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="HTTP_404_NOT_FOUND")


def ctr_register_client(request: ClientRequest, gateway_keys: GatewayKeys) -> ResponseData:
    key = _validated(request)
    try:
        client = register_client(request.name, key)
    except Conflict as e:
        raise _conflict(e) from None
    # A warning, so that it is kept at the level production logs at (HIG-260): a client the operator did not mean to
    # register is a way in.
    log.warning(f"Client {client.uuid} registered with signing key {key['kid']}")
    return ResponseData(data={**client_info(client), "gateway": gateway_info(gateway_keys)})


def ctr_list_clients() -> ResponseData:
    return ResponseData(data=[client_info(client) for client in list_clients()])


def ctr_get_client(client_id) -> ResponseData:
    try:
        return ResponseData(data=client_info(get_client(client_id)))
    except NotFound:
        raise _not_found() from None


def ctr_own_client(client_id) -> ResponseData:
    """
        Whose area this is, for the PWA's card of the client (HIG-126): its id and its name, nothing of its keys. A
        cliente-analista reads it too.
    """
    try:
        client = get_client(client_id)
    except NotFound:
        raise _not_found() from None
    return ResponseData(data={"uuid": str(client.uuid), "name": client.name})


def ctr_add_own_signing_key(principal: Principal, request: OwnedKeyRequest, noted: dict) -> ResponseData:
    """
        A client adds a key of its own: besides a token signed with a key it has, it proves it holds the new one.
        The operator adds keys without it (ctr_add_signing_key): it is who lets a client back in.

        `noted` gets the kid of the key, for the entry of the audit (HIG-260): the request's address does not carry
        it.
    """
    key = _validated(request)
    noted["kid"] = key["kid"]
    try:
        verify_key_proof(request.proof, key, principal.client_id, settings.gateway_audience, principal.jti,
                         time.time())
        # A proof is good once. It is bound to the jti of the access token, which serves many requests for ten
        # minutes (ADR-0025): what is remembered is that a proof for that token was used.
        if not remember_token(principal.client_id, f"key-proof:{principal.jti}",
                              datetime.now(timezone.utc) + timedelta(seconds=ACCESS_LIFETIME + CLOCK_SKEW)):
            raise InvalidToken("key proof already used")
    except InvalidToken as e:
        log.warning(f"Rejected a new signing key for client {principal.client_id}: {e}")
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="INVALID_KEY_PROOF") from None
    return _add_signing_key(principal.client_id, key)


def ctr_add_signing_key(client_id, request: SigningKeyRequest, noted: dict) -> ResponseData:
    key = _validated(request)
    noted["kid"] = key["kid"]
    return _add_signing_key(client_id, key)


def _add_signing_key(client_id, key: dict) -> ResponseData:
    try:
        client = add_signing_key(client_id, key)
    except NotFound:
        raise _not_found() from None
    except Conflict as e:
        raise _conflict(e) from None
    # Warnings, so that they are kept at the level production logs at: whoever holds a key of a client can add
    # another one, and this line is how a key nobody recognises is found later.
    log.warning(f"Signing key {key['kid']} added to client {client.uuid}")
    return ResponseData(data=client_info(client))


def _stored_kid(keys: list, kid: str) -> str:
    """
        The kid of the log of a removal (HIG-260): the one stored under the kid that came in the address, the
        thumbprint the gateway wrote when the key was added; never the text the caller sent.
    """
    return next((known["kid"] for known in keys if known.get("kid") == kid), "?")


def ctr_remove_signing_key(client_id, kid: str, keep_one: bool) -> ResponseData:
    try:
        removed = _stored_kid(get_client(client_id).signingKeys, kid)
        client = remove_signing_key(client_id, kid, keep_one=keep_one)
    except NotFound:
        raise _not_found() from None
    except Conflict as e:
        raise _conflict(e) from None
    log.warning(f"Signing key {removed} removed from client {client.uuid}")
    return ResponseData(data=client_info(client))


def ctr_add_service_key(client_id, request: ServiceKeyRequest, noted: dict) -> ResponseData:
    key = _validated(request)
    noted["kid"] = key["kid"]
    try:
        client = add_service_key(client_id, key, request.worker)
    except NotFound:
        raise _not_found() from None
    except Conflict as e:
        raise _conflict(e) from None
    # The name the log writes is the enum's own, not the one that came in the request: the same text, but nothing
    # the caller wrote reaches the log.
    worker = next(known for known in Worker if known is request.worker)
    # A warning, so that it is kept at the level production logs at: it opens a client's chatbots to the engine.
    log.warning(f"Service key {key['kid']} of worker {worker.value} added to client {client.uuid}")
    return ResponseData(data=client_info(client))


def ctr_remove_service_key(client_id, kid: str) -> ResponseData:
    try:
        removed = _stored_kid(get_client(client_id).serviceKeys, kid)
        client = remove_service_key(client_id, kid)
    except NotFound:
        raise _not_found() from None
    log.warning(f"Service key {removed} removed from client {client.uuid}")
    return ResponseData(data=client_info(client))


async def ctr_delete_client(client_id) -> ResponseData:
    try:
        # The database and the register of erasures, in a thread (H14): only the notice to the engine is awaited.
        client = await run_in_threadpool(get_client, client_id)
        deleted = await run_in_threadpool(delete_client, client.uuid)
    except NotFound:
        raise _not_found() from None
    except Conflict as e:
        raise _conflict(e) from None
    except RegisterUnavailable as e:
        # A deletion that could not be written down in the register of erasures is not made.
        log.error(f"The register of erasures is unavailable, nothing was deleted: {e}")
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                            detail="HTTP_503_SERVICE_UNAVAILABLE") from None
    # A warning, so that it is kept at the level production logs at: a deletion cannot be undone.
    log.warning(f"Client deleted: {client.uuid} with {deleted}")
    await announce(CLIENT, client.uuid)
    return ResponseData(data={"uuid": str(client.uuid), "deleted": deleted})


def ctr_gateway_keys(gateway_keys: GatewayKeys) -> ResponseData:
    return ResponseData(data=gateway_info(gateway_keys))
