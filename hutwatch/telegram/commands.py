"""Telegram bot command handlers."""

from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Optional

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import BadRequest
from telegram.ext import ContextTypes

from ..battery import remote_battery_low
from ..alerts import AUTO_TYPES
from ..ble.sensor_store import SensorStore
from ..formatting import (
    alert_type_label,
    build_remote_device_list,
    create_ascii_graph,
    format_age_long,
    format_alert_value,
    format_uptime,
    parse_time_arg,
    resolve_alert_type,
    resolve_device,
)
from ..i18n import t, wind_direction_text
from ..models import AppConfig, DeviceInfo

if TYPE_CHECKING:
    from ..db import Database
    from ..remote import RemotePoller
    from ..weather import WeatherFetcher

logger = logging.getLogger(__name__)


def _format_timestamp() -> str:
    """Format current timestamp for display."""
    return datetime.now().strftime("%d.%m. %H:%M")


class CommandHandlers:
    """Telegram command handlers."""

    def __init__(
        self,
        config: AppConfig,
        store: SensorStore,
        db: Optional["Database"] = None,
        weather: Optional["WeatherFetcher"] = None,
        remote: Optional["RemotePoller"] = None,
        alert_manager: Optional[object] = None,
    ) -> None:
        self._config = config
        self._store = store
        self._db = db
        self._weather = weather
        self._remote = remote
        self._alert_manager = alert_manager
        self._reports_enabled = False
        self._show_hidden: bool = False
        self._start_time = datetime.now()

    def _get_devices_with_config_names(self) -> list[DeviceInfo]:
        """Get all devices with config names populated."""
        if not self._db:
            return []

        devices = self._db.get_all_devices(include_hidden=self._show_hidden)
        for device in devices:
            sensor_config = self._config.get_sensor_by_mac(device.mac)
            if sensor_config:
                device.config_name = sensor_config.name
        return devices

    def _resolve_device(self, identifier: str) -> Optional[DeviceInfo]:
        """Resolve device by order number, alias, config name, MAC, or r<N>."""
        if not self._db:
            return None
        return resolve_device(identifier, self._db, self._config, self._remote)

    def _format_remote_temps_lines(self) -> list[str]:
        """Format remote site sensor data as Telegram Markdown lines."""
        if not self._remote:
            return []

        lines: list[str] = []
        now = datetime.now()
        remote_ids = self._remote_id_map()

        for site_name, site_data in self._remote.get_all_site_data().items():
            direction = "⇄" if self._is_peer_site(site_name) else "→"

            if not site_data.sensors:
                if not site_data.online:
                    lines.append("")
                    status_parts = [t("remote_offline")]
                    if site_data.last_fetch:
                        fetch_age = (now - site_data.last_fetch).total_seconds()
                        status_parts.append(
                            t("remote_last_seen", age=format_age_long(fetch_age))
                        )
                    status_str = ", ".join(status_parts)
                    lines.append(f"{direction} *{site_data.site_name}*: _{status_str}_")
                continue

            # Site header. Per-sensor age already encodes staleness, so we don't
            # duplicate fetch age on the header — just an offline marker if needed.
            offline_str = f" _{t('remote_offline')}_" if not site_data.online else ""
            lines.append("")
            lines.append(f"{direction} *{site_data.site_name}*{offline_str}")

            for s in site_data.sensors:
                if s.temperature is None:
                    continue

                r_id = remote_ids.get(s.mac.upper(), "") if s.mac else ""
                prefix = f"{r_id}. " if r_id else ""

                line = f"{prefix}*{s.name}*: {s.temperature:.1f}°C"
                if s.humidity is not None:
                    line += f", {s.humidity:.0f}%"
                if remote_battery_low(self._store, s):
                    line += f" {t('tg_battery_low_indicator')}"

                # Effective age = sensor age + time since fetch
                effective_age = s.age_seconds or 0
                if site_data.last_fetch:
                    effective_age += (now - site_data.last_fetch).total_seconds()
                line += f" _{format_age_long(effective_age)}_"

                lines.append(line)

            # Remote weather. Drop the bold location when it would just repeat
            # the site name above.
            if site_data.weather:
                w = site_data.weather
                if not w.location or w.location == site_data.site_name:
                    weather_line = f"🌤️ {w.temperature:.1f}°C"
                else:
                    weather_line = f"🌤️ *{w.location}*: {w.temperature:.1f}°C"
                if w.humidity is not None:
                    weather_line += f", {w.humidity:.0f}%"
                lines.append(weather_line)

        return lines

    def _is_peer_site(self, site_name: str) -> bool:
        """Check if a remote site is a bidirectional peer."""
        if not self._remote:
            return False
        return self._remote.is_peer(site_name) or self._remote.is_incoming_peer(site_name)

    def _has_remote_data(self) -> bool:
        """Return True if any remote site has data to display."""
        return bool(self._remote and self._remote.get_all_site_data())

    def _local_site_name(self) -> Optional[str]:
        """Resolve the local instance's site name from config or db setting."""
        if self._config.site_name:
            return self._config.site_name
        if self._db:
            return self._db.get_setting("site_name")
        return None

    def _remote_id_map(self) -> dict[str, str]:
        """Build a MAC → r-id map for the currently visible remote devices."""
        if not self._remote:
            return {}
        return {
            mac.upper(): r_id
            for r_id, _, _, mac in build_remote_device_list(self._remote)
        }

    @property
    def reports_enabled(self) -> bool:
        """Check if scheduled reports are enabled."""
        return self._reports_enabled

    @reports_enabled.setter
    def reports_enabled(self, value: bool) -> None:
        """Set scheduled reports state."""
        self._reports_enabled = value

    async def temps(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle /temps command - show current temperatures."""
        if not update.effective_message:
            return

        lines = [t("tg_temps_header", timestamp=_format_timestamp())]

        # Local site header — only shown when remote sites are also listed,
        # so the local block has visual symmetry with the remote site headers.
        if self._has_remote_data():
            local_name = self._local_site_name()
            if local_name:
                lines.append("")
                lines.append(f"🏡 *{local_name}*")

        # Use device ordering if database is available
        if self._db:
            devices = self._get_devices_with_config_names()
            for device in devices:
                reading = self._store.get_latest(device.mac)
                name = device.get_display_name()

                if reading:
                    age = datetime.now() - reading.timestamp
                    age_str = self._format_age(age)

                    line = f"{device.display_order}. *{name}*: {reading.temperature:.1f}°C"
                    if reading.humidity is not None:
                        line += f", {reading.humidity:.0f}%"
                    if self._store.get_battery_low(device.mac):
                        line += f" {t('tg_battery_low_indicator')}"
                    line += f" _{age_str}_"
                else:
                    line = f"{device.display_order}. *{name}*: {t('common_no_data_md')}"

                lines.append(line)
        else:
            # Fallback to config-based ordering
            for sensor_config in self._config.sensors:
                reading = self._store.get_latest(sensor_config.mac)

                if reading:
                    age = datetime.now() - reading.timestamp
                    age_str = self._format_age(age)

                    line = f"*{sensor_config.name}*: {reading.temperature:.1f}°C"
                    if reading.humidity is not None:
                        line += f", {reading.humidity:.0f}%"
                    if self._store.get_battery_low(sensor_config.mac):
                        line += f" {t('tg_battery_low_indicator')}"
                    line += f" _{age_str}_"
                else:
                    line = f"*{sensor_config.name}*: {t('common_no_data_md')}"

                lines.append(line)

        # Add weather info if available
        if self._weather and self._weather.latest:
            from ..weather import get_weather_emoji

            w = self._weather.latest
            emoji = get_weather_emoji(w.symbol_code)
            lines.append("")
            lines.append(f"{emoji} *{self._weather.location_name}*: {w.temperature:.1f}°C")

        # Add remote site data
        lines.extend(self._format_remote_temps_lines())

        await update.effective_message.reply_text(
            "\n".join(lines),
            parse_mode="Markdown",
        )

    async def status(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle /status command - show system status."""
        if not update.effective_message:
            return

        lines = [t("tg_status_header", timestamp=_format_timestamp())]

        # Sensor status
        lines.append(t("tg_status_sensors_label"))

        # Use device ordering if database is available
        if self._db:
            devices = self._get_devices_with_config_names()
            active = 0
            for device in devices:
                reading = self._store.get_latest(device.mac)
                name = device.get_display_name()
                status_emoji = "✅" if reading else "❌"

                if reading:
                    active += 1
                    age = datetime.now() - reading.timestamp
                    if age > timedelta(minutes=10):
                        status_emoji = "⚠️"

                    info = f"{reading.temperature:.1f}°C"
                    if reading.rssi is not None:
                        info += f", RSSI: {reading.rssi} dBm"
                    if reading.battery_voltage is not None:
                        info += f", {reading.battery_voltage:.2f}V"
                    elif reading.battery_percent is not None:
                        info += f", {reading.battery_percent}%"
                    alert_markers = self._alert_indicators(device.mac)
                    info += alert_markers
                    # A triggered batt_low alert already shows the same 🪫 marker
                    if (
                        self._store.get_battery_low(reading.mac)
                        and t("alert_battery_indicator") not in alert_markers
                    ):
                        info += f" {t('tg_battery_low_indicator')}"

                    lines.append(f"  {status_emoji} {device.display_order}. {name}: {info}")
                else:
                    lines.append(f"  {status_emoji} {device.display_order}. {name}: {t('common_no_connection')}")

            total = len(devices)
        else:
            # Fallback to config-based ordering
            for sensor_config in self._config.sensors:
                reading = self._store.get_latest(sensor_config.mac)
                status_emoji = "✅" if reading else "❌"

                if reading:
                    age = datetime.now() - reading.timestamp
                    if age > timedelta(minutes=10):
                        status_emoji = "⚠️"

                    info = f"{reading.temperature:.1f}°C"
                    if reading.rssi is not None:
                        info += f", RSSI: {reading.rssi} dBm"
                    if reading.battery_voltage is not None:
                        info += f", {reading.battery_voltage:.2f}V"
                    elif reading.battery_percent is not None:
                        info += f", {reading.battery_percent}%"
                    if self._store.get_battery_low(reading.mac):
                        info += f" {t('tg_battery_low_indicator')}"

                    lines.append(f"  {status_emoji} {sensor_config.name}: {info}")
                else:
                    lines.append(f"  {status_emoji} {sensor_config.name}: {t('common_no_connection')}")

            total = len(self._config.sensors)
            active = len([
                s for s in self._config.sensors
                if self._store.get_latest(s.mac) is not None
            ])

        lines.append(f"\n{t('tg_status_summary', active=active, total=total)}")

        # Remote site status
        if self._remote:
            remote_data = self._remote.get_all_site_data()
            if remote_data:
                now = datetime.now()
                lines.append("")
                for site_name, site_data in remote_data.items():
                    direction = "⇄" if self._is_peer_site(site_name) else "→"
                    fetch_str = ""
                    if site_data.last_fetch:
                        fetch_age = (now - site_data.last_fetch).total_seconds()
                        fetch_str = f" _({t('remote_last_seen', age=format_age_long(fetch_age))})_"
                    if site_data.online:
                        n_sensors = len([s for s in site_data.sensors if s.temperature is not None])
                        lines.append(f"  ✅ {direction} {site_data.site_name}: {n_sensors} sensors{fetch_str}")
                    else:
                        lines.append(f"  ❌ {direction} {site_data.site_name}: {t('remote_offline')}{fetch_str}")

        # Report status
        report_status = t("tg_status_report_on") if self._reports_enabled else t("tg_status_report_off")
        lines.append(f"\n{t('tg_status_report_label')} {report_status}")

        # Uptime
        uptime = datetime.now() - self._start_time
        uptime_str = self._format_uptime(uptime)
        lines.append(f"{t('tg_status_uptime_label')} {uptime_str}")

        await update.effective_message.reply_text(
            "\n".join(lines),
            parse_mode="Markdown",
        )

    async def report(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle /report command - toggle scheduled reports."""
        if not update.effective_message:
            return

        args = context.args or []

        if not args:
            status = t("tg_status_report_on") if self._reports_enabled else t("tg_status_report_off")
            await update.effective_message.reply_text(
                t("tg_report_status", status=status),
                parse_mode="Markdown",
            )
            return

        cmd = args[0].lower()
        if cmd in ("on", "päällä", "1", "true"):
            self._reports_enabled = True
            await update.effective_message.reply_text(
                t("tg_report_enabled"),
                parse_mode="Markdown",
            )
        elif cmd in ("off", "pois", "0", "false"):
            self._reports_enabled = False
            await update.effective_message.reply_text(
                t("tg_report_disabled"),
                parse_mode="Markdown",
            )
        else:
            await update.effective_message.reply_text(
                t("tg_report_unknown"),
                parse_mode="Markdown",
            )

    async def devices(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle /devices command - list all devices with their order numbers."""
        if not update.effective_message:
            return

        if not self._db:
            await update.effective_message.reply_text(
                "❌ " + t("common_db_not_available")
            )
            return

        devices = self._db.get_all_devices(include_hidden=True)
        for device in devices:
            sensor_config = self._config.get_sensor_by_mac(device.mac)
            if sensor_config:
                device.config_name = sensor_config.name

        if not devices:
            await update.effective_message.reply_text(
                "❌ " + t("common_no_devices")
            )
            return

        lines = [t("tg_devices_header", timestamp=_format_timestamp())]

        for device in devices:
            display_name = device.get_full_display_name()
            hidden_mark = f" {t('tg_hidden_marker')}" if device.hidden else ""
            lines.append(
                f"{device.display_order}. {display_name} - `{device.mac}` ({device.sensor_type}){hidden_mark}"
            )

        await update.effective_message.reply_text(
            "\n".join(lines),
            parse_mode="Markdown",
        )

    async def rename(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle /rename command - set device alias."""
        if not update.effective_message:
            return

        if not self._db:
            await update.effective_message.reply_text(
                "❌ " + t("common_db_not_available")
            )
            return

        args = context.args or []

        if len(args) < 2:
            await update.effective_message.reply_text(
                t("tg_rename_usage"),
                parse_mode="Markdown",
            )
            return

        identifier = args[0]
        new_alias = " ".join(args[1:])

        # Handle clearing alias
        if new_alias == "-":
            new_alias = None

        # Resolve device
        device = self._resolve_device(identifier)
        if not device:
            await update.effective_message.reply_text(
                "❌ " + t("tg_rename_not_found", identifier=identifier)
            )
            return

        # Set alias
        if self._db.set_device_alias(device.mac, new_alias):
            if new_alias:
                await update.effective_message.reply_text(
                    t("tg_rename_success", order=device.display_order, name=new_alias),
                    parse_mode="Markdown",
                )
            else:
                await update.effective_message.reply_text(
                    t("tg_rename_cleared", order=device.display_order),
                    parse_mode="Markdown",
                )
        else:
            await update.effective_message.reply_text(
                "❌ " + t("tg_rename_failed")
            )

    def _parse_time_arg(self, arg: str) -> tuple[Optional[int], Optional[int]]:
        """Parse time argument like '6', '24h', '7d'. Returns (hours, days)."""
        return parse_time_arg(arg)

    async def history(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle /history command - show temperature history."""
        if not update.effective_message:
            return

        args = context.args or []

        # Parse arguments: /history [sensor_identifier] [time]
        sensor_identifier: Optional[str] = None
        hours: Optional[int] = 6
        days: Optional[int] = None

        for arg in args:
            h, d = self._parse_time_arg(arg)
            if h is not None or d is not None:
                hours = h
                days = d
            else:
                sensor_identifier = arg

        # Use database for longer history
        use_db = self._db and (days or (hours and hours > 24))

        if sensor_identifier:
            # Try to resolve device by number/alias/name/MAC
            device = self._resolve_device(sensor_identifier)
            if device:
                display_name = device.get_display_name()
                mac = device.mac
            else:
                await update.effective_message.reply_text(
                    "❌ " + t("common_sensor_not_found", identifier=sensor_identifier)
                )
                return

            if use_db:
                await self._send_db_history(
                    update, display_name, mac, hours, days
                )
            else:
                readings = self._store.get_history(mac, hours or 6)
                await self._send_history(
                    update, display_name, readings, hours or 6
                )
        else:
            # Show history for all sensors
            time_str = f"{days}d" if days else f"{hours}h"
            avg_abbr = t("common_avg_abbr")
            lines = [t("tg_history_header", time=time_str, timestamp=_format_timestamp())]

            # Use device ordering if database is available
            if self._db:
                devices = self._get_devices_with_config_names()
                for device in devices:
                    name = device.get_display_name()
                    if use_db:
                        stats = self._db.get_stats(device.mac, hours=hours, days=days)
                        if stats and stats["sample_count"] > 0:
                            lines.append(
                                f"{device.display_order}. *{name}*: "
                                f"min {stats['temp_min']:.1f}°C, "
                                f"max {stats['temp_max']:.1f}°C, "
                                f"{avg_abbr} {stats['temp_avg']:.1f}°C"
                            )
                        else:
                            lines.append(f"{device.display_order}. *{name}*: {t('common_no_history_md')}")
                    else:
                        readings = self._store.get_history(device.mac, hours or 6)
                        if readings:
                            temps = [r.temperature for r in readings]
                            lines.append(
                                f"{device.display_order}. *{name}*: "
                                f"min {min(temps):.1f}°C, "
                                f"max {max(temps):.1f}°C, "
                                f"{avg_abbr} {sum(temps)/len(temps):.1f}°C"
                            )
                        else:
                            lines.append(f"{device.display_order}. *{name}*: {t('common_no_history_md')}")
            else:
                for sensor_config in self._config.sensors:
                    if use_db:
                        stats = self._db.get_stats(sensor_config.mac, hours=hours, days=days)
                        if stats and stats["sample_count"] > 0:
                            lines.append(
                                f"*{sensor_config.name}*: "
                                f"min {stats['temp_min']:.1f}°C, "
                                f"max {stats['temp_max']:.1f}°C, "
                                f"{avg_abbr} {stats['temp_avg']:.1f}°C"
                            )
                        else:
                            lines.append(f"*{sensor_config.name}*: {t('common_no_history_md')}")
                    else:
                        readings = self._store.get_history(sensor_config.mac, hours or 6)
                        if readings:
                            temps = [r.temperature for r in readings]
                            lines.append(
                                f"*{sensor_config.name}*: "
                                f"min {min(temps):.1f}°C, "
                                f"max {max(temps):.1f}°C, "
                                f"{avg_abbr} {sum(temps)/len(temps):.1f}°C"
                            )
                        else:
                            lines.append(f"*{sensor_config.name}*: {t('common_no_history_md')}")

            # Add weather history if available
            if self._db and self._weather:
                weather_stats = self._db.get_weather_stats(hours=hours, days=days)
                if weather_stats and weather_stats["sample_count"] > 0:
                    lines.append("")
                    lines.append(
                        f"🌤️ *{self._weather.location_name}*: "
                        f"min {weather_stats['temp_min']:.1f}°C, "
                        f"max {weather_stats['temp_max']:.1f}°C, "
                        f"{avg_abbr} {weather_stats['temp_avg']:.1f}°C"
                    )

            await update.effective_message.reply_text(
                "\n".join(lines),
                parse_mode="Markdown",
            )

    async def _send_history(
        self,
        update: Update,
        sensor_name: str,
        readings: list,
        hours: int,
    ) -> None:
        """Send detailed history for a single sensor from memory."""
        if not update.effective_message:
            return

        if not readings:
            await update.effective_message.reply_text(
                "❌ " + t("common_no_history_for_sensor", name=sensor_name)
            )
            return

        temps = [r.temperature for r in readings]
        lines = [
            t("tg_history_detail_header", name=sensor_name, time=f"{hours}h", timestamp=_format_timestamp()),
            f"Min: {min(temps):.1f}°C",
            f"Max: {max(temps):.1f}°C",
            f"{t('tg_history_avg')}: {sum(temps)/len(temps):.1f}°C",
            f"{t('tg_history_readings')}: {len(readings)}",
        ]

        await update.effective_message.reply_text(
            "\n".join(lines),
            parse_mode="Markdown",
        )

    async def _send_db_history(
        self,
        update: Update,
        sensor_name: str,
        mac: str,
        hours: Optional[int],
        days: Optional[int],
    ) -> None:
        """Send detailed history for a single sensor from database."""
        if not update.effective_message or not self._db:
            return

        stats = self._db.get_stats(mac, hours=hours, days=days)

        if not stats or stats["sample_count"] == 0:
            await update.effective_message.reply_text(
                "❌ " + t("common_no_history_for_sensor", name=sensor_name)
            )
            return

        time_str = f"{days}d" if days else f"{hours}h"
        lines = [
            t("tg_history_detail_header", name=sensor_name, time=time_str, timestamp=_format_timestamp()),
            f"Min: {stats['temp_min']:.1f}°C",
            f"Max: {stats['temp_max']:.1f}°C",
            f"{t('tg_history_avg')}: {stats['temp_avg']:.1f}°C",
            f"{t('tg_history_datapoints')}: {stats['sample_count']}",
        ]

        if stats.get("humidity_avg"):
            lines.append(f"{t('tg_history_humidity_avg')}: {stats['humidity_avg']:.0f}%")

        await update.effective_message.reply_text(
            "\n".join(lines),
            parse_mode="Markdown",
        )

    async def stats(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle /stats command - show detailed statistics."""
        if not update.effective_message:
            return

        if not self._db:
            await update.effective_message.reply_text(
                "❌ " + t("common_db_not_available")
            )
            return

        args = context.args or []

        # Parse arguments: /stats [sensor_identifier] [time]
        sensor_identifier: Optional[str] = None
        hours: Optional[int] = None
        days: int = 1  # Default 1 day

        for arg in args:
            h, d = self._parse_time_arg(arg)
            if h is not None:
                hours = h
                days = 0
            elif d is not None:
                days = d
            else:
                sensor_identifier = arg

        if sensor_identifier:
            # Try to resolve device by number/alias/name/MAC
            device = self._resolve_device(sensor_identifier)
            if device:
                display_name = device.get_display_name()
                mac = device.mac
            else:
                await update.effective_message.reply_text(
                    "❌ " + t("common_sensor_not_found", identifier=sensor_identifier)
                )
                return

            await self._send_stats(
                update, display_name, mac, hours, days
            )
        else:
            # Show stats for all sensors
            time_str = f"{days}d" if days else f"{hours}h"
            lines = [t("tg_stats_header", time=time_str, timestamp=_format_timestamp())]

            devices = self._get_devices_with_config_names()
            for device in devices:
                name = device.get_display_name()
                stats = self._db.get_stats(
                    device.mac,
                    hours=hours,
                    days=days if not hours else None,
                )

                if stats and stats["sample_count"] > 0:
                    lines.append(
                        f"{device.display_order}. *{name}*:\n"
                        f"  Min: {stats['temp_min']:.1f}°C, "
                        f"Max: {stats['temp_max']:.1f}°C, "
                        f"{t('common_avg_abbr').title()}: {stats['temp_avg']:.1f}°C"
                    )
                else:
                    lines.append(f"{device.display_order}. *{name}*: {t('common_no_data_md')}")

            # Add weather stats if available
            if self._weather:
                weather_stats = self._db.get_weather_stats(
                    hours=hours,
                    days=days if not hours else None,
                )
                if weather_stats and weather_stats["sample_count"] > 0:
                    lines.append("")
                    lines.append(
                        f"🌤️ *{self._weather.location_name}*:\n"
                        f"  Min: {weather_stats['temp_min']:.1f}°C, "
                        f"Max: {weather_stats['temp_max']:.1f}°C, "
                        f"{t('common_avg_abbr').title()}: {weather_stats['temp_avg']:.1f}°C"
                    )
                    if weather_stats.get("precipitation_total") and weather_stats["precipitation_total"] > 0:
                        lines.append(f"  {t('tg_stats_precipitation')}: {weather_stats['precipitation_total']:.1f} mm")

            await update.effective_message.reply_text(
                "\n".join(lines),
                parse_mode="Markdown",
            )

    async def _send_stats(
        self,
        update: Update,
        sensor_name: str,
        mac: str,
        hours: Optional[int],
        days: Optional[int],
    ) -> None:
        """Send detailed statistics for a single sensor."""
        if not update.effective_message or not self._db:
            return

        stats = self._db.get_stats(mac, hours=hours, days=days)

        if not stats or stats["sample_count"] == 0:
            await update.effective_message.reply_text(
                "❌ " + t("common_no_stats_for_sensor", name=sensor_name)
            )
            return

        time_str = t("time_days", n=days) if days else t("time_hours", n=hours)
        lines = [
            t("tg_stats_detail_header", name=sensor_name, time=time_str, timestamp=_format_timestamp()),
            t("tg_stats_temp_label"),
            f"  Min: {stats['temp_min']:.1f}°C",
            f"  Max: {stats['temp_max']:.1f}°C",
            f"  {t('tg_stats_avg_label')}: {stats['temp_avg']:.1f}°C",
        ]

        if stats.get("humidity_avg"):
            lines.append(f"\n{t('tg_stats_humidity_label')} {stats['humidity_avg']:.0f}%")

        lines.append(f"\n{t('tg_stats_datapoints')}: {stats['sample_count']}")

        await update.effective_message.reply_text(
            "\n".join(lines),
            parse_mode="Markdown",
        )

    async def graph(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle /graph command - show ASCII temperature graph."""
        if not update.effective_message:
            return

        if not self._db:
            await update.effective_message.reply_text(
                "❌ " + t("common_db_not_available")
            )
            return

        args = context.args or []

        # Parse arguments: /graph [sensor_identifier] [time]
        sensor_identifier: Optional[str] = None
        hours = 24
        days: Optional[int] = None

        for arg in args:
            h, d = self._parse_time_arg(arg)
            if h is not None:
                hours = h
                days = None
            elif d is not None:
                days = d
                hours = d * 24
            else:
                sensor_identifier = arg

        # Dynamic width based on time range
        if hours <= 24:
            width = 24
        elif hours <= 72:
            width = 36
        else:
            width = 48

        # Time string for display
        time_str = f"{days}d" if days else f"{hours}h"

        if not sensor_identifier:
            weather_hint = t("tg_graph_weather_hint") if self._weather else ""
            await update.effective_message.reply_text(
                t("tg_graph_usage") + weather_hint,
                parse_mode="Markdown",
            )
            return

        # Check if requesting weather graph
        if sensor_identifier.lower() in ("sää", "saa", "weather", "ulko"):
            if not self._weather:
                await update.effective_message.reply_text(
                    "❌ " + t("weather_not_configured")
                )
                return

            data = self._db.get_weather_graph_data(hours)
            display_name = self._weather.location_name

            if not data:
                await update.effective_message.reply_text(
                    "❌ " + t("weather_no_data")
                )
                return

            await self._send_temperature_graph(
                update.effective_message, data, display_name, time_str, hours, width, "🌤️",
            )
            return

        # Try to resolve device by number/alias/name/MAC
        device = self._resolve_device(sensor_identifier)
        if not device:
            await update.effective_message.reply_text(
                "❌ " + t("common_sensor_not_found", identifier=sensor_identifier)
            )
            return

        display_name = device.get_display_name()
        data = self._db.get_graph_data(device.mac, hours)

        if not data:
            await update.effective_message.reply_text(
                "❌ " + t("common_no_data_for_sensor", name=display_name)
            )
            return

        await self._send_temperature_graph(
            update.effective_message, data, display_name, time_str, hours, width, "📈",
        )

    async def _send_temperature_graph(
        self,
        message,
        data: list[tuple[datetime, float]],
        display_name: str,
        time_str: str,
        hours: int,
        width: int,
        emoji: str,
    ) -> None:
        """Send a temperature graph as PNG (or ASCII fallback) with stats caption."""
        temps = [tmp for _, tmp in data]
        avg_abbr = t("common_avg_abbr").title()
        stats_line = (
            f"Min: {min(temps):.1f}°C | Max: {max(temps):.1f}°C | "
            f"{avg_abbr}: {sum(temps)/len(temps):.1f}°C"
        )
        header = f"{emoji} *{display_name}* ({time_str}) ({_format_timestamp()})"

        from .plot import render_temperature_graph
        buf = render_temperature_graph(data, f"{display_name} ({time_str})", hours)

        if buf is not None:
            await message.reply_photo(
                photo=buf,
                caption=f"{header}\n{stats_line}",
                parse_mode="Markdown",
            )
            return

        graph, timeline = self._create_ascii_graph(data, width=width, height=8)
        await message.reply_text(
            f"{header}\n```\n{graph}\n{timeline}```\n{stats_line}",
            parse_mode="Markdown",
        )

    def _create_ascii_graph(
        self,
        data: list[tuple[datetime, float]],
        width: int = 24,
        height: int = 8,
    ) -> tuple[str, str]:
        """Create ASCII art graph from data points."""
        return create_ascii_graph(data, width, height)

    async def weather(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle /weather command - show current weather."""
        if not update.effective_message:
            return

        if not self._weather:
            await update.effective_message.reply_text(
                "❌ " + t("weather_not_configured_detail")
            )
            return

        from ..weather import get_weather_emoji

        w = self._weather.latest

        if not w:
            await update.effective_message.reply_text(
                "❌ " + t("weather_not_available")
            )
            return

        emoji = get_weather_emoji(w.symbol_code)
        location = self._weather.location_name

        lines = [
            t("tg_weather_header", emoji=emoji, location=location, timestamp=_format_timestamp()),
            f"{t('tg_weather_temp')} {w.temperature:.1f}°C",
        ]

        if w.humidity is not None:
            lines.append(f"{t('tg_weather_humidity')} {w.humidity:.0f}%")

        if w.wind_speed is not None:
            wind_dir = wind_direction_text(w.wind_direction)
            lines.append(f"{t('tg_weather_wind')} {w.wind_speed:.1f} m/s {wind_dir}")

        if w.pressure is not None:
            lines.append(f"{t('tg_weather_pressure')} {w.pressure:.0f} hPa")

        if w.precipitation is not None and w.precipitation > 0:
            lines.append(f"{t('tg_weather_precipitation')} {w.precipitation:.1f} mm")

        if w.cloud_cover is not None:
            lines.append(f"{t('tg_weather_cloud_cover')} {w.cloud_cover:.0f}%")

        # Add weather history from database if available
        if self._db:
            stats = self._db.get_weather_stats(hours=24)
            if stats and stats["sample_count"] > 1:
                lines.append("")
                lines.append(f"{t('tg_weather_24h')} min {stats['temp_min']:.1f}°C, max {stats['temp_max']:.1f}°C")
                if stats.get("precipitation_total") and stats["precipitation_total"] > 0:
                    lines.append(f"{t('tg_weather_precip_total')} {stats['precipitation_total']:.1f} mm")

        await update.effective_message.reply_text(
            "\n".join(lines),
            parse_mode="Markdown",
        )

    def _is_own_chat(self, chat) -> bool:
        """True only for the configured chat (heating status tells whether anyone is home)."""
        return bool(self._config.telegram) and chat is not None and str(chat.id) == str(self._config.telegram.chat_id)

    async def heating(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle /heating (/lammitys) - status of the configured heating controller.

        Answers only in the configured chat: the status tells whether anyone is home.
        """
        if not update.effective_message:
            return
        if not self._is_own_chat(update.effective_chat):
            logger.warning("Ignored /heating from an unconfigured chat")
            return

        if not self._config.heating_url:
            await update.effective_message.reply_text(
                t("tg_heating_not_configured"), parse_mode="Markdown"
            )
            return

        from ..heating import fetch_heating, format_heating, site_sensors_from_remote

        data = await fetch_heating(self._config.heating_url)
        if data is None:
            await update.effective_message.reply_text(t("tg_heating_unavailable"))
            return
        await update.effective_message.reply_text(
            format_heating(data, datetime.now().astimezone(), site_sensors_from_remote(self._remote)),
            parse_mode="Markdown",
        )

    async def help(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle /help command."""
        if not update.effective_message:
            return

        from .. import __version__
        await update.effective_message.reply_text(t("tg_help_full", version=__version__), parse_mode="Markdown")

    def _menu_keyboard(self) -> list:
        """Main menu buttons; the heating button only when a controller is configured."""
        keyboard = [
            [
                InlineKeyboardButton(t("tg_menu_btn_temps"), callback_data="temps"),
                InlineKeyboardButton(t("tg_menu_btn_weather"), callback_data="weather"),
            ],
            [
                InlineKeyboardButton(t("tg_menu_btn_history_1d"), callback_data="history_1d"),
                InlineKeyboardButton(t("tg_menu_btn_history_7d"), callback_data="history_7d"),
            ],
            [
                InlineKeyboardButton(t("tg_menu_btn_stats_1d"), callback_data="stats_1d"),
                InlineKeyboardButton(t("tg_menu_btn_stats_7d"), callback_data="stats_7d"),
            ],
        ]
        if self._config.heating_url:
            keyboard.append([InlineKeyboardButton(t("tg_menu_btn_heating"), callback_data="heating")])
        keyboard.append([
            InlineKeyboardButton(t("tg_menu_btn_status"), callback_data="status"),
            InlineKeyboardButton(t("tg_menu_btn_help"), callback_data="help"),
        ])
        return keyboard

    async def menu(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle /menu command - show main menu with buttons."""
        if not update.effective_message:
            return

        reply_markup = InlineKeyboardMarkup(self._menu_keyboard())

        await update.effective_message.reply_text(
            t("tg_menu_header"),
            parse_mode="Markdown",
            reply_markup=reply_markup,
        )

    async def button_callback(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle button callbacks."""
        query = update.callback_query
        if not query:
            return

        await query.answer()

        data = query.data

        # Create a fake context.args for commands that need it
        if data == "temps":
            context.args = []
            await self._send_temps_with_buttons(query)
        elif data == "weather":
            await self._send_weather_with_buttons(query)
        elif data == "status":
            context.args = []
            await self._send_status_response(query)
        elif data == "help":
            await self._send_help_response(query)
        elif data.startswith("history_"):
            time_arg = data.replace("history_", "")
            await self._send_history_response(query, time_arg)
        elif data.startswith("stats_"):
            time_arg = data.replace("stats_", "")
            await self._send_stats_response(query, time_arg)
        elif data == "heating":
            await self._send_heating_with_buttons(query)
        elif data == "menu":
            await self._send_menu(query)

    async def _send_menu(self, query) -> None:
        """Send main menu."""
        reply_markup = InlineKeyboardMarkup(self._menu_keyboard())

        await query.edit_message_text(
            t("tg_menu_header"),
            parse_mode="Markdown",
            reply_markup=reply_markup,
        )

    async def _send_heating_with_buttons(self, query) -> None:
        """Send heating status with refresh/back buttons (configured chat only)."""
        if not self._is_own_chat(query.message.chat if query.message else None):
            logger.warning("Ignored heating button from an unconfigured chat")
            return
        if not self._config.heating_url:
            text = t("tg_heating_not_configured")
        else:
            from ..heating import fetch_heating, format_heating, site_sensors_from_remote

            data = await fetch_heating(self._config.heating_url)
            if data is None:
                text = t("tg_heating_unavailable")
            else:
                text = format_heating(
                    data, datetime.now().astimezone(), site_sensors_from_remote(self._remote)
                )
        keyboard = [
            [
                InlineKeyboardButton(t("tg_menu_btn_refresh"), callback_data="heating"),
                InlineKeyboardButton(t("tg_menu_btn_back"), callback_data="menu"),
            ],
        ]
        try:
            await query.edit_message_text(
                text,
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
        except BadRequest as e:
            if "not modified" not in str(e).lower():  # refresh within the same minute
                raise

    async def _send_temps_with_buttons(self, query) -> None:
        """Send temperatures with navigation buttons."""
        lines = [t("tg_temps_header", timestamp=_format_timestamp())]

        if self._has_remote_data():
            local_name = self._local_site_name()
            if local_name:
                lines.append("")
                lines.append(f"🏡 *{local_name}*")

        if self._db:
            devices = self._get_devices_with_config_names()
            for device in devices:
                reading = self._store.get_latest(device.mac)
                name = device.get_display_name()

                if reading:
                    age = datetime.now() - reading.timestamp
                    age_str = self._format_age(age)

                    line = f"{device.display_order}. *{name}*: {reading.temperature:.1f}°C"
                    if reading.humidity is not None:
                        line += f", {reading.humidity:.0f}%"
                    if self._store.get_battery_low(device.mac):
                        line += f" {t('tg_battery_low_indicator')}"
                    line += f" _{age_str}_"
                else:
                    line = f"{device.display_order}. *{name}*: {t('common_no_data_md')}"

                lines.append(line)

        # Add weather
        if self._weather and self._weather.latest:
            from ..weather import get_weather_emoji
            w = self._weather.latest
            emoji = get_weather_emoji(w.symbol_code)
            lines.append("")
            lines.append(f"{emoji} *{self._weather.location_name}*: {w.temperature:.1f}°C")

        # Add remote site data
        lines.extend(self._format_remote_temps_lines())

        keyboard = [
            [
                InlineKeyboardButton(t("tg_menu_btn_refresh"), callback_data="temps"),
                InlineKeyboardButton(t("tg_menu_btn_back"), callback_data="menu"),
            ],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            "\n".join(lines),
            parse_mode="Markdown",
            reply_markup=reply_markup,
        )

    async def _send_weather_with_buttons(self, query) -> None:
        """Send weather with navigation buttons."""
        if not self._weather or not self._weather.latest:
            await query.edit_message_text("❌ " + t("weather_not_available"))
            return

        from ..weather import get_weather_emoji

        w = self._weather.latest
        emoji = get_weather_emoji(w.symbol_code)
        location = self._weather.location_name

        lines = [
            t("tg_weather_header", emoji=emoji, location=location, timestamp=_format_timestamp()),
            f"{t('tg_weather_temp')} {w.temperature:.1f}°C",
        ]

        if w.humidity is not None:
            lines.append(f"{t('tg_weather_humidity')} {w.humidity:.0f}%")

        if w.wind_speed is not None:
            wind_dir = wind_direction_text(w.wind_direction)
            lines.append(f"{t('tg_weather_wind')} {w.wind_speed:.1f} m/s {wind_dir}")

        if w.pressure is not None:
            lines.append(f"{t('tg_weather_pressure')} {w.pressure:.0f} hPa")

        if self._db:
            stats = self._db.get_weather_stats(hours=24)
            if stats and stats["sample_count"] > 1:
                lines.append("")
                lines.append(f"{t('tg_weather_24h')} min {stats['temp_min']:.1f}°C, max {stats['temp_max']:.1f}°C")

        keyboard = [
            [
                InlineKeyboardButton(t("tg_menu_btn_refresh"), callback_data="weather"),
                InlineKeyboardButton(t("tg_menu_btn_back"), callback_data="menu"),
            ],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            "\n".join(lines),
            parse_mode="Markdown",
            reply_markup=reply_markup,
        )

    async def _send_history_response(self, query, time_arg: str) -> None:
        """Send history with navigation buttons."""
        hours = None
        days = None

        if time_arg.endswith("d"):
            days = int(time_arg[:-1])
        else:
            hours = int(time_arg.replace("h", ""))

        time_str = f"{days}d" if days else f"{hours}h"
        avg_abbr = t("common_avg_abbr")
        lines = [t("tg_history_header", time=time_str, timestamp=_format_timestamp())]

        if self._db:
            devices = self._get_devices_with_config_names()
            for device in devices:
                name = device.get_display_name()
                stats = self._db.get_stats(device.mac, hours=hours, days=days)
                if stats and stats["sample_count"] > 0:
                    lines.append(
                        f"{device.display_order}. *{name}*: "
                        f"min {stats['temp_min']:.1f}°C, "
                        f"max {stats['temp_max']:.1f}°C, "
                        f"{avg_abbr} {stats['temp_avg']:.1f}°C"
                    )
                else:
                    lines.append(f"{device.display_order}. *{name}*: {t('common_no_history_md')}")

            # Add weather
            if self._weather:
                weather_stats = self._db.get_weather_stats(hours=hours, days=days)
                if weather_stats and weather_stats["sample_count"] > 0:
                    lines.append("")
                    lines.append(
                        f"🌤️ *{self._weather.location_name}*: "
                        f"min {weather_stats['temp_min']:.1f}°C, "
                        f"max {weather_stats['temp_max']:.1f}°C, "
                        f"{avg_abbr} {weather_stats['temp_avg']:.1f}°C"
                    )

        keyboard = [
            [
                InlineKeyboardButton("1d", callback_data="history_1d"),
                InlineKeyboardButton("7d", callback_data="history_7d"),
                InlineKeyboardButton("30d", callback_data="history_30d"),
            ],
            [
                InlineKeyboardButton(t("tg_menu_btn_back"), callback_data="menu"),
            ],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            "\n".join(lines),
            parse_mode="Markdown",
            reply_markup=reply_markup,
        )

    async def _send_stats_response(self, query, time_arg: str) -> None:
        """Send stats with navigation buttons."""
        hours = None
        days = None

        if time_arg.endswith("d"):
            days = int(time_arg[:-1])
        else:
            hours = int(time_arg.replace("h", ""))

        time_str = f"{days}d" if days else f"{hours}h"
        lines = [t("tg_stats_header", time=time_str, timestamp=_format_timestamp())]

        if self._db:
            devices = self._get_devices_with_config_names()
            for device in devices:
                name = device.get_display_name()
                stats = self._db.get_stats(
                    device.mac,
                    hours=hours,
                    days=days if not hours else None,
                )

                if stats and stats["sample_count"] > 0:
                    lines.append(
                        f"{device.display_order}. *{name}*:\n"
                        f"  Min: {stats['temp_min']:.1f}°C, "
                        f"Max: {stats['temp_max']:.1f}°C, "
                        f"{t('common_avg_abbr').title()}: {stats['temp_avg']:.1f}°C"
                    )
                else:
                    lines.append(f"{device.display_order}. *{name}*: {t('common_no_data_md')}")

            # Add weather
            if self._weather:
                weather_stats = self._db.get_weather_stats(
                    hours=hours,
                    days=days if not hours else None,
                )
                if weather_stats and weather_stats["sample_count"] > 0:
                    lines.append("")
                    lines.append(
                        f"🌤️ *{self._weather.location_name}*:\n"
                        f"  Min: {weather_stats['temp_min']:.1f}°C, "
                        f"Max: {weather_stats['temp_max']:.1f}°C, "
                        f"{t('common_avg_abbr').title()}: {weather_stats['temp_avg']:.1f}°C"
                    )

        keyboard = [
            [
                InlineKeyboardButton("1d", callback_data="stats_1d"),
                InlineKeyboardButton("7d", callback_data="stats_7d"),
                InlineKeyboardButton("30d", callback_data="stats_30d"),
            ],
            [
                InlineKeyboardButton(t("tg_menu_btn_back"), callback_data="menu"),
            ],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            "\n".join(lines),
            parse_mode="Markdown",
            reply_markup=reply_markup,
        )

    async def _send_status_response(self, query) -> None:
        """Send status with navigation buttons."""
        lines = [t("tg_status_header", timestamp=_format_timestamp())]
        lines.append(t("tg_status_sensors_label"))

        if self._db:
            devices = self._get_devices_with_config_names()
            active = 0
            for device in devices:
                reading = self._store.get_latest(device.mac)
                name = device.get_display_name()
                status_emoji = "✅" if reading else "❌"

                if reading:
                    active += 1
                    age = datetime.now() - reading.timestamp
                    if age > timedelta(minutes=10):
                        status_emoji = "⚠️"

                    info = f"{reading.temperature:.1f}°C"
                    if reading.battery_percent is not None:
                        info += f", {reading.battery_percent}%"

                    lines.append(f"  {status_emoji} {device.display_order}. {name}: {info}")
                else:
                    lines.append(f"  {status_emoji} {device.display_order}. {name}: {t('common_no_connection')}")

            total = len(devices)
            lines.append(f"\n{t('tg_status_summary', active=active, total=total)}")

            # Remote site status
            if self._remote:
                remote_data = self._remote.get_all_site_data()
                if remote_data:
                    now = datetime.now()
                    lines.append("")
                    for site_name, site_data in remote_data.items():
                        direction = "⇄" if self._is_peer_site(site_name) else "→"
                        fetch_str = ""
                        if site_data.last_fetch:
                            fetch_age = (now - site_data.last_fetch).total_seconds()
                            fetch_str = f" _({t('remote_last_seen', age=format_age_long(fetch_age))})_"
                        if site_data.online:
                            n_sensors = len([s for s in site_data.sensors if s.temperature is not None])
                            lines.append(f"  ✅ {direction} {site_data.site_name}: {n_sensors} sensors{fetch_str}")
                        else:
                            lines.append(f"  ❌ {direction} {site_data.site_name}: {t('remote_offline')}{fetch_str}")

            # Uptime
            uptime = datetime.now() - self._start_time
            uptime_str = self._format_uptime(uptime)
            lines.append(f"\n{t('tg_status_uptime_label')} {uptime_str}")

        keyboard = [
            [
                InlineKeyboardButton(t("tg_menu_btn_refresh"), callback_data="status"),
                InlineKeyboardButton(t("tg_menu_btn_back"), callback_data="menu"),
            ],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        await query.edit_message_text(
            "\n".join(lines),
            parse_mode="Markdown",
            reply_markup=reply_markup,
        )

    async def _send_help_response(self, query) -> None:
        """Send help with navigation buttons."""
        keyboard = [
            [
                InlineKeyboardButton(t("tg_menu_btn_back"), callback_data="menu"),
            ],
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        from .. import __version__
        await query.edit_message_text(
            t("tg_help_short", version=__version__),
            parse_mode="Markdown",
            reply_markup=reply_markup,
        )

    async def hide(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle /hide command - hide a device."""
        if not update.effective_message or not self._db:
            return

        args = context.args
        if not args:
            await update.effective_message.reply_text(
                t("tg_hide_not_found", id="?"),
                parse_mode="Markdown",
            )
            return

        identifier = " ".join(args)
        device = resolve_device(identifier, self._db, self._config)
        if not device:
            await update.effective_message.reply_text(
                t("tg_hide_not_found", id=identifier),
                parse_mode="Markdown",
            )
            return

        self._db.set_device_hidden(device.mac, True)
        name = device.get_display_name()
        await update.effective_message.reply_text(
            t("tg_hide_success", name=name),
            parse_mode="Markdown",
        )

    async def unhide(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle /unhide command - unhide a device."""
        if not update.effective_message or not self._db:
            return

        args = context.args
        if not args:
            await update.effective_message.reply_text(
                t("tg_hide_not_found", id="?"),
                parse_mode="Markdown",
            )
            return

        identifier = " ".join(args)
        device = resolve_device(identifier, self._db, self._config)
        if not device:
            await update.effective_message.reply_text(
                t("tg_hide_not_found", id=identifier),
                parse_mode="Markdown",
            )
            return

        self._db.set_device_hidden(device.mac, False)
        name = device.get_display_name()
        await update.effective_message.reply_text(
            t("tg_unhide_success", name=name),
            parse_mode="Markdown",
        )

    async def showhidden(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle /showhidden command - toggle showing hidden devices."""
        if not update.effective_message:
            return

        self._show_hidden = not self._show_hidden
        msg = t("tg_showhidden_on") if self._show_hidden else t("tg_showhidden_off")
        await update.effective_message.reply_text(msg, parse_mode="Markdown")

    async def alert(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
    ) -> None:
        """Handle /alert command - manage temperature alerts."""
        if not update.effective_message or not self._db:
            return

        if not self._alert_manager:
            await update.effective_message.reply_text(
                t("common_db_not_available"),
                parse_mode="Markdown",
            )
            return

        args = context.args or []

        # No args → list all alerts
        if not args:
            await self._alert_list(update)
            return

        # Need at least 3 args: <device...> <type> <value>
        if len(args) < 3:
            await update.effective_message.reply_text(
                t("tg_alert_usage"),
                parse_mode="Markdown",
            )
            return

        # Last arg is value, second-to-last is type, rest is device identifier
        value_str = args[-1]
        alert_type_str = args[-2].lower()
        identifier = " ".join(args[:-2])

        # Resolve device
        device = self._resolve_device(identifier)
        if not device:
            await update.effective_message.reply_text(
                t("common_sensor_not_found", identifier=identifier),
                parse_mode="Markdown",
            )
            return

        name = device.get_display_name()

        # Handle recovery on/off
        if alert_type_str == "recovery":
            enabled = value_str.lower() == "on"
            # Set recovery for both alert types on this device
            found = False
            for atype in ("temp_low", "temp_high"):
                if self._alert_manager.set_notify_recovery(device.mac, atype, enabled):
                    found = True
            if found:
                type_label = t("alert_temp_low") + "/" + t("alert_temp_high")
                key = "alert_recovery_on" if enabled else "alert_recovery_off"
                await update.effective_message.reply_text(
                    t(key, name=name, type=type_label),
                    parse_mode="Markdown",
                )
            else:
                await update.effective_message.reply_text(
                    t("alert_not_found", name=name, type="recovery"),
                    parse_mode="Markdown",
                )
            return

        # Validate alert type
        resolved = resolve_alert_type(alert_type_str)
        if not resolved:
            await update.effective_message.reply_text(
                t("tg_alert_usage"),
                parse_mode="Markdown",
            )
            return

        alert_type, type_label = resolved

        # Handle "off" → remove or disable the alert
        if value_str.lower() == "off":
            if self._alert_manager.remove_alert(device.mac, alert_type):
                key = "alert_disabled" if alert_type in AUTO_TYPES else "alert_removed"
                await update.effective_message.reply_text(
                    t(key, name=name, type=type_label),
                    parse_mode="Markdown",
                )
            else:
                await update.effective_message.reply_text(
                    t("alert_not_found", name=name, type=type_label),
                    parse_mode="Markdown",
                )
            return

        # Parse threshold value
        try:
            threshold = float(value_str)
        except ValueError:
            await update.effective_message.reply_text(
                t("tg_alert_usage"),
                parse_mode="Markdown",
            )
            return

        unit = self._alert_unit(device.mac, alert_type)
        if unit is None:
            await update.effective_message.reply_text(
                t("alert_battery_unknown", name=name),
                parse_mode="Markdown",
            )
            return

        # Set alert
        self._alert_manager.set_alert(device.mac, alert_type, threshold, unit=unit)
        await update.effective_message.reply_text(
            t(
                "alert_set_success",
                name=name,
                type=type_label,
                threshold=format_alert_value(threshold, unit),
            ),
            parse_mode="Markdown",
        )

    def _alert_indicators(self, mac: str) -> str:
        """Status markers for a device's currently triggered alerts."""
        if not self._alert_manager:
            return ""

        markers: list[str] = []
        for alert in self._alert_manager.get_alerts(mac):
            if not alert.enabled or not alert.triggered:
                continue
            if alert.alert_type == "batt_low":
                markers.append(t("alert_battery_indicator"))
            elif alert.alert_type == "silent":
                markers.append(t("alert_silent_indicator"))
        return (" " + " ".join(markers)) if markers else ""

    def _alert_unit(self, mac: str, alert_type: str) -> Optional[str]:
        """Resolve the unit for a new alert rule, or None if undeterminable."""
        if alert_type == "silent":
            return "h"
        if alert_type != "batt_low":
            return "C"

        reading = self._store.get_latest(mac) if self._store else None
        if reading is not None:
            if reading.battery_voltage is not None:
                return "V"
            if reading.battery_percent is not None:
                return "%"

        stored = self._db.get_latest_battery(mac) if self._db else None
        if stored:
            return stored[1]

        # Keep an existing rule's unit when the sensor is currently quiet
        for rule in self._alert_manager.get_alerts(mac):
            if rule.alert_type == "batt_low":
                return rule.unit
        return None

    async def _alert_list(self, update: Update) -> None:
        """List all configured alerts and available devices."""
        assert update.effective_message is not None

        lines: list[str] = []

        # Show current alerts
        alerts = self._alert_manager.get_alerts()
        if alerts:
            lines.append(t("alert_list_header"))
            for alert in alerts:
                device = self._db.get_device(alert.mac) if self._db else None
                if device:
                    sensor_config = self._config.get_sensor_by_mac(device.mac)
                    if sensor_config:
                        device.config_name = sensor_config.name
                    name = device.get_display_name()
                    order = device.display_order or 0
                else:
                    name = alert.mac
                    order = 0

                type_label = alert_type_label(alert.alert_type)
                if not alert.enabled:
                    status = t("alert_status_disabled")
                elif alert.triggered:
                    status = t("alert_status_triggered")
                else:
                    status = t("alert_status_ok")
                if alert.auto:
                    status += f" _{t('alert_auto_marker')}_"

                lines.append(t(
                    "alert_list_item",
                    order=order,
                    name=name,
                    type=type_label,
                    threshold=format_alert_value(alert.threshold, alert.unit),
                    status=status,
                ))
        else:
            lines.append(t("alert_none"))

        # Show available devices
        lines.append("")
        lines.append(t("alert_available_devices"))

        # Local devices
        devices = self._get_devices_with_config_names()
        for device in devices:
            lines.append(t("alert_device_local", order=device.display_order, name=device.get_display_name()))

        # Remote devices
        if self._remote:
            for r_id, site_name, sensor_name, mac in build_remote_device_list(self._remote):
                lines.append(t("alert_device_remote", r_id=r_id, site=site_name, name=sensor_name, mac=mac))

        await update.effective_message.reply_text(
            "\n".join(lines),
            parse_mode="Markdown",
        )

    def _format_age(self, age: timedelta) -> str:
        """Format timedelta as human-readable string."""
        return format_age_long(age.total_seconds())

    def _format_uptime(self, uptime: timedelta) -> str:
        """Format uptime as human-readable string."""
        return format_uptime(uptime)
