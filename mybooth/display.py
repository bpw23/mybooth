import os
import time
from pathlib import Path

import pygame
from pygame.locals import*
from PIL import Image
from mybooth.utils import net_ctl, path_to_usb_drive, get_wifi_ssid, get_usb_drive_info
from mybooth.settings import SettingsView, format_bytes


BASE_DIR = Path(__file__).resolve().parent.parent
FONT_DIR = BASE_DIR / "fonts"
IMAGE_DIR = BASE_DIR / "images"


def load_image(filename, w=0, h=0): 
    '''Load images with scaling and converting alpha
    '''       
    image = pygame.image.load(str(IMAGE_DIR / filename)).convert_alpha()
    if w > 0 and h > 0:     #scale image if value set
        image = pygame.transform.scale(image, (w,h))
    return image


def _picture_from_pillow(filename, size=None):
    with Image.open(filename) as pil_img:
        rgb_img = pil_img.convert("RGB")
        if size is not None:
            try:
                resample = Image.Resampling.LANCZOS
            except AttributeError:
                resample = Image.LANCZOS
            rgb_img = rgb_img.resize(size, resample)
        return pygame.image.fromstring(rgb_img.tobytes(), rgb_img.size, rgb_img.mode)
 

def blit_image(filename, surface, pos_x, pos_y, w=0, h=0): 
    '''Load images with scaling and converting alpha
    '''       
    image = pygame.image.load(str(IMAGE_DIR / filename)).convert_alpha()
    if w > 0 and h > 0:     #scale image if value set
        image = pygame.transform.scale(image, (w,h))
    surface.blit(image, (pos_x,pos_y))
    return pygame.Rect(pos_x, pos_y,image.get_width(),image.get_height())
    
    
def _draw_rounded_rect(surface, color, rect, width=0, radius=8):
    try:
        pygame.draw.rect(surface, color, rect, width, border_radius=radius)
    except TypeError:
        pygame.draw.rect(surface, color, rect, width)


def _surface_size(surface):
    try:
        return surface.get_size()
    except AttributeError:
        info = pygame.display.Info()
        return info.current_w, info.current_h


def _make_font(fontfile, size):
    size = max(12, int(size))
    if fontfile == "":
        return pygame.font.SysFont("", size)
    return pygame.font.Font(str(FONT_DIR / fontfile), size)


def layout_scale(w, h):
    return min(max(1, w) / 1440.0, max(1, h) / 900.0)


def countdown_layout(w, h, style='clock'):
    """Return resolution-dependent preview rect and countdown geometry."""
    scale = layout_scale(w, h)
    margin_x = max(20, int(w * 0.03))
    top_y = max(10, int(h * 0.015))
    bottom_margin = max(10, int(h * 0.015))
    gap = max(8, int(h * 0.015))

    if style == 'bar':
        preview_h = max(140, int(h * 0.77))
        preview_w = min(max(200, w - 2 * margin_x), int(preview_h * 1.5))
        preview_rect = pygame.Rect((w - preview_w) // 2, top_y, preview_w, preview_h)

        bottom_top = preview_rect.bottom + gap
        avail_h = max(56, h - bottom_top - bottom_margin)
        bar_left = int(w * 0.27)
        bar_right = int(w * 0.85)
        bar_w = max(160, bar_right - bar_left)
        bar_h = max(28, min(int(58 * scale), avail_h - 14))
        bar_y = bottom_top + (avail_h - bar_h) // 2
        bar_rect = pygame.Rect(bar_left, bar_y, bar_w, bar_h)

        outer_radius = max(38, min(int(96 * scale), int((avail_h - 6) / 2)))
        inner_radius = max(32, int(outer_radius * (120.0 / 126.0)))
        center_y = bottom_top + avail_h // 2
        font_size = max(57, int(bar_h * 1.89))
    else:
        # Variant C: larger preview (~76% height) with the round clock slightly overlapping the bottom edge.
        preview_h = max(140, int(h * 0.76))
        preview_w = min(max(200, w - 2 * margin_x), int(preview_h * 1.5))
        preview_rect = pygame.Rect((w - preview_w) // 2, top_y, preview_w, preview_h)

        bottom_top = preview_rect.bottom + gap
        avail_h = max(70, h - bottom_top - bottom_margin)
        outer_radius = max(48, min(int(120 * scale), int(h * 0.14), int(w * 0.13)))
        inner_radius = max(40, int(outer_radius * (120.0 / 126.0)))
        center_y = h - outer_radius - bottom_margin
        bar_rect = pygame.Rect(int(w * 0.27), h - max(36, int(52 * scale)) - bottom_margin,
                               max(160, int(w * 0.58)), max(28, int(52 * scale)))
        font_size = max(48, int(outer_radius * (220.0 / 126.0)))

    return {
        'style': style,
        'scale': scale,
        'preview_rect': preview_rect,
        'bar_rect': bar_rect,
        'center_x': w // 2,
        'center_y': center_y,
        'outer_radius': outer_radius,
        'inner_radius': inner_radius,
        'font_size': font_size,
        'bottom_top': bottom_top,
        'avail_h': avail_h,
    }


def draw_text(text, fontfile, size, color, position_x, position_y, on_surface):
    '''Draw text on surface
    '''
    w, _ = _surface_size(on_surface)
    font_art = _make_font(fontfile, size)
    rendered = font_art.render(str(text), 1, color)
    if isinstance(position_x, str):
        if position_x == "center":
            position_x = int((w - rendered.get_width()) / 2)
        elif position_x == "right":
            position_x = int(w - rendered.get_width())
        else:
            position_x = 0
    on_surface.blit(rendered, (int(position_x), int(position_y)))
    return rendered


class draw_hud(object):
    BAR_HEIGHT = 52
    _BG_COLOR = (22, 24, 30, 242)
    _BORDER_COLOR = (62, 69, 86)
    _PILL_BG = (36, 40, 50)
    _PILL_BORDER = (62, 69, 86)
    _BTN_BG = (42, 47, 58)
    _BTN_BORDER = (78, 86, 106)
    _ACCENT = (255, 206, 102)
    _TEXT = (240, 242, 246)
    _MUTED = (160, 168, 184)

    def __init__(self, screen, fpsClock, State_Machine, net, camera, object_areas):
        self.screen = screen
        self.fpsClock = fpsClock
        self.w, _ = _surface_size(screen)
        self.s = self._create_bar_surface(self.w)
        self.State_Machine = State_Machine
        self.net = net
        self.camera = camera
        self.object_areas = object_areas
        self.pic_camera = load_image("camera.png", 28, 28)
        self.pic_camera_search = load_image("camera_search.png", 28, 28)
        self.pic_usb_connected = load_image("usb_connected.png", 28, 28)
        self.pic_usb_disconnected = load_image("usb_disconnected.png", 28, 28)
        self.pic_wlan_connected = load_image("wlan_connected.png", 28, 28)
        self.pic_wlan_disconnected = load_image("wlan_disconnected.png", 28, 28)
        self.pic_shutdown = load_image("shutdown.png", 26, 26)
        self.pic_settings = load_image("camera2.png", 26, 26)
        self.pic_btn_left = load_image("arrow_down_left.png", 24, 24)
        self.pic_btn_down = load_image("arrow_down.png", 24, 24)
        self.pic_btn_right = load_image("arrow_down_right.png", 24, 24)
        self._fonts = {}
        self._icon_power = self._build_power_icon(24, self._TEXT)
        self._icon_gear = self._build_gear_icon(24, self._ACCENT)
        self._icon_help = self._build_help_icon(24, self._ACCENT)
        self._icon_arrow_left = self._build_arrow_icon(22, 'left', self._TEXT)
        self._icon_arrow_down = self._build_arrow_icon(22, 'down', self._TEXT)
        self._icon_arrow_right = self._build_arrow_icon(22, 'right', self._TEXT)
        self._icon_camera = self._build_camera_icon(24, self._TEXT)
        self._icon_wifi_on = self._build_wifi_icon(24, True)
        self._icon_wifi_off = self._build_wifi_icon(24, False)
        self.shutdown_rect = pygame.Rect(10, 7, 38, 38)
        self.settings_rect = pygame.Rect(56, 7, 152, 38)
        self.help_rect = pygame.Rect(216, 7, 38, 38)
        self.usb_pill_rect = None
        self.gpio_left_rect = pygame.Rect(self.w - 224, 7, 34, 38)
        self.gpio_down_rect = pygame.Rect(self.w - 186, 7, 34, 38)
        self.gpio_right_rect = pygame.Rect(self.w - 148, 7, 34, 38)
        self.cam_rect = pygame.Rect(self.w - 92, 7, 38, 38)
        self.wlan_rect = pygame.Rect(self.w - 48, 7, 38, 38)
        self.help_open = False
        self.help_panel_rect = None
        self.help_close_rect = None
        self.usb_open = False
        self.usb_info = None
        self._usb_info_updated_at = 0.0
        self.usb_panel_rect = None
        self.usb_close_rect = None
        self.wifi_open = False
        self.wifi_text = ''
        self.wifi_panel_rect = None
        self.wifi_close_rect = None
        self.wifi_until = 0
        self.help_entries = (
            ('Enter', 'Foto aufnehmen (Start / Hauptbildschirm)'),
            ('D', 'Debugleiste und Mauszeiger umschalten'),
            ('F', 'Vollbildmodus umschalten'),
            ('Esc', 'Beenden (Einstellungen / Hilfe / USB: schließen)'),
            ('Beliebige Taste', 'USB-Hinweis beim Start überspringen'),
            ('Button 16 / ↓', 'Foto aufnehmen / QR-Download starten'),
            ('Button 18 / →', 'Rechte Hardware-Taste simulieren'),
            ('Button 22 / ←', "Zurück zu 'Foto aufnehmen'"),
            ('Mausrad', 'In Einstellungen scrollen'),
        )
        self._update_layout(self.w)

    def _create_bar_surface(self, width):
        flags = getattr(pygame, 'SRCALPHA', 0)
        try:
            return pygame.Surface((max(1, width), self.BAR_HEIGHT), flags).convert_alpha()
        except TypeError:
            return pygame.Surface((max(1, width), self.BAR_HEIGHT)).convert_alpha()

    def _font(self, size):
        if size not in self._fonts:
            self._fonts[size] = pygame.font.SysFont("", size)
        return self._fonts[size]

    def _update_layout(self, width):
        self.w = width
        y = (self.BAR_HEIGHT - 38) // 2
        self.shutdown_rect = pygame.Rect(10, y, 38, 38)
        self.settings_rect = pygame.Rect(56, y, 148, 38)
        self.help_rect = pygame.Rect(212, y, 38, 38)
        self.wlan_rect = pygame.Rect(width - 48, y, 38, 38)
        self.cam_rect = pygame.Rect(width - 92, y, 38, 38)
        self.gpio_right_rect = pygame.Rect(width - 138, y, 34, 38)
        self.gpio_down_rect = pygame.Rect(width - 176, y, 34, 38)
        self.gpio_left_rect = pygame.Rect(width - 214, y, 34, 38)

    def _refresh_usb_info(self, force=False):
        now = time.monotonic()
        if force or self.usb_info is None or (now - self._usb_info_updated_at) >= 5.0:
            self.usb_info = get_usb_drive_info()
            self._usb_info_updated_at = now
        return self.usb_info

    def show_wifi(self):
        if self.wifi_open:
            self.wifi_open = False
            return
        ssid = get_wifi_ssid()
        self.wifi_text = ssid if ssid else ''
        self.wifi_open = True
        self.help_open = False
        self.usb_open = False

    def close_wifi(self):
        self.wifi_open = False

    def toggle_help(self):
        self.help_open = not self.help_open
        if self.help_open:
            self.usb_open = False
            self.wifi_open = False

    def close_help(self):
        self.help_open = False

    def toggle_usb(self):
        if self.usb_open:
            self.usb_open = False
        else:
            self._refresh_usb_info(force=True)
            self.usb_open = True
            self.help_open = False
            self.wifi_open = False

    def close_usb(self):
        self.usb_open = False

    def popup_open(self):
        return self.help_open or self.usb_open or self.wifi_open

    def _close_popups(self):
        self.close_help()
        self.close_usb()
        self.close_wifi()

    def handle_event(self, event):
        """Handle popup events before state-specific input handling."""
        if not self.popup_open():
            return False

        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self._close_popups()
            return True
        if event.type == pygame.MOUSEBUTTONDOWN:
            return True
        if event.type != pygame.MOUSEBUTTONUP:
            return False
        if event.button != 1:
            return True

        if self.wifi_open:
            panel_rect = self.wifi_panel_rect
            close_rect = self.wifi_close_rect
            close_popup = self.close_wifi
            toggle_rect = self.wlan_rect
        elif self.usb_open:
            panel_rect = self.usb_panel_rect
            close_rect = self.usb_close_rect
            close_popup = self.close_usb
            toggle_rect = self.usb_pill_rect
        else:
            panel_rect = self.help_panel_rect
            close_rect = self.help_close_rect
            close_popup = self.close_help
            toggle_rect = self.help_rect

        if close_rect is not None and close_rect.collidepoint(event.pos):
            close_popup()
            return True
        if panel_rect is not None and panel_rect.collidepoint(event.pos):
            return True

        close_popup()
        # Do not immediately reopen a popup through its active toggle button.
        if toggle_rect is not None and toggle_rect.collidepoint(event.pos):
            return True
        return False

    def _sys_font(self, size):
        if size not in self._sys_fonts:
            self._sys_fonts[size] = pygame.font.SysFont("", size)
        return self._sys_fonts[size]

    def _sync_width(self):
        current_w, _ = _surface_size(self.screen)
        if current_w > 0 and current_w != self.w:
            self.w = current_w
            self.s = pygame.Surface((self.w, self.BAR_HEIGHT)).convert_alpha()
            self.usb_rect = pygame.Rect(self.w - 146, 8, 40, 40)
            self.cam_rect = pygame.Rect(self.w - 98, 8, 40, 40)
            self.wlan_rect = pygame.Rect(self.w - 50, 8, 40, 40)

    def _draw_popup_frame(self, title, panel_w, panel_h, mouse_pos):
        w, h = _surface_size(self.screen)
        panel_w = min(panel_w, max(260, w - 32))
        panel_h = min(panel_h, max(160, h - self.BAR_HEIGHT - 32))
        panel_x = (w - panel_w) // 2
        panel_y = min(self.BAR_HEIGHT + 16, max(self.BAR_HEIGHT + 10, (h - panel_h) // 2))
        panel_rect = pygame.Rect(panel_x, panel_y, panel_w, panel_h)

        # Subtle drop shadow
        shadow_rect = panel_rect.move(0, 4)
        _draw_rounded_rect(self.screen, (8, 10, 14), shadow_rect, radius=12)
        _draw_rounded_rect(self.screen, (26, 29, 36), panel_rect, radius=12)
        _draw_rounded_rect(self.screen, (84, 92, 112), panel_rect, 2, radius=12)

        draw_text(title, '', 28, self._ACCENT,
                  panel_x + 22, panel_y + 18, self.screen)

        close_rect = pygame.Rect(panel_x + panel_w - 46, panel_y + 12, 34, 34)
        close_hovered = close_rect.collidepoint(mouse_pos)
        self._draw_button_bg(
            self.screen, close_rect, close_hovered,
            base_color=(56, 62, 74), base_border=(110, 118, 136),
            hover_color=(210, 74, 64), hover_border=(255, 165, 155),
            radius=8)
        close_surf = self._font(24).render('X', 1, (255, 255, 255))
        self.screen.blit(close_surf, (
            close_rect.x + (close_rect.width - close_surf.get_width()) // 2,
            close_rect.y + (close_rect.height - close_surf.get_height()) // 2))

        pygame.draw.line(self.screen, (68, 74, 90),
                         (panel_x + 20, panel_y + 56),
                         (panel_x + panel_w - 20, panel_y + 56), 1)
        return panel_rect, close_rect

    def _draw_button_bg(self, surface, rect, hovered, base_color=None,
                        base_border=None, hover_color=(72, 82, 102),
                        hover_border=(255, 206, 102), radius=8):
        if hovered:
            _draw_rounded_rect(surface, hover_color, rect, radius=radius)
            _draw_rounded_rect(surface, hover_border, rect, 2, radius=radius)
        elif base_color is not None:
            _draw_rounded_rect(surface, base_color, rect, radius=radius)
            if base_border is not None:
                _draw_rounded_rect(surface, base_border, rect, 1, radius=radius)

    def _draw_pill(self, surface, x, y, h, parts):
        """Draw a rounded info pill with a list of (text, color) segments."""
        font = self._font(21)
        rendered = [(font.render(text, True, color), color) for text, color in parts]
        pad_x = 12
        gap = 8
        total_w = pad_x * 2 + sum(surf.get_width() for surf, _ in rendered) + gap * max(0, len(rendered) - 1)
        rect = pygame.Rect(x, y, total_w, h)
        _draw_rounded_rect(surface, self._PILL_BG, rect, radius=8)
        _draw_rounded_rect(surface, self._PILL_BORDER, rect, 1, radius=8)
        cur_x = x + pad_x
        for surf, _ in rendered:
            surface.blit(surf, (cur_x, y + (h - surf.get_height()) // 2))
            cur_x += surf.get_width() + gap
        return rect

    def _draw_wifi_window(self, mouse_pos):
        w, _ = _surface_size(self.screen)
        panel_w = min(500, w - 40)
        panel_h = 170
        self.wifi_panel_rect, self.wifi_close_rect = self._draw_popup_frame(
            'WLAN-Informationen', panel_w, panel_h, mouse_pos)
        panel_x = self.wifi_panel_rect.x
        panel_y = self.wifi_panel_rect.y
        connected = self.net.check_connection()

        if self.wifi_text:
            draw_text('Netzwerk (SSID):', '', 22, self._ACCENT, panel_x + 24, panel_y + 74, self.screen)
            draw_text(self.wifi_text[:40], '', 22, self._TEXT, panel_x + 195, panel_y + 74, self.screen)
        else:
            draw_text('Kein WLAN verbunden', '', 24, self._ACCENT, panel_x + 24, panel_y + 74, self.screen)

        status_label = 'Internetverbindung aktiv' if connected else 'Keine Internetverbindung'
        status_color = (96, 200, 128) if connected else (224, 92, 82)
        draw_text('Status:', '', 22, self._ACCENT, panel_x + 24, panel_y + 110, self.screen)
        draw_text(status_label, '', 22, status_color, panel_x + 195, panel_y + 110, self.screen)

    def _draw_help_window(self, mouse_pos):
        w, _ = _surface_size(self.screen)
        panel_w = min(700, w - 40)
        row_h = 34
        panel_h = 104 + len(self.help_entries) * row_h
        self.help_panel_rect, self.help_close_rect = self._draw_popup_frame(
            'Tastenbelegung & Steuerung', panel_w, panel_h, mouse_pos)
        panel_x = self.help_panel_rect.x
        panel_y = self.help_panel_rect.y

        y = panel_y + 70
        key_col_w = min(210, self.help_panel_rect.width // 3)
        for key_label, description in self.help_entries:
            draw_text(key_label, '', 22, self._ACCENT,
                      panel_x + 24, y, self.screen)
            draw_text(description, '', 22, self._TEXT,
                      panel_x + 24 + key_col_w, y, self.screen)
            y += row_h

        draw_text('Klick auf ? oder X (bzw. außerhalb) schließt dieses Fenster.', '', 18,
                  self._MUTED, panel_x + 24, panel_y + self.help_panel_rect.height - 28, self.screen)

    def _draw_usb_window(self, mouse_pos):
        info = self.usb_info or self._refresh_usb_info(force=True)
        w, _ = _surface_size(self.screen)
        panel_w = min(560, w - 40)
        panel_h = 304 if info.get('connected') else 185
        self.usb_panel_rect, self.usb_close_rect = self._draw_popup_frame(
            'USB-Stick Informationen', panel_w, panel_h, mouse_pos)
        panel_x = self.usb_panel_rect.x
        panel_y = self.usb_panel_rect.y

        if not info.get('connected'):
            draw_text('Kein beschreibbarer USB-Stick verbunden.', '', 24,
                      self._ACCENT, panel_x + 24, panel_y + 76, self.screen)
            draw_text(self.State_Machine.path_to_pics, '', 21,
                      self._MUTED, panel_x + 24, panel_y + 114, self.screen)
            return

        total = info.get('total_bytes')
        used = info.get('used_bytes')
        free = info.get('free_bytes')
        image_count = info.get('image_count', 0)
        file_count = info.get('file_count', 0)
        used_text = format_bytes(used)
        if total and used is not None and total > 0:
            pct = int(round(used * 100 / total))
            used_text = f'{used_text} ({pct} %)'

        rows = (
            ('Stick:', info.get('name', '-')),
            ('Anzahl Bilder:', str(image_count)),
            ('Dateien gesamt:', str(file_count)),
            ('Speicherverbrauch:', used_text),
            ('Speichergröße:', format_bytes(total)),
            ('Freier Speicher:', format_bytes(free)),
        )
        y = panel_y + 72
        for label, value in rows:
            draw_text(label, '', 22, self._ACCENT, panel_x + 24, y, self.screen)
            draw_text(value, '', 22, self._TEXT, panel_x + 215, y, self.screen)
            y += 31

        if total and used is not None and total > 0:
            ratio = max(0.0, min(1.0, used / total))
            bar_rect = pygame.Rect(panel_x + 24, panel_y + self.usb_panel_rect.height - 30,
                                   self.usb_panel_rect.width - 48, 14)
            _draw_rounded_rect(self.screen, (48, 52, 62), bar_rect, radius=7)
            fill_w = max(0, min(bar_rect.width, int(bar_rect.width * ratio)))
            if fill_w > 0:
                if ratio >= 0.9:
                    fill_color = (224, 92, 82)
                elif ratio >= 0.75:
                    fill_color = (238, 184, 72)
                else:
                    fill_color = (96, 200, 128)
                _draw_rounded_rect(
                    self.screen, fill_color,
                    pygame.Rect(bar_rect.x, bar_rect.y, fill_w, bar_rect.height),
                    radius=7)
            _draw_rounded_rect(self.screen, (112, 120, 140), bar_rect, 1, radius=7)

    def _usb_summary_parts(self):
        info = self._refresh_usb_info()
        if not info.get('connected'):
            return [('USB:', self._MUTED), ('kein Stick', (220, 120, 110))]
        parts = [
            ('USB:', self._ACCENT),
            (f"{info.get('image_count', 0)} Bilder", self._TEXT),
        ]
        used = info.get('used_bytes')
        total = info.get('total_bytes')
        if used is not None and total:
            parts.append(('·', self._MUTED))
            parts.append((f"{format_bytes(used)}/{format_bytes(total)}", self._TEXT))
        return parts

    def _draw_info_card(self, rect, label, value, value_color=(242, 245, 250)):
        pygame.draw.rect(self.s, (38, 42, 52), rect)
        pygame.draw.rect(self.s, (62, 68, 82), rect, 1)
        label_surf = self._sys_font(17).render(label, 1, (152, 164, 184))
        value_surf = self._sys_font(23).render(value, 1, value_color)
        self.s.blit(label_surf, (rect.x + 10, rect.y + 5))
        self.s.blit(value_surf, (rect.x + 10, rect.y + 21))

    def _blit_centered_icon(self, icon, rect):
        self.s.blit(icon, (
            rect.x + (rect.width - icon.get_width()) // 2,
            rect.y + (rect.height - icon.get_height()) // 2))

    @staticmethod
    def _hi_surface(size, scale=6):
        hi = size * scale
        flags = getattr(pygame, 'SRCALPHA', 0)
        try:
            surf = pygame.Surface((hi, hi), flags).convert_alpha()
        except TypeError:
            surf = pygame.Surface((hi, hi)).convert_alpha()
        surf.fill((0, 0, 0, 0))
        return surf, hi, scale

    @staticmethod
    def _finalize_icon(surf, size):
        return pygame.transform.smoothscale(surf, (size, size))

    def _build_power_icon(self, size, color):
        surf, hi, s = self._hi_surface(size)
        cx, cy = hi // 2, int(hi * 0.54)
        r = int(hi * 0.31)
        stroke = max(2, int(2.2 * s))
        import math
        pts = []
        start_deg, end_deg = -52, 232
        for deg in range(start_deg, end_deg + 1, 4):
            rad = math.radians(deg)
            pts.append((cx + r * math.cos(rad), cy + r * math.sin(rad)))
        pygame.draw.lines(surf, color, False, pts, stroke)
        pygame.draw.line(surf, color, (cx, int(hi * 0.14)), (cx, int(hi * 0.48)), stroke)
        return self._finalize_icon(surf, size)

    def _build_gear_icon(self, size, color):
        import math
        surf, hi, s = self._hi_surface(size)
        cx, cy = hi / 2.0, hi / 2.0
        r_outer = hi * 0.40
        r_root = hi * 0.30
        r_hole = hi * 0.14
        teeth = 8
        pts = []
        for i in range(teeth):
            base = (2.0 * math.pi * i) / teeth
            step = (2.0 * math.pi) / teeth
            for frac, rad in (
                (0.00, r_root),
                (0.18, r_root),
                (0.28, r_outer),
                (0.56, r_outer),
                (0.66, r_root),
                (0.84, r_root),
            ):
                ang = base + step * frac
                pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
        pygame.draw.polygon(surf, color, pts)
        pygame.draw.circle(surf, (0, 0, 0, 0), (int(round(cx)), int(round(cy))), int(round(r_hole)))
        return self._finalize_icon(surf, size)

    def _build_help_icon(self, size, color):
        surf, hi, s = self._hi_surface(size)
        cx, cy = hi // 2, hi // 2
        r = int(hi * 0.42)
        stroke = max(2, int(1.8 * s))
        pygame.draw.circle(surf, color, (cx, cy), r, stroke)
        q_font = pygame.font.SysFont('', int(hi * 0.66), bold=True)
        q_surf = q_font.render('?', True, color)
        surf.blit(q_surf, ((hi - q_surf.get_width()) // 2, (hi - q_surf.get_height()) // 2 + int(s * 0.2)))
        return self._finalize_icon(surf, size)

    def _build_arrow_icon(self, size, direction, color):
        surf, hi, s = self._hi_surface(size)
        stroke = max(2, int(2.2 * s))
        cx, cy = hi // 2, hi // 2
        if direction == 'left':
            shaft = ((int(hi * 0.76), cy), (int(hi * 0.26), cy))
            head = [(int(hi * 0.44), int(hi * 0.28)), (int(hi * 0.24), cy), (int(hi * 0.44), int(hi * 0.72))]
        elif direction == 'right':
            shaft = ((int(hi * 0.24), cy), (int(hi * 0.74), cy))
            head = [(int(hi * 0.56), int(hi * 0.28)), (int(hi * 0.76), cy), (int(hi * 0.56), int(hi * 0.72))]
        else:  # down
            shaft = ((cx, int(hi * 0.22)), (cx, int(hi * 0.74)))
            head = [(int(hi * 0.28), int(hi * 0.56)), (cx, int(hi * 0.76)), (int(hi * 0.72), int(hi * 0.56))]
        pygame.draw.line(surf, color, shaft[0], shaft[1], stroke)
        pygame.draw.lines(surf, color, False, head, stroke)
        return self._finalize_icon(surf, size)

    def _build_camera_icon(self, size, color):
        surf, hi, s = self._hi_surface(size)
        stroke = max(2, int(1.9 * s))
        body = pygame.Rect(int(hi * 0.12), int(hi * 0.30), int(hi * 0.76), int(hi * 0.50))
        _draw_rounded_rect(surf, color, body, stroke, radius=int(hi * 0.10))
        bump_pts = [
            (int(hi * 0.30), int(hi * 0.31)),
            (int(hi * 0.38), int(hi * 0.17)),
            (int(hi * 0.62), int(hi * 0.17)),
            (int(hi * 0.70), int(hi * 0.31)),
        ]
        pygame.draw.lines(surf, color, False, bump_pts, stroke)
        pygame.draw.circle(surf, color, (hi // 2, int(hi * 0.55)), int(hi * 0.15), stroke)
        return self._finalize_icon(surf, size)

    def _build_wifi_icon(self, size, connected):
        import math
        surf, hi, s = self._hi_surface(size)
        cx, cy = hi / 2.0, hi * 0.72
        color = (240, 242, 246) if connected else (130, 138, 152)
        stroke = max(2, int(1.9 * s))
        for frac in (0.19, 0.35, 0.51):
            r = hi * frac
            pts = []
            for deg in range(-132, -47, 4):
                rad = math.radians(deg)
                pts.append((cx + math.cos(rad) * r, cy + math.sin(rad) * r))
            pygame.draw.lines(surf, color, False, pts, stroke)
        pygame.draw.circle(surf, color, (int(round(cx)), int(round(cy))), max(2, int(hi * 0.065)))
        dot_color = (96, 206, 132) if connected else (224, 92, 82)
        pygame.draw.circle(surf, dot_color, (int(hi * 0.80), int(hi * 0.22)), int(hi * 0.12))
        return self._finalize_icon(surf, size)

    def update(self):
        self._sync_width()
        mouse_pos = pygame.mouse.get_pos()
        w, _ = _surface_size(self.screen)
        if w != self.w or self.s.get_width() != w:
            self.s = self._create_bar_surface(w)
            self._update_layout(w)

        self.s.fill(self._BG_COLOR)
        pygame.draw.line(self.s, self._BORDER_COLOR,
                         (0, self.BAR_HEIGHT - 1), (self.w, self.BAR_HEIGHT - 1), 1)

        # Left action buttons (supersampled crisp icons)
        self._draw_button_bg(
            self.s, self.shutdown_rect, self.shutdown_rect.collidepoint(mouse_pos),
            base_color=self._BTN_BG, base_border=self._BTN_BORDER,
            hover_color=(180, 56, 50), hover_border=(255, 140, 130))
        self._blit_centered_icon(self._icon_power, self.shutdown_rect)

        self._draw_button_bg(
            self.s, self.settings_rect, self.settings_rect.collidepoint(mouse_pos),
            base_color=self._BTN_BG, base_border=self._BTN_BORDER)
        self.s.blit(self._icon_gear, (
            self.settings_rect.x + 10,
            self.settings_rect.y + (self.settings_rect.height - self._icon_gear.get_height()) // 2))
        settings_surf = self._font(21).render("Einstellungen", True, self._TEXT)
        self.s.blit(settings_surf, (
            self.settings_rect.x + 40,
            self.settings_rect.y + (self.settings_rect.height - settings_surf.get_height()) // 2))

        help_active = self.help_open or self.help_rect.collidepoint(mouse_pos)
        self._draw_button_bg(
            self.s, self.help_rect, help_active,
            base_color=self._BTN_BG, base_border=self._BTN_BORDER)
        self._blit_centered_icon(self._icon_help, self.help_rect)

        # Center status pills (FPS, STATE, Fotos, Kamera, USB)
        pill_y = (self.BAR_HEIGHT - 34) // 2
        cur_x = self.help_rect.right + 14
        max_right = self.gpio_left_rect.left - 12

        storage = self.camera.storage_info
        storage_text = "--/-- MB" if storage is None else f"{int(storage[0])}/{int(storage[1])} MB"
        pill_specs = [
            ('status', [
                (f"{int(self.fpsClock.get_fps())} FPS", (130, 215, 145)),
                ('|', self._MUTED),
                (str(self.State_Machine.active_state or '-'), self._TEXT),
            ]),
            ('pics', [
                ('Fotos:', self._MUTED),
                (str(self.State_Machine.pic_nr), self._TEXT),
            ]),
            ('cam', [
                ('Kam:', self._MUTED),
                (storage_text, self._TEXT),
            ]),
            ('usb', self._usb_summary_parts()),
        ]
        self.usb_pill_rect = None
        font = self._font(21)
        for name, parts in pill_specs:
            est_w = 24 + sum(font.size(t)[0] for t, _ in parts) + 8 * max(0, len(parts) - 1)
            if cur_x + est_w > max_right:
                continue
            pill_rect = self._draw_pill(self.s, cur_x, pill_y, 34, parts)
            if name == 'usb':
                self.usb_pill_rect = pill_rect
                if self.usb_open or pill_rect.collidepoint(mouse_pos):
                    _draw_rounded_rect(self.s, self._ACCENT, pill_rect, 2, radius=8)
            cur_x = pill_rect.right + 8

        # Right hardware-button simulators (Left=GPIO 22, Down=GPIO 16, Right=GPIO 18)
        for rect, icon in (
            (self.gpio_left_rect, self._icon_arrow_left),
            (self.gpio_down_rect, self._icon_arrow_down),
            (self.gpio_right_rect, self._icon_arrow_right),
        ):
            self._draw_button_bg(
                self.s, rect, rect.collidepoint(mouse_pos),
                base_color=self._BTN_BG, base_border=self._BTN_BORDER)
            self._blit_centered_icon(icon, rect)

        _draw_rounded_rect(self.s, self._PILL_BG, self.cam_rect, radius=8)
        _draw_rounded_rect(self.s, self._PILL_BORDER, self.cam_rect, 1, radius=8)
        self._blit_centered_icon(self._icon_camera, self.cam_rect)

        self._draw_button_bg(
            self.s, self.wlan_rect, self.wlan_rect.collidepoint(mouse_pos),
            base_color=self._BTN_BG, base_border=self._BTN_BORDER)
        wifi_icon = self._icon_wifi_on if self.net.check_connection() else self._icon_wifi_off
        self._blit_centered_icon(wifi_icon, self.wlan_rect)
        self.object_areas.append(self.wlan_rect.copy())

        self.screen.blit(self.s, (0, 0))

        if self.wifi_open:
            self._draw_wifi_window(mouse_pos)
        else:
            self.wifi_panel_rect = None
            self.wifi_close_rect = None
        if self.help_open:
            self._draw_help_window(mouse_pos)
        else:
            self.help_panel_rect = None
            self.help_close_rect = None
        if self.usb_open:
            self._draw_usb_window(mouse_pos)
        else:
            self.usb_panel_rect = None
            self.usb_close_rect = None


class show(object):
    def __init__(self, net, cam, object_areas, logger, config):
        self.picture = None     # actual picture to show on screen
        self.net = net
        self.cam = cam
        self.object_areas = object_areas
        self.logger = logger
        self.config = config
        self.settings_view = SettingsView(config)
        self.countdown_start_time = 0
        info = pygame.display.Info()
        self.w = info.current_w
        self.h = info.current_h
        # load original images
        self._raw_arrow_down_left = load_image("arrow_down_left.png")
        self._raw_arrow_down = load_image("arrow_down.png")
        self._raw_arrow_up = load_image("arrow_up.png")
        self.pic_process = load_image("paint.png")
        self.pic_capture_background = load_image("capture.png")
        self._scaled_cache = {}
        # picture values
        self.picture_path = None
        self._picture_screen_size = None
        self.pic_size = (0, 0)
        self.pic_format = 0

    @staticmethod
    def _scale_factor(w, h):
        return max(0.35, min(w / 1440.0, h / 900.0))

    def _get_scaled(self, key, image, size):
        size = (max(1, int(size[0])), max(1, int(size[1])))
        cache_key = (key, size)
        if cache_key not in self._scaled_cache:
            self._scaled_cache[cache_key] = pygame.transform.smoothscale(image, size)
        return self._scaled_cache[cache_key]

    def _blit_capture_bg(self, screen, w, h):
        bg = self._get_scaled('capture_bg', self.pic_capture_background, (w, h))
        screen.blit(bg, (0, 0))

    def countdown_preview_rect(self, w, h):
        style = self.config.get('countdown_style', 'clock')
        return countdown_layout(w, h, style)['preview_rect']

    def screen(self, screen, screentype, picture=None, *args):
        w, h = _surface_size(screen)
        self.w, self.h = w, h
        scale = self._scale_factor(w, h)

        if screentype == "usb_check":
            screen.fill((0, 0, 0))
            draw_text('Kein USB-Stick erkannt', 'Amatic-Bold.ttf', int(90 * scale),
                      (255, 255, 255), 'center', int(h * 0.20), screen)
            draw_text('Du kannst ohne Stick fortfahren.',
                      'Amatic-Bold.ttf', int(45 * scale), (255, 255, 255), 'center', int(h * 0.40), screen)
            draw_text('Bilder werden auf der Fotobox gespeichert.',
                      'Amatic-Bold.ttf', int(45 * scale), (255, 255, 255), 'center', int(h * 0.51), screen)
            draw_text('Beliebige Taste drücken, um fortzufahren.',
                      'Amatic-Bold.ttf', int(45 * scale), (255, 255, 255), 'center', int(h * 0.64), screen)
            draw_text('Beim Einstecken startet die App automatisch.',
                      'Amatic-Bold.ttf', int(38 * scale), (255, 255, 255), 'center', int(h * 0.77), screen)
            pygame.display.update()

        elif screentype == "startup":
            screen.fill((0, 0, 0))
            days = self.config.get('ftp_retention_days', 30)
            draw_text('Server-Speicher wird geprüft', 'Amatic-Bold.ttf', int(80 * scale),
                      (255, 255, 255), 'center', int(h * 0.28), screen)
            draw_text(f'Bilder älter als {days} Tage werden vom Server gelöscht.',
                      'Amatic-Bold.ttf', int(45 * scale), (255, 255, 255), 'center', int(h * 0.45), screen)
            draw_text('Bitte warten ...', 'Amatic-Bold.ttf', int(45 * scale),
                      (255, 255, 255), 'center', int(h * 0.56), screen)
            pygame.display.update()

        elif screentype == "init":
            font2 = _make_font("Amatic-Bold.ttf", int(115 * scale))
            screen.fill((0, 0, 0))
            arrow_size = int(130 * scale)
            arrow = self._get_scaled('arrow_down', self._raw_arrow_down, (arrow_size, arrow_size))
            screen.blit(arrow, ((w - arrow_size) // 2, h - arrow_size - int(24 * scale)))
            text_1 = font2.render("Erstes  Testbild  aufnehmen", 1, (255, 255, 255))
            text_2 = font2.render("und  Fotobox  +  Beleuchtung  einrichten", 1, (255, 255, 255))
            screen.blit(text_1, ((w - text_1.get_width()) // 2, int(h * 0.36)))
            screen.blit(text_2, ((w - text_2.get_width()) // 2, int(h * 0.36) + text_1.get_height() + int(10 * scale)))

        elif screentype == "main":
            self.picture = None
            self.picture_path = None
            font2 = _make_font("Amatic-Bold.ttf", int(190 * scale))
            screen.fill((0, 0, 0))
            arrow_size = int(130 * scale)
            arrow = self._get_scaled('arrow_down', self._raw_arrow_down, (arrow_size, arrow_size))
            screen.blit(arrow, ((w - arrow_size) // 2, h - arrow_size - int(20 * scale)))
            text_main = font2.render("Foto  aufnehmen", 1, (255, 255, 255))
            screen.blit(text_main, ((w - text_main.get_width()) // 2, (h - text_main.get_height()) // 2))
            if len(args) > 0 and args[0] == "onlyqr" and self.config.get("qr_download_enabled", True):
                draw_text(
                    "Sie  benötigen  eine  QR-Code  Scanner  App  auf  ihrem  Handy  um  die  Bilder  herunter  zu  laden!",
                    "Amatic-Bold.ttf", int(46 * scale), (255, 165, 9), "center", int(h * 0.12), screen)

        elif screentype == "take_photo":
            screen.fill((0, 0, 0))
            self._blit_capture_bg(screen, w, h)
            arrow_size = int(180 * scale)
            arrow = self._get_scaled('arrow_up', self._raw_arrow_up, (arrow_size, arrow_size))
            screen.blit(arrow, ((w - arrow_size) // 2, int(10 * scale)))
            draw_text("Lächeln", "Amatic-Bold.ttf", int(420 * scale),
                      (255, 255, 255), "center", int(h * 0.16), screen)
            pygame.display.update()  # needed, cause the main loop is interrupted

        elif screentype == "countdown":
            screen.fill((0, 0, 0))
            self._blit_capture_bg(screen, w, h)
            preview_rect = self.countdown_preview_rect(w, h)
            pygame.draw.rect(screen, (255, 255, 255), preview_rect)

        elif screentype == "processing":
            screen.fill((0, 0, 0))
            proc_w = int(self.pic_process.get_width() * scale)
            proc_h = int(self.pic_process.get_height() * scale)
            proc = self._get_scaled('process', self.pic_process, (proc_w, proc_h))
            screen.blit(proc, ((w - proc_w) // 2, int(h * 0.22)))
            draw_text(f"Foto {picture}", "Amatic-Bold.ttf", int(60 * scale),
                      (180, 180, 180), "center", int(h * 0.88), screen)
            draw_text("Bearbeite Foto", "Amatic-Bold.ttf", int(150 * scale),
                      (255, 255, 255), "center", int(h * 0.55), screen)
            pygame.display.update()  # needed, cause the main loop is interrupted

        elif screentype == "settings":
            ftp_info = picture if isinstance(picture, dict) else None
            status = args[0] if len(args) > 0 else ''
            busy = args[1] if len(args) > 1 else False
            self.settings_view.draw(screen, ftp_info, status, busy)

        elif screentype == "show":
            if (self.picture is None or self.picture_path != picture or
                    self._picture_screen_size != (w, h)):
                self.logger.info("SHOW: load pic " + str(picture))
                try:
                    raw_pic = pygame.image.load(picture)
                except Exception as exc:
                    self.logger.warning(f"SHOW: pygame.image.load failed ({exc}); using Pillow fallback")
                    raw_pic = _picture_from_pillow(picture)
                self.picture_path = picture
                self._picture_screen_size = (w, h)
                raw_size = raw_pic.get_rect().size
                if raw_size[1] <= 0 or h <= 0:
                    raise ValueError(f"Invalid picture or screen size: {raw_size}, h={h}")
                self.pic_format = raw_size[0] / raw_size[1]
                self.logger.debug(f"pic size: {raw_size}")
                target_h = max(1, int(h * 0.68))
                target_w = max(1, int(target_h * self.pic_format))
                if target_w > int(w * 0.94):
                    target_w = max(1, int(w * 0.94))
                    target_h = max(1, int(target_w / self.pic_format))
                try:
                    self.picture = pygame.transform.smoothscale(raw_pic, (target_w, target_h))
                except Exception as smooth_exc:
                    self.logger.warning(f"SHOW: smoothscale failed ({smooth_exc}); trying scale fallback")
                    try:
                        self.picture = pygame.transform.scale(raw_pic, (target_w, target_h))
                    except Exception as scale_exc:
                        self.logger.warning(f"SHOW: pygame scaling failed ({scale_exc}); using Pillow fallback")
                        self.picture = _picture_from_pillow(picture, (target_w, target_h))
                self.pic_size = self.picture.get_rect().size

            font2 = _make_font("Amatic-Bold.ttf", int(95 * scale))
            screen.fill((0, 0, 0))
            screen.blit(self.picture, ((w - self.pic_size[0]) // 2, int(h * 0.02)))

            arrow_size = int(125 * scale)
            arrow_left = self._get_scaled('arrow_down_left', self._raw_arrow_down_left, (arrow_size, arrow_size))
            text_new = font2.render("Neues Foto aufnehmen", 1, (255, 255, 255))
            left_margin = int(w * 0.03)
            label_y = h - arrow_size - text_new.get_height() - int(16 * scale)
            screen.blit(text_new, (left_margin, label_y))
            screen.blit(arrow_left, (left_margin + int(80 * scale), h - arrow_size - int(12 * scale)))

            if self.net.check_connection() and self.config.get("qr_download_enabled", True):
                arrow_down = self._get_scaled('arrow_down', self._raw_arrow_down, (arrow_size, arrow_size))
                text_dl = font2.render("Foto  runterladen", 1, (255, 255, 255))
                screen.blit(text_dl, (w // 2, label_y))
                screen.blit(arrow_down, ((w - arrow_size) // 2, h - arrow_size - int(12 * scale)))

            if len(args) > 0 and self.config.get("show_picture_index", False):
                idx_surf = _make_font("Amatic-Bold.ttf", int(58 * scale)).render(f"Foto  {args[0]}", 1, (255, 255, 255))
                screen.blit(idx_surf, (w - idx_surf.get_width() - int(24 * scale), h - idx_surf.get_height() - int(20 * scale)))

        elif screentype == "upload":
            font = _make_font("Amatic-Bold.ttf", int(140 * scale))
            screen.fill((0, 0, 0))
            proc_w = int(self.pic_process.get_width() * scale)
            proc_h = int(self.pic_process.get_height() * scale)
            proc = self._get_scaled('process', self.pic_process, (proc_w, proc_h))
            screen.blit(proc, ((w - proc_w) // 2, int(h * 0.22)))
            txt_working = font.render("Bereite  QR-Code  für  download  vor", 1, (255, 255, 255))
            screen.blit(txt_working, ((w - txt_working.get_width()) // 2, int(h * 0.52)))
            pygame.display.update()  # needed, cause the main loop is interrupted

        elif screentype == "qr_download":
            self.logger.info("SHOW: qr download")
            head_font = _make_font("Amatic-Bold.ttf", int(88 * scale))
            btn_font = _make_font("Amatic-Bold.ttf", int(80 * scale))
            num_font = _make_font("Amatic-Bold.ttf", int(56 * scale))
            step_font = _make_font("Amatic-Bold.ttf", int(46 * scale))
            screen.fill((0, 0, 0))

            text_head = head_font.render("Foto jetzt auf dem Handy speichern", 1, (255, 255, 255))
            head_y = int(h * 0.03)
            screen.blit(text_head, ((w - text_head.get_width()) // 2, head_y))

            # Left column: large QR code on white rounded card
            qr_size = int(min(400 * scale, h * 0.48, w * 0.34))
            qr_code = pygame.image.load(os.getcwd() + "/link.png")
            qr_code = pygame.transform.smoothscale(qr_code, (qr_size, qr_size))
            pad = max(12, int(18 * scale))
            card_size = qr_size + pad * 2
            qr_card_x = int(w * 0.06)
            qr_card_y = head_y + text_head.get_height() + int(h * 0.04)
            qr_card_rect = pygame.Rect(qr_card_x, qr_card_y, card_size, card_size)
            _draw_rounded_rect(screen, (255, 255, 255), qr_card_rect, radius=16)
            screen.blit(qr_code, (qr_card_x + pad, qr_card_y + pad))

            # Right column: numbered step-by-step instructions
            days = self.config.get('ftp_retention_days', 30)
            steps = (
                ("1", "QR-Code mit der Handy-Kamera oder einer QR-App scannen."),
                ("2", "Den angezeigten Link öffnen – dein Foto erscheint im Browser."),
                ("3", "Wichtig: Das geöffnete Bild auf dem Handy speichern (lange tippen → „Bild sichern / herunterladen“)."),
                ("4", "Der QR-Code ist nur jetzt sichtbar und später nicht mehr verfügbar!"),
                ("5", f"Der Download-Link bleibt {days} Tage verfügbar und wird dann automatisch gelöscht."),
            )
            text_x = qr_card_rect.right + int(w * 0.05)
            max_text_w = max(200, w - text_x - int(w * 0.05))
            badge_size = max(36, int(56 * scale))
            text_start_x = text_x + badge_size + int(18 * scale)
            wrap_w = max(160, max_text_w - badge_size - int(18 * scale))
            cur_y = qr_card_y

            for num, body in steps:
                # Word-wrap step text to right column width
                words = body.split()
                lines = []
                current = ""
                for word in words:
                    candidate = word if not current else current + " " + word
                    if step_font.size(candidate)[0] <= wrap_w:
                        current = candidate
                    else:
                        if current:
                            lines.append(current)
                        current = word
                if current:
                    lines.append(current)

                # Highlight step 3 (save image on phone) and step 4 (only available now)
                badge_color = (255, 196, 86) if num == "3" else (70, 78, 96)
                badge_text_color = (18, 20, 26) if num == "3" else (255, 255, 255)
                text_color = (255, 224, 140) if num == "3" else (245, 245, 245)

                badge_rect = pygame.Rect(text_x, cur_y + int(4 * scale), badge_size, badge_size)
                _draw_rounded_rect(screen, badge_color, badge_rect, radius=badge_size // 2)
                num_surf = num_font.render(num, 1, badge_text_color)
                screen.blit(num_surf, (
                    badge_rect.centerx - num_surf.get_width() // 2,
                    badge_rect.centery - num_surf.get_height() // 2,
                ))

                line_y = cur_y
                line_step = step_font.get_linesize() + int(4 * scale)
                for line in lines:
                    screen.blit(step_font.render(line, 1, text_color), (text_start_x, line_y))
                    line_y += line_step

                cur_y = max(badge_rect.bottom, line_y) + int(22 * scale)

            # Bottom-left action: new photo
            arrow_size = int(125 * scale)
            arrow_left = self._get_scaled('arrow_down_left', self._raw_arrow_down_left, (arrow_size, arrow_size))
            text_new = btn_font.render("Neues Foto aufnehmen", 1, (255, 255, 255))
            left_margin = int(w * 0.03)
            screen.blit(text_new, (left_margin, h - arrow_size - text_new.get_height() - int(16 * scale)))
            screen.blit(arrow_left, (left_margin + int(80 * scale), h - arrow_size - int(12 * scale)))

        elif screentype == "error":
            font2 = _make_font("Amatic-Bold.ttf", int(120 * scale))
            screen.fill((0, 0, 0))
            text_main = font2.render("OOPS,  etwas  lief  schief", 1, (255, 255, 255))
            screen.blit(text_main, ((w - text_main.get_width()) // 2, (h - text_main.get_height()) // 2))

        elif screentype == "quit":
            font2 = _make_font("Amatic-Bold.ttf", int(120 * scale))
            screen.fill((0, 0, 0))
            text_main = font2.render("Beende  die  Fotobox...  bitte  warten", 1, (255, 255, 255))
            screen.blit(text_main, ((w - text_main.get_width()) // 2, (h - text_main.get_height()) // 2))
            pygame.display.update()  # needed, cause the main loop is quit

        elif screentype == "shutdown":
            font2 = _make_font("Amatic-Bold.ttf", int(120 * scale))
            screen.fill((0, 0, 0))
            text_main = font2.render("Beende  die  Fotobox...  bitte  warten", 1, (255, 255, 255))
            screen.blit(text_main, ((w - text_main.get_width()) // 2, (h - text_main.get_height()) // 2))
            pygame.display.update()  # needed, cause the main loop is quit

        else:
            self.logger.warning("SHOW: an undefinded screen has been called!")
                  
