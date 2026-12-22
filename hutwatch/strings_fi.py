"""Finnish (fi) strings for HutWatch UI."""

STRINGS: dict = {
    # ── Common ────────────────────────────────────────────────────────
    "common_no_data": "ei dataa",
    "common_no_data_md": "_ei dataa_",
    "common_no_connection": "ei yhteyttä",
    "common_no_history_md": "_ei historiaa_",
    "common_weather_default_name": "Sää",
    "common_db_not_available": "Tietokanta ei käytössä",
    "common_no_devices": "Ei laitteita",
    "common_sensor_not_found": "Anturia '{identifier}' ei löytynyt",
    "common_no_data_for_sensor": "Ei dataa anturille {name}",
    "common_no_stats_for_sensor": "Ei tilastoja anturille {name}",
    "common_no_history_for_sensor": "Ei historiaa anturille {name}",
    "common_avg_abbr": "ka",
    "common_precipitation": "sade",
    "common_bt_permission_missing": (
        "⚠️  Varoitus: terminaalisovellukselta \"{app}\" puuttuu macOS:n Bluetooth-käyttöoikeuden\n"
        "    kuvaus (NSBluetoothAlwaysUsageDescription). macOS kaataa HutWatchin heti, kun\n"
        "    BLE-skannaus alkaa — näet vain viestin \"zsh: abort\".\n"
        "    Aja HutWatch terminaalissa, jolla on Bluetooth-lupa\n"
        "    (Järjestelmäasetukset → Tietosuoja ja suojaus → Bluetooth)."
    ),
    "common_bt_permission_continue": "    Paina Enter jatkaaksesi silti tai Ctrl+C lopettaaksesi.",

    # ── Time formatting ───────────────────────────────────────────────
    "time_ago_seconds": "{n}s sitten",
    "time_ago_minutes": "{n}min sitten",
    "time_ago_hours": "{n}h sitten",
    "time_short_seconds": "{n}s",
    "time_short_minutes": "{n}min",
    "time_short_hours": "{n}h",
    "time_uptime_dhm": "{d}pv {h}h {m}min",
    "time_uptime_hm": "{h}h {m}min",
    "time_uptime_m": "{m}min",
    "time_days": lambda n, **_: f"{n} päivä" if n == 1 else f"{n} päivää",
    "time_hours": lambda n, **_: f"{n} tunti" if n == 1 else f"{n} tuntia",
    "time_ago_suffix": "{age} sitten",
    "time_fetched_ago": "haettu {age} sitten",

    # ── Weather ───────────────────────────────────────────────────────
    "weather_wind_directions": [
        "pohjoisesta", "koillisesta", "idästä", "kaakosta",
        "etelästä", "lounaasta", "lännestä", "luoteesta",
    ],
    "weather_not_configured": "Sää ei käytössä",
    "weather_not_configured_detail": "Sää ei käytössä (ei konfiguroitu)",
    "weather_not_available": "Säätietoja ei saatavilla",
    "weather_no_data": "Ei säädataa",
    "weather_temperature": "Lämpötila",
    "weather_humidity": "Kosteus",
    "weather_wind": "Tuuli",
    "weather_pressure": "Ilmanpaine",
    "weather_precipitation_1h": "Sade (1h)",
    "weather_cloud_cover": "Pilvisyys",
    "weather_precip_total": "Sade yhteensä",

    # ── Telegram: temps ───────────────────────────────────────────────
    "tg_temps_header": "🌡️ *Lämpötilat* ({timestamp})\n",

    # ── Telegram: status ──────────────────────────────────────────────
    "tg_status_header": "🔧 *Järjestelmän tila* ({timestamp})\n",
    "tg_status_sensors_label": "*Anturit:*",
    "tg_status_summary": "*Yhteenveto:* {active}/{total} anturia aktiivisia",
    "tg_status_report_on": "päällä ✅",
    "tg_status_report_off": "pois ❌",
    "tg_status_report_label": "*Ajastettu raportointi:*",
    "tg_status_uptime_label": "*Käynnissä:*",

    # ── Telegram: report ──────────────────────────────────────────────
    "tg_report_status": (
        "📬 Ajastettu raportointi on *{status}*\n\n"
        "Käyttö:\n"
        "`/report on` - ota käyttöön\n"
        "`/report off` - poista käytöstä"
    ),
    "tg_report_enabled": "✅ Ajastettu raportointi *käytössä*",
    "tg_report_disabled": "❌ Ajastettu raportointi *pois käytöstä*",
    "tg_report_unknown": "❓ Käytä: `/report on` tai `/report off`",

    # ── Telegram: devices ─────────────────────────────────────────────
    "tg_devices_header": "📱 *Laitteet* ({timestamp})\n",

    # ── Telegram: rename ──────────────────────────────────────────────
    "tg_rename_usage": (
        "Käyttö: `/rename <nro> <nimi>`\n"
        "Esim: `/rename 1 Olohuone`\n"
        "Poista alias: `/rename 1 -`"
    ),
    "tg_rename_not_found": "Laitetta '{identifier}' ei löytynyt",
    "tg_rename_success": "✅ Laite {order} nimetty: *{name}*",
    "tg_rename_cleared": "✅ Laite {order} alias poistettu",
    "tg_rename_failed": "Nimeäminen epäonnistui",

    # ── Telegram: hide/unhide ────────────────────────────────────────
    "tg_hide_success": "✅ Laite *{name}* piilotettu",
    "tg_unhide_success": "✅ Laite *{name}* näytetään",
    "tg_hide_not_found": "❌ Laitetta ei löytynyt: {id}",
    "tg_showhidden_on": "👁 Piilotetut laitteet näytetään",
    "tg_showhidden_off": "🙈 Piilotetut laitteet piilotettu",
    "tg_hidden_marker": "🙈",

    # ── Telegram: history ─────────────────────────────────────────────
    "tg_history_header": "📈 *Historia ({time})* ({timestamp})\n",
    "tg_history_detail_header": "📈 *{name} - Historia ({time})* ({timestamp})\n",
    "tg_history_avg": "Keskiarvo",
    "tg_history_readings": "Lukemia",
    "tg_history_datapoints": "Datapisteitä",
    "tg_history_humidity_avg": "Kosteus (ka)",

    # ── Telegram: stats ───────────────────────────────────────────────
    "tg_stats_header": "📊 *Tilastot ({time})* ({timestamp})\n",
    "tg_stats_detail_header": "📊 *{name} - Tilastot ({time})* ({timestamp})\n",
    "tg_stats_temp_label": "🌡 *Lämpötila:*",
    "tg_stats_avg_label": "Keskiarvo",
    "tg_stats_humidity_label": "💧 *Kosteus (ka):*",
    "tg_stats_datapoints": "📈 Datapisteitä",
    "tg_stats_precipitation": "Sade",

    # ── Telegram: graph ───────────────────────────────────────────────
    "tg_graph_usage": (
        "Käyttö: `/graph <anturi> [aika]`\n"
        "Esim: `/graph 1 24h`, `/graph 1 7d`"
    ),
    "tg_graph_weather_hint": " tai `/graph sää`",

    # ── Telegram: weather ─────────────────────────────────────────────
    "tg_weather_header": "{emoji} *{location} - Sää* ({timestamp})\n",
    "tg_weather_temp": "🌡 *Lämpötila:*",
    "tg_weather_humidity": "💧 *Kosteus:*",
    "tg_weather_wind": "💨 *Tuuli:*",
    "tg_weather_pressure": "📊 *Ilmanpaine:*",
    "tg_weather_precipitation": "🌧 *Sade (1h):*",
    "tg_weather_cloud_cover": "☁️ *Pilvisyys:*",
    "tg_weather_24h": "📈 *24h:*",
    "tg_weather_precip_total": "🌧 *Sade yhteensä:*",

    # ── Telegram: heating ─────────────────────────────────────────────
    "tg_heating_header": "🔥 *Lämmitys* {time}",
    "tg_heating_price": "💶 Nyt {now:.1f} c/kWh · halvin {at} ({low:.1f} c)",
    "tg_heating_room": "{icon} {name} {room:.1f}° · lattia {floor:.1f}°",
    "tg_heating_room_no_data": "▫️ {name}: ei tietoa",
    "tg_heating_lost": " · ei yhteyttä {age}",
    "tg_heating_outdoor": "🌡️ Ulkona {temp:.1f}°",
    "tg_heating_sensor": " · {name} {temp:.1f}°",
    "tg_heating_sensor_own": "mittari",
    "tg_heating_stale": " ⏳",
    "tg_heating_others": "*Muut mittarit*",
    "tg_heating_other": "▫️ {name} {temp:.1f}°",
    "tg_heating_site": "🏠 *{name}*",
    "tg_heating_not_configured": "❌ Lämmitystä ei ole määritetty (heating\\_url)",
    "tg_heating_unavailable": "❌ Lämmityksen tila ei ole saatavilla",

    # ── Telegram: help ────────────────────────────────────────────────
    "tg_help_full": (
        "🏠 *HutWatch v{version} - Ohje*\n"
        "\n"
        "*Peruskomennot:*\n"
        "/temps - Nykyiset lämpötilat + sää\n"
        "/status - Järjestelmän tila\n"
        "/weather - Ulkosää yksityiskohtaisesti\n"
        "/lammitys - Lattialämmityksen tila\n"
        "/report on|off - Raportointi päälle/pois\n"
        "\n"
        "*Laitteiden hallinta:*\n"
        "/devices - Listaa laitteet numeroineen\n"
        "/rename <nro> <nimi> - Vaihda laitteen alias\n"
        "/hide <nro> - Piilota laite\n"
        "/unhide <nro> - Näytä laite\n"
        "/showhidden - Näytä/piilota piilotetut\n"
        "\n"
        "*Hälytykset:*\n"
        "/alert - Näytä/hallitse hälytyksiä\n"
        "\n"
        "*Historia ja tilastot:*\n"
        "/history [anturi] [aika] - Historia + sää\n"
        "/stats [anturi] [aika] - Tilastot + sää\n"
        "/graph <anturi|sää> [aika] - ASCII-graafi\n"
        "\n"
        "*Anturin valinta:*\n"
        "Numero: `/history 1`\n"
        "Alias: `/history Olohuone`\n"
        "Nimi: `/history Ruuvi1`\n"
        "Sää: `/graph sää 48h`\n"
        "\n"
        "*Aikaformaatit:*\n"
        "`6` tai `6h` - 6 tuntia\n"
        "`7d` - 7 päivää\n"
        "\n"
        "*Esimerkkejä:*\n"
        "`/history 1 24h`\n"
        "`/stats 7d`\n"
        "`/graph 2 48h`\n"
        "`/graph sää 24h`\n"
    ),
    "tg_help_short": (
        "🏠 *HutWatch v{version} - Ohje*\n"
        "\n"
        "*Komennot:*\n"
        "/menu - Päävalikko napeilla\n"
        "/temps - Lämpötilat\n"
        "/weather - Ulkosää\n"
        "/history [aika] - Historia\n"
        "/stats [aika] - Tilastot\n"
        "\n"
        "*Aikaformaatit:*\n"
        "`6h` - 6 tuntia\n"
        "`7d` - 7 päivää"
    ),

    # ── Telegram: menu ────────────────────────────────────────────────
    "tg_menu_header": "🏠 *HutWatch*\n\nValitse toiminto:",
    "tg_menu_btn_temps": "🌡️ Lämpötilat",
    "tg_menu_btn_weather": "🌤️ Sää",
    "tg_menu_btn_history_1d": "📈 Historia 1d",
    "tg_menu_btn_history_7d": "📈 Historia 7d",
    "tg_menu_btn_stats_1d": "📊 Tilastot 1d",
    "tg_menu_btn_stats_7d": "📊 Tilastot 7d",
    "tg_menu_btn_heating": "🔥 Lämmitys",
    "tg_menu_btn_status": "🔧 Status",
    "tg_menu_btn_help": "❓ Ohje",
    "tg_menu_btn_refresh": "🔄 Päivitä",
    "tg_menu_btn_back": "🏠 Valikko",

    # ── Telegram: shutdown ────────────────────────────────────────────
    "tg_shutdown_message": "🔴 *HutWatch pysähtyy*",

    # ── Telegram: peer watchdog ───────────────────────────────────────
    "tg_peer_offline": "⚠️ *{name}* offline — viimeksi nähty {age}",
    "tg_peer_recovered": "✅ *{name}* takaisin verkossa",

    # ── Scheduler ─────────────────────────────────────────────────────
    "scheduler_report_header": "📊 *Lämpötilaraportti* ({timestamp})\n",

    # ── TUI: view labels ──────────────────────────────────────────────
    "tui_view_history": "Historia",
    "tui_view_stats": "Tilastot",
    "tui_view_devices": "Laitteet",
    "tui_view_graph": "Graafi",

    # ── TUI: dashboard ────────────────────────────────────────────────
    "tui_temperatures": "Lämpötilat",
    "tui_no_sensor_data": "Ei anturidataa vielä...",
    "tui_24h_summary": "24h yhteenveto",

    # ── TUI: status section ───────────────────────────────────────────
    "tui_status_label": "Status",
    "tui_sensors_active": "{active}/{total} aktiivista",
    "tui_sensors_label": "Anturit:",
    "tui_sensors_not_configured": "ei konfiguroitu",
    "tui_battery": "akku",
    "tui_battery_low_indicator": "akku!",
    "tg_battery_low_indicator": "🪫",
    "tui_uptime_label": "Käynnissä:",

    # ── TUI: footer commands ──────────────────────────────────────────
    "tui_cmd_history": "[h] historia",
    "tui_cmd_stats": "[s] tilastot",
    "tui_cmd_devices": "[d] laitteet",
    "tui_cmd_graph": "[g <n>] graafi",
    "tui_cmd_status_toggle": "[t] tila",
    "tui_cmd_summary_toggle": "[y] yhteenveto",
    "tui_cmd_show_hidden": "[f] piilotetut",
    "tui_cmd_rename": "[n <n> <nimi>] nimeä",
    "tui_cmd_site_name": "[p <nimi>] paikka",
    "tui_cmd_weather_refresh": "[wr] päivitä sää",
    "tui_cmd_weather_set": "[w <paikka>] sää",
    "tui_cmd_quit": "[q] lopeta",
    "tui_cmd_back": "[Enter] dashboard  [r] päivitä  [q] lopeta",

    # ── TUI: history view ─────────────────────────────────────────────
    "tui_history_readings": "{n} lukemaa",
    "tui_history_datapoints": "{n} datapistettä",
    "tui_history_no_data_period": "Ei dataa valitulle ajanjaksolle",
    "tui_history_period_hint": "Aikajakso: h 6, h 1d, h 7d, h 30d",

    # ── TUI: stats view ──────────────────────────────────────────────
    "tui_stats_temp_label": "Lämpötila:",
    "tui_stats_humidity_label": "Kosteus:",
    "tui_stats_wind_label": "Tuuli:",
    "tui_stats_precip_label": "Sade:",
    "tui_stats_data_label": "Data:",
    "tui_stats_points": "{n} pistettä",
    "tui_stats_no_data_period": "Ei dataa valitulle ajanjaksolle",
    "tui_stats_period_hint": "Aikajakso: s 6h, s 1d, s 7d, s 30d",

    # ── TUI: devices view ─────────────────────────────────────────────
    "tui_devices_no_devices": "Ei laitteita",
    "tui_devices_col_num": "#",
    "tui_devices_col_name": "Nimi",
    "tui_devices_col_alias": "Alias",
    "tui_devices_col_mac": "MAC",
    "tui_devices_col_type": "Tyyppi",
    "tui_devices_rename_hint": "Nimeä: n <nro> <nimi>   Poista alias: n <nro> -",
    "tui_devices_hide_hint": "Piilota: hide <nro>   Näytä: unhide <nro>",

    # ── TUI: graph view ───────────────────────────────────────────────
    "tui_graph_no_data": "Ei dataa",
    "tui_graph_period_hint": "Aikajakso: g {sensor} 6h, g {sensor} 7d",

    # ── TUI: command feedback ─────────────────────────────────────────
    "tui_status_toggle_visible": "Status-osio näkyvillä",
    "tui_status_toggle_hidden": "Status-osio piilotettu",
    "tui_summary_toggle_expanded": "Laajennettu yhteenveto näkyvillä",
    "tui_summary_toggle_inline": "Tiivistetty yhteenveto (min–max rivissä)",
    "tui_graph_usage": "Käyttö: g <anturi> [aika]  (esim. g 1, g 1 7d, g sää)",
    "tui_graph_weather_not_available": "Sää ei käytössä",
    "tui_sensor_not_found": "Anturia '{identifier}' ei löytynyt",
    "tui_rename_usage": "Käyttö: n <nro> <nimi>  tai  n <nro> -  (tyhjennä)",
    "tui_rename_alias_cleared": "Alias poistettu: {name}",
    "tui_rename_success": "Nimetty uudelleen: {old} -> {new}",
    "tui_site_name_current": "Paikan nimi: {name}  (tyhjennä: p -)",
    "tui_site_name_usage": "Käyttö: p <nimi>  (esim. p Mökki)",
    "tui_site_name_cleared": "Paikan nimi poistettu",
    "tui_site_name_set": "Paikan nimi asetettu: {name}",
    "tui_weather_cmd_not_supported": "Sään asetus ei tuettu tässä tilassa",
    "tui_weather_cmd_usage": (
        "Käyttö: w <paikka>  tai  w <lat> <lon> [nimi]\n"
        "  Esim: w Helsinki  tai  w 60.17 24.94 Helsinki"
    ),
    "tui_weather_setting": "Asetetaan sää: {name}...",
    "tui_weather_searching": "Haetaan paikkaa: {query}...",
    "tui_weather_set": "Sää asetettu: {name} ({lat}, {lon})",
    "tui_weather_set_error": "Virhe sään asetuksessa: {error}",
    "tui_weather_refreshing": "Päivitetään sää...",
    "tui_weather_refreshed": "Sää päivitetty",
    "tui_weather_refresh_failed": "Sään päivitys epäonnistui",
    "tui_weather_error": "Virhe: {error}",
    "tui_weather_not_available": "Sää ei käytössä",
    "tui_geocode_failed": "Geokoodaus epäonnistui (HTTP {status})",
    "tui_geocode_not_found": "Paikkaa '{query}' ei löytynyt",
    "tui_geocode_error": "Geokoodausvirhe: {error}",
    "tui_unknown_command": "Tuntematon komento: {cmd}",
    "tui_hide_success": "Laite {name} piilotettu",
    "tui_unhide_success": "Laite {name} näytetään",
    "tui_hide_not_found": "Laitetta ei löytynyt: {id}",
    "tui_show_hidden_on": "Piilotetut laitteet näytetään",
    "tui_show_hidden_off": "Piilotetut laitteet piilotettu",
    "tui_hidden_marker": "[H]",

    # ── Remote sites ─────────────────────────────────────────────────
    "remote_offline": "ei yhteyttä",
    "remote_fetched_ago": "haettu {age} sitten",
    "remote_last_seen": "viimeksi nähty {age} sitten",
    "remote_cached": "välimuistissa",
    "remote_peers_status": lambda online, total, **_: f"⇄ {online}/{total}" if total > 0 else "",

    # ── Console ───────────────────────────────────────────────────────
    "console_no_data_yet": "Ei anturidataa vielä...",
    "console_header": "Anturilukemat ({count} anturia)",
    "console_col_sensor": "Anturi",
    "console_col_temp": "Lämpö",
    "console_col_humidity": "Kost.",
    "console_col_battery": "Akku",
    "console_battery_low_note": "! = paristo vähissä",
    "console_col_age": "Ikä",
    "console_press_enter": "Paina Enter näyttääksesi lukemat, Ctrl+C lopettaaksesi",

    # ── Alerts ─────────────────────────────────────────────────────────
    "alert_temp_low": "alaraja",
    "alert_temp_high": "yläraja",
    "alert_triggered": "⚠️ *{name}*: Lämpötila {temp:.1f}°C {direction} rajan {threshold:.1f}°C",
    "alert_recovery": "✅ *{name}*: Lämpötila palautunut normaaliksi ({temp:.1f}°C, raja {threshold:.1f}°C)",
    "alert_direction_below": "alittaa",
    "alert_direction_above": "ylittää",
    "alert_none": "Ei hälytyksiä asetettu",
    "alert_list_header": "🔔 *Hälytykset*\n",
    "alert_list_item": "{order}. *{name}*: {type} {threshold} {status}",
    "alert_status_ok": "✅",
    "alert_status_triggered": "⚠️",
    "alert_status_disabled": "⏸",
    "alert_set_success": "✅ Hälytys asetettu: *{name}* {type} {threshold}",
    "alert_removed": "✅ Hälytys poistettu: *{name}* {type}",
    "alert_disabled": "✅ Hälytys pois käytöstä: *{name}* {type}",
    "alert_not_found": "Hälytystä ei löytynyt: {name} {type}",
    "alert_recovery_on": "✅ Palautumisilmoitus päällä: *{name}* {type}",
    "alert_recovery_off": "✅ Palautumisilmoitus pois: *{name}* {type}",
    # Battery and silence alerts
    "alert_type_batt_low": "paristo",
    "alert_type_silent": "hiljaisuus",
    "alert_battery_low": "🪫 *{name}*: Paristo vähissä ({value}, raja {threshold})",
    "alert_battery_reminder": "🪫 *{name}*: Paristo edelleen vähissä ({value}) — muistutus",
    "alert_battery_recovery": "🔋 *{name}*: Paristo taas kunnossa ({value})",
    "alert_silent": "🔇 *{name}*: Ei vastannut {value} (raja {threshold})",
    "alert_silent_reminder": "🔇 *{name}*: Edelleen hiljaa, {value} viimeisestä lukemasta — muistutus",
    "alert_delayed": "{text}\n🕐 Tapahtui {time}, viesti viivästyi",
    "alert_silent_recovery": "🔊 *{name}*: Laite vastaa taas",
    "alert_auto_marker": "auto",
    "alert_battery_indicator": "🪫",
    "alert_silent_indicator": "🔇",
    "alert_battery_unknown": "Laite ei raportoi paristotietoa: {name}",
    "tg_alert_usage": (
        "Käyttö:\n"
        "`/alert` - näytä hälytykset\n"
        "`/alert <laite> low <arvo>` - aseta lämpötilan alaraja\n"
        "`/alert <laite> high <arvo>` - aseta lämpötilan yläraja\n"
        "`/alert <laite> batt <arvo>` - paristoraja (V tai %)\n"
        "`/alert <laite> silent <tunnit>` - hiljaisuusraja\n"
        "`/alert <laite> low|high|batt|silent off` - poista käytöstä\n"
        "`/alert <laite> recovery on/off` - palautumisilmoitus\n"
        "Paristo- ja hiljaisuusrajat syntyvät automaattisesti asetuksista.\n"
        "Etäanturit: `r1`, `r2` jne."
    ),
    "alert_available_devices": "*Laitteet:*",
    "alert_device_local": "{order}. {name}",
    "alert_device_remote": "{r_id}. ↗ {site} / {name}  (`{mac}`)",
    "tui_cmd_alert": "[a] hälytykset",
    "tui_alert_usage": "Käyttö: a <nro/r1> low|high|batt|silent <arvo>  tai  ... off",
    "tui_alert_cursor_hint": "↑↓ valitse laite  Enter valitse  Esc peruuta  q lopeta",
    "tui_alert_indicator": "⚠",
}
