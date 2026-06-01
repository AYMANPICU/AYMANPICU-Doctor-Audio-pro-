from Plugins.Plugin import PluginDescriptor
from Plugins.Plugin import PluginDescriptor
from Plugins.Plugin import PluginDescriptor
from Screens.Screen import Screen
from Components.Label import Label
from Components.ActionMap import ActionMap
from Components.Button import Button
from Screens.MessageBox import MessageBox
from Components.MenuList import MenuList
from Tools.BoundFunction import boundFunction
from GlobalActions import globalActionMap

try:
    from keymapparser import readKeymap
except ImportError:
    from Components.ActionMap import loadKeymap as readKeymap

from Components.Sources.StaticText import StaticText
from Components.config import (
    config, ConfigSelectionNumber, getConfigListEntry, ConfigSelection,
    ConfigYesNo, ConfigInteger, ConfigSubsection, ConfigText, configfile, NoSave
)
from Components.ConfigList import ConfigListScreen
from Tools.Directories import resolveFilename, SCOPE_PLUGINS, fileExists
from enigma import (
    eConsoleAppContainer, getDesktop, eListboxPythonMultiContent,
    gFont, RT_HALIGN_LEFT, RT_HALIGN_RIGHT, RT_HALIGN_CENTER, RT_VALIGN_CENTER,
    iPlayableService, eTimer, loadPNG, eSettings, BT_SCALE
)
from Components.MultiContent import MultiContentEntryText, MultiContentEntryPixmapAlphaTest

try:
    from Screens.VirtualKeyBoard import VirtualKeyBoard
except ImportError:
    VirtualKeyBoard = None

import os
import json
import time
import threading
import ctypes
from functools import lru_cache
from collections import OrderedDict
import logging
from logging.handlers import RotatingFileHandler
import base64

try:
    from enigma import addFont as _addFont
    _FA_FONT = resolveFilename(SCOPE_PLUGINS, "Extensions/DoctorAudioPro/fonts/fa-solid-900.ttf")
    if os.path.exists(_FA_FONT): _addFont(_FA_FONT, "FA", 100, 0)
except Exception: pass

PLUGIN_VERSION = '10.0'
MAX_DELAY = 50
MAX_AUDIO_DELAY_MS = 30000
GRID_COLS_CATEGORY = 5
GRID_COLS_CHANNELS = 5

def _grid_dims(cols):
    return (1920 // cols, 258, 4, 0, 0, 0, 0, 0, 0)

class ConnectionStatus:
    DISCONNECTED = 0
    CONNECTING = 1
    CONNECTED = 2
    ERROR = 3
    RESTARTING = 4
    ICONS = {0: "○", 1: "◐", 2: "●", 3: "✕", 4: "↻"}

config.plugins.DoctorAudioPro = ConfigSubsection()
config.plugins.DoctorAudioPro.currentService = ConfigText()
config.plugins.DoctorAudioPro.sync = ConfigSelection(default="alsasink", choices=[("alsasink", _("GStreamer")), ("ffmpeg", _("FFmpeg"))])
config.plugins.DoctorAudioPro.skin = ConfigSelection(default='Grid', choices=[('Grid', _('Grid View'))])
config.plugins.DoctorAudioPro.update = ConfigYesNo(default=True)
config.plugins.DoctorAudioPro.mainmenu = ConfigYesNo(default=False)
config.plugins.DoctorAudioPro.keepaudio = ConfigYesNo(default=False)
config.plugins.DoctorAudioPro.keepAllProviders = ConfigYesNo(default=False)
config.plugins.DoctorAudioPro.volLevel = ConfigSelectionNumber(default=1, stepwidth=1, min=1, max=10, wraparound=True)
config.plugins.DoctorAudioPro.tsDelay = ConfigInteger(default=0, limits=[0, MAX_DELAY])
config.plugins.DoctorAudioPro.audioDelay = ConfigInteger(default=0, limits=[0, MAX_AUDIO_DELAY_MS])
config.plugins.DoctorAudioPro.delay = NoSave(ConfigInteger(default=0, limits=[0, MAX_DELAY]))
config.plugins.DoctorAudioPro.playlist = ConfigSelection(choices=[("1", _("Press OK"))], default="1")
config.plugins.DoctorAudioPro.running = ConfigYesNo(default=False)
config.plugins.DoctorAudioPro.lastidx = ConfigText()
config.plugins.DoctorAudioPro.lastplayed = NoSave(ConfigText())
config.plugins.DoctorAudioPro.rememberTimeshift = ConfigYesNo(default=True)
config.plugins.DoctorAudioPro.timeshiftMode = ConfigSelection(default="ram", choices=[("ram", _("RAM")), ("disk", _("Disk"))])
config.plugins.DoctorAudioPro.autoStartAudio = ConfigYesNo(default=True)
config.plugins.DoctorAudioPro.epgLastUpdate = ConfigInteger(default=0)
config.plugins.DoctorAudioPro.settingsPath = ConfigSelection(default="/etc/enigma2/mixaudio/", choices=[("/etc/enigma2/mixaudio/", "/etc/enigma2/mixaudio/")])
config.plugins.DoctorAudioPro.piconPathSimple = ConfigSelection(default="/usr/lib/enigma2/python/Plugins/Extensions/DoctorAudioPro/picons/", choices=[("/usr/lib/enigma2/python/Plugins/Extensions/DoctorAudioPro/picons/", "Plugin Picons"), ("/usr/share/enigma2/picon/", "System Picon")])
config.plugins.DoctorAudioPro.token = ConfigText(default="", fixed_size=False)
config.plugins.DoctorAudioPro.providerTokens = ConfigText(default="{}", fixed_size=False)

try:
    from .skin import *
except ImportError:
    pass

def safe_set_ram_timeshift(seconds):
    try:
        if hasattr(eSettings, 'setRamTimeshift'):
            eSettings.setRamTimeshift(seconds)
    except Exception: pass

@lru_cache(maxsize=128)
def cached_loadPNG(path):
    if not path or "default.png" in path: return None
    return loadPNG(path) if fileExists(path) else None

mixlib = None
lib_path = os.path.join(os.path.dirname(__file__), "main.so")
if os.path.exists(lib_path):
    try:
        mixlib = ctypes.CDLL(lib_path)
        mixlib.mix_start.argtypes =[ctypes.c_char_p, ctypes.c_char_p, ctypes.c_float, ctypes.c_int]
        mixlib.mix_start.restype = ctypes.c_int
        mixlib.mix_stop.argtypes =[]
        mixlib.mix_status.restype = ctypes.c_int
        mixlib.epg_load.argtypes =[ctypes.c_char_p]
        mixlib.epg_find_current.argtypes =[ctypes.c_char_p]
        mixlib.epg_find_current.restype = ctypes.c_char_p
        mixlib.config_load.argtypes =[ctypes.c_char_p]
        mixlib.token_set.argtypes =[ctypes.c_char_p, ctypes.c_char_p]
        mixlib.token_get.argtypes =[ctypes.c_char_p]
        mixlib.token_get.restype = ctypes.c_char_p
        mixlib.playlist_generate.argtypes =[ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p]
        mixlib.playlist_generate.restype = ctypes.c_int
        mixlib.grid_build.argtypes =[ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        mixlib.grid_build.restype = ctypes.c_char_p
        mixlib.hardware_mute.argtypes =[]
        mixlib.hardware_mute.restype = ctypes.c_int
        mixlib.hardware_unmute.argtypes =[]
        mixlib.hardware_unmute.restype = ctypes.c_int
        mixlib.download_bein_epg.argtypes =[]
        mixlib.download_bein_epg.restype = ctypes.c_int
        mixlib.save_service_settings.argtypes =[ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_int]
        mixlib.save_service_settings.restype = ctypes.c_int
        mixlib.get_service_settings.argtypes =[ctypes.c_char_p]
        mixlib.get_service_settings.restype = ctypes.c_char_p
        mixlib.delete_service_settings.argtypes =[ctypes.c_char_p]
        mixlib.delete_service_settings.restype = ctypes.c_int
        mixlib.hosts_load.argtypes =[ctypes.c_char_p]
        mixlib.hosts_load.restype = None
        mixlib.playlist_update_from_token.argtypes =[ctypes.c_char_p, ctypes.c_char_p]
        mixlib.playlist_update_from_token.restype = ctypes.c_char_p
        mixlib.choices_build.argtypes =[]
        mixlib.choices_build.restype = ctypes.c_char_p
    except Exception: pass

def _load_channels_config():
    channels_path = resolveFilename(SCOPE_PLUGINS, "Extensions/DoctorAudioPro/channels.json")
    if os.path.exists(channels_path):
        try:
            with open(channels_path, 'r', encoding='utf-8') as f: return json.load(f)
        except Exception: pass
    return {}

def get_all_providers():
    cfg = _load_channels_config()
    result =[]
    for key, data in cfg.items():
        result.append((key, data.get("display_name", key.replace("_", " ").title())))
    return result

def get_provider_lists(provider_key):
    cfg = _load_channels_config()
    try:
        lists = cfg[provider_key].get("lists", {})
        list_names = cfg[provider_key].get("list_names", {})
        result =[]
        for list_key in lists:
            result.append((list_key, list_names.get(list_key, list_key.upper())))
        return result
    except Exception: return[]

def _build_provider_choices():
    providers = get_all_providers()
    if providers: return[(key, _(name)) for key, name in providers]
    return[("orange", _("Orange"))]

config.plugins.DoctorAudioPro.provider = ConfigSelection(default=_build_provider_choices()[0][0] if _build_provider_choices() else "", choices=_build_provider_choices())

class ProviderTokenManager:
    @classmethod
    def init_from_enigma2(cls):
        try:
            tokens = json.loads(config.plugins.DoctorAudioPro.providerTokens.value or "{}")
            if mixlib:
                for pk, tk in tokens.items():
                    decoded = base64.b64decode(tk.encode()).decode()
                    mixlib.token_set(pk.encode('utf-8'), decoded.encode('utf-8'))
        except Exception: pass

    @classmethod
    def get(cls, provider_key):
        if mixlib: return mixlib.token_get(provider_key.encode('utf-8')).decode('utf-8')
        return ""

    @classmethod
    def set(cls, provider_key, token):
        if mixlib: mixlib.token_set(provider_key.encode('utf-8'), token.encode('utf-8'))
        try:
            tokens = json.loads(config.plugins.DoctorAudioPro.providerTokens.value or "{}")
            if token: tokens[provider_key] = base64.b64encode(token.encode()).decode()
            else: tokens.pop(provider_key, None)
            config.plugins.DoctorAudioPro.providerTokens.value = json.dumps(tokens)
            config.plugins.DoctorAudioPro.providerTokens.save()
        except Exception: pass

    @classmethod
    def all_tokens(cls):
        try:
            tokens = json.loads(config.plugins.DoctorAudioPro.providerTokens.value or "{}")
            return {pk: base64.b64decode(tk.encode()).decode() for pk, tk in tokens.items() if tk}
        except Exception: return {}

class EPGManager:
    _instance = None
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(EPGManager, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized: return
        self._initialized = True

    def get_epg_path(self):
        return "/etc/enigma2/mixaudio/simple_epg.json"

    def is_cache_valid(self):
        try:
            last_update = config.plugins.DoctorAudioPro.epgLastUpdate.value
            if last_update > 0 and (time.time() - last_update) < 1200:
                return os.path.exists(self.get_epg_path())
        except Exception: pass
        return False

    def load_epg(self):
        if mixlib and os.path.exists(self.get_epg_path()):
            mixlib.epg_load(self.get_epg_path().encode('utf-8'))
            return True
        return False

    def download_epg_sync(self, force=False):
        if not force and self.is_cache_valid(): return "Cached"
        if mixlib and mixlib.download_bein_epg():
            config.plugins.DoctorAudioPro.epgLastUpdate.value = int(time.time())
            config.plugins.DoctorAudioPro.epgLastUpdate.save()
            self.load_epg()
            return "Success"
        return "Error"

    def find_epg(self, channel_name):
        if not mixlib or not channel_name: return None, None
        try:
            res = mixlib.epg_find_current(str(channel_name).encode('utf-8'))
            if res:
                data_str = res.decode('utf-8')
                if data_str and data_str != "{}":
                    return json.loads(data_str), None
        except Exception: pass
        return None, None

    def get_cache_age_str(self):
        try:
            last_update = config.plugins.DoctorAudioPro.epgLastUpdate.value
            if last_update > 0:
                elapsed = int(time.time() - last_update)
                if elapsed < 60: return "{}s ago".format(elapsed)
                elif elapsed < 3600: return "{}m ago".format(elapsed // 60)
                else: return "{}h ago".format(elapsed // 3600)
        except Exception: pass
        return "Unknown"

epg_manager = EPGManager()

class AudioManager:
    def __init__(self):
        self.status = 0
        self.status_callback = None
        self.poll_timer = eTimer()
        self.current_url = None
        try: self.poll_timer.timeout.connect(self._poll_status)
        except Exception: self.poll_timer.callback.append(self._poll_status)

    @staticmethod
    def startup_cleanup():
        if mixlib: mixlib.mix_stop()

    def _poll_status(self):
        if mixlib:
            new_status = mixlib.mix_status()
            if new_status != self.status:
                self.status = new_status
                if self.status_callback:
                    status_map = {0: ConnectionStatus.DISCONNECTED, 1: ConnectionStatus.CONNECTING, 2: ConnectionStatus.CONNECTED}
                    self.status_callback(status_map.get(new_status, ConnectionStatus.DISCONNECTED))
        self.poll_timer.start(1000, True)

    def start(self, url, sink, volume, delay_ms):
        self.current_url = url
        if mixlib and url:
            mixlib.mix_start(str(url).encode('utf-8'), str(sink).encode('utf-8'), float(volume), int(delay_ms))
            if self.status_callback: self.status_callback(ConnectionStatus.CONNECTING)
            self.poll_timer.start(500, True)
            return True
        return False

    def stop(self):
        self.poll_timer.stop()
        self.current_url = None
        self.status = 0
        if mixlib: mixlib.mix_stop()
        if self.status_callback: self.status_callback(ConnectionStatus.DISCONNECTED)

    def stop_process_only(self): self.stop()
    def pause(self): return False
    def resume(self): return False
    def setStatusCallback(self, cb): self.status_callback = cb
    def cleanup(self): self.stop()

gst_manager = AudioManager()

def get_grid_cols(is_category=False):
    return GRID_COLS_CATEGORY if is_category else GRID_COLS_CHANNELS

def build_grid_cards(items, sel_row=0, sel_col=0, show_epg=True, cols=5):
    if not items or not mixlib: return []
    
    items_for_c = [{"name": str(ch[0] or ""), "url": str(ch[1] or "")} for ch in items]
    json_str = json.dumps(items_for_c)
    
    res_ptr = mixlib.grid_build(json_str.encode('utf-8'), int(sel_row), int(sel_col), 1 if show_epg else 0, int(cols))
    if not res_ptr: return[]
    
    try: 
        layout_data = json.loads(res_ptr.decode('utf-8'))
    except Exception: return[]
        
    result =[]
    for row_num, row_cards in enumerate(layout_data):
        row_items = tuple(items[row_num * cols : (row_num + 1) * cols])
        res = [row_items] 
        for card_elements in row_cards:
            for el in card_elements:
                x, y, w, h = el["x"], el["y"], el["w"], el["h"]
                if el["type"] == "pixmap":
                    ptr = cached_loadPNG(el["png"])
                    if ptr:
                        res.append(MultiContentEntryPixmapAlphaTest(pos=(x, y), size=(w, h), png=ptr, flags=BT_SCALE))
                    else:
                        if "fallback_bg" in el:
                            bg = el["fallback_bg"]
                            res.append(MultiContentEntryText(pos=(x, y), size=(w, h), font=2, text="", backcolor=bg, backcolor_sel=bg))
                        else:
                            res.append(MultiContentEntryText(pos=(x, y), size=(w, h), font=3, text=u"\uf8d7", flags=RT_HALIGN_CENTER | RT_VALIGN_CENTER, color=0x5C4033, color_sel=0x5C4033))
                elif el["type"] == "text":
                    txt, fnt, col, sel_col = el["text"], el["font"], el["color"], el["color_sel"]
                    res.append(MultiContentEntryText(pos=(x, y), size=(w, h), font=fnt, text=str(txt), flags=RT_HALIGN_CENTER | RT_VALIGN_CENTER, color=col, color_sel=sel_col))
        result.append(res)
    return result

def sanitize_url(url):
    if not url: return None
    url = str(url).strip().replace(' ', '%20')
    return url if url.startswith(('http://', 'https://')) else None

def getPlaylist():
    if fileExists('/etc/enigma2/mixaudio.json'):
        try:
            with open('/etc/enigma2/mixaudio.json', 'r', encoding='utf-8') as f: return json.loads(f.read())
        except Exception: pass
    return None

def savePlaylist(data):
    try:
        with open('/etc/enigma2/mixaudio.json', 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        return True
    except Exception: return False

def get_provider_playlist_path(provider_key, list_key):
    return '/etc/enigma2/mixaudio_{}_{}.json'.format(provider_key.lower(), list_key.lower())

def load_provider_playlist(provider_key, list_key):
    path = get_provider_playlist_path(provider_key, list_key)
    if fileExists(path):
        try:
            with open(path, 'r', encoding='utf-8') as f: return json.load(f)
        except Exception: pass
    return None

def updatePlaylistFromToken(token, provider_key):
    if not token or len(token) < 2: return False, _("Token is too short")
    ProviderTokenManager.set(provider_key, token)
    if mixlib:
        res_ptr = mixlib.playlist_update_from_token(provider_key.encode('utf-8'), token.encode('utf-8'))
        if res_ptr:
            created = res_ptr.decode('utf-8')
            if created: return True, "Created: " + created
    return False, "Failed"

class AudioMuteManager:
    def __init__(self, session):
        self.session = session
        self.last_service = None
        self.is_muted = False
        self.restoreTimer = eTimer()
        try: self.restoreTimer.timeout.connect(self.restoreService)
        except AttributeError: self.restoreTimer.callback.append(self.restoreService)

    def mute(self):
        if self.is_muted or config.plugins.DoctorAudioPro.keepaudio.value: return False
        self.last_service = self.session.nav.getCurrentlyPlayingServiceReference()
        self.session.nav.stopService()
        if mixlib and mixlib.hardware_mute():
            self.is_muted = True
        if self.last_service: self.session.nav.playService(self.last_service)
        return self.is_muted

    def unmute(self):
        if not self.is_muted: return
        if mixlib: mixlib.hardware_unmute()
        self.restart_service_delayed()
        self.is_muted = False

    def restart_service_delayed(self):
        self.last_service = self.session.nav.getCurrentlyPlayingServiceReference()
        self.session.nav.stopService()
        self.restoreTimer.start(100, True)

    def restoreService(self):
        if self.last_service: self.session.nav.playService(self.last_service)


class DoctorAudioProSetup(Screen, ConfigListScreen):
    def __init__(self, session):
        Screen.__init__(self, session)
        self.currentSkin = config.plugins.DoctorAudioPro.skin.value
        self.old_provider = config.plugins.DoctorAudioPro.provider.value
        self.old_timeshiftMode = config.plugins.DoctorAudioPro.timeshiftMode.value
        self._current_editing_provider = config.plugins.DoctorAudioPro.provider.value
        self._pending_tokens = {}
        saved_token = ProviderTokenManager.get(self._current_editing_provider)
        config.plugins.DoctorAudioPro.token.value = saved_token
        self.old_token = saved_token
        try: self.skin = SKIN_IPAudioSetup_ICONE
        except Exception: pass
        self.list =[]
        ConfigListScreen.__init__(self, self.list, session=session)
        self["actions"] = ActionMap(["SetupActions", "ColorActions"], {"cancel": self.keyCancel, "save": self.apply, "ok": self.keyOK}, -2)
        self["green_key"] = StaticText(_("Save"))
        self["red_key"] = StaticText(_("Cancel"))
        self["blue_key"] = StaticText(_(""))
        self.createSetup()

    def createSetup(self):
        self.list =[
            getConfigListEntry(_("Playlist Token (Press OK)"), config.plugins.DoctorAudioPro.token),
            getConfigListEntry(_("Provider"), config.plugins.DoctorAudioPro.provider),
            getConfigListEntry(_("Keep All Providers"), config.plugins.DoctorAudioPro.keepAllProviders),
            getConfigListEntry(_("Audio Output"), config.plugins.DoctorAudioPro.sync),
            getConfigListEntry(_("Volume Boost (1-10)"), config.plugins.DoctorAudioPro.volLevel),
            getConfigListEntry(_("Mix Audio (Keep TV Sound)"), config.plugins.DoctorAudioPro.keepaudio),
            getConfigListEntry(_("Remember Timeshift"), config.plugins.DoctorAudioPro.rememberTimeshift),
            getConfigListEntry(_("Timeshift Mode"), config.plugins.DoctorAudioPro.timeshiftMode),
            getConfigListEntry(_("Auto Start Audio"), config.plugins.DoctorAudioPro.autoStartAudio),
            getConfigListEntry(_("Show in Main Menu"), config.plugins.DoctorAudioPro.mainmenu),
        ]
        self["config"].list = self.list
        self["config"].setList(self.list)
        config.plugins.DoctorAudioPro.provider.addNotifier(self._onProviderChanged, immediate_feedback=False)

    def _onProviderChanged(self, configElement):
        self._pending_tokens[self._current_editing_provider] = config.plugins.DoctorAudioPro.token.value
        new_provider = configElement.value
        self._current_editing_provider = new_provider
        token = self._pending_tokens.get(new_provider, ProviderTokenManager.get(new_provider))
        config.plugins.DoctorAudioPro.token.value = token
        try: self["config"].invalidate(self.list[0])
        except Exception: pass

    def _removeNotifier(self):
        try: config.plugins.DoctorAudioPro.provider.removeNotifier(self._onProviderChanged)
        except Exception: pass

    def keyOK(self):
        current = self["config"].getCurrent()
        if current and current[1] == config.plugins.DoctorAudioPro.token: self.openVirtualKeyboard()
        else: ConfigListScreen.keyOK(self)

    def openVirtualKeyboard(self):
        if VirtualKeyBoard is not None:
            self.session.openWithCallback(self.virtualKeyboardCallback, VirtualKeyBoard, title=_("Enter Playlist Token"), text=config.plugins.DoctorAudioPro.token.value)

    def virtualKeyboardCallback(self, text):
        if text is not None:
            config.plugins.DoctorAudioPro.token.value = text
            self["config"].invalidateCurrent()

    def apply(self):
        self._removeNotifier()
        provider_key = config.plugins.DoctorAudioPro.provider.value
        keep_all = config.plugins.DoctorAudioPro.keepAllProviders.value
        self._pending_tokens[self._current_editing_provider] = config.plugins.DoctorAudioPro.token.value
        new_token = self._pending_tokens.get(provider_key, "")
        
        token_changed = (self.old_token != new_token or self.old_provider != provider_key)
        
        for pk, pt in self._pending_tokens.items(): ProviderTokenManager.set(pk, pt)
        for x in self["config"].list: x[1].save()
        configfile.save()
        
        created_all =[]
        failed_all =[]
        
        if token_changed:
            providers_to_check = {provider_key: new_token}
            if keep_all:
                for pk, pt in ProviderTokenManager.all_tokens().items():
                    if pk != provider_key and pt: providers_to_check[pk] = pt

            for pk, pt in providers_to_check.items():
                if not pt: continue
                success, message = updatePlaylistFromToken(pt, pk)
                if success: created_all.append(message)
                else: failed_all.append("{}: {}".format(pk, message))

            if not keep_all:
                import glob
                for f in glob.glob('/etc/enigma2/mixaudio_*.json'):
                    fname = os.path.basename(f)
                    if not fname.startswith('mixaudio_{}_'.format(provider_key)):
                        try: os.remove(f)
                        except Exception: pass

            if created_all:
                self.session.open(MessageBox, _("Playlists Created!\n{}").format("\n".join(created_all)), MessageBox.TYPE_INFO, timeout=3)
                self.old_token = new_token
                self.old_provider = provider_key
            elif failed_all:
                self.session.open(MessageBox, _("Failed to create playlists:\n{}").format("\n".join(failed_all)), MessageBox.TYPE_ERROR, timeout=4)

        skin_changed = self.currentSkin != config.plugins.DoctorAudioPro.skin.value
        if self.old_timeshiftMode != config.plugins.DoctorAudioPro.timeshiftMode.value:
            safe_set_ram_timeshift(30 if config.plugins.DoctorAudioPro.timeshiftMode.value == "ram" else 0)
        self.close(skin_changed)

    def keyCancel(self):
        self._removeNotifier()
        self._pending_tokens.clear()
        for x in self["config"].list: x[1].cancel()
        self.close()

class TimeshiftCounter(Screen):
    def __init__(self, session, duration, start_index=0):
        Screen.__init__(self, session)
        try: self.skin = SKIN_TimeshiftCounter
        except Exception: pass
        self.start_index = start_index
        self.current = start_index
        self.max_count = start_index + duration
        self['counter'] = Label(str(self.current + 1))
        self.timer = eTimer()
        try: self.timer.timeout.connect(self.updateCounter)
        except Exception: self.timer.callback.append(self.updateCounter)
        self.timer.start(1000, False)

    def updateCounter(self):
        self.current += 1
        if self.current >= self.max_count: self.timer.stop(); self.close()
        else: self['counter'].setText(str(self.current + 1))


class DoctorAudioProScreen(Screen):
    def __init__(self, session):
        Screen.__init__(self, session)
        self.session = session
        
        self.is_grid_mode = True
        self.grid_state = 'categories'
        self.grid_row   = 0
        self.grid_col   = 0
        self.grid_category_items =[]
        self._cat_row = 0
        self._cat_col = 0
        self._chan_row = 0
        self._chan_col = 0
        
        try: self.skin = SKIN_IPAudioScreen_GRID
        except Exception: pass

        self.choices =[]
        self.hosts = {}
        self.radioList =[]
        self.plIndex = 0
        self.audioPaused = False
        self.url = ""
        self.current_channel = ""
        self.current_ref_string = ""
        self.connection_status = ConnectionStatus.DISCONNECTED
        self.epg_thread = None

        row_h = _grid_dims(GRID_COLS_CHANNELS)[1]
        self["list"] = MenuList([], enableWrapAround=True, content=eListboxPythonMultiContent)
        for i, s in enumerate([22, 22, 10, 68, 26, 26, 15, 18]):
            font_type = 'FA' if i == 3 else ('Bold' if i in [0,4,6,7] else 'Regular')
            self["list"].l.setFont(i, gFont(font_type, s))
        self["list"].l.setItemHeight(row_h)

        self['server'] = Label(_("Loading..."))
        self['event_name'] = Label(_("Please wait..."))
        self['sync'] = Label()
        self['connection'] = Label(ConnectionStatus.ICONS[ConnectionStatus.DISCONNECTED])

        self["key_green"] = Button(_("Reset"))
        self["key_yellow"] = Button(_("Delay -"))
        self["key_blue"] = Button(_("Delay +"))
        self["key_red"] = Button(_("Forget"))

        self["IPAudioAction"] = ActionMap(["IPAudioActions"], {
            "ok": self.ok, "ok_long": boundFunction(self.ok, long=True), "cancel": boundFunction(self.exit, True),
            "menu": self.openConfig, "info": self.openPlaylistEditor, "green": self.resetAudio, "red": self.deleteChannelSettings,
            "right": self.right, "left": self.left, "pause": self.pause, "pauseAudio": self.pauseAudioProcess,
            "delayUP": self.delayUP, "delayDown": self.delayDown, "up": self.moveUp, "down": self.moveDown,
            "yellow": self.audioDelayDown, "blue": self.audioDelayUp, "0": self.forceReloadEPG
        }, -1)

        self.audioMute = AudioMuteManager(session)
        self.timeShiftTimer = eTimer()
        self.epgAutoTimer = eTimer()
        self.refreshTimer = eTimer()

        try:
            self.timeShiftTimer.timeout.connect(self.unpauseService)
            self.epgAutoTimer.timeout.connect(self.auto_refresh_epg)
            self.refreshTimer.timeout.connect(self.doRefreshList)
        except Exception:
            self.timeShiftTimer.callback.append(self.unpauseService)
            self.epgAutoTimer.callback.append(self.auto_refresh_epg)
            self.refreshTimer.callback.append(self.doRefreshList)

        gst_manager.setStatusCallback(self.onConnectionStatusChange)
        self.lastservice = None
        self.updateLastService()
        self.onLayoutFinish.append(self.onLayoutFinished)
        self.onClose.append(self.onScreenClose)

    def updateLastService(self):
        self.lastservice = self.session.nav.getCurrentlyPlayingServiceReference()
        self.current_ref_string = self.lastservice.toString() if self.lastservice else "None"

    def onLayoutFinished(self):
        self.setTitle("DoctorAudioPro v{}".format(PLUGIN_VERSION))
        self['server'].setText("DoctorAudioPro")
        self['event_name'].setText(_("Ready"))
        
        chan_path = resolveFilename(SCOPE_PLUGINS, "Extensions/DoctorAudioPro/channels.json")
        if mixlib and os.path.exists(chan_path): mixlib.config_load(chan_path.encode('utf-8'))
        
        hosts_path = resolveFilename(SCOPE_PLUGINS, "Extensions/DoctorAudioPro/hosts.json")
        if mixlib and os.path.exists(hosts_path): mixlib.hosts_load(hosts_path.encode('utf-8'))
        
        ProviderTokenManager.init_from_enigma2()
        epg_manager.load_epg()

        self.loadHosts()
        self.buildChoices()

        if config.plugins.DoctorAudioPro.running.value:
            self.url = config.plugins.DoctorAudioPro.lastplayed.value
        self.fetchEPG(silent=True)
        self.epgAutoTimer.start(1800000, True)
        self.loadServiceSettings()
        self._restore_position()

    def _save_position_state(self, gs_override=None):
        try:
            chan_idx = self._chan_row * GRID_COLS_CHANNELS + self._chan_col
            cat_idx = self._cat_row * GRID_COLS_CATEGORY + self._cat_col
            state = {'pi': self.plIndex, 'ci': chan_idx, 'cat_i': cat_idx, 'open_state': gs_override if gs_override else self.grid_state}
            config.plugins.DoctorAudioPro.lastidx.value = json.dumps(state)
            config.plugins.DoctorAudioPro.lastidx.save()
        except Exception: pass

    def _restore_position(self):
        try:
            raw = config.plugins.DoctorAudioPro.lastidx.value
            if raw:
                state = json.loads(raw)
                saved_pi, saved_ci, saved_cat_i = state.get('pi', 0), state.get('ci', 0), state.get('cat_i', 0)
                open_state = state.get('open_state', 'categories')
                self._cat_row, self._cat_col = saved_cat_i // GRID_COLS_CATEGORY, saved_cat_i % GRID_COLS_CATEGORY

                if 0 <= saved_pi < len(self.choices):
                    self.plIndex = saved_pi
                    self._chan_row, self._chan_col = saved_ci // GRID_COLS_CHANNELS, saved_ci % GRID_COLS_CHANNELS
                    if open_state == 'channels':
                        self._load_playlist_for_choice(self.choices[self.plIndex])
                        if self.radioList:
                            max_ci = max(0, len(self.radioList) - 1)
                            if saved_ci > max_ci:
                                saved_ci = max_ci
                                self._chan_row, self._chan_col = saved_ci // GRID_COLS_CHANNELS, saved_ci % GRID_COLS_CHANNELS
                            self.grid_row, self.grid_col = self._chan_row, self._chan_col
                            self["list"].moveToIndex(self.grid_row)
                            self._rebuild_grid_list()
                            self.updateUI()
                            return
        except Exception: pass
        self._show_category_grid(row=self._cat_row, col=self._cat_col)
        self["list"].moveToIndex(self._cat_row)

    def fetchEPG(self, silent=False, force=False):
        if not force and epg_manager.is_cache_valid(): self.processEPGResult("Cached", silent); return
        if self.epg_thread and self.epg_thread.is_alive(): return
        self['server'].setText("Downloading EPG...")
        self.epg_thread = threading.Thread(target=self._worker_download_epg, args=(force,))
        self.epg_thread.daemon = True
        self.epg_thread.start()
        self.epg_poll_timer = eTimer()
        try: self.epg_poll_timer.timeout.connect(lambda: self._check_epg_thread(silent))
        except Exception: self.epg_poll_timer.callback.append(lambda: self._check_epg_thread(silent))
        self.epg_poll_timer.start(200, False)

    def _worker_download_epg(self, force):
        try: self._epg_download_result = epg_manager.download_epg_sync(force=force)
        except Exception: self._epg_download_result = "Error"

    def _check_epg_thread(self, silent):
        if self.epg_thread and self.epg_thread.is_alive(): return
        self.epg_poll_timer.stop()
        self.processEPGResult(getattr(self, "_epg_download_result", "Error"), silent)

    def processEPGResult(self, res, silent):
        if res in ["Success", "Cached"]:
            if not silent: self.session.open(MessageBox, "EPG Updated", MessageBox.TYPE_INFO, timeout=2)
            self.refreshTimer.start(100, True)
        elif "UsingOldCache" in str(res): self.refreshTimer.start(100, True)
        elif not silent: self.session.open(MessageBox, "EPG Update Failed", MessageBox.TYPE_ERROR, timeout=3)

    def forceReloadEPG(self): self.fetchEPG(silent=False, force=True)
    def auto_refresh_epg(self): 
        self.fetchEPG(silent=True, force=True)
        self.epgAutoTimer.start(1800000, True)

    def doRefreshList(self):
        self.refreshTimer.stop()
        if self.radioList or self.grid_state == 'categories':
            self._rebuild_grid_list()
            self.updateUI()

    def onScreenClose(self):
        self.timeShiftTimer.stop()
        self.refreshTimer.stop()
        self.epgAutoTimer.stop()
        gst_manager.setStatusCallback(None)

    def loadHosts(self):
        hosts_path = resolveFilename(SCOPE_PLUGINS, "Extensions/DoctorAudioPro/hosts.json")
        if fileExists(hosts_path):
            try:
                with open(hosts_path, 'r', encoding='utf-8') as f: self.hosts = json.loads(f.read(), object_pairs_hook=OrderedDict)
            except Exception: self.hosts = {}
        else: self.hosts = {}

    def buildChoices(self):
        if mixlib:
            res_ptr = mixlib.choices_build()
            if res_ptr:
                try:
                    self.choices = json.loads(res_ptr.decode('utf-8'))
                    return
                except Exception: pass
        self.choices = ['custom::custom']

    def _get_current_list_label(self):
        if not self.choices or self.plIndex >= len(self.choices): return "N/A"
        current = self.choices[self.plIndex]
        if '::' not in current: return current
        prefix, key = current.split('::', 1)
        if prefix == 'custom': return _("Playlist")
        if prefix == 'host': return key
        cfg = _load_channels_config()
        return "{} {}".format(cfg.get(prefix, {}).get("display_name", prefix), cfg.get(prefix, {}).get("list_names", {}).get(key, key.upper()))

    def updateSyncLabel(self):
        player_name = "GStreamer" if config.plugins.DoctorAudioPro.sync.value == "alsasink" else "FFmpeg"
        epg_status = "EPG: {}".format(epg_manager.get_cache_age_str()) if config.plugins.DoctorAudioPro.epgLastUpdate.value > 0 else "EPG: --"
        self['sync'].setText('{} {} | Vid: {}s | Aud: {}ms | {} | {}'.format(ConnectionStatus.ICONS.get(self.connection_status, "?"), self._get_current_list_label(), config.plugins.DoctorAudioPro.tsDelay.value, config.plugins.DoctorAudioPro.audioDelay.value, player_name, epg_status))

    def loadServiceSettings(self):
        if not config.plugins.DoctorAudioPro.rememberTimeshift.value: return
        ts_val, ad_val = 0, 0
        if mixlib and self.current_ref_string and self.current_ref_string != "None":
            res = mixlib.get_service_settings(self.current_ref_string.encode('utf-8'))
            if res:
                try:
                    data = json.loads(res.decode('utf-8'))
                    if data:
                        ts_val = int(data.get("timeshift", 0))
                        ad_val = int(data.get("audioDelay", 0))
                except Exception: pass
        config.plugins.DoctorAudioPro.tsDelay.value = ts_val
        config.plugins.DoctorAudioPro.audioDelay.value = ad_val
        self.updateSyncLabel()

    def saveServiceSettings(self, url=None, channel_name=None):
        if not config.plugins.DoctorAudioPro.autoStartAudio.value or not self.current_ref_string or self.current_ref_string == "None": return
        if mixlib:
            mixlib.save_service_settings(
                self.current_ref_string.encode('utf-8'),
                (url or "").encode('utf-8'),
                (channel_name or "Unknown").encode('utf-8'),
                int(config.plugins.DoctorAudioPro.tsDelay.value),
                int(config.plugins.DoctorAudioPro.audioDelay.value)
            )

    def deleteChannelSettings(self):
        if not self.current_ref_string or self.current_ref_string == "None": return
        if mixlib and mixlib.delete_service_settings(self.current_ref_string.encode('utf-8')):
            self.session.open(MessageBox, _("Settings removed."), MessageBox.TYPE_INFO, timeout=3)

    def ok(self, long=False):
        self.updateLastService()
        if long:
            if self.lastservice: self.startAudio()
            return
            
        cols = GRID_COLS_CATEGORY if self.grid_state == 'categories' else GRID_COLS_CHANNELS
        items = self.grid_category_items if self.grid_state == 'categories' else self.radioList
        idx = self.grid_row * cols + self.grid_col
        if idx >= len(items): return
        
        if self.grid_state == 'categories':
            _label, choice_key = items[idx]
            new_plIndex = self.choices.index(choice_key) if choice_key in self.choices else 0
            self._cat_row, self._cat_col = self.grid_row, self.grid_col
            if self.plIndex != new_plIndex: self._chan_row, self._chan_col = 0, 0
            self.plIndex = new_plIndex
            self._load_playlist_for_choice(choice_key)
            self["list"].moveToIndex(self._chan_row)
            return
        else:
            channel_name, raw_url = items[idx]
            self.url = sanitize_url(raw_url)
            if not self.url: return
            self.current_channel = channel_name
            config.plugins.DoctorAudioPro.lastplayed.value = self.url
            self.saveServiceSettings(url=self.url, channel_name=channel_name)
            self.startAudio()
            return

    def startAudio(self):
        if not self.url: return
        if not config.plugins.DoctorAudioPro.keepaudio.value: self.audioMute.mute()
        if gst_manager.start(self.url, config.plugins.DoctorAudioPro.sync.value, config.plugins.DoctorAudioPro.volLevel.value, config.plugins.DoctorAudioPro.audioDelay.value):
            config.plugins.DoctorAudioPro.running.value = True
            config.plugins.DoctorAudioPro.running.save()
            if config.plugins.DoctorAudioPro.rememberTimeshift.value: self.applyTimeshift()

    def getTimeshift(self):
        service = self.session.nav.getCurrentService()
        return service and service.timeshift()

    def applyTimeshift(self):
        if not config.plugins.DoctorAudioPro.running.value: return
        if self.timeShiftTimer.isActive(): return
        ts = self.getTimeshift()
        if ts is None: return
        if not ts.isTimeshiftEnabled() and config.plugins.DoctorAudioPro.delay.value > 0:
            config.plugins.DoctorAudioPro.delay.value = 0
        target  = int(config.plugins.DoctorAudioPro.tsDelay.value or 0)
        current = int(config.plugins.DoctorAudioPro.delay.value or 0)
        if target == current: return
        if target <= 0:
            try:
                if ts.isTimeshiftEnabled(): ts.stopTimeshift()
            except Exception: pass
            safe_set_ram_timeshift(0)
            config.plugins.DoctorAudioPro.delay.value = 0
            return
        if not ts.isTimeshiftEnabled():
            try:
                safe_set_ram_timeshift(30 if config.plugins.DoctorAudioPro.timeshiftMode.value == "ram" else 0)
                ts.startTimeshift(); ts.activateTimeshift()
            except Exception: return
            self.timeShiftTimer.start(target * 1000, True)
            self.session.open(TimeshiftCounter, duration=target)
            config.plugins.DoctorAudioPro.delay.value = target
            return
        if current < target:
            diff = target - current
            service = self.session.nav.getCurrentService()
            pauseable = service and service.pause()
            if pauseable:
                pauseable.pause()
                self.timeShiftTimer.start(diff * 1000, True)
                self.session.open(TimeshiftCounter, duration=diff, start_index=current)
            config.plugins.DoctorAudioPro.delay.value = target
            return
        if current > target:
            try: ts.stopTimeshift()
            except Exception: pass
            try:
                safe_set_ram_timeshift(30 if config.plugins.DoctorAudioPro.timeshiftMode.value == "ram" else 0)
                ts.startTimeshift(); ts.activateTimeshift()
            except Exception: return
            service = self.session.nav.getCurrentService()
            pauseable = service and service.pause()
            if pauseable:
                pauseable.pause()
                self.timeShiftTimer.start(target * 1000, True)
                self.session.open(TimeshiftCounter, duration=target)
            config.plugins.DoctorAudioPro.delay.value = target

    def pause(self): self.applyTimeshift()

    def unpauseService(self):
        self.timeShiftTimer.stop()
        try:
            service = self.session.nav.getCurrentService()
            pauseable = service and service.pause()
            if pauseable: pauseable.unpause()
        except Exception: pass

    def pauseAudioProcess(self): pass

    def resetAudio(self):
        if self.audioMute.is_muted or os.path.exists('/dev/dvb/adapter0/audio10'):
            if DoctorAudioProHandler.instance: DoctorAudioProHandler.instance.block_autostart = True
        gst_manager.stop()
        self.audioMute.unmute()
        config.plugins.DoctorAudioPro.running.value = False
        config.plugins.DoctorAudioPro.running.save()
        self.audioPaused = False
        self.updateSyncLabel()

    def delayUP(self):
        if config.plugins.DoctorAudioPro.tsDelay.value < MAX_DELAY:
            config.plugins.DoctorAudioPro.tsDelay.value += 1; config.plugins.DoctorAudioPro.tsDelay.save(); self.updateSyncLabel(); self.saveServiceSettings()

    def delayDown(self):
        if config.plugins.DoctorAudioPro.tsDelay.value > 0:
            config.plugins.DoctorAudioPro.tsDelay.value -= 1; config.plugins.DoctorAudioPro.tsDelay.save(); self.updateSyncLabel(); self.saveServiceSettings()

    def audioDelayUp(self):
        val = config.plugins.DoctorAudioPro.audioDelay.value + 500
        if val <= MAX_AUDIO_DELAY_MS:
            config.plugins.DoctorAudioPro.audioDelay.value = val; config.plugins.DoctorAudioPro.audioDelay.save(); self.updateSyncLabel(); self.saveServiceSettings()
            if config.plugins.DoctorAudioPro.running.value and self.url: gst_manager.start(self.url, config.plugins.DoctorAudioPro.sync.value, config.plugins.DoctorAudioPro.volLevel.value, val)

    def audioDelayDown(self):
        val = config.plugins.DoctorAudioPro.audioDelay.value - 500
        if val >= 0:
            config.plugins.DoctorAudioPro.audioDelay.value = val; config.plugins.DoctorAudioPro.audioDelay.save(); self.updateSyncLabel(); self.saveServiceSettings()
            if config.plugins.DoctorAudioPro.running.value and self.url: gst_manager.start(self.url, config.plugins.DoctorAudioPro.sync.value, config.plugins.DoctorAudioPro.volLevel.value, val)

    def moveUp(self): self._grid_move(-1, 0)
    def moveDown(self): self._grid_move(1, 0)
    def right(self): self._grid_move(0, 1)
    def left(self): self._grid_move(0, -1)

    def _build_category_items(self):
        items =[]; cfg = _load_channels_config()
        for choice in self.choices:
            if '::' not in choice: label = choice
            else:
                prefix, key = choice.split('::', 1)
                if prefix == 'custom': label = _("Playlist")
                elif prefix == 'host': label = key
                else: label = "{} {}".format(cfg.get(prefix, {}).get("display_name", prefix), cfg.get(prefix, {}).get("list_names", {}).get(key, key.upper()))
            items.append((label, choice))
        return items

    def _show_category_grid(self, row=None, col=None):
        if row is None: row = self._cat_row
        if col is None: col = self._cat_col
        self.grid_state = 'categories'
        self.grid_row, self.grid_col = row, col
        self._cat_row, self._cat_col = row, col
        self.grid_category_items = self._build_category_items()
        self['server'].setText("DoctorAudioPro"); self['event_name'].setText(_("Select a playlist"))
        self["list"].l.setItemHeight(_grid_dims(GRID_COLS_CATEGORY)[1])
        self["list"].l.setList(build_grid_cards(self.grid_category_items, sel_row=row, sel_col=col, show_epg=False, cols=GRID_COLS_CATEGORY))
        self["list"].show()

    def _show_channel_grid(self, items, row=None, col=None):
        if row is None: row = self._chan_row
        if col is None: col = self._chan_col
        if items:
            max_idx = len(items) - 1
            if row * GRID_COLS_CHANNELS + col > max_idx:
                row, col = max_idx // GRID_COLS_CHANNELS, max_idx % GRID_COLS_CHANNELS

        self.grid_state = 'channels'
        self.grid_row, self.grid_col = row, col
        self._chan_row, self._chan_col = row, col
        self.radioList = items
        self["list"].l.setItemHeight(_grid_dims(GRID_COLS_CHANNELS)[1])
        self["list"].l.setList(build_grid_cards(items, sel_row=row, sel_col=col, show_epg=True, cols=GRID_COLS_CHANNELS))
        self["list"].show()
        self.updateUI()

    def _rebuild_grid_list(self):
        if self.grid_state == 'categories': self["list"].l.setList(build_grid_cards(self.grid_category_items, sel_row=self.grid_row, sel_col=self.grid_col, show_epg=False, cols=GRID_COLS_CATEGORY))
        else: self["list"].l.setList(build_grid_cards(self.radioList, sel_row=self.grid_row, sel_col=self.grid_col, show_epg=True, cols=GRID_COLS_CHANNELS))

    def _grid_move(self, drow, dcol):
        is_cat = (self.grid_state == 'categories')
        cols = GRID_COLS_CATEGORY if is_cat else GRID_COLS_CHANNELS
        items = self.grid_category_items if is_cat else self.radioList
        total = len(items)
        if not total: return
        total_rows = (total + cols - 1) // cols
        new_row = self.grid_row + drow; new_col = self.grid_col + dcol
        if new_col < 0: new_col = 0
        elif new_col >= cols: new_col = cols - 1
        if new_row < 0: new_row = 0
        elif new_row >= total_rows: new_row = total_rows - 1
        last_in_row = min(cols, total - new_row * cols) - 1
        if new_col > last_in_row: new_col = last_in_row
        if new_row != self.grid_row or new_col != self.grid_col:
            self.grid_row, self.grid_col = new_row, new_col
            if is_cat: self._cat_row, self._cat_col = new_row, new_col
            else: self._chan_row, self._chan_col = new_row, new_col
            self["list"].moveToIndex(self.grid_row); self._rebuild_grid_list(); self.updateUI()

    def _load_playlist_for_choice(self, choice_key):
        if '::' not in choice_key: self.loadCustomPlaylist(); return
        prefix, key = choice_key.split('::', 1)
        if prefix == 'custom': self.loadCustomPlaylist()
        elif prefix == 'host': self.loadHostPlaylist(key if key != 'Free' else 'Serie A', key)
        else: self.loadProviderPlaylist(prefix, key)

    def loadProviderPlaylist(self, provider_key, list_key):
        playlist = load_provider_playlist(provider_key, list_key)
        items =[(str(ch.get('channel', '')), str(ch.get('url', ''))) for ch in playlist.get('playlist', []) if ch.get('channel')] if playlist else[]
        if items: self.radioList = items; self._show_channel_grid(items)
        else: self["list"].hide(); self['event_name'].setText(_('Playlist is empty'))

    def loadCustomPlaylist(self):
        playlist = getPlaylist()
        items =[(str(ch.get('channel', '')), str(ch.get('url', ''))) for ch in playlist.get('playlist', []) if ch.get('channel')] if playlist else[]
        if items: self.radioList = items; self._show_channel_grid(items)
        else: self["list"].hide(); self['event_name'].setText(_('Playlist is empty'))

    def loadHostPlaylist(self, real_key, display_name):
        items =[]
        if self.hosts.get(real_key) and 'cmds' in self.hosts[real_key]:
            for cmd in self.hosts[real_key].get('cmds',[]):
                parts = cmd.split('|')
                if len(parts) >= 2: items.append((parts[0], parts[1]))
        if items: self.radioList = items; self._show_channel_grid(items)

    def updateUI(self):
        if self.grid_state == 'categories':
            self['server'].setText("DoctorAudioPro"); self['event_name'].setText(_("Select a playlist")); self.updateSyncLabel(); return
        if not self.radioList: return
        idx = (self.grid_row * get_grid_cols() + self.grid_col)
        if 0 <= idx < len(self.radioList):
            channel_name = self.radioList[idx][0]
            self['server'].setText(channel_name)
            current_event, next_event = epg_manager.find_epg(channel_name)
            if current_event:
                is_live = current_event.get("is_live", False)
                raw_title = current_event.get("title", "").lower()
                status_prefix = "Replay" if any(x in raw_title for x in["replay", "repeat"]) else ("LIVE" if is_live or any(x in raw_title for x in["live", "direct"]) else "Now")
                self['event_name'].setText("{} {} : {}".format(status_prefix, current_event.get("start_time", ""), current_event.get("title", "")))
            else: self['event_name'].setText(_("Live Stream"))
        self.updateSyncLabel()

    def onConnectionStatusChange(self, status):
        self.connection_status = status
        try: self['connection'].setText(ConnectionStatus.ICONS.get(status, "?"))
        except Exception: pass

    def openConfig(self): self.session.openWithCallback(self.configCallback, DoctorAudioProSetup)
    def openPlaylistEditor(self): self.session.openWithCallback(self.configCallback, DoctorAudioProPlaylist)
    def configCallback(self, result=None): self.buildChoices(); self.plIndex = 0; self._load_playlist_for_choice(self.choices[0] if self.choices else ""); self.updateSyncLabel(); self.doRefreshList()

    def exit(self, save=False):
        if self.grid_state == 'channels':
            self._chan_row, self._chan_col = self.grid_row, self.grid_col
            self._save_position_state()
            self._show_category_grid(row=self._cat_row, col=self._cat_col)
            self["list"].moveToIndex(self._cat_row)
            return
            
        self._cat_row, self._cat_col = self.grid_row, self.grid_col
        self._save_position_state(gs_override='categories')
        self.timeShiftTimer.stop(); self.refreshTimer.stop(); self.epgAutoTimer.stop()
        gst_manager.setStatusCallback(None)
        self.close()

class DoctorAudioProPlaylist(Screen):
    def __init__(self, session):
        Screen.__init__(self, session)
        try: self.skin = SKIN_IPAudioPlaylist_ICONE
        except Exception: pass
        self.radioList =[]
        self['server'] = Label(""); self['event_name'] = Label(""); self['sync'] = Label("")
        self["list"] = MenuList([], enableWrapAround=True, content=eListboxPythonMultiContent)
        self["list"].l.setFont(0, gFont('Bold', 22)); self["list"].l.setFont(1, gFont('Bold', 22)); self["list"].l.setFont(2, gFont('Regular', 20))
        self["list"].l.setItemHeight(65)
        self["key_green"] = Button(_("Remove Link")); self["key_red"] = Button(_("Reset Playlist"))
        self["IPAudioAction"] = ActionMap(["IPAudioActions", "OkCancelActions"], {"cancel": self.exit, "green": self.removeItem, "red": self.clearPlaylist, "ok": self.exit}, -1)
        self.onLayoutFinish.append(self.loadPlaylist)

    def loadPlaylist(self):
        playlist = getPlaylist()
        items =[(str(ch.get('channel', '')), str(ch.get('url', ''))) for ch in playlist.get('playlist', []) if ch.get('channel')] if playlist else[]
        if items:
            self.radioList = items; self["list"].l.setList(build_grid_cards(items)); self["list"].show(); self.updateUI()
        else: self["list"].hide(); self['event_name'].setText(_('Playlist is empty'))

    def updateUI(self):
        if not self.radioList: return
        idx = self['list'].getSelectionIndex()
        if idx is not None and idx < len(self.radioList):
            channel_name = self.radioList[idx][0]; self['server'].setText(channel_name)
            current_event, next_event = epg_manager.find_epg(channel_name)
            self['event_name'].setText(current_event.get("title", "") if current_event else _("Live Stream"))
        self['sync'].setText('Vid: {}s | Aud: {}ms | {}'.format(config.plugins.DoctorAudioPro.tsDelay.value, config.plugins.DoctorAudioPro.audioDelay.value, "GStreamer" if config.plugins.DoctorAudioPro.sync.value == "alsasink" else "FFmpeg"))

    def removeItem(self):
        playlist = getPlaylist()
        if not playlist or not playlist.get('playlist'): return
        index = self['list'].getSelectionIndex()
        if index is None or index >= len(playlist['playlist']): return
        del playlist['playlist'][index]
        if savePlaylist(playlist): self.loadPlaylist()

    def clearPlaylist(self):
        if savePlaylist({'playlist':[]}): self.loadPlaylist()

    def exit(self): self.close()

class DoctorAudioProHandler:
    instance = None
    def __init__(self, session):
        DoctorAudioProHandler.instance = self
        self.session = session
        self.audioMute = AudioMuteManager(session)
        self._event_connected = False
        self.block_autostart = False
        self.autoStartTimer = eTimer()
        self.timeshiftTimer = eTimer()
        try:
            self.autoStartTimer.timeout.connect(self.checkAutoStart)
            self.timeshiftTimer.timeout.connect(self.unpauseAfterTimeshift)
        except Exception:
            self.autoStartTimer.callback.append(self.checkAutoStart)
            self.timeshiftTimer.callback.append(self.unpauseAfterTimeshift)
        self.session.nav.event.append(self.__event)
        self._event_connected = True

    def _enableRamTimeshift(self):
        safe_set_ram_timeshift(30 if config.plugins.DoctorAudioPro.timeshiftMode.value == "ram" else 0)

    def _disableRamTimeshift(self):
        if getattr(self, '_we_started_timeshift', False):
            safe_set_ram_timeshift(0)
            self._we_started_timeshift = False

    def __event(self, event):
        if event == iPlayableService.evEnd or event == iPlayableService.evStopped:
            if config.plugins.DoctorAudioPro.running.value:
                gst_manager.stop(); self.audioMute.unmute()
                config.plugins.DoctorAudioPro.running.value = False; config.plugins.DoctorAudioPro.running.save()
                self._disableRamTimeshift()
        elif event == iPlayableService.evStart:
            if config.plugins.DoctorAudioPro.autoStartAudio.value: self.autoStartTimer.start(2000, True)

    def checkAutoStart(self):
        self.autoStartTimer.stop()
        if self.block_autostart: self.block_autostart = False; return
        if not config.plugins.DoctorAudioPro.autoStartAudio.value: return
        try:
            service_ref = self.session.nav.getCurrentlyPlayingServiceReference()
            if not service_ref: return
            service_str = service_ref.toString()
            if mixlib:
                res = mixlib.get_service_settings(service_str.encode('utf-8'))
                if res:
                    audio_info = json.loads(res.decode('utf-8'))
                    if audio_info:
                        safe_url = sanitize_url(audio_info.get("url", ""))
                        if safe_url:
                            config.plugins.DoctorAudioPro.tsDelay.value = int(audio_info.get("timeshift", 0))
                            config.plugins.DoctorAudioPro.audioDelay.value = int(audio_info.get("audioDelay", 0))
                            self.startAutoAudio(safe_url, audio_info.get("channel", ""), config.plugins.DoctorAudioPro.tsDelay.value, config.plugins.DoctorAudioPro.audioDelay.value)
        except Exception: pass

    def startAutoAudio(self, url, channel_name, timeshift, audioDelay):
        if not config.plugins.DoctorAudioPro.keepaudio.value: self.audioMute.mute()
        if gst_manager.start(url, config.plugins.DoctorAudioPro.sync.value, config.plugins.DoctorAudioPro.volLevel.value, audioDelay):
            config.plugins.DoctorAudioPro.running.value = True; config.plugins.DoctorAudioPro.running.save()
            config.plugins.DoctorAudioPro.lastplayed.value = url
            if config.plugins.DoctorAudioPro.rememberTimeshift.value and timeshift > 0:
                try:
                    service = self.session.nav.getCurrentService()
                    ts = service and service.timeshift()
                    if ts and not ts.isTimeshiftEnabled():
                        self._enableRamTimeshift()
                        ts.startTimeshift(); ts.activateTimeshift()
                        self._we_started_timeshift = True
                        self.timeshiftTimer.start(timeshift * 1000, True)
                        self.session.open(TimeshiftCounter, duration=timeshift)
                        config.plugins.DoctorAudioPro.delay.value = timeshift
                except Exception: pass

    def unpauseAfterTimeshift(self):
        self.timeshiftTimer.stop()
        try:
            service = self.session.nav.getCurrentService()
            pauseable = service and service.pause()
            if pauseable: pauseable.unpause()
        except Exception: pass

    def cleanup(self):
        self.autoStartTimer.stop(); self.timeshiftTimer.stop()
        if self._event_connected:
            try: self.session.nav.event.remove(self.__event); self._event_connected = False
            except Exception: pass

class DoctorAudioProLauncher:
    def __init__(self, session): self.session = session
    def gotSession(self):
        keymap = resolveFilename(SCOPE_PLUGINS, "Extensions/DoctorAudioPro/keymap.xml")
        if fileExists(keymap):
            readKeymap(keymap)
            globalActionMap.actions['IPAudioSelection'] = self.showPlugin
    def showPlugin(self):
        if not isinstance(self.session.current_dialog, DoctorAudioProScreen): self.session.open(DoctorAudioProScreen)

def sessionstart(reason, session=None, **kwargs):
    if reason == 0:
        config.plugins.DoctorAudioPro.running.value = False; config.plugins.DoctorAudioPro.running.save()
        config.plugins.DoctorAudioPro.delay.value = 0; AudioManager.startup_cleanup()
        safe_set_ram_timeshift(30 if config.plugins.DoctorAudioPro.timeshiftMode.value == "ram" else 0)
    if reason == 0 and session:
        DoctorAudioProHandler(session); DoctorAudioProLauncher(session).gotSession()
    if reason == 1:
        if DoctorAudioProHandler.instance: DoctorAudioProHandler.instance.cleanup()
        gst_manager.cleanup()

def main(session, **kwargs): session.open(DoctorAudioProScreen)

def showInMenu(menuid, **kwargs):
    if menuid == "mainmenu": return[("DoctorAudioPro", main, "DoctorAudioPro", 1)]
    return[]

def Plugins(**kwargs):
    descriptors =[
        PluginDescriptor(where=[PluginDescriptor.WHERE_SESSIONSTART], fnc=sessionstart),
        PluginDescriptor(name="DoctorAudioPro", description="Mix Audio Streaming v{}".format(PLUGIN_VERSION), icon="logo.png", where=PluginDescriptor.WHERE_PLUGINMENU, fnc=main)
    ]
    if config.plugins.DoctorAudioPro.mainmenu.value: descriptors.append(PluginDescriptor(where=[PluginDescriptor.WHERE_MENU], fnc=showInMenu))
    return descriptors