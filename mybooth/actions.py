import pygame
import pygame.gfxdraw
from pygame.locals import*
import time
import os, random, math
from mybooth.display import FONT_DIR, countdown_layout, draw_text


def load_sliced_sprites(w, h, filename):
    images = []
    master_image = pygame.image.load(os.path.join('./images',
    filename)).convert_alpha()
    master_image.set_colorkey((255,0,255))
    master_width, master_height = master_image.get_size()
    for i in range(int(master_width/w)):
        images.append(master_image.subsurface((i*w,0,w,h)))
    return images


class smoke(pygame.Rect):
    def __init__(self, location, imagefile, max_radius = 100, speed = 10, gravity = 10, nbr_of_particles = 10):
        self.width = 1
        self.height = 1
        self.image = imagefile
        self.rect = self.image.get_rect()
        self.rect.topleft = location
        self.max_radius = max_radius
        self.speed = speed
        self.gravity = gravity
        self.particles = []
        self.image = pygame.image.load(os.path.join('', imagefile)).convert_alpha()
        self.nbr_of_particles = nbr_of_particles
        for x in range(0,nbr_of_particles,1):
            pass

    def update(self, time_passed, screen):
        self.centery-=3    #You might want to increase or decrease this
        self.centerx += random.randint(-2, 2)#You might want to raise or lower this as well
        screen.blit(self.image, self.rect)

class particle(object):
    def __init__(self):
        self.speed
        self.direction
        self.imagefile
        self.gravity

    def update(self):
        pass

class SpriteAnimation(pygame.sprite.Sprite):
    def __init__(self, imagefile, img_w, img_h, initial_position, fps, loop=False):
        pygame.sprite.Sprite.__init__(self)
        self.act_frame = 0
        # create the images for the animation
        self.frames = load_sliced_sprites(img_w, img_h, imagefile)
        self.image = self.frames[0]
        self.rect = self.image.get_rect()
        self.rect.topleft = initial_position
        self.fps = fps
        self.change_time = 1.0/self.fps
        self.time = 0
        self.loop = loop
        
    def update(self, time_passed, screen):
        self.time += time_passed
        if self.time >= self.change_time:
            self.act_frame = (self.act_frame + 1) % len(self.frames)
            self.image = self.frames[self.act_frame]
            self.time = 0
        # on end of frames set status false
        if self.act_frame + 1 == len(self.frames) and not self.loop:
            screen.blit(self.image, self.rect)
            return False
        else:
            return True


class Countdown(object):
    _SUPERSAMPLE = 2

    def __init__(self, countdown_time, text_size, pos_w, pos_h, fps, screen,
                 preview_rect=None, style='clock'):
        pygame.sprite.Sprite.__init__(self)
        self.act_frame = 0
        self.frames = []
        self.screen = screen
        self.style = style if style in ('clock', 'bar') else 'clock'
        # create the images for the animation
        for x in range(max(0, int(countdown_time)), 0, -1):
            self.frames.append(str(x))
        self.frames.append(" ")
        self.fps = fps if fps > 0 else 1
        self.change_time = 1.0 / self.fps
        self.total_time = max(0.0, (len(self.frames) - 1) * self.change_time)
        self.pos_h = pos_h
        self.pos_w = pos_w
        self.time = 0
        self.elapsed = 0.0
        self.finished = False

        screen_w, screen_h = screen.get_size()
        layout = countdown_layout(screen_w, screen_h, self.style)
        self._bar_rect = layout['bar_rect']
        self._outer_radius = layout['outer_radius']
        self._inner_radius = layout['inner_radius']
        self._center_x = layout['center_x']
        self._center_y = layout['center_y']
        font_size = layout['font_size']

        self._font = pygame.font.Font(str(FONT_DIR / "Amatic-Bold.ttf"), font_size)
        text_color = (255, 255, 255) if self.style == 'bar' else (0, 0, 0)
        self._digit_surfaces = {
            label: self._font.render(label, True, text_color)
            for label in self.frames
        }
        self._bg_rect, self._bg_patch = self._capture_bg_patch(screen)
        self._base_clock = self._render_base_clock()
        wedge_hi_size = (self._inner_radius * 2 + 4) * self._SUPERSAMPLE
        self._hi_wedge_surface = self._make_alpha_surface(wedge_hi_size, wedge_hi_size)
        self.image = self._digit_surfaces[self.frames[self.act_frame]]
        self.rect = self.image.get_rect()
        self.rect.center = (self._center_x, self._center_y)

        if len(self.frames) > 1:
            self._draw_clock(screen, 0.0)

    def _capture_bg_patch(self, screen):
        if self.style == 'bar':
            raw_rect = self._bar_rect.inflate(16, 28)
        else:
            max_w = max((surf.get_width() for surf in self._digit_surfaces.values()), default=0)
            max_h = max((surf.get_height() for surf in self._digit_surfaces.values()), default=0)
            half_w = max(self._outer_radius + 6, max_w // 2 + 8)
            half_h = max(self._outer_radius + 6, max_h // 2 + 8)
            raw_rect = pygame.Rect(
                self._center_x - half_w,
                self._center_y - half_h,
                half_w * 2,
                half_h * 2,
            )
        screen_rect = screen.get_rect()
        clipped = raw_rect.clip(screen_rect) if hasattr(raw_rect, 'clip') else raw_rect
        try:
            patch = screen.subsurface(clipped).copy()
            return clipped, patch
        except Exception:
            return clipped, None

    def _make_alpha_surface(self, width, height):
        flags = getattr(pygame, 'SRCALPHA', 0)
        try:
            return pygame.Surface((width, height), flags).convert_alpha()
        except TypeError:
            return pygame.Surface((width, height)).convert_alpha()

    def _smoothscale(self, surface, size):
        if hasattr(pygame.transform, 'smoothscale'):
            return pygame.transform.smoothscale(surface, size)
        return pygame.transform.scale(surface, size)

    def _render_base_clock(self):
        diameter = self._outer_radius * 2 + 4
        scale = self._SUPERSAMPLE
        hi_size = diameter * scale
        hi_surface = self._make_alpha_surface(hi_size, hi_size)
        hi_center = hi_size // 2
        pygame.draw.circle(
            hi_surface,
            (100, 100, 100, 255),
            (hi_center, hi_center),
            self._outer_radius * scale,
        )
        return self._smoothscale(hi_surface, (diameter, diameter))

    def _render_wedge(self, progress):
        diameter = self._inner_radius * 2 + 4
        if progress <= 0.0:
            return None
        scale = self._SUPERSAMPLE
        hi_surface = self._hi_wedge_surface
        hi_surface.fill((0, 0, 0, 0))
        hi_center = hi_surface.get_width() // 2
        hi_radius = self._inner_radius * scale
        if progress >= 1.0:
            pygame.draw.circle(hi_surface, (200, 200, 200, 255),
                               (hi_center, hi_center), hi_radius)
        else:
            steps = max(2, int(math.ceil(progress * 180)))
            sweep = 2.0 * math.pi * progress
            points = [(hi_center, hi_center)]
            for idx in range(steps + 1):
                theta = -math.pi / 2.0 + sweep * (idx / steps)
                points.append((
                    hi_center + hi_radius * math.cos(theta),
                    hi_center + hi_radius * math.sin(theta),
                ))
            pygame.draw.polygon(hi_surface, (200, 200, 200, 255), points)
        return self._smoothscale(hi_surface, (diameter, diameter))

    def _draw_rounded_rect(self, surface, color, rect, width=0, radius=10):
        try:
            pygame.draw.rect(surface, color, rect, width, border_radius=radius)
        except TypeError:
            pygame.draw.rect(surface, color, rect, width)

    def _draw_bar(self, screen, progress):
        bar = self._bar_rect
        radius = max(8, bar.height // 2)
        self._draw_rounded_rect(screen, (38, 42, 52), bar, radius=radius)

        remaining = max(0.0, self.total_time - self.elapsed)
        if remaining <= 1.2:
            fill_color = (226, 86, 76)
        elif remaining <= 2.5:
            fill_color = (242, 186, 72)
        else:
            fill_color = (96, 206, 132)

        fill_w = int(bar.width * progress)
        if fill_w > 0:
            fill_rect = pygame.Rect(bar.x, bar.y, max(min(bar.width, fill_w), bar.height), bar.height)
            fill_rect.width = min(bar.width, max(fill_w, 8))
            self._draw_rounded_rect(screen, fill_color, fill_rect, radius=radius)

        self._draw_rounded_rect(screen, (220, 224, 232), bar, 2, radius=radius)

        label = self.frames[self.act_frame]
        if label.strip():
            self.image = self._digit_surfaces.get(label)
            if self.image is None:
                self.image = self._font.render(label, True, (255, 255, 255))
                self._digit_surfaces[label] = self.image
            text_x = bar.centerx - self.image.get_width() // 2
            text_y = bar.centery - self.image.get_height() // 2
            # Subtle dark shadow for contrast over bright fill colors
            shadow = self._font.render(label, True, (0, 0, 0))
            screen.blit(shadow, (text_x + 2, text_y + 2))
            self.rect = pygame.Rect(text_x, text_y,
                                    self.image.get_width(), self.image.get_height())
            screen.blit(self.image, (text_x, text_y))

    def _draw_clock(self, screen, progress=None):
        if progress is None:
            progress = (self.act_frame / (len(self.frames) - 1)
                        if len(self.frames) > 1 else 1.0)
        progress = min(1.0, max(0.0, progress))

        if self._bg_patch is not None:
            screen.blit(self._bg_patch, (self._bg_rect.x, self._bg_rect.y))

        if self.style == 'bar':
            self._draw_bar(screen, progress)
            return

        outer_half = self._base_clock.get_width() // 2
        screen.blit(self._base_clock,
                    (self._center_x - outer_half, self._center_y - outer_half))

        wedge = self._render_wedge(progress)
        if wedge is not None:
            inner_half = wedge.get_width() // 2
            screen.blit(wedge,
                        (self._center_x - inner_half, self._center_y - inner_half))

        label = self.frames[self.act_frame]
        self.image = self._digit_surfaces.get(label)
        if self.image is None:
            self.image = self._font.render(label, True, (0, 0, 0))
            self._digit_surfaces[label] = self.image
        if label.strip():
            text_x = self._center_x - self.image.get_width() // 2
            text_y = self._center_y - self.image.get_height() // 2
            self.rect = pygame.Rect(text_x, text_y,
                                    self.image.get_width(), self.image.get_height())
            screen.blit(self.image, (text_x, text_y))

    def update(self, time_passed, screen):
        if len(self.frames) <= 1 or self.total_time <= 0:
            self.finished = True
            return False

        self.elapsed += max(0.0, time_passed)
        self.act_frame = min(int(self.elapsed / self.change_time), len(self.frames) - 1)
        progress = min(1.0, self.elapsed / self.total_time)
        self._draw_clock(screen, progress)

        if self.act_frame >= len(self.frames) - 1 or self.elapsed >= self.total_time:
            self.finished = True
            return False
        return True
 
        

