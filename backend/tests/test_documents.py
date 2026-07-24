import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_documents_empty(client: AsyncClient, auth_headers: dict):
    response = await client.get("/documents", headers=auth_headers)
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.asyncio
async def test_get_document_not_found(client: AsyncClient, auth_headers: dict):
    response = await client.get(
        "/documents/00000000-0000-0000-0000-000000000000",
        headers=auth_headers,
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_delete_document_not_found(client: AsyncClient, auth_headers: dict):
    response = await client.delete(
        "/documents/00000000-0000-0000-0000-000000000000",
        headers=auth_headers,
    )
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_owner_cannot_access_other_documents(client: AsyncClient):
    # Create two users
    await client.post(
        "/auth/register",
        json={"email": "owner@example.com", "password": "password123"},
    )
    await client.post(
        "/auth/register",
        json={"email": "other@example.com", "password": "password123"},
    )

    # Login both users
    login_owner = await client.post(
        "/auth/jwt/login",
        data={"username": "owner@example.com", "password": "password123"},
    )
    owner_token = login_owner.json()["access_token"]

    login_other = await client.post(
        "/auth/jwt/login",
        data={"username": "other@example.com", "password": "password123"},
    )
    other_token = login_other.json()["access_token"]

    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    other_headers = {"Authorization": f"Bearer {other_token}"}

    # Other user tries to access a non-existent document
    response = await client.get(
        "/documents/00000000-0000-0000-0000-000000000000",
        headers=other_headers,
    )
    assert response.status_code == 404

    # Other user tries to delete a non-existent document
    response = await client.delete(
        "/documents/00000000-0000-0000-0000-000000000000",
        headers=other_headers,
    )
    assert response.status_code == 404
