"""Member invitations and password changes.

Covers the "an admin issues the temporary password" path. The API sends no invite
email, so when an admin adds a brand-new email they must hand the password over out
of band - and the member can then rotate it to something only they know.
"""

from __future__ import annotations

from tests.conftest import PASSWORD

MEMBERS_URL = "/api/v1/members/"
LOGIN_URL = "/api/v1/auth/token/"
CHANGE_PASSWORD_URL = "/api/v1/auth/change-password/"

#: Passes every configured validator (length, common-password, numeric).
TEMP_PASSWORD = "Temp-Passw0rd!"
NEW_PASSWORD = "Ch0sen-Passw0rd!"


def _add_member(api_client, auth, actor, organization, **overrides):
    payload = {
        "email": "newcomer@acme.test",
        "role": "VIEWER",
        "full_name": "Nia Newcomer",
        "password": TEMP_PASSWORD,
    }
    payload.update(overrides)
    return api_client.post(
        MEMBERS_URL, payload, format="json", **auth(actor, organization)
    )


def test_admin_can_issue_a_password_that_lets_the_new_member_sign_in(
    api_client, auth, owner, organization
):
    response = _add_member(api_client, auth, owner, organization)

    assert response.status_code == 201, response.content
    assert response.json()["role"] == "VIEWER"

    login = api_client.post(
        LOGIN_URL,
        {"email": "newcomer@acme.test", "password": TEMP_PASSWORD},
        format="json",
    )

    assert login.status_code == 200, login.content
    assert login.json()["organizations"][0]["role"] == "VIEWER"


def test_a_weak_temporary_password_is_rejected(api_client, auth, owner, organization):
    response = _add_member(api_client, auth, owner, organization, password="password")

    assert response.status_code == 400, response.content


def test_an_email_that_already_has_an_account_keeps_its_own_password(
    api_client, auth, owner, auditor, organization, auditor_membership
):
    response = _add_member(
        api_client,
        auth,
        owner,
        organization,
        email=auditor.email,
        password="Ign0red-Passw0rd!",
    )

    assert response.status_code == 201, response.content

    login = api_client.post(
        LOGIN_URL, {"email": auditor.email, "password": PASSWORD}, format="json"
    )

    assert login.status_code == 200, login.content


def test_only_an_admin_can_add_a_member(
    api_client, auth, auditor, organization, auditor_membership
):
    response = _add_member(api_client, auth, auditor, organization)

    assert response.status_code == 403, response.content


def test_a_member_can_replace_the_temporary_password(
    api_client, auth, owner, organization
):
    assert _add_member(api_client, auth, owner, organization).status_code == 201
    access = api_client.post(
        LOGIN_URL,
        {"email": "newcomer@acme.test", "password": TEMP_PASSWORD},
        format="json",
    ).json()["access"]

    changed = api_client.post(
        CHANGE_PASSWORD_URL,
        {"current_password": TEMP_PASSWORD, "new_password": NEW_PASSWORD},
        format="json",
        HTTP_AUTHORIZATION=f"Bearer {access}",
    )

    assert changed.status_code == 204, changed.content
    assert (
        api_client.post(
            LOGIN_URL,
            {"email": "newcomer@acme.test", "password": TEMP_PASSWORD},
            format="json",
        ).status_code
        == 401
    )
    assert (
        api_client.post(
            LOGIN_URL,
            {"email": "newcomer@acme.test", "password": NEW_PASSWORD},
            format="json",
        ).status_code
        == 200
    )


def test_changing_a_password_needs_the_current_one(
    api_client, auth, owner, organization
):
    assert _add_member(api_client, auth, owner, organization).status_code == 201
    access = api_client.post(
        LOGIN_URL,
        {"email": "newcomer@acme.test", "password": TEMP_PASSWORD},
        format="json",
    ).json()["access"]

    response = api_client.post(
        CHANGE_PASSWORD_URL,
        {"current_password": "not-the-password", "new_password": NEW_PASSWORD},
        format="json",
        HTTP_AUTHORIZATION=f"Bearer {access}",
    )

    assert response.status_code == 400, response.content
