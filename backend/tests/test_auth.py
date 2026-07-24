import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_user(client: AsyncClient):
    response = await client.post(
        "/auth/register",
        json={"email": "newuser@example.com", "password": "securepassword123"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "id" in data
    assert data["email"] == "newuser@example.com"
    assert data["is_active"] is True


@pytest.mark.asyncio
async def test_register_duplicate_user(client: AsyncClient):
    await client.post(
        "/auth/register",
        json={"email": "dup@example.com", "password": "password123"},
    )
    response = await client.post(
        "/auth/register",
        json={"email": "dup@example.com", "password": "password123"},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient):
    await client.post(
        "/auth/register",
        json={"email": "login@example.com", "password": "password123"},
    )
    response = await client.post(
        "/auth/jwt/login",
        data={"username": "login@example.com", "password": "password123"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient):
    await client.post(
        "/auth/register",
        json={"email": "wrong@example.com", "password": "password123"},
    )
    response = await client.post(
        "/auth/jwt/login",
        data={"username": "wrong@example.com", "password": "wrongpassword"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_protected_endpoint_without_token(client: AsyncClient):
    response = await client.get("/documents")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_protected_endpoint_with_token(client: AsyncClient, auth_headers: dict):
    response = await client.get("/documents", headers=auth_headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)


@pytest.mark.asyncio
async def test_user_scoping(client: AsyncClient):
    # Create two users
    await client.post(
        "/auth/register",
        json={"email": "user1@example.com", "password": "password123"},
    )
    await client.post(
        "/auth/register",
        json={"email": "user2@example.com", "password": "password123"},
    )

    # Login both users
    login1 = await client.post(
        "/auth/jwt/login",
        data={"username": "user1@example.com", "password": "password123"},
    )
    token1 = login1.json()["access_token"]

    login2 = await client.post(
        "/auth/jwt/login",
        data={"username": "user2@example.com", "password": "password123"},
    )
    token2 = login2.json()["access_token"]

    # Both should see empty document lists
    response1 = await client.get("/documents", headers={"Authorization": f"Bearer {token1}"})
    response2 = await client.get("/documents", headers={"Authorization": f"Bearer {token2}"})

    assert response1.status_code == 200
    assert response2.status_code == 200
    assert response1.json() == []
    assert response2.json() == []
