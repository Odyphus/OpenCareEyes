"""Pure presentation projection for companion-oriented status surfaces.

The projector deliberately has no Qt dependency.  It turns the immutable
application state into a small, stable value object that can be shared by the
companion home, tray and bubble without duplicating product wording.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal

from opencareyes.i18n import tr
from opencareyes.state import AppState


@dataclass(frozen=True, slots=True)
class FeatureStatusPresentation:
    """One feature's preference and its real runtime result."""

    feature_id: Literal["filter", "dimmer", "breaks", "focus"]
    label: str
    desired_enabled: bool
    effective_enabled: bool
    suppressed_by: tuple[str, ...]
    resume_condition: str
    status_text: str
    detail: str


@dataclass(frozen=True, slots=True)
class BreakClock:
    """The announcement can be a time or an explanation of why time is paused."""

    text: str
    seconds: int | None = None
    total: int = 0
    is_long: bool = False

    @property
    def display(self) -> str:
        return _format_duration(self.seconds) if self.seconds is not None else self.text


@dataclass(frozen=True, slots=True)
class StatusPresentation:
    """Comparable text projection used by all low-frequency status surfaces."""

    headline: str
    detail: str
    clock: BreakClock
    pause_text: str
    resume_condition: str
    filter: FeatureStatusPresentation
    dimmer: FeatureStatusPresentation
    breaks: FeatureStatusPresentation
    focus: FeatureStatusPresentation
    can_start_rest: bool = False

    @property
    def next_break_text(self) -> str:
        return self.clock.text

    @property
    def effects(self) -> tuple[FeatureStatusPresentation, ...]:
        """Return the four effect rows in their canonical display order."""

        return (self.filter, self.dimmer, self.breaks, self.focus)


_MISSING = object()

_FEATURE_LABELS = {
    "filter": "色温",
    "dimmer": "调暗",
    "breaks": "休息提醒",
    "focus": "专注遮罩",
}

_SUPPRESSION_LABELS = {
    "global_pause": "全局暂停",
    "fullscreen": "全屏应用",
    "presentation": "演示模式",
    "d3d_fullscreen": "全屏游戏",
    "app_rule": "应用规则",
    "idle": "暂时离开电脑",
    "natural_rest": "自然休息",
    "locked": "锁屏",
    "session_locked": "锁屏",
    "suspended": "系统睡眠",
    "system_suspended": "系统睡眠",
    "hdr_active": "HDR",
}


def _read(value: object, path: str, default: Any = None) -> Any:
    """Read a dotted path from dataclasses, mappings or compatible objects."""

    current: Any = value
    for name in path.split("."):
        if current is None:
            return default
        if isinstance(current, Mapping):
            current = current.get(name, _MISSING)
        else:
            current = getattr(current, name, _MISSING)
        if current is _MISSING:
            return default
    return current


def _unique_reasons(value: object) -> tuple[str, ...]:
    if isinstance(value, str):
        values = (value,)
    else:
        try:
            values = tuple(value)  # type: ignore[arg-type]
        except TypeError:
            return ()
    return tuple(dict.fromkeys(str(item) for item in values if str(item)))


def _reason_label(reason: str) -> str:
    if reason.startswith("app:"):
        app_id = reason.removeprefix("app:")
        return tr('应用 {0}', app_id) if app_id else tr("应用规则")
    return tr(_SUPPRESSION_LABELS.get(reason, "当前情境"))


def _reason_text(reasons: tuple[str, ...]) -> str:
    return tr("、").join(_reason_label(reason) for reason in reasons)


def _inferred_resume_condition(reasons: tuple[str, ...]) -> str:
    reason_set = set(reasons)
    if reason_set & {"locked", "session_locked"}:
        return tr("解锁后自动恢复")
    if reason_set & {"suspended", "system_suspended"}:
        return tr("唤醒电脑后自动恢复")
    if "global_pause" in reason_set:
        return tr("手动恢复后继续")
    if reason_set & {"fullscreen", "presentation", "d3d_fullscreen"}:
        return tr("退出全屏或演示后自动恢复")
    if reason_set & {"idle", "natural_rest"}:
        return tr("检测到继续使用后自动恢复")
    if "hdr_active" in reason_set:
        return tr("关闭 HDR 后重新检测")
    if "app_rule" in reason_set or any(
        reason.startswith("app:") for reason in reasons
    ):
        return tr("切换离开该应用后自动恢复")
    if reasons:
        return tr("当前情境结束后自动恢复")
    return ""


def _format_duration(seconds: object) -> str:
    try:
        value = max(0, int(seconds))
    except (TypeError, ValueError):
        return "--"
    if value >= 3600:
        hours, remainder = divmod(value, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    minutes, secs = divmod(value, 60)
    return f"{minutes}:{secs:02d}"


class StatusPresenter:
    """Project :class:`AppState` into user-facing, species-neutral status."""

    @staticmethod
    def is_fullscreen_context(state: object) -> bool:
        return bool(_read(state, 'context.fullscreen', False)) or _read(
            state, 'context.notification_mode', '',
        ) in {'presentation', 'd3d_fullscreen'}

    @classmethod
    def project(cls, state: AppState) -> StatusPresentation:
        global_pause = bool(_read(state, "global_pause.active", False))
        pause_text, pause_resume = cls._global_pause_copy(state, global_pause)

        filter_status = cls._feature_status(state, "filter")
        dimmer_status = cls._feature_status(state, "dimmer")
        breaks_status = cls._feature_status(state, "breaks")
        focus_status = cls._feature_status(state, "focus")
        effects = (filter_status, dimmer_status, breaks_status, focus_status)

        resume_condition = pause_resume or next(
            (item.resume_condition for item in effects if item.resume_condition),
            "",
        )
        clock = cls.break_clock(state, breaks_status)
        headline, detail = cls._companion_copy(
            state,
            breaks_status=breaks_status,
            global_pause=global_pause,
            pause_text=pause_text,
            next_break_text=clock.text,
        )
        return StatusPresentation(
            headline=headline,
            detail=detail,
            clock=clock,
            pause_text=pause_text,
            resume_condition=resume_condition,
            filter=filter_status,
            dimmer=dimmer_status,
            breaks=breaks_status,
            focus=focus_status,
            can_start_rest=(
                breaks_status.desired_enabled and not global_pause
                and not breaks_status.suppressed_by
                and bool(_read(state, 'capabilities.breaks_available', True))
                and str(_read(state, 'breaks.phase', 'stopped')) != 'resting'
            ),
        )

    @staticmethod
    def _legacy_desired(state: object, feature_id: str) -> bool:
        path = {
            "filter": "display.filter_enabled",
            "dimmer": "display.dimmer_enabled",
            "breaks": "breaks.enabled",
            "focus": "focus.enabled",
        }[feature_id]
        return bool(_read(state, path, False))

    @classmethod
    def _feature_status(
        cls,
        state: object,
        feature_id: Literal["filter", "dimmer", "breaks", "focus"],
    ) -> FeatureStatusPresentation:
        if feature_id == "filter" and _read(state, "display_health.backend") == "windows_night_light":
            return FeatureStatusPresentation(
                feature_id="filter",
                label=tr("Windows 夜间模式"),
                desired_enabled=False,
                effective_enabled=False,
                suppressed_by=(),
                resume_condition="",
                status_text=tr("由 Windows 管理"),
                detail=tr("强度和定时在系统设置中调整；软件仅提供独立的手动调暗。"),
            )
        runtime = _read(state, f"effective_policy.{feature_id}", None)
        desired_value = _read(runtime, "desired_enabled", _MISSING)
        desired = (
            cls._legacy_desired(state, feature_id)
            if desired_value is _MISSING
            else bool(desired_value)
        )
        effective_value = _read(runtime, "effective_enabled", _MISSING)
        effective = desired if effective_value is _MISSING else bool(effective_value)
        reasons = _unique_reasons(_read(runtime, "suppressed_by", ()))
        resume = str(_read(runtime, "resume_condition", "") or "")

        health_status = str(_read(state, "display_health.status", "") or "")
        health_message = str(_read(state, "display_health.message", "") or "")
        health_pending = bool(_read(state, "display_health.pending", False))
        hdr_active = bool(_read(state, "display_health.hdr_active", False))
        if feature_id == "filter" and desired and hdr_active:
            reasons = _unique_reasons((*reasons, "hdr_active"))
            effective = False
        if not desired or not reasons:
            resume = ""
        elif not resume:
            resume = _inferred_resume_condition(reasons)

        preference_text = tr("开启") if desired else tr("关闭")
        if not desired:
            status_text = tr("未开启")
            actual_text = tr("未运行")
        elif effective:
            status_text = tr("实际生效")
            actual_text = tr("正在运行")
        elif reasons:
            status_text = tr("已开启，当前暂停")
            actual_text = tr('因{0}暂停', _reason_text(reasons))
        elif feature_id in {"filter", "dimmer"} and health_pending:
            status_text = tr("正在应用")
            actual_text = tr("等待系统确认")
        elif feature_id in {"filter", "dimmer"} and health_status in {
            "error",
            "degraded",
            "unavailable",
        }:
            status_text = tr("应用失败") if health_status == "error" else tr("暂不可用")
            actual_text = health_message or tr("系统未确认效果")
        else:
            status_text = tr("已开启，尚未生效")
            actual_text = tr("尚未运行")

        detail = tr('用户偏好：{0}；实际效果：{1}', preference_text, actual_text)
        if resume:
            detail = f"{detail}；{resume}"
        return FeatureStatusPresentation(
            feature_id=feature_id,
            label=tr(_FEATURE_LABELS[feature_id]),
            desired_enabled=desired,
            effective_enabled=effective,
            suppressed_by=reasons,
            resume_condition=resume,
            status_text=status_text,
            detail=detail,
        )

    @staticmethod
    def _global_pause_copy(state: object, active: bool) -> tuple[str, str]:
        if not active:
            return "", ""
        mode = str(_read(state, "global_pause.mode", "none") or "none")
        until = _read(state, "global_pause.until", None)
        if isinstance(until, datetime):
            local_until = until.astimezone().strftime("%H:%M")
            resume = tr('{0} 自动恢复', local_until)
        elif mode == "next_schedule":
            resume = tr("下一次自动切换时恢复")
        elif mode == "timed":
            resume = tr("暂停时间结束后自动恢复")
        else:
            resume = tr("等待手动恢复")
        return tr('全局暂停中，{0}', resume), resume

    @classmethod
    def next_break_text(
        cls,
        state: object,
        status: FeatureStatusPresentation | None = None,
        *,
        remaining: int | None = None,
        long_remaining: int | None = None,
        compact: bool = False,
    ) -> str:
        return cls.break_clock(
            state, status, remaining=remaining, long_remaining=long_remaining, compact=compact,
        ).text

    @classmethod
    def break_clock(
        cls,
        state: object,
        status: FeatureStatusPresentation | None = None,
        *,
        remaining: int | None = None,
        long_remaining: int | None = None,
        total: int | None = None,
        compact: bool = False,
    ) -> BreakClock:
        """Use the current tick when available. Cadence freezes during a rest or snooze."""
        status = status or cls._feature_status(state, "breaks")
        phase = str(_read(state, "breaks.phase", "stopped") or "stopped")
        if not status.desired_enabled:
            return BreakClock(tr("休息提醒未开启"))
        global_pause = bool(_read(state, "global_pause.active", False))
        if compact and (global_pause or status.suppressed_by):
            return BreakClock(tr("休息计时已暂停"))
        if global_pause:
            return BreakClock(tr("休息计时已暂停 · 恢复后继续"))
        if status.suppressed_by:
            suffix = status.resume_condition or tr("当前情境结束后自动恢复")
            return BreakClock(tr('休息计时已暂停 · {0}', suffix))
        if bool(_read(state, "breaks.paused", False)):
            return BreakClock(tr("休息计时已暂停"))
        if phase == "prompting":
            return BreakClock(tr("该休息一下了"))
        if remaining is None:
            remaining = _read(state, "breaks.remaining", 0)
            if phase == "working":
                remaining = _read(state, "break_cadence.short_remaining", 0) or remaining
        if phase == "resting":
            return BreakClock(tr('本次休息剩余 {0}', _format_duration(remaining)))
        if phase == "snoozed":
            return BreakClock(tr('已延后 · {0} 后提醒', _format_duration(remaining)))
        if total is None:
            total = int(_read(state, "breaks.total", 0) or 0)
        is_long = False
        if phase == "working" and _read(state, "break_cadence.long_enabled", False):
            if long_remaining is None:
                long_remaining = _read(state, "break_cadence.long_remaining", None)
            # BreakReminder gives the long break priority on a tie.
            if long_remaining is not None and int(long_remaining) <= int(remaining or 0):
                remaining = int(long_remaining)
                total = int(_read(state, "break_cadence.long_interval", 0) or 0)
                is_long = True
        if int(remaining or 0) <= 0:
            return BreakClock(tr("正在准备下一次休息"))
        return BreakClock(
            tr('距离下次休息 {0}', _format_duration(remaining)), int(remaining), total, is_long,
        )

    @staticmethod
    def _companion_copy(
        state: object,
        *,
        breaks_status: FeatureStatusPresentation,
        global_pause: bool,
        pause_text: str,
        next_break_text: str,
    ) -> tuple[str, str]:
        phase = str(_read(state, "breaks.phase", "stopped") or "stopped")
        companion_enabled = bool(_read(state, "companion.enabled", True))
        companion_visible = bool(_read(state, "companion.visible", True))
        companion_reasons = _unique_reasons(
            _read(state, "companion.suppressed_by", ())
        )

        if phase == "resting":
            return tr("休息进行中"), tr("放下手头工作，和伙伴一起看看远处。")
        if phase == "prompting":
            return tr("该休息一下了"), tr("伙伴在等你完成一次短暂休息。")
        if global_pause:
            return tr("陪伴已暂停"), pause_text
        if companion_reasons:
            resume = _inferred_resume_condition(companion_reasons)
            return tr("伙伴暂时安静"), tr('因{0}隐藏；{1}', _reason_text(companion_reasons), resume)
        if breaks_status.suppressed_by:
            return tr("伙伴正在安静陪伴"), breaks_status.detail
        if not companion_enabled:
            return tr("桌面伙伴未开启"), tr("可以随时从托盘或伙伴小屋重新开启。")
        if not companion_visible:
            return tr("伙伴在托盘等你"), tr("显示桌面伙伴后即可继续互动。")
        return tr("伙伴正在陪伴你"), next_break_text
