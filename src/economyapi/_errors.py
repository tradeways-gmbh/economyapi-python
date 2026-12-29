"""What the client raises. No message ever contains the API key."""

from __future__ import annotations

from collections.abc import Mapping


class EconomyApiError(Exception):
    """The base of everything the client raises about a request."""


class ConnectionFailedError(EconomyApiError):
    """The API could not be reached, or the connection broke, on every attempt."""


class ApiError(EconomyApiError):
    """The API refused the request or failed. ``code`` says why; each known code has a subclass."""

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status: int,
        param: str | None = None,
        request_id: str | None = None,
        retry_after: float | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        """The HTTP status."""
        self.param = param
        """The refused parameter, by its name in the API."""
        self.request_id = request_id
        """Names the request to our support."""
        self.retry_after = retry_after
        """Seconds until another attempt makes sense, where the API said so."""
        self.headers = dict(headers or {})
        """The headers of the answer, by their names in lower case."""

    def __str__(self) -> str:
        request = f", request {self.request_id}" if self.request_id else ""
        return f"{self.message} ({self.code}, HTTP {self.status}{request})"

    def __reduce__(self) -> tuple[object, ...]:
        return (_restore, (type(self), self.args, self.__dict__))


def _restore(kind: type[ApiError], args: tuple[object, ...], state: dict[str, object]) -> ApiError:
    """Unpickles an error, such as one raised in a worker process."""
    error = kind.__new__(kind, *args)
    error.args = args
    error.__dict__.update(state)
    return error


class InvalidRequestError(ApiError):
    """A parameter is unknown or invalid; ``param`` names it."""


class UnauthorizedError(ApiError):
    """The key is unknown or revoked."""


class ForbiddenError(ApiError):
    """The key may not ask this, such as for a date before its history."""


class NotFoundError(ApiError):
    """It does not exist, or the key does not read it."""


class ConflictError(ApiError):
    """The request conflicts with the state of the API."""


class RateLimitedError(ApiError):
    """The account made its requests for today (``retry_after``: seconds until 00:00 UTC)."""


class InternalError(ApiError):
    """The API failed, on every attempt."""


class InvalidResponseError(ApiError):
    """The answer is none this client understands, such as a proxy's error page."""


BY_CODE: dict[str, type[ApiError]] = {
    "invalid_request": InvalidRequestError,
    "unauthorized": UnauthorizedError,
    "forbidden": ForbiddenError,
    "not_found": NotFoundError,
    "conflict": ConflictError,
    "rate_limited": RateLimitedError,
    "internal": InternalError,
    "invalid_response": InvalidResponseError,
}
