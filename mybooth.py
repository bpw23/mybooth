#!/usr/bin/env python3

''' ZUM STARTEN OBEN DEN PAPIERFLIEGER ANKLICKEN !!!!
'''

import pygame
import sys
import time
from pygame.locals import*
import datetime
import os
import json
import logging
import subprocess
from pathlib import Path
from mybooth.control import init_gpio, close_gpio
from mybooth.qr_upload import gen_hash_filename, generate_qr_code, ftp_upload 
from mybooth.pic_utils import write_exif, process_pic
from mybooth.states import JobTimeout, StateMachine
from mybooth.camera import cam_ctl
from mybooth.demo_camera import DemoCamera
from mybooth.display import show, draw_hud
from mybooth.actions import SpriteAnimation, Countdown
from mybooth.utils import net_ctl, log_setup, ensure_config
    
# init values
objects = []
object_areas = []

# resolve resources relative to the project, not the caller's working directory
os.chdir(Path(__file__).resolve().parent)

# read configuration file (create default config.json if missing)
if not os.path.exists('config.json'):
    print("INFO: config.json not found - creating default configuration.")
config = ensure_config('config.json')
if config == "":
    print("ERROR: Configuration file couldn't be read or created!")
    sys.exit(-1)

# set logging
logger = log_setup()
logger.info('Starting mybooth ----------------------------------------------')

# start network check
netctl = net_ctl(logger, config['net_check_url'], config['net_check_timeout'])

# init pygame
pygame.init()
pygame.font.init()


def _show_start_splash(screen):
    w, h = screen.get_size()
    screen.fill((0, 0, 0))
    title_font = pygame.font.SysFont("", max(36, int(h * 0.065)))
    title = title_font.render("mybooth Fotobox startet ...", True, (255, 255, 255))
    screen.blit(title, ((w - title.get_width()) // 2, int(h * 0.42)))
    hint_font = pygame.font.SysFont("", max(24, int(h * 0.035)))
    hint = hint_font.render("Bitte warten ...", True, (220, 220, 220))
    screen.blit(hint, ((w - hint.get_width()) // 2, int(h * 0.42) + title.get_height() + 20))
    pygame.display.update()


# Create the pygame surface before camera initialization so the start menu gives feedback.
logger.info('SCREEN: setting up screen')
w = pygame.display.Info().current_w
h = pygame.display.Info().current_h
size = w, h
if config['start_fullscreen']:
    screen = pygame.display.set_mode((size), pygame.FULLSCREEN)
else:
    screen = pygame.display.set_mode((size))

if not pygame.display.get_init():
    logger.error("DISPLAY: screen init failed!")
    sys.exit()

pygame.display.set_caption('mybooth - a simple python photobooth app')
_show_start_splash(screen)

#loadconfig()
set_debug = config['debug_mode']
path_to_pics = str(Path.home()) + config['path_to_pics']

# Use a hardware-free demo on development systems without Raspberry Pi hardware.
demo_mode = config.get('demo_mode')
if demo_mode is None:
    demo_mode = not Path('/proc/device-tree/model').exists()
config['demo_mode'] = demo_mode

#init GPIO handling
init_gpio()

#init camera
if demo_mode:
    camera = DemoCamera(logger, config)
else:
    camera = cam_ctl(logger, config)

# set framerate setting
FPS = 60                        #frames per second setting
fpsClock = pygame.time.Clock()
MOUSE_HIDDEN_STATES = {'countdown', 'take_photo', 'processing', 'upload'}


def _mouse_visible_for_state(state, debug):
    if state == 'settings':
        return True
    if state in MOUSE_HIDDEN_STATES:
        return False
    return debug

      
# start state machine and show first screen
sm=StateMachine(screen,path_to_pics, camera, netctl, logger, objects, object_areas, config)
sm.activate("startup" if demo_mode else "usb_check")

# init overlay info bar
hud = draw_hud(screen,fpsClock, sm, netctl, camera, object_areas) 

if set_debug:      
    logger.debug(f"Display info: {pygame.display.Info()}")
    logger.debug(f"Display modes: {pygame.display.list_modes()}")

# main loop
run = True
restart = False
mouse_visible = None

try:
    while run:
        object_areas.clear()
        hud_was_open = hud.help_open or hud.usb_open or hud.wifi_open
        for event in pygame.event.get():
            if hud.handle_event(event):
                continue
            if sm.active_state == "usb_check" and not (
                    hud.help_open or hud.usb_open or hud.wifi_open) and event.type in (
                    pygame.KEYDOWN, pygame.USEREVENT,
                    pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
                sm.skip_usb_check()
                continue
            if sm.active_state == "settings" and sm.handle_event(event):
                continue
            if set_debug:
                pass              # in debug log every new event
                #logger.debug("EVENTS:" + str(event))

            if event.type == pygame.KEYDOWN:
                # debug mode on/off
                if event.key == pygame.K_d:
                    set_debug = not set_debug
                    if not set_debug:
                        hud.close_help()
                        hud.close_usb()
                        hud.close_wifi()

                # fullscreen toggle
                if event.key == pygame.K_f:
                    pygame.display.toggle_fullscreen()

            # if any mouse button is pressed
            if event.type == pygame.MOUSEBUTTONDOWN:
                # if the left button is pressed
                if event.button == 1:
                    pass

                # if the middle button is pressed
                elif event.button == 2:
                    pass

                # if the right button is pressed
                elif event.button == 3:
                    pass

                # if the wheel is turned forward
                elif event.button == 4:
                    pass

                # if the wheel is turned back
                elif event.button == 5:
                    pass

            # if any mouse button is released
            if event.type == pygame.MOUSEBUTTONUP:
                # if the left button is released
                if event.button == 1:
                    if (set_debug or sm.active_state == "init" or hud.help_open or hud.usb_open or hud.wifi_open) and sm.active_state != "settings":
                        usb_clicked = (
                            hud.usb_pill_rect is not None and hud.usb_pill_rect.collidepoint(event.pos)
                        )
                        if hud.gpio_left_rect.collidepoint(event.pos):
                            pygame.event.post(pygame.event.Event(pygame.USEREVENT, {"button": 22}))
                            continue
                        if hud.gpio_down_rect.collidepoint(event.pos):
                            pygame.event.post(pygame.event.Event(pygame.USEREVENT, {"button": 16}))
                            continue
                        if hud.gpio_right_rect.collidepoint(event.pos):
                            pygame.event.post(pygame.event.Event(pygame.USEREVENT, {"button": 18}))
                            continue
                        if hud.shutdown_rect.collidepoint(event.pos):
                            hud.close_help()
                            hud.close_usb()
                            hud.close_wifi()
                            run = False
                            continue
                        if hud.settings_rect.collidepoint(event.pos):
                            hud.close_help()
                            hud.close_usb()
                            hud.close_wifi()
                            sm.activate("settings")
                            continue
                        if hud.help_rect.collidepoint(event.pos):
                            hud.toggle_help()
                            continue
                        if usb_clicked:
                            hud.toggle_usb()
                            continue
                        if hud.wlan_rect.collidepoint(event.pos):
                            hud.show_wifi()
                            continue
                        if hud.wifi_open:
                            hud.close_wifi()
                            continue
                        if hud.help_open:
                            if (hud.help_close_rect is not None and hud.help_close_rect.collidepoint(event.pos)) or (
                                    hud.help_panel_rect is not None and not hud.help_panel_rect.collidepoint(event.pos)):
                                hud.close_help()
                                continue
                        if hud.usb_open:
                            if (hud.usb_close_rect is not None and hud.usb_close_rect.collidepoint(event.pos)) or (
                                    hud.usb_panel_rect is not None and not hud.usb_panel_rect.collidepoint(event.pos)):
                                hud.close_usb()
                                continue

                # if the middle button is released
                elif event.button == 2:
                    pass

                # if the right button is released
                elif event.button == 3:
                    pass

                # if the wheel stops turning forward
                elif event.button == 4:
                    pass

                # if the wheel stops turning back
                elif event.button == 5:
                    print (f"obj_areas: {object_areas}")

            # Keyboard quit
            if event.type == KEYDOWN and event.key == K_ESCAPE and sm.active_state != "settings" and (
                    hud.help_open or hud.usb_open or hud.wifi_open):
                hud.close_help()
                hud.close_usb()
                hud.close_wifi()
                continue
            if (event.type == pygame.QUIT) or (event.type == KEYDOWN and event.key == K_ESCAPE): # or (event.type==USEREVENT and event.button==18):
                run = False

            # Hardware button events
            if ((sm.active_state == "show_pic" or sm.active_state == "qr_download") and event.type==USEREVENT and event.button==22):
                sm.activate("main")

            if (sm.active_state == "show_pic" and netctl.check_connection() and
                    config.get("qr_download_enabled", True) and
                    event.type == USEREVENT and event.button == 16):
                sm.activate("upload")

            if (sm.active_state == "main") and ((event.type == KEYDOWN and event.key == K_RETURN) or (event.type==USEREVENT and event.button==16)):
                sm.activate("countdown")

            if (sm.active_state == "init") and ((event.type == KEYDOWN and event.key == K_RETURN) or (event.type==USEREVENT and event.button==16)):
                sm.activate("countdown")

        #update background screen depending on state
        try:
            sm.update()
        except JobTimeout as exc:
            logger.error(f"STATE: Job timed out ({exc}); exiting for service restart")
            sm.activate("error")
            time.sleep(4)
            run = False
            restart = True

        if hud_was_open and not hud.popup_open():
            sm.redraw_current()

        desired_mouse_visible = _mouse_visible_for_state(sm.active_state, set_debug) or (
            hud.help_open or hud.usb_open or hud.wifi_open)
        if desired_mouse_visible != mouse_visible:
            try:
                pygame.mouse.set_visible(desired_mouse_visible)
            except Exception:
                pass
            mouse_visible = desired_mouse_visible

        # set/get framerate
        time_passed = fpsClock.tick(FPS) / 1000.0

        # display objects in list
        for o in objects[:]:
            status = o.update(time_passed, screen)
            if status == False and o in objects:
                # if animation has finished delete object from animation list
                objects.remove(o)

        # show hud in debug mode
        if sm.active_state != "settings" and (
                set_debug or sm.active_state == "init" or hud_was_open or hud.popup_open()):
            hud.update()

        # refresh the complete screen so preview and countdown areas are always visible
        pygame.display.update()
except Exception:
    logger.exception("FATAL: Unhandled exception in main loop")
    raise
    
            
# exit: close only the application, never power off the Raspberry Pi.
sm.activate("quit")

close_gpio()
sm.close()
camera.close()
netctl.quit()
pygame.quit()
logger.info("mybooth quit --------------------------------------------------")

if restart:
    sys.exit(1)
sys.exit()


   
            

