#!/usr/bin/env python3
"""Switches Cinnamon theme between Mint-Y (light) and Mint-Y-Dark based on
sunrise/sunset for a configurable city. Sits in the system tray."""

import json
import subprocess
import threading
from datetime import datetime, timedelta
from pathlib import Path

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('AppIndicator3', '0.1')
from gi.repository import Gtk, GLib, AppIndicator3  # noqa: E402

import requests  # noqa: E402


CONFIG_DIR = Path.home() / '.config' / 'theme-switcher'
CONFIG_FILE = CONFIG_DIR / 'config.json'
CACHE_FILE = CONFIG_DIR / 'cache.json'
LOG_FILE = CONFIG_DIR / 'theme-switcher.log'

DEFAULT_CITY = 'Ingolstadt, Germany'
USER_AGENT = 'theme-switcher/1.0 (linux-mint cinnamon)'

LIGHT = {'icon': 'Mint-Y',      'cinnamon': 'Mint-Y',      'gtk': 'Mint-Y'}
DARK  = {'icon': 'Mint-Y-Dark', 'cinnamon': 'Mint-Y-Dark', 'gtk': 'Mint-Y-Dark'}


def log(msg: str) -> None:
    line = f'[{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}] {msg}'
    print(line, flush=True)
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open('a') as f:
            f.write(line + '\n')
    except Exception:
        pass


def apply_theme(dark: bool) -> None:
    s = DARK if dark else LIGHT
    subprocess.run(['gsettings', 'set', 'org.cinnamon.desktop.interface', 'icon-theme', s['icon']], check=False)
    subprocess.run(['gsettings', 'set', 'org.cinnamon.theme', 'name', s['cinnamon']], check=False)
    subprocess.run(['gsettings', 'set', 'org.cinnamon.desktop.interface', 'gtk-theme', s['gtk']], check=False)
    log(f'Applied {"DARK" if dark else "LIGHT"} theme')


def load_config() -> dict:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if CONFIG_FILE.exists():
        try:
            return json.loads(CONFIG_FILE.read_text())
        except Exception:
            log('config.json unreadable — recreating')
    cfg = {'city': DEFAULT_CITY}
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2))
    return cfg


def save_config(cfg: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2))


def load_cache() -> dict:
    if CACHE_FILE.exists():
        try:
            return json.loads(CACHE_FILE.read_text())
        except Exception:
            pass
    return {}


def save_cache(cache: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(json.dumps(cache, indent=2))


def geocode(city: str) -> tuple:
    r = requests.get(
        'https://nominatim.openstreetmap.org/search',
        params={'q': city, 'format': 'json', 'limit': 1},
        headers={'User-Agent': USER_AGENT},
        timeout=10,
    )
    r.raise_for_status()
    data = r.json()
    if not data:
        raise ValueError(f'No results for city: {city}')
    return float(data[0]['lat']), float(data[0]['lon'])


def fetch_sun_times(lat: float, lon: float, date) -> tuple:
    r = requests.get(
        'https://api.sunrise-sunset.org/json',
        params={'lat': lat, 'lng': lon, 'date': date.isoformat(), 'formatted': 0},
        timeout=10,
    )
    r.raise_for_status()
    data = r.json()
    if data.get('status') != 'OK':
        raise RuntimeError(f'sunrise-sunset.org status: {data.get("status")}')
    sunrise = datetime.fromisoformat(data['results']['sunrise']).astimezone()
    sunset = datetime.fromisoformat(data['results']['sunset']).astimezone()
    return sunrise, sunset


class ThemeSwitcher:
    def __init__(self):
        self.cfg = load_config()
        self.cache = load_cache()
        self.next_sunrise = None
        self.next_sunset = None
        self.is_dark = False
        self.online = False
        self.next_timeout_id = None

        self.indicator = AppIndicator3.Indicator.new(
            'theme-switcher',
            'weather-clear',
            AppIndicator3.IndicatorCategory.APPLICATION_STATUS,
        )
        self.indicator.set_status(AppIndicator3.IndicatorStatus.ACTIVE)
        self.indicator.set_title('Theme Switcher')

        self.menu = Gtk.Menu()

        self.status_item = Gtk.MenuItem(label='Initializing…')
        self.status_item.set_sensitive(False)
        self.menu.append(self.status_item)

        self.city_item = Gtk.MenuItem(label=f'City: {self.cfg["city"]}')
        self.city_item.set_sensitive(False)
        self.menu.append(self.city_item)

        self.menu.append(Gtk.SeparatorMenuItem())

        self.toggle_item = Gtk.MenuItem(label='Toggle theme')
        self.toggle_item.connect('activate', self.on_toggle)
        self.menu.append(self.toggle_item)

        change_city = Gtk.MenuItem(label='Change city…')
        change_city.connect('activate', self.on_change_city)
        self.menu.append(change_city)

        refresh = Gtk.MenuItem(label='Refresh now')
        refresh.connect('activate', lambda _: self.refresh_async())
        self.menu.append(refresh)

        self.menu.append(Gtk.SeparatorMenuItem())

        quit_item = Gtk.MenuItem(label='Quit')
        quit_item.connect('activate', lambda _: Gtk.main_quit())
        self.menu.append(quit_item)

        self.menu.show_all()
        self.indicator.set_menu(self.menu)

        apply_theme(False)
        self.is_dark = False
        self.update_indicator()

        self.refresh_async()
        GLib.timeout_add_seconds(300, self.periodic_tick)

    def update_indicator(self):
        icon = 'weather-clear-night' if self.is_dark else 'weather-clear'
        self.indicator.set_icon_full(icon, 'Theme Switcher')
        mode = 'DARK' if self.is_dark else 'LIGHT'
        net = 'online' if self.online else 'offline'
        if self.next_sunrise and self.next_sunset:
            sr = self.next_sunrise.strftime('%a %H:%M')
            ss = self.next_sunset.strftime('%a %H:%M')
            self.status_item.set_label(f'{mode} · next sunrise {sr} · next sunset {ss}')
        else:
            self.status_item.set_label(f'{mode} · {net}')
        self.city_item.set_label(f'City: {self.cfg["city"]} ({net})')

    def refresh_async(self):
        threading.Thread(target=self._refresh_worker, daemon=True).start()

    def _refresh_worker(self):
        city = self.cfg['city']
        try:
            coord_key = f'geocode::{city}'
            if coord_key in self.cache:
                lat = self.cache[coord_key]['lat']
                lon = self.cache[coord_key]['lon']
            else:
                lat, lon = geocode(city)
                self.cache[coord_key] = {'lat': lat, 'lon': lon}
                save_cache(self.cache)

            now = datetime.now().astimezone()
            today = now.date()
            sr_today, ss_today = self._sun_times_cached(lat, lon, city, today)

            if now < sr_today:
                next_sr, next_ss = sr_today, ss_today
            elif now < ss_today:
                next_ss = ss_today
                sr_tomo, _ = self._sun_times_cached(lat, lon, city, today + timedelta(days=1))
                next_sr = sr_tomo
            else:
                sr_tomo, ss_tomo = self._sun_times_cached(lat, lon, city, today + timedelta(days=1))
                next_sr, next_ss = sr_tomo, ss_tomo

            self._prune_cache(city)
            save_cache(self.cache)
            GLib.idle_add(self._apply_fetch_result, next_sr, next_ss)
        except Exception as e:
            log(f'Network/fetch error: {e}')
            GLib.idle_add(self._apply_offline)

    def _sun_times_cached(self, lat, lon, city, date):
        key = f'sun::{city}::{date.isoformat()}'
        if key in self.cache:
            c = self.cache[key]
            return datetime.fromisoformat(c['sunrise']), datetime.fromisoformat(c['sunset'])
        sr, ss = fetch_sun_times(lat, lon, date)
        self.cache[key] = {'sunrise': sr.isoformat(), 'sunset': ss.isoformat()}
        return sr, ss

    def _prune_cache(self, city):
        cutoff = (datetime.now().date() - timedelta(days=1)).isoformat()
        for k in list(self.cache.keys()):
            if k.startswith('sun::') and k.rsplit('::', 1)[-1] < cutoff:
                del self.cache[k]

    def _apply_offline(self):
        self.online = False
        if self.next_sunrise is None:
            apply_theme(False)
            self.is_dark = False
        self.update_indicator()
        GLib.timeout_add_seconds(60, self._retry_once)
        return False

    def _retry_once(self):
        if not self.online:
            self.refresh_async()
        return False

    def _apply_fetch_result(self, next_sr, next_ss):
        self.online = True
        self.next_sunrise = next_sr
        self.next_sunset = next_ss
        desired_dark = next_sr < next_ss  # if sunrise comes first, it's night now
        if desired_dark != self.is_dark:
            apply_theme(desired_dark)
            self.is_dark = desired_dark
        self.schedule_next_flip()
        self.update_indicator()
        return False

    def schedule_next_flip(self):
        if self.next_timeout_id is not None:
            GLib.source_remove(self.next_timeout_id)
            self.next_timeout_id = None
        now = datetime.now().astimezone()
        if self.next_sunrise < self.next_sunset:
            target, will_be_dark = self.next_sunrise, False
        else:
            target, will_be_dark = self.next_sunset, True
        secs = max(1, int((target - now).total_seconds()))
        log(f'Next flip in {secs}s → {"DARK" if will_be_dark else "LIGHT"} at {target.isoformat()}')
        self.next_timeout_id = GLib.timeout_add_seconds(secs, self._on_scheduled_flip, will_be_dark)

    def _on_scheduled_flip(self, will_be_dark):
        self.next_timeout_id = None
        apply_theme(will_be_dark)
        self.is_dark = will_be_dark
        self.update_indicator()
        self.refresh_async()
        return False

    def periodic_tick(self):
        if self.next_sunrise and self.next_sunset:
            now = datetime.now().astimezone()
            if now > min(self.next_sunrise, self.next_sunset) + timedelta(minutes=2):
                # we slept through a scheduled flip (suspend/clock skew) — resync
                self.refresh_async()
        else:
            self.refresh_async()
        return True

    def on_toggle(self, _):
        self.is_dark = not self.is_dark
        apply_theme(self.is_dark)
        self.update_indicator()

    def on_change_city(self, _):
        dialog = Gtk.Dialog(title='Change city', transient_for=None, flags=0)
        dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_OK, Gtk.ResponseType.OK,
        )
        dialog.set_default_size(360, 100)
        box = dialog.get_content_area()
        label = Gtk.Label(label='City (e.g. "Ingolstadt, Germany"):')
        label.set_margin_top(8); label.set_margin_bottom(4)
        label.set_margin_start(12); label.set_margin_end(12)
        box.add(label)
        entry = Gtk.Entry()
        entry.set_text(self.cfg['city'])
        entry.set_activates_default(True)
        entry.set_margin_start(12); entry.set_margin_end(12); entry.set_margin_bottom(8)
        box.add(entry)
        ok_btn = dialog.get_widget_for_response(Gtk.ResponseType.OK)
        ok_btn.set_can_default(True)
        ok_btn.grab_default()
        dialog.show_all()
        resp = dialog.run()
        new_city = entry.get_text().strip()
        dialog.destroy()
        if resp == Gtk.ResponseType.OK and new_city and new_city != self.cfg['city']:
            log(f'City changed: {self.cfg["city"]!r} → {new_city!r}')
            self.cfg['city'] = new_city
            save_config(self.cfg)
            self.cache = {}
            save_cache(self.cache)
            self.next_sunrise = None
            self.next_sunset = None
            self.online = False
            self.update_indicator()
            self.refresh_async()


def main():
    log('Theme Switcher starting')
    ThemeSwitcher()
    Gtk.main()


if __name__ == '__main__':
    main()
