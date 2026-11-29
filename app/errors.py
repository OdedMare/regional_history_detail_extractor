"""Errors that leave the service, with Hebrew messages (as in PakashAgent)."""


class ExtractorError(Exception):
    """Base class. `str(error)` is the Hebrew message returned to callers."""

    status_code = 500


class ModelError(ExtractorError):
    """The model could not be reached or did not return valid JSON."""

    status_code = 502


class NotFoundError(ExtractorError):
    status_code = 404


class DatabaseError(ExtractorError):
    status_code = 503
