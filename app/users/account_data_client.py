"""Asks purchases and baskets to delete a user's data, when the account is deleted.

Modules talk to each other only through their API, never through each other's
tables or code, so this calls DELETE /api/purchases?user_id= and
DELETE /api/baskets?user_id= over HTTP, with the user's own login token
(each module only lets users delete their own data). Both answer 204 even when
there is nothing to delete, so it is safe to call them again.
It uses only the standard library (urllib), so it adds no dependency.
"""

from urllib.error import URLError
from urllib.request import Request, urlopen

from app import config

TIMEOUT_SECONDS = 5

# The modules that keep data of a user, apart from users itself.
PATHS = ["/api/purchases", "/api/baskets"]


class AccountDataUnavailable(Exception):
    """purchases or baskets could not be reached or did not delete the data."""


def delete_account_data(user_id, authorization):
    """Delete the user's purchases, budgets and shopping lists.

    authorization is the "Bearer <token>" header of the request that deletes the account.
    """
    for path in PATHS:
        request = Request(
            f"{config.API_BASE_URL}{path}?user_id={int(user_id)}",
            method="DELETE",
            headers={"Authorization": authorization},
        )
        try:
            with urlopen(request, timeout=TIMEOUT_SECONDS):
                pass
        except (URLError, TimeoutError, ValueError) as error:
            # HTTPError (an error status) is a URLError too.
            raise AccountDataUnavailable(f"{path}: {error}") from error
