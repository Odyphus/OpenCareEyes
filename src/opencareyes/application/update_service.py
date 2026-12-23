"""Explicit, privacy-minimal GitHub release checks."""

from __future__ import annotations

import json
import re
from urllib.request import Request, urlopen

from opencareyes.constants import APP_VERSION
from opencareyes.state import UpdateState


RELEASE_API_URL = "https://api.github.com/repos/Odyphus/OpenCareEyes/releases/latest"
PREVIEW_API_URL = "https://api.github.com/repos/Odyphus/OpenCareEyes/releases?per_page=30"
RELEASE_PAGE = "https://github.com/Odyphus/OpenCareEyes/releases/tag/"
_MAX_RESPONSE_BYTES = 1024 * 1024
_VERSION = re.compile(
    r"^v?(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:(a|b|rc)([1-9]\d*))?(?:\+[0-9A-Za-z.-]+)?$"
)
_PHASE = {"a": 0, "b": 1, "rc": 2, None: 3}
_PRERELEASE_VERSION = re.compile(
    r"^v?(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"-[0-9A-Za-z.-]+(?:\+[0-9A-Za-z.-]+)?$"
)


class ManualUpdateService:
    """Check once only when :meth:`check_for_updates` is called by the user."""

    def __init__(
        self,
        current_version: str = APP_VERSION,
        *,
        opener=urlopen,
    ) -> None:
        self._current_version = current_version
        self._opener = opener
        self._state = UpdateState("idle", current_version)

    @property
    def state(self) -> UpdateState:
        return self._state

    def check_for_updates(self) -> UpdateState:
        self._state = UpdateState("checking", self._current_version)
        current = _version_key(self._current_version)
        if current is None:
            return self._finish(UpdateState("failed", self._current_version))

        preview = current[3] < _PHASE[None]
        request = Request(
            PREVIEW_API_URL if preview else RELEASE_API_URL,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "OpenCareEyes-UpdateCheck",
            },
        )
        response = None
        try:
            response = self._opener(request, timeout=5.0)
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
            if len(raw) > _MAX_RESPONSE_BYTES:
                raise ValueError("Release response is too large")
            payload = json.loads(raw.decode("utf-8"))
        except (OSError, UnicodeError, ValueError, TypeError, json.JSONDecodeError):
            return self._finish(UpdateState("failed", self._current_version))
        finally:
            close = getattr(response, "close", None)
            if callable(close):
                close()

        if not isinstance(payload, list if preview else dict):
            return self._finish(UpdateState("failed", self._current_version))
        candidates = []
        for release in payload if preview else [payload]:
            if not isinstance(release, dict):
                continue
            tag = release.get("tag_name")
            key = _version_key(tag)
            if not preview and (
                release.get("draft")
                or release.get("prerelease")
                or (key and key[3] < _PHASE[None])
                or (isinstance(tag, str) and _PRERELEASE_VERSION.fullmatch(tag))
            ):
                return self._finish(UpdateState("up_to_date", self._current_version))
            if release.get("draft") or key is None:
                continue
            # A preview tag may also be marked as a stable release by mistake.
            # Tag syntax determines version order, including b9 < b10 < rc1 < final.
            candidates.append((key, tag, release))
        if not candidates:
            return self._finish(UpdateState("failed", self._current_version))
        latest, tag, release = max(candidates, key=lambda entry: entry[0])
        release_url = RELEASE_PAGE + tag
        if release.get("html_url") != release_url:
            return self._finish(UpdateState("failed", self._current_version))
        return self._finish(
            UpdateState(
                "available" if latest > current else "up_to_date",
                self._current_version,
                tag.removeprefix("v").split("+", 1)[0],
                release_url,
            )
        )

    # Compact compatibility alias for UI adapters.
    check = check_for_updates

    def _finish(self, state: UpdateState) -> UpdateState:
        self._state = state
        return state


def _version_key(value: object) -> tuple[int, int, int, int, int] | None:
    if not isinstance(value, str) or len(value) > 80:
        return None
    match = _VERSION.fullmatch(value)
    if match is None:
        return None
    major, minor, patch, phase, serial = match.groups()
    return int(major), int(minor), int(patch), _PHASE[phase], int(serial or 0)
