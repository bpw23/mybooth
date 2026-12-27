"""Mouse-driven settings and FTP server panel for the settings screen."""

import json
from pathlib import Path

import pygame

from mybooth.utils import write_config


BASE_DIR = Path(__file__).resolve().parent.parent
FONT_DIR = BASE_DIR / 'fonts'
IMAGE_DIR = BASE_DIR / 'images'
LOGO_DIR = IMAGE_DIR / 'logos'
FONT_EXTENSIONS = frozenset({'.ttf', '.otf'})
LOGO_EXTENSIONS = frozenset({'.png', '.jpg', '.jpeg', '.bmp', '.webp', '.gif'})

BG = (16, 18, 24)
PANEL = (26, 29, 36)
ROW_A = (32, 36, 44)
ROW_B = (38, 42, 52)
ROW_EDIT = (56, 52, 36)
BORDER = (58, 65, 82)
WHITE = (242, 244, 248)
GREY = (166, 174, 190)
ACCENT = (255, 206, 102)
GREEN = (102, 206, 132)
RED = (224, 92, 82)
BTN = (48, 54, 68)
BTN_ACTIVE = (66, 74, 92)

CATEGORIES = (
    ('general', 'Grundeinstellungen'),
    ('overlay', 'Bild-Overlay'),
    ('camera', 'Kamera'),
    ('ftp', 'QR Code / FTP'),
)

CATEGORY_KEYS = {
    'general': (
        'debug_mode',
        'start_fullscreen',
        'demo_mode',
        'wait_seconds_before_capture',
        'countdown_style',
        'pic_save_filename_as_nr',
        'show_picture_index',
        'path_to_pics',
        'net_check_url',
        'net_check_timeout',
        'job_timeout',
    ),
    'overlay': (
        'image_logo',
        'image_logo_x',
        'image_logo_y',
        'image_text',
        'image_text_font',
        'image_text_font_size',
        'image_text_color',
        'image_text_x',
        'image_text_y',
    ),
    'camera': (
        'focus_enabled',
        'preview_fps',
        'focus_timeout',
        'camera_width',
        'camera_height',
    ),
    'ftp': (
        'qr_download_enabled',
        'ftp_server',
        'ftp_user',
        'ftp_pwd',
        'ftp_retention_enabled',
        'ftp_retention_days',
        'ftp_timeout',
        'startup_cleanup_timeout',
        'upload_timeout',
        'ftp_upload_path',
        'ftp_download_base_url',
    ),
}

KEY_LABELS = {
    # Grundeinstellungen
    'debug_mode': 'Debug-Modus',
    'start_fullscreen': 'Vollbild beim Start',
    'demo_mode': 'Demo-Modus',
    'wait_seconds_before_capture': 'Countdown-Dauer (Sek.)',
    'countdown_style': 'Countdown-Stil',
    'pic_save_filename_as_nr': 'Dateiname als Nummer',
    'show_picture_index': 'Bildnummer anzeigen',
    'path_to_pics': 'Speicherpfad (Bilder)',
    'net_check_url': 'Netzwerk-Prüf-URL',
    'net_check_timeout': 'Netzwerk-Timeout (Sek.)',
    'job_timeout': 'Aufgaben-Timeout (Sek.)',
    # Overlay
    'image_logo': 'Logo-Bild',
    'image_logo_x': 'Logo Position X',
    'image_logo_y': 'Logo Position Y',
    'image_text': 'Overlay-Text',
    'image_text_font': 'Schriftart',
    'image_text_font_size': 'Schriftgröße',
    'image_text_color': 'Textfarbe (RGBA)',
    'image_text_x': 'Text Position X',
    'image_text_y': 'Text Position Y',
    # Kamera
    'focus_enabled': 'Autofokus aktiviert',
    'preview_fps': 'Vorschau-FPS',
    'focus_timeout': 'Fokus-Timeout (Sek.)',
    'camera_width': 'Bildbreite Kamera (px)',
    'camera_height': 'Bildhöhe Kamera (px)',
    # FTP / QR Code
    'qr_download_enabled': 'QR-Code Download',
    'ftp_server': 'FTP-Server',
    'ftp_user': 'Benutzername',
    'ftp_pwd': 'Passwort',
    'ftp_retention_enabled': 'Alte Bilder auto. löschen',
    'ftp_retention_days': 'Aufbewahrung (Tage)',
    'ftp_timeout': 'FTP-Timeout (Sek.)',
    'startup_cleanup_timeout': 'Start-Bereinigung Timeout (Sek.)',
    'upload_timeout': 'Upload-Timeout (Sek.)',
    'ftp_upload_path': 'Upload-Verzeichnis',
    'ftp_download_base_url': 'Download-Basis-URL',
}

KEY_HELP = {
    'debug_mode': 'Zeigt oben die Debug-Titelzeile mit FPS, Status, Kamera- und USB-Infos sowie den Mauszeiger.',
    'start_fullscreen': 'Startet die Fotobox direkt im Vollbildmodus statt im Fenster.',
    'demo_mode': 'Nutzt eine Demo-Kamera ohne physische Kamera/USB und deaktiviert FTP-Uploads.',
    'wait_seconds_before_capture': 'Dauer des Countdowns in Sekunden vor dem Auslösen der Kamera.',
    'countdown_style': 'Darstellung des Countdowns: Runde Uhr (ragt leicht ins Bild) oder Fortschrittsbalken zwischen Menschen und Fotograf.',
    'pic_save_filename_as_nr': 'Speichert Fotos mit fortlaufender Nummer (z. B. Prinsenhof-1.jpg) statt Uhrzeit.',
    'show_picture_index': 'Blendet die aktuelle Bildnummer unten rechts in der Foto-Vorschau ein.',
    'path_to_pics': 'Lokaler Ordner (relativ zum Benutzerverzeichnis) für Roh- und fertige Fotos.',
    'net_check_url': 'Adresse, die regelmäßig angefragt wird, um die Internetverbindung zu prüfen.',
    'net_check_timeout': 'Maximale Wartezeit in Sekunden pro Internet-Verbindungsprüfung.',
    'job_timeout': 'Max. Wartezeit in Sekunden für Aufgaben ohne eigenes Timeout (z. B. Foto-Aufnahme & Bildverarbeitung). Bei Überschreitung zeigt die App einen Fehler und startet neu.',
    'image_logo': 'Bilddatei aus dem Ordner images/, die als Logo auf das fertige Foto gelegt wird.',
    'image_logo_x': 'Horizontaler Abstand (Pixel von links) für das Logo auf dem fertigen Foto.',
    'image_logo_y': 'Vertikaler Abstand (Pixel von oben) für das Logo auf dem fertigen Foto.',
    'image_text': 'Freitext, der zusätzlich auf jedes fertige Foto gedruckt wird.',
    'image_text_font': 'Schriftart (.ttf/.otf aus dem Ordner fonts/) für den Overlay-Text.',
    'image_text_font_size': 'Schriftgröße in Pixeln für den Overlay-Text.',
    'image_text_color': 'Textfarbe als JSON-Liste [Rot, Grün, Blau, Alpha] mit Werten von 0 bis 255.',
    'image_text_x': 'Horizontaler Abstand (Pixel von links) für den Overlay-Text.',
    'image_text_y': 'Vertikaler Abstand (Pixel von oben) für den Overlay-Text.',
    'focus_enabled': 'Löst vor dem Foto den Autofokus der Kamera aus.',
    'preview_fps': 'Gewünschte Bildrate der Live-Vorschau während des Countdowns.',
    'focus_timeout': 'Maximale Wartezeit in Sekunden für das Fokussieren und Starten der Vorschau.',
    'camera_width': 'Breite der Kamerabilder in Pixeln (z. B. 3076). Wird für Demo-Bilder und die Bild-Overlay-Vorschau genutzt.',
    'camera_height': 'Höhe der Kamerabilder in Pixeln (z. B. 2314). Wird für Demo-Bilder und die Bild-Overlay-Vorschau genutzt.',
    'qr_download_enabled': 'Legt fest, ob Fotos per FTP hochgeladen und per QR-Code heruntergeladen werden können.',
    'ftp_server': 'Hostname oder IP-Adresse des FTP-Servers für den QR-Code-Download.',
    'ftp_user': 'Benutzername für die Anmeldung am FTP-Server.',
    'ftp_pwd': 'Passwort für die Anmeldung am FTP-Server.',
    'ftp_retention_enabled': 'Löscht beim Start automatisch alte hochgeladene Bilder vom FTP-Server.',
    'ftp_retention_days': 'Alter in Tagen, ab dem Bilder beim Start vom FTP-Server gelöscht werden.',
    'ftp_timeout': 'Maximale Wartezeit in Sekunden für einzelne FTP-Verbindungen und Übertragungen.',
    'startup_cleanup_timeout': 'Maximale Wartezeit in Sekunden für das Aufräumen alter Server-Bilder beim Start.',
    'upload_timeout': 'Maximale Wartezeit in Sekunden für den Upload eines einzelnen Fotos per FTP.',
    'ftp_upload_path': 'Unterverzeichnis auf dem FTP-Server für die hochgeladenen Bilder (leer = Stammverzeichnis).',
    'ftp_download_base_url': 'Basis-URL für den Download-Link im QR-Code.',
}

DROPDOWN_KEYS = frozenset({'image_text_font', 'image_logo', 'countdown_style'})

COUNTDOWN_STYLE_LABELS = {
    'clock': 'Runde Uhr (im Bild)',
    'bar': 'Fortschrittsbalken',
}

_KNOWN_KEYS = frozenset(k for keys in CATEGORY_KEYS.values() for k in keys)


def _list_files(directory, extensions):
    try:
        entries = [
            entry.name for entry in directory.iterdir()
            if entry.is_file() and entry.suffix.lower() in extensions
        ]
        return sorted(entries, key=lambda name: name.lower())
    except OSError:
        return []


def _parse_color(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (TypeError, ValueError, json.JSONDecodeError):
            return None
    if not isinstance(value, (list, tuple)) or len(value) < 3:
        return None
    try:
        rgb = [max(0, min(255, int(value[i]))) for i in range(3)]
    except (TypeError, ValueError):
        return None
    return tuple(rgb)


def _draw_rounded_rect(surface, color, rect, width=0, radius=8):
    try:
        pygame.draw.rect(surface, color, rect, width, border_radius=radius)
    except TypeError:
        pygame.draw.rect(surface, color, rect, width)


def format_bytes(value):
    if value is None:
        return 'unbekannt'
    amount = float(value)
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if amount < 1024 or unit == 'TB':
            if unit == 'B':
                return f'{int(amount)} {unit}'
            return f'{amount:.1f} {unit}'
        amount /= 1024
    return f'{amount:.1f} TB'


class SettingsView:
    """Draw and handle the categorized settings screen without blocking network I/O."""

    def __init__(self, config, config_path='config.json'):
        self.config = config
        self.config_path = config_path
        self.active_category = 'general'
        self.rows = []
        self.category_rects = {}
        self.editing_key = None
        self.edit_text = ''
        self.last_changed_key = ''
        self.error = ''
        self.confirm_delete = False
        self.scroll = 0
        self._max_scroll = 0
        self._fonts = {}
        self._preview_fonts = {}
        self._logo_thumbs = {}
        self.dropdown_key = None
        self.dropdown_options = []
        self.dropdown_rect = None
        self.dropdown_anchor_rect = None
        self.dropdown_option_rects = []
        self.dropdown_scroll = 0
        self._dropdown_max_scroll = 0
        self._back_rect = None
        self._refresh_rect = None
        self._delete_rect = None
        self._confirm_yes_rect = None
        self._confirm_no_rect = None
        self._scroll_up_rect = None
        self._scroll_down_rect = None
        self._scroll_track_rect = None
        self._scroll_thumb_rect = None

    def reset(self):
        self.editing_key = None
        self.edit_text = ''
        self.error = ''
        self.confirm_delete = False
        self.scroll = 0
        self._close_dropdown()

    def _close_dropdown(self):
        self.dropdown_key = None
        self.dropdown_options = []
        self.dropdown_rect = None
        self.dropdown_anchor_rect = None
        self.dropdown_option_rects = []
        self.dropdown_scroll = 0
        self._dropdown_max_scroll = 0

    @staticmethod
    def _label_for(key):
        return KEY_LABELS.get(key, key)

    def _preview_font(self, font_name, size=24):
        cache_key = (str(font_name), int(size))
        if cache_key not in self._preview_fonts:
            try:
                self._preview_fonts[cache_key] = pygame.font.Font(
                    str(FONT_DIR / str(font_name)), int(size))
            except Exception:
                self._preview_fonts[cache_key] = None
        return self._preview_fonts[cache_key]

    def _logo_thumb(self, filename, max_w=42, max_h=30):
        cache_key = (str(filename), max_w, max_h)
        if cache_key not in self._logo_thumbs:
            try:
                logo_path = LOGO_DIR / str(filename)
                if not logo_path.is_file():
                    logo_path = IMAGE_DIR / str(filename)
                raw = pygame.image.load(str(logo_path))
                if pygame.display.get_surface() is not None:
                    raw = raw.convert_alpha()
                rw, rh = raw.get_size()
                if rw > 0 and rh > 0:
                    ratio = min(max_w / rw, max_h / rh)
                    tw = max(1, int(rw * ratio))
                    th = max(1, int(rh * ratio))
                    self._logo_thumbs[cache_key] = pygame.transform.smoothscale(raw, (tw, th))
                else:
                    self._logo_thumbs[cache_key] = None
            except Exception:
                self._logo_thumbs[cache_key] = None
        return self._logo_thumbs[cache_key]

    def _dropdown_options_for(self, key):
        if key == 'image_text_font':
            return _list_files(FONT_DIR, FONT_EXTENSIONS)
        if key == 'image_logo':
            return [''] + _list_files(LOGO_DIR, LOGO_EXTENSIONS)
        if key == 'countdown_style':
            return ['clock', 'bar']
        return []

    @staticmethod
    def _draw_dropdown_arrow(surface, cx, cy, is_open=False, color=ACCENT):
        if is_open:
            pts = [(cx, cy - 4), (cx - 6, cy + 3), (cx + 6, cy + 3)]
        else:
            pts = [(cx, cy + 4), (cx - 6, cy - 3), (cx + 6, cy - 3)]
        pygame.draw.polygon(surface, color, pts)

    def _font(self, size):
        size = max(12, int(size))
        if size not in self._fonts:
            self._fonts[size] = pygame.font.SysFont('', size)
        return self._fonts[size]

    @staticmethod
    def _screen_size(screen):
        try:
            return screen.get_size()
        except AttributeError:
            width = screen.get_width()
            try:
                height = screen.get_height()
            except AttributeError:
                height = pygame.display.Info().current_h
            return width, height

    def _keys_for_category(self, category):
        always_show = {'countdown_style', 'qr_download_enabled', 'camera_width', 'camera_height'}
        ordered = [k for k in CATEGORY_KEYS.get(category, ()) if k in self.config or k in always_show]
        if category == 'general':
            for key in self.config.keys():
                if key not in _KNOWN_KEYS:
                    ordered.append(key)
        return ordered

    def _text(self, screen, text, x, y, size=22, color=WHITE, max_width=None):
        font = self._font(size)
        value = str(text)
        if max_width is not None:
            probe = font.render(value, True, color)
            if probe.get_width() > max_width and probe.get_width() > 0:
                keep = max(1, int(len(value) * max_width / probe.get_width()) - 3)
                value = value[:keep] + '...'
        rendered = font.render(value, True, color)
        screen.blit(rendered, (int(x), int(y)))
        return rendered

    def _button(self, screen, rect, label, color, font_size=22, border=None, text_color=WHITE):
        _draw_rounded_rect(screen, color, rect, radius=8)
        if border is not None:
            _draw_rounded_rect(screen, border, rect, 1, radius=8)
        font = self._font(font_size)
        rendered = font.render(label, True, text_color)
        if rendered.get_width() > rect.width - 14:
            rendered = font.render(label[:14] + '...', True, text_color)
        screen.blit(
            rendered,
            (rect.x + max(6, (rect.width - rendered.get_width()) // 2),
             rect.y + max(2, (rect.height - rendered.get_height()) // 2)),
        )

    def _draw_sidebar(self, screen, x, y, width, height, mouse_pos):
        sidebar = pygame.Rect(x, y, width, height)
        _draw_rounded_rect(screen, PANEL, sidebar, radius=12)
        _draw_rounded_rect(screen, BORDER, sidebar, 1, radius=12)

        self._text(screen, 'Bereiche', x + 18, y + 18, 22, GREY)
        self.category_rects = {}
        btn_y = y + 52
        btn_h = 52
        gap = 10
        for cat_id, label in CATEGORIES:
            rect = pygame.Rect(x + 14, btn_y, width - 28, btn_h)
            is_active = self.active_category == cat_id
            hovered = rect.collidepoint(mouse_pos)
            if is_active:
                bg = (52, 58, 72)
                border = ACCENT
                fg = ACCENT
            elif hovered:
                bg = (42, 47, 58)
                border = (110, 118, 138)
                fg = WHITE
            else:
                bg = (34, 38, 46)
                border = (52, 58, 72)
                fg = WHITE
            _draw_rounded_rect(screen, bg, rect, radius=8)
            _draw_rounded_rect(screen, border, rect, 2 if is_active else 1, radius=8)
            if is_active:
                indicator = pygame.Rect(rect.x + 6, rect.y + 10, 4, rect.height - 20)
                _draw_rounded_rect(screen, ACCENT, indicator, radius=2)

            count = len(self._keys_for_category(cat_id))
            label_surf = self._font(23).render(label, True, fg)
            screen.blit(label_surf, (rect.x + 20, rect.y + (rect.height - label_surf.get_height()) // 2))
            count_surf = self._font(19).render(str(count), True, GREY)
            screen.blit(count_surf, (rect.right - count_surf.get_width() - 14,
                                     rect.y + (rect.height - count_surf.get_height()) // 2))
            self.category_rects[cat_id] = rect
            btn_y += btn_h + gap

        hint_y = y + height - 76
        if hint_y > btn_y + 10:
            pygame.draw.line(screen, BORDER, (x + 16, hint_y - 12), (x + width - 16, hint_y - 12), 1)
            self._text(screen, 'Ein/Aus: klicken', x + 18, hint_y, 18, GREY)
            self._text(screen, 'Zahlen: - / + oder tippen', x + 18, hint_y + 22, 18, GREY)
            self._text(screen, 'Text: klicken & Enter', x + 18, hint_y + 44, 18, GREY)

    def _draw_ftp_card(self, screen, x, y, width, info, status, busy):
        card_h = 152
        card = pygame.Rect(x, y, width, card_h)
        _draw_rounded_rect(screen, PANEL, card, radius=12)
        _draw_rounded_rect(screen, BORDER, card, 1, radius=12)

        self._text(screen, 'FTP-Server Status', x + 18, y + 14, 24, ACCENT)
        server_text = 'Server: ' + (str(self.config.get('ftp_server', '')) or '-')
        upload_path = self.config.get('ftp_upload_path', '') or '/'
        self._text(screen, server_text + '   |   Pfad: ' + str(upload_path),
                   x + 18, y + 46, 20, GREY, max_width=width - 260)

        if info is None:
            summary = 'Lade Serverdaten ...' if busy else 'Keine Serverdaten'
            summary_color = GREY
        elif info.get('error'):
            summary = 'FTP-Fehler: ' + str(info['error'])
            summary_color = RED
        else:
            used = format_bytes(info.get('used_bytes'))
            if not info.get('size_complete', True) and info.get('used_bytes') is not None:
                used = 'mind. ' + used
            summary = (f"Dateien: {info.get('file_count', 0)}   |   "
                       f"Bilder: {info.get('image_count', 0)}   |   "
                       f"Belegt: {used}")
            summary_color = WHITE

        self._text(screen, summary, x + 18, y + 78, 22, summary_color, max_width=width - 260)
        message = self.error or status
        if message:
            self._text(screen, message, x + 18, y + 112, 19,
                       RED if self.error else GREY, max_width=width - 260)

        btn_w = min(220, max(160, width // 4))
        btn_x = x + width - btn_w - 16
        self._refresh_rect = pygame.Rect(btn_x, y + 20, btn_w, 44)
        self._delete_rect = pygame.Rect(btn_x, y + 80, btn_w, 48)
        self._button(screen, self._refresh_rect, 'Aktualisieren', BTN, 21, border=BORDER)
        delete_label = 'Bitte warten ...' if busy else 'Alle Bilder löschen'
        self._button(screen, self._delete_rect, delete_label, (148, 44, 44), 21, border=RED)
        return card_h

    def _draw_scrollbar(self, screen, x, y, width, height, total_height):
        arrow_h = 26
        track_x = x + width - 22
        track_w = 18
        self._scroll_up_rect = pygame.Rect(track_x, y, track_w, arrow_h)
        self._scroll_down_rect = pygame.Rect(track_x, y + height - arrow_h, track_w, arrow_h)
        inner_y = y + arrow_h + 4
        inner_h = max(20, height - 2 * arrow_h - 8)
        self._scroll_track_rect = pygame.Rect(track_x, inner_y, track_w, inner_h)

        can_up = self.scroll > 0
        can_down = self.scroll < self._max_scroll

        _draw_rounded_rect(screen, (30, 34, 42), self._scroll_track_rect, radius=6)
        _draw_rounded_rect(screen, BORDER, self._scroll_track_rect, 1, radius=6)

        thumb_h = max(32, int(inner_h * (height / max(1, total_height))))
        thumb_h = min(inner_h, thumb_h)
        ratio = self.scroll / self._max_scroll if self._max_scroll > 0 else 0
        thumb_y = inner_y + int((inner_h - thumb_h) * ratio)
        self._scroll_thumb_rect = pygame.Rect(track_x + 2, thumb_y, track_w - 4, thumb_h)
        _draw_rounded_rect(screen, (148, 156, 174), self._scroll_thumb_rect, radius=5)

        for rect, enabled, direction in (
            (self._scroll_up_rect, can_up, -1),
            (self._scroll_down_rect, can_down, 1),
        ):
            bg = BTN if enabled else (28, 30, 38)
            fg = ACCENT if enabled else (85, 90, 102)
            _draw_rounded_rect(screen, bg, rect, radius=5)
            _draw_rounded_rect(screen, BORDER, rect, 1, radius=5)
            cx = rect.x + rect.width // 2
            cy = rect.y + rect.height // 2
            if direction < 0:
                pts = [(cx, cy - 4), (cx - 5, cy + 4), (cx + 5, cy + 4)]
            else:
                pts = [(cx, cy + 4), (cx - 5, cy - 4), (cx + 5, cy - 4)]
            pygame.draw.polygon(screen, fg, pts)

    def _draw_tooltip(self, screen, width, height, text, anchor_rect):
        font = self._font(19)
        max_text_w = min(380, max(180, width - 60))
        words = str(text).split()
        lines = []
        current = ''
        for word in words:
            candidate = word if not current else current + ' ' + word
            if font.size(candidate)[0] <= max_text_w:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        if not lines:
            return

        line_h = font.get_linesize() + 2
        pad_x = 12
        pad_y = 9
        box_w = max(font.size(line)[0] for line in lines) + pad_x * 2
        box_h = len(lines) * line_h + pad_y * 2

        box_x = anchor_rect.right + 10
        if box_x + box_w > width - 16:
            box_x = max(16, anchor_rect.left - box_w - 10)
        box_y = anchor_rect.centery - box_h // 2
        box_y = max(16, min(height - box_h - 16, box_y))

        box_rect = pygame.Rect(box_x, box_y, box_w, box_h)
        _draw_rounded_rect(screen, (8, 10, 14), box_rect.move(0, 3), radius=8)
        _draw_rounded_rect(screen, (22, 25, 32), box_rect, radius=8)
        _draw_rounded_rect(screen, ACCENT, box_rect, 1, radius=8)

        ty = box_y + pad_y
        for line in lines:
            screen.blit(font.render(line, True, WHITE), (box_x + pad_x, ty))
            ty += line_h

    def _draw_settings_rows(self, screen, x, y, width, height):
        keys = self._keys_for_category(self.active_category)
        self.rows = []
        self._scroll_up_rect = None
        self._scroll_down_rect = None
        self._scroll_track_rect = None
        self._scroll_thumb_rect = None

        if not keys:
            self._text(screen, 'Keine Einstellungen in diesem Bereich', x + 16, y + 16, 24, GREY)
            self._max_scroll = 0
            return

        available = max(1, height)
        row_height = 50
        row_gap = 6
        step = row_height + row_gap
        total_height = len(keys) * step - row_gap
        self._max_scroll = max(0, total_height - available)
        self.scroll = max(0, min(self.scroll, self._max_scroll))

        has_scrollbar = self._max_scroll > 0
        list_width = width - 30 if has_scrollbar else width
        font_size = 22

        prev_clip = screen.get_clip() if hasattr(screen, 'get_clip') and hasattr(screen, 'set_clip') else None
        if hasattr(screen, 'set_clip'):
            screen.set_clip(pygame.Rect(x, y, list_width, available))

        hovered_help = None
        mouse_pos = pygame.mouse.get_pos()

        try:
            for index, key in enumerate(keys):
                row_y = y + index * step - self.scroll
                if row_y + row_height <= y or row_y >= y + available:
                    continue
                row_rect = pygame.Rect(x, row_y, list_width, row_height)
                if key == 'countdown_style':
                    value = self.config.get(key, 'clock')
                elif key == 'qr_download_enabled':
                    value = self.config.get(key, True)
                elif key == 'camera_width':
                    value = self.config.get(key, 3076)
                elif key == 'camera_height':
                    value = self.config.get(key, 2314)
                else:
                    value = self.config[key]
                is_bool = isinstance(value, bool)
                is_number = isinstance(value, (int, float)) and not is_bool
                is_editing = self.editing_key == key
                is_dropdown = key in DROPDOWN_KEYS
                is_dropdown_open = self.dropdown_key == key

                key_width = min(340, int(list_width * 0.44))
                value_x = x + key_width + 12
                right = x + list_width - 12
                minus_rect = None
                plus_rect = None
                if is_number:
                    plus_rect = pygame.Rect(right - 40, row_y + 7, 40, row_height - 14)
                    minus_rect = pygame.Rect(right - 86, row_y + 7, 40, row_height - 14)
                    value_right = minus_rect.x - 10
                else:
                    value_right = right
                value_rect = pygame.Rect(value_x, row_y + 7,
                                         max(30, value_right - value_x), row_height - 14)

                background = ROW_EDIT if (is_editing or is_dropdown_open) else (ROW_B if index % 2 else ROW_A)
                _draw_rounded_rect(screen, background, row_rect, radius=8)
                _draw_rounded_rect(screen, ACCENT if (is_editing or is_dropdown_open) else BORDER, row_rect,
                                   2 if (is_editing or is_dropdown_open) else 1, radius=8)

                help_text = KEY_HELP.get(key)
                label_max_w = key_width - (48 if help_text else 20)
                label_text = self._label_for(key)
                self._text(
                    screen, label_text, x + 14,
                    row_y + (row_height - font_size) // 2 + 2,
                    font_size, WHITE, max_width=label_max_w,
                )
                if help_text:
                    help_rect = pygame.Rect(x + key_width - 28,
                                            row_y + (row_height - 22) // 2,
                                            22, 22)
                    help_hovered = help_rect.collidepoint(mouse_pos)
                    _draw_rounded_rect(
                        screen, (68, 76, 94) if help_hovered else (46, 52, 64),
                        help_rect, radius=11)
                    _draw_rounded_rect(
                        screen, ACCENT if help_hovered else BORDER,
                        help_rect, 1, radius=11)
                    q_surf = self._font(18).render('?', True, ACCENT if help_hovered else GREY)
                    screen.blit(q_surf, (
                        help_rect.x + (help_rect.width - q_surf.get_width()) // 2,
                        help_rect.y + (help_rect.height - q_surf.get_height()) // 2))
                    if help_hovered:
                        hovered_help = (help_text, help_rect.copy())

                if is_editing:
                    shown = self.edit_text + '_'
                    val_color = ACCENT
                elif key == 'ftp_pwd':
                    shown = '********'
                    val_color = GREY
                elif is_bool:
                    shown = 'Ein' if value else 'Aus'
                    val_color = GREEN if value else GREY
                elif isinstance(value, (dict, list)):
                    shown = json.dumps(value, ensure_ascii=False)
                    val_color = WHITE
                else:
                    shown = str(value)
                    val_color = WHITE

                if is_bool:
                    pill_w = 78
                    pill_rect = pygame.Rect(value_x, row_y + 9, pill_w, row_height - 18)
                    _draw_rounded_rect(
                        screen, (36, 78, 52) if value else (58, 60, 68),
                        pill_rect, radius=14)
                    _draw_rounded_rect(
                        screen, GREEN if value else BORDER,
                        pill_rect, 1, radius=14)
                    lbl = self._font(20).render(shown, True, WHITE if value else GREY)
                    screen.blit(lbl, (pill_rect.x + (pill_rect.width - lbl.get_width()) // 2,
                                      pill_rect.y + (pill_rect.height - lbl.get_height()) // 2))
                elif key == 'image_text':
                    if is_editing:
                        _draw_rounded_rect(screen, (22, 24, 30), value_rect, radius=6)
                        _draw_rounded_rect(screen, ACCENT, value_rect, 1, radius=6)
                    overlay_rgb = _parse_color(self.config.get('image_text_color'))
                    text_color = overlay_rgb if overlay_rgb is not None else val_color
                    lum = (0.299 * text_color[0] + 0.587 * text_color[1] + 0.114 * text_color[2])
                    if lum < 70 and not is_editing:
                        _draw_rounded_rect(screen, (230, 232, 238), value_rect, radius=6)
                    preview_font = self._preview_font(self.config.get('image_text_font', ''), 26)
                    if preview_font is not None:
                        try:
                            text_to_render = shown
                            surf = preview_font.render(text_to_render, True, text_color)
                            max_tw = max(20, value_rect.width - 16)
                            if surf.get_width() > max_tw and len(text_to_render) > 4:
                                keep = max(1, int(len(text_to_render) * max_tw / surf.get_width()) - 3)
                                surf = preview_font.render(text_to_render[:keep] + '...', True, text_color)
                            screen.blit(surf, (
                                value_x + 8,
                                value_rect.y + (value_rect.height - surf.get_height()) // 2,
                            ))
                        except Exception:
                            self._text(
                                screen, shown, value_x + 8,
                                row_y + (row_height - font_size) // 2 + 2,
                                font_size, text_color, max_width=value_rect.width - 14,
                            )
                    else:
                        self._text(
                            screen, shown, value_x + 8,
                            row_y + (row_height - font_size) // 2 + 2,
                            font_size, text_color, max_width=value_rect.width - 14,
                        )
                elif key == 'image_text_color':
                    swatch_w = 48
                    swatch_h = 26
                    swatch_rect = pygame.Rect(value_rect.right - swatch_w - 6,
                                              row_y + (row_height - swatch_h) // 2,
                                              swatch_w, swatch_h)
                    if is_editing:
                        _draw_rounded_rect(screen, (22, 24, 30), value_rect, radius=6)
                        _draw_rounded_rect(screen, ACCENT, value_rect, 1, radius=6)
                    self._text(
                        screen, shown, value_x + 8,
                        row_y + (row_height - font_size) // 2 + 2,
                        font_size, val_color,
                        max_width=max(20, value_rect.width - swatch_w - 24),
                    )
                    rgb = _parse_color(self.edit_text if is_editing else value)
                    if rgb is not None:
                        _draw_rounded_rect(screen, rgb, swatch_rect, radius=5)
                        _draw_rounded_rect(screen, (220, 224, 232), swatch_rect, 1, radius=5)
                    else:
                        _draw_rounded_rect(screen, (40, 40, 48), swatch_rect, radius=5)
                        _draw_rounded_rect(screen, RED, swatch_rect, 1, radius=5)
                elif is_dropdown:
                    _draw_rounded_rect(screen, (22, 24, 30), value_rect, radius=6)
                    _draw_rounded_rect(screen, ACCENT if is_dropdown_open else BORDER,
                                       value_rect, 1, radius=6)
                    arrow_cx = value_rect.right - 16
                    arrow_cy = value_rect.centery
                    preview_right = value_rect.right - 34

                    if key == 'image_text_font':
                        sample_text = str(self.config.get('image_text', '')).strip() or 'Beispiel'
                        if len(sample_text) > 16:
                            sample_text = sample_text[:16]
                        preview_font = self._preview_font(value, 26)
                        preview_w = 0
                        if preview_font is not None:
                            try:
                                sample_surf = preview_font.render(sample_text, True, ACCENT)
                                max_pw = max(60, int(value_rect.width * 0.42))
                                if sample_surf.get_width() > max_pw:
                                    sample_surf = preview_font.render('Abc 123', True, ACCENT)
                                sx = preview_right - sample_surf.get_width()
                                sy = value_rect.y + (value_rect.height - sample_surf.get_height()) // 2
                                screen.blit(sample_surf, (sx, sy))
                                preview_w = sample_surf.get_width() + 14
                            except Exception:
                                preview_w = 0
                        self._text(
                            screen, shown, value_x + 8,
                            row_y + (row_height - font_size) // 2 + 2,
                            font_size, val_color,
                            max_width=max(20, value_rect.width - 46 - preview_w),
                        )
                    elif key == 'countdown_style':
                        style_label = COUNTDOWN_STYLE_LABELS.get(value, str(value))
                        self._text(
                            screen, style_label, value_x + 8,
                            row_y + (row_height - font_size) // 2 + 2,
                            font_size, val_color,
                            max_width=max(20, value_rect.width - 46),
                        )
                    else:  # image_logo
                        logo_label = shown if value else 'Kein Logo'
                        preview_w = 0
                        if value:
                            thumb = self._logo_thumb(value, 42, value_rect.height - 6)
                            if thumb is not None:
                                tw, th = thumb.get_size()
                                box_rect = pygame.Rect(preview_right - tw - 6,
                                                       value_rect.y + (value_rect.height - th - 4) // 2,
                                                       tw + 6, th + 4)
                                _draw_rounded_rect(screen, (240, 240, 240), box_rect, radius=4)
                                screen.blit(thumb, (box_rect.x + 3, box_rect.y + 2))
                                preview_w = box_rect.width + 12
                        self._text(
                            screen, logo_label, value_x + 8,
                            row_y + (row_height - font_size) // 2 + 2,
                            font_size, val_color if value else GREY,
                            max_width=max(20, value_rect.width - 46 - preview_w),
                        )
                    self._draw_dropdown_arrow(screen, arrow_cx, arrow_cy,
                                              is_open=is_dropdown_open)
                else:
                    if is_editing:
                        _draw_rounded_rect(screen, (22, 24, 30), value_rect, radius=6)
                        _draw_rounded_rect(screen, ACCENT, value_rect, 1, radius=6)
                    self._text(
                        screen, shown, value_x + 8,
                        row_y + (row_height - font_size) // 2 + 2,
                        font_size, val_color, max_width=value_rect.width - 14,
                    )

                if minus_rect is not None:
                    self._button(screen, minus_rect, '-', BTN, 24, border=BORDER)
                    self._button(screen, plus_rect, '+', BTN, 24, border=BORDER)

                visible_rect = (row_rect.clip(pygame.Rect(x, y, list_width, available))
                                if hasattr(row_rect, 'clip') else row_rect)
                self.rows.append({
                    'key': key,
                    'rect': visible_rect,
                    'value_rect': value_rect,
                    'minus_rect': minus_rect,
                    'plus_rect': plus_rect,
                })
                if is_dropdown_open:
                    self.dropdown_anchor_rect = value_rect.copy()
        finally:
            if hasattr(screen, 'set_clip'):
                screen.set_clip(prev_clip)

        if has_scrollbar:
            self._draw_scrollbar(screen, x, y, width, available, total_height)

        return hovered_help

    def _draw_dropdown(self, screen, width, height, mouse_pos):
        if self.dropdown_key is None or self.dropdown_anchor_rect is None:
            self.dropdown_rect = None
            self.dropdown_option_rects = []
            return
        options = self.dropdown_options
        anchor = self.dropdown_anchor_rect
        item_h = 44
        pad = 6
        menu_w = max(anchor.width, min(460, width - 60))
        menu_x = max(20, min(anchor.x, width - menu_w - 20))

        total_h = max(item_h, len(options) * item_h) + pad * 2
        space_below = height - anchor.bottom - 18
        space_above = anchor.top - 18
        if space_below >= min(total_h, 220) or space_below >= space_above:
            max_h = max(item_h + pad * 2, space_below)
            menu_h = min(total_h, max_h)
            menu_y = anchor.bottom + 4
        else:
            max_h = max(item_h + pad * 2, space_above)
            menu_h = min(total_h, max_h)
            menu_y = anchor.top - menu_h - 4

        menu_rect = pygame.Rect(menu_x, menu_y, menu_w, menu_h)
        self.dropdown_rect = menu_rect
        inner_h = menu_h - pad * 2
        self._dropdown_max_scroll = max(0, len(options) * item_h - inner_h)
        self.dropdown_scroll = max(0, min(self.dropdown_scroll, self._dropdown_max_scroll))

        _draw_rounded_rect(screen, (8, 10, 14), menu_rect.move(0, 4), radius=10)
        _draw_rounded_rect(screen, (24, 27, 34), menu_rect, radius=10)
        _draw_rounded_rect(screen, ACCENT, menu_rect, 2, radius=10)

        self.dropdown_option_rects = []
        if not options:
            self._text(screen, 'Keine Dateien gefunden', menu_x + 14, menu_y + 12, 20, GREY)
            return

        current_value = str(self.config.get(self.dropdown_key, ''))
        clip_rect = pygame.Rect(menu_x + 2, menu_y + pad, menu_w - 4, inner_h)
        prev_clip = screen.get_clip() if hasattr(screen, 'get_clip') and hasattr(screen, 'set_clip') else None
        if hasattr(screen, 'set_clip'):
            screen.set_clip(clip_rect)

        try:
            for idx, option in enumerate(options):
                oy = menu_y + pad + idx * item_h - self.dropdown_scroll
                if oy + item_h <= clip_rect.top or oy >= clip_rect.bottom:
                    continue
                opt_rect = pygame.Rect(menu_x + 6, oy + 2, menu_w - 12, item_h - 4)
                is_selected = option == current_value
                is_hovered = opt_rect.collidepoint(mouse_pos)
                if is_selected:
                    bg = (58, 54, 38)
                    border = ACCENT
                elif is_hovered:
                    bg = (46, 52, 66)
                    border = BORDER
                else:
                    bg = (30, 34, 42)
                    border = None
                _draw_rounded_rect(screen, bg, opt_rect, radius=6)
                if border is not None:
                    _draw_rounded_rect(screen, border, opt_rect, 1, radius=6)

                if self.dropdown_key == 'image_text_font':
                    preview_font = self._preview_font(option, 24)
                    preview_w = 0
                    if preview_font is not None:
                        try:
                            sample = preview_font.render('Abc 123', True, ACCENT)
                            sx = opt_rect.right - sample.get_width() - 12
                            sy = opt_rect.y + (opt_rect.height - sample.get_height()) // 2
                            screen.blit(sample, (sx, sy))
                            preview_w = sample.get_width() + 20
                        except Exception:
                            preview_w = 0
                    self._text(
                        screen, option, opt_rect.x + 12,
                        opt_rect.y + (opt_rect.height - 20) // 2,
                        20, ACCENT if is_selected else WHITE,
                        max_width=max(40, opt_rect.width - 24 - preview_w),
                    )
                elif self.dropdown_key == 'countdown_style':
                    opt_label = COUNTDOWN_STYLE_LABELS.get(option, str(option))
                    self._text(
                        screen, opt_label, opt_rect.x + 12,
                        opt_rect.y + (opt_rect.height - 20) // 2,
                        20, ACCENT if is_selected else WHITE,
                        max_width=max(40, opt_rect.width - 24),
                    )
                else:  # image_logo
                    text_x = opt_rect.x + 10
                    if option:
                        thumb = self._logo_thumb(option, 42, opt_rect.height - 8)
                        if thumb is not None:
                            tw, th = thumb.get_size()
                            box_rect = pygame.Rect(text_x, opt_rect.y + (opt_rect.height - th - 4) // 2,
                                                   tw + 6, th + 4)
                            _draw_rounded_rect(screen, (240, 240, 240), box_rect, radius=4)
                            screen.blit(thumb, (box_rect.x + 3, box_rect.y + 2))
                            text_x = box_rect.right + 12
                        opt_label = option
                    else:
                        opt_label = 'Kein Logo'
                    self._text(
                        screen, opt_label, text_x,
                        opt_rect.y + (opt_rect.height - 20) // 2,
                        20, ACCENT if is_selected else (WHITE if option else GREY),
                        max_width=max(40, opt_rect.right - text_x - 10),
                    )

                visible_opt = opt_rect.clip(clip_rect) if hasattr(opt_rect, 'clip') else opt_rect
                self.dropdown_option_rects.append((option, visible_opt))
        finally:
            if hasattr(screen, 'set_clip'):
                screen.set_clip(prev_clip)

    def _draw_overlay_preview(self, screen, x, y, width, height):
        card = pygame.Rect(x, y, width, height)
        _draw_rounded_rect(screen, PANEL, card, radius=12)
        _draw_rounded_rect(screen, BORDER, card, 1, radius=12)

        try:
            cam_w = max(100, int(self.config.get('camera_width', 3076)))
        except (TypeError, ValueError):
            cam_w = 3076
        try:
            cam_h = max(100, int(self.config.get('camera_height', 2314)))
        except (TypeError, ValueError):
            cam_h = 2314

        bg_w = cam_w + 100
        bg_h = cam_h + 330

        self._text(screen, 'Vorschau', x + 16, y + 10, 20, ACCENT)
        self._text(screen, f'Kamerabild: {cam_w} × {cam_h} px  |  Ausgabe: {bg_w} × {bg_h} px',
                   x + 110, y + 12, 18, GREY, max_width=max(40, width - 126))

        avail_x = x + 16
        avail_y = y + 38
        avail_w = max(80, width - 32)
        avail_h = max(60, height - 50)

        scale = min(avail_w / bg_w, avail_h / bg_h)
        canvas_w = max(1, int(round(bg_w * scale)))
        canvas_h = max(1, int(round(bg_h * scale)))
        canvas_x = avail_x + (avail_w - canvas_w) // 2
        canvas_y = avail_y + (avail_h - canvas_h) // 2
        canvas_rect = pygame.Rect(canvas_x, canvas_y, canvas_w, canvas_h)

        # Shadow + white print background
        _draw_rounded_rect(screen, (10, 12, 16), canvas_rect.move(0, 3), radius=3)
        pygame.draw.rect(screen, (255, 255, 255), canvas_rect)
        pygame.draw.rect(screen, (140, 148, 164), canvas_rect, 1)

        # Photo placeholder inside white border (matches process_pic offset = (50, 50))
        photo_rect = pygame.Rect(
            canvas_x + int(round(50 * scale)),
            canvas_y + int(round(50 * scale)),
            max(1, int(round(cam_w * scale))),
            max(1, int(round(cam_h * scale))),
        )
        pygame.draw.rect(screen, (52, 90, 150), photo_rect)
        pygame.draw.line(screen, (78, 118, 178), photo_rect.topleft, photo_rect.bottomright, 1)
        pygame.draw.line(screen, (78, 118, 178), photo_rect.topright, photo_rect.bottomleft, 1)
        lbl = self._font(18).render(f'{cam_w} × {cam_h}', True, (220, 232, 250))
        if lbl.get_width() < photo_rect.width - 8 and lbl.get_height() < photo_rect.height - 8:
            screen.blit(lbl, (photo_rect.centerx - lbl.get_width() // 2,
                              photo_rect.centery - lbl.get_height() // 2))

        prev_clip = screen.get_clip() if hasattr(screen, 'get_clip') and hasattr(screen, 'set_clip') else None
        if hasattr(screen, 'set_clip'):
            screen.set_clip(canvas_rect)

        try:
            # Logo preview at scaled configured position
            logo_name = str(self.config.get('image_logo', '') or '').strip()
            if logo_name and logo_name.lower() not in ('none', 'kein logo'):
                logo_path = LOGO_DIR / logo_name
                if not logo_path.is_file():
                    logo_path = IMAGE_DIR / logo_name
                if logo_path.is_file():
                    try:
                        logo_raw = pygame.image.load(str(logo_path))
                        if pygame.display.get_surface() is not None:
                            logo_raw = logo_raw.convert_alpha()
                        lw = max(1, int(round(logo_raw.get_width() * scale)))
                        lh = max(1, int(round(logo_raw.get_height() * scale)))
                        logo_scaled = pygame.transform.smoothscale(logo_raw, (lw, lh))
                        lx = canvas_x + int(round(int(self.config.get('image_logo_x', 2000)) * scale))
                        ly = canvas_y + int(round(int(self.config.get('image_logo_y', 1960)) * scale))
                        screen.blit(logo_scaled, (lx, ly))
                    except Exception:
                        pass

            # Text preview at scaled configured position/font/color
            text_val = str(self.config.get('image_text', ''))
            if text_val:
                try:
                    raw_size = int(self.config.get('image_text_font_size', 100))
                except (TypeError, ValueError):
                    raw_size = 100
                scaled_size = max(8, int(round(raw_size * scale)))
                font_name = str(self.config.get('image_text_font', ''))
                pfont = self._preview_font(font_name, scaled_size) or self._font(scaled_size)
                rgb = _parse_color(self.config.get('image_text_color')) or (0, 0, 0)
                tx = canvas_x + int(round(int(self.config.get('image_text_x', 800)) * scale))
                ty = canvas_y + int(round(int(self.config.get('image_text_y', 2050)) * scale))
                screen.blit(pfont.render(text_val, True, rgb), (tx, ty))
        finally:
            if hasattr(screen, 'set_clip'):
                screen.set_clip(prev_clip)

    def _draw_confirmation(self, screen, width, height):
        overlay_w = min(620, width - 40)
        overlay_h = 250
        overlay = pygame.Rect((width - overlay_w) // 2, (height - overlay_h) // 2,
                              overlay_w, overlay_h)
        _draw_rounded_rect(screen, (10, 10, 14), overlay.move(0, 6), radius=12)
        _draw_rounded_rect(screen, (58, 22, 24), overlay, radius=12)
        _draw_rounded_rect(screen, RED, overlay, 2, radius=12)
        self._text(screen, 'Wirklich alle Server-Bilder löschen?',
                   overlay.x + 26, overlay.y + 32, 30, WHITE, max_width=overlay.width - 52)
        self._text(screen, 'Dies kann nicht rückgängig gemacht werden.',
                   overlay.x + 26, overlay.y + 84, 22, GREY, max_width=overlay.width - 52)
        btn_w = (overlay.width - 78) // 2
        self._confirm_yes_rect = pygame.Rect(overlay.x + 26, overlay.y + 162, btn_w, 56)
        self._confirm_no_rect = pygame.Rect(overlay.x + 52 + btn_w, overlay.y + 162, btn_w, 56)
        self._button(screen, self._confirm_yes_rect, 'Wirklich löschen', (168, 46, 46), 24, border=RED)
        self._button(screen, self._confirm_no_rect, 'Abbrechen', BTN, 24, border=BORDER)

    def draw(self, screen, ftp_info=None, status='', busy=False):
        width, height = self._screen_size(screen)
        mouse_pos = pygame.mouse.get_pos()
        screen.fill(BG)

        # Top header bar
        self._text(screen, 'Einstellungen', 28, 22, 38, WHITE)
        self._back_rect = pygame.Rect(width - 170, 18, 142, 46)
        self._button(screen, self._back_rect, 'Zurück', BTN, 23, border=BORDER)
        pygame.draw.line(screen, BORDER, (28, 76), (width - 28, 76), 1)

        # Left category sidebar
        sidebar_x = 28
        content_y = 94
        content_h = height - content_y - 24
        sidebar_w = min(280, max(200, width // 4))
        self._draw_sidebar(screen, sidebar_x, content_y, sidebar_w, content_h, mouse_pos)

        # Right content panel
        right_x = sidebar_x + sidebar_w + 24
        right_w = max(200, width - right_x - 28)

        cat_label = dict(CATEGORIES).get(self.active_category, 'Einstellungen')
        self._text(screen, cat_label, right_x, content_y + 2, 28, ACCENT)
        if self.error and self.active_category != 'ftp':
            self._text(screen, self.error, right_x + 220, content_y + 8, 20, RED,
                       max_width=right_w - 220)

        rows_y = content_y + 42
        rows_h = content_h - 42

        if self.active_category == 'ftp':
            card_h = self._draw_ftp_card(screen, right_x, rows_y, right_w, ftp_info, status, busy)
            rows_y += card_h + 16
            rows_h = max(60, rows_h - card_h - 16)
        else:
            self._refresh_rect = None
            self._delete_rect = None

        preview_h = 0
        if self.active_category == 'overlay':
            preview_h = max(240, min(420, int(content_h * 0.50)))
            self._draw_overlay_preview(screen, right_x, rows_y, right_w, preview_h)
            rows_y += preview_h + 14
            rows_h = max(120, rows_h - preview_h - 14)

        hovered_help = self._draw_settings_rows(screen, right_x, rows_y, right_w, rows_h)

        if self.dropdown_key is not None:
            self._draw_dropdown(screen, width, height, mouse_pos)
        elif hovered_help is not None and not self.confirm_delete:
            self._draw_tooltip(screen, width, height, hovered_help[0], hovered_help[1])

        if self.confirm_delete:
            self._draw_confirmation(screen, width, height)

    def _save(self, key, value):
        previous = self.config.get(key)
        self.config[key] = value
        if not write_config(self.config_path, self.config):
            self.config[key] = previous
            self.error = 'Konfiguration konnte nicht gespeichert werden.'
            return False
        self.error = ''
        self.last_changed_key = key
        return True

    def _start_edit(self, key):
        self.editing_key = key
        if key == 'camera_width':
            value = self.config.get(key, 3076)
        elif key == 'camera_height':
            value = self.config.get(key, 2314)
        else:
            value = self.config[key]
        if isinstance(value, (dict, list)):
            self.edit_text = json.dumps(value, ensure_ascii=False)
        else:
            self.edit_text = str(value)
        self.error = ''

    def _finish_edit(self, save):
        key = self.editing_key
        if key is None:
            return True
        if not save:
            self.editing_key = None
            self.edit_text = ''
            return True
        if key == 'camera_width':
            original = self.config.get(key, 3076)
        elif key == 'camera_height':
            original = self.config.get(key, 2314)
        else:
            original = self.config[key]
        try:
            if isinstance(original, bool):
                raise ValueError('boolean')
            if isinstance(original, int):
                value = int(self.edit_text)
            elif isinstance(original, float):
                value = float(self.edit_text)
            elif isinstance(original, str):
                value = self.edit_text
            else:
                value = json.loads(self.edit_text)
        except (TypeError, ValueError, json.JSONDecodeError):
            self.error = 'Ungültiger Wert für ' + key
            return False
        if not self._save(key, value):
            return False
        self.editing_key = None
        self.edit_text = ''
        return True

    def _change_value(self, key, delta=0):
        if key == 'qr_download_enabled':
            value = bool(self.config.get(key, True))
        elif key == 'camera_width':
            value = int(self.config.get(key, 3076))
        elif key == 'camera_height':
            value = int(self.config.get(key, 2314))
        else:
            value = self.config[key]
        if isinstance(value, bool):
            new_value = not value
        elif isinstance(value, int):
            new_value = value + delta
        elif isinstance(value, float):
            new_value = round(value + delta, 6)
        else:
            return True
        return 'changed' if self._save(key, new_value) else True

    def _handle_click(self, position):
        if self._back_rect is not None and self._back_rect.collidepoint(position):
            self.confirm_delete = False
            self._close_dropdown()
            return 'back'
        if self.dropdown_key is not None:
            for option, rect in self.dropdown_option_rects:
                if rect.collidepoint(position):
                    key = self.dropdown_key
                    self._close_dropdown()
                    return 'changed' if self._save(key, option) else True
            self._close_dropdown()
            return True
        if self.confirm_delete:
            if (self._confirm_yes_rect is not None and
                    self._confirm_yes_rect.collidepoint(position)):
                self.confirm_delete = False
                return 'delete_all'
            self.confirm_delete = False
            return True
        for cat_id, rect in self.category_rects.items():
            if rect.collidepoint(position):
                if self.active_category != cat_id:
                    self.active_category = cat_id
                    self.scroll = 0
                    self.error = ''
                    self.editing_key = None
                    self.edit_text = ''
                    self._close_dropdown()
                return True
        if self._refresh_rect is not None and self._refresh_rect.collidepoint(position):
            return 'refresh'
        if self._delete_rect is not None and self._delete_rect.collidepoint(position):
            self.confirm_delete = True
            self.error = ''
            return True
        if self._scroll_up_rect is not None and self._scroll_up_rect.collidepoint(position):
            self.scroll = max(0, self.scroll - 120)
            return True
        if self._scroll_down_rect is not None and self._scroll_down_rect.collidepoint(position):
            self.scroll = min(self._max_scroll, self.scroll + 120)
            return True
        if self._scroll_track_rect is not None and self._scroll_track_rect.collidepoint(position):
            if self._max_scroll > 0 and self._scroll_track_rect.height > 0:
                rel = (position[1] - self._scroll_track_rect.y) / self._scroll_track_rect.height
                self.scroll = max(0, min(self._max_scroll, int(rel * self._max_scroll)))
            return True

        for row in self.rows:
            key = row['key']
            if row['minus_rect'] is not None and row['minus_rect'].collidepoint(position):
                cur_val = self.config.get(key, 3076 if key == 'camera_width' else (2314 if key == 'camera_height' else 0))
                return self._change_value(key, -1 if isinstance(cur_val, int) else -0.1)
            if row['plus_rect'] is not None and row['plus_rect'].collidepoint(position):
                cur_val = self.config.get(key, 3076 if key == 'camera_width' else (2314 if key == 'camera_height' else 0))
                return self._change_value(key, 1 if isinstance(cur_val, int) else 0.1)
            if row['rect'].collidepoint(position):
                if key == 'qr_download_enabled' or isinstance(self.config.get(key), bool):
                    return self._change_value(key)
                if key in DROPDOWN_KEYS:
                    self.dropdown_key = key
                    self.dropdown_options = self._dropdown_options_for(key)
                    self.dropdown_anchor_rect = row['value_rect'].copy()
                    self.dropdown_scroll = 0
                    self.error = ''
                    return True
                self._start_edit(key)
                return True
        return None

    def _handle_edit_event(self, event):
        if event.type == pygame.MOUSEBUTTONUP and getattr(event, 'button', 1) == 1:
            position = getattr(event, 'pos', None)
            if position is None:
                position = pygame.mouse.get_pos()
            if (self._back_rect is not None and
                    self._back_rect.collidepoint(position)):
                self.editing_key = None
                self.edit_text = ''
                self.confirm_delete = False
                return 'back'
            self.editing_key = None
            self.edit_text = ''
            # Allow clicking directly on another category or row
            return self._handle_click(position) or True
        if event.type == getattr(pygame, 'TEXTINPUT', -1):
            self.edit_text += getattr(event, 'text', '')
            return True
        if event.type != pygame.KEYDOWN:
            return True
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            if self._finish_edit(True):
                return 'changed'
            return True
        if event.key == pygame.K_ESCAPE:
            self._finish_edit(False)
            return True
        if event.key == pygame.K_BACKSPACE:
            self.edit_text = self.edit_text[:-1]
            return True
        # Only fall back to KEYDOWN.unicode on Pygame 1.x (Pygame 2 emits TEXTINPUT).
        if not hasattr(pygame, 'TEXTINPUT'):
            character = getattr(event, 'unicode', '')
            if character and character.isprintable():
                self.edit_text += character
        return True

    def handle_event(self, event):
        if event.type == getattr(pygame, 'QUIT', -1):
            return None
        if self.editing_key is not None:
            return self._handle_edit_event(event)
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            position = getattr(event, 'pos', None)
            if position is None:
                position = pygame.mouse.get_pos()
            return self._handle_click(position)
        if event.type == getattr(pygame, 'MOUSEWHEEL', -1):
            if self.dropdown_key is not None:
                self.dropdown_scroll = max(
                    0, min(self._dropdown_max_scroll, self.dropdown_scroll - event.y * 36))
                return True
            self.scroll = max(0, min(self._max_scroll, self.scroll - event.y * 40))
            return True
        if event.type == getattr(pygame, 'MOUSEMOTION', -1):
            return True
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            if self.dropdown_key is not None:
                self._close_dropdown()
                return True
            self.confirm_delete = False
            return 'back'
        return None
