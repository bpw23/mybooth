# -*- coding: utf-8 -*-

import os
import shutil
import time

import pygame

from mybooth.actions import Countdown
from mybooth.display import countdown_layout, draw_text, show
from mybooth.ftp_server import delete_all_images, ftp_server_info
from mybooth.pic_utils import process_pic, write_exif
from mybooth.qr_upload import ftp_upload, gen_hash_filename, generate_qr_code
from mybooth.upload_retention import cleanup_old_uploads, track_upload
from mybooth.utils import path_to_usb_drive, read_config, write_config
from mybooth.worker import CameraWorker


_FTP_JOB_KINDS = frozenset({'startup_cleanup', 'upload', 'ftp_info', 'delete_all'})
_SETTINGS_FTP_JOB_KINDS = frozenset({'ftp_info', 'delete_all'})


class JobTimeout(TimeoutError):
    pass


class StateMachine(object):
    def __init__(self, screen, path_to_pics, camera, net, logger, objects, object_areas, config):
        self.screen = screen
        self.path_to_pics = path_to_pics
        self.active_state = None
        self.pic_nr = 0
        self.last_pic = ''
        self.camera = camera
        self.show = show(net, camera, object_areas, logger, config)
        self.logger = logger
        self.objects = objects
        self.c_object = None
        self.config = config
        self.worker = getattr(camera, 'executor', None)
        self._owns_worker = self.worker is None
        if self._owns_worker:
            self.worker = CameraWorker(thread_name_prefix='mybooth-job')
        self.ftp_worker = CameraWorker(thread_name_prefix='ftp-job')
        self._abandoned_ftp_jobs = set()
        self._job = None
        self._job_kind = None
        self._job_started = 0
        self._job_timeout = 45
        self._countdown_started = False
        self._error_until = 0
        self._startup_finished = False
        self._startup_notice_until = 0
        self._usb_check_next = 0
        self._usb_check_not_before = 0.0
        self.settings_view = getattr(self.show, 'settings_view', None)
        self.ftp_info = None
        self.settings_status = ''
        self._settings_dirty = False
        self._main_usb_present = None
        self._main_usb_check_next = 0.0
        self._show_net_connected = None
        self._show_net_check_next = 0.0

    def _collect_abandoned_ftp_jobs(self):
        for job in list(self._abandoned_ftp_jobs):
            if job.done():
                try:
                    job.result()
                except Exception:
                    pass
                self._abandoned_ftp_jobs.discard(job)

    def _usb_present(self):
        try:
            return bool(path_to_usb_drive())
        except Exception as exc:
            self.logger.warning(f'USB: Could not check for a USB drive: {exc}')
            return False

    def skip_usb_check(self):
        if self.active_state == 'usb_check' and time.monotonic() >= self._usb_check_not_before:
            self.activate('startup')

    def _update_usb_check(self):
        if time.monotonic() < self._usb_check_next:
            return
        self._usb_check_next = time.monotonic() + 0.5
        if self._usb_present():
            self.activate('startup')

    def _start_job(self, kind, function):
        self._collect_abandoned_ftp_jobs()
        if self._job is not None:
            self.logger.warning(f'STATE: Job {kind} requested while another job is active')
            return False
        if kind in _FTP_JOB_KINDS and self._abandoned_ftp_jobs:
            self.logger.warning('STATE: FTP job rejected while an earlier job is still running')
            return False
        self._job_kind = kind
        self._job_started = time.monotonic()
        if kind == 'prepare_countdown':
            timeout_key, default_timeout = 'focus_timeout', 15
        elif kind == 'startup_cleanup':
            timeout_key, default_timeout = 'startup_cleanup_timeout', 300
        elif kind == 'upload':
            timeout_key, default_timeout = 'upload_timeout', 120
        elif kind == 'ftp_info':
            timeout_key, default_timeout = 'settings_ftp_timeout', 60
        elif kind == 'delete_all':
            timeout_key, default_timeout = 'delete_all_timeout', 300
        else:
            timeout_key, default_timeout = 'job_timeout', 45
        try:
            self._job_timeout = max(5, float(self.config.get(timeout_key, default_timeout)))
        except (TypeError, ValueError):
            self._job_timeout = default_timeout
        if kind in _FTP_JOB_KINDS:
            self._job = self.ftp_worker.submit(function)
        else:
            self._job = self.worker.submit(function)
        return True

    def _restart_ftp_worker(self):
        self.ftp_worker.shutdown(wait=False, cancel_futures=True)
        self.ftp_worker = CameraWorker(thread_name_prefix='ftp-job')

    def _poll_job(self):
        if self._job is None:
            return None
        if not self._job.done():
            if time.monotonic() - self._job_started > self._job_timeout:
                if self._job_kind in _FTP_JOB_KINDS:
                    kind = self._job_kind
                    self._abandoned_ftp_jobs.add(self._job)
                    self._job = None
                    self._job_kind = None
                    return kind, None, TimeoutError(kind + ' timed out')
                raise JobTimeout(self._job_kind)
            return None
        job = self._job
        kind = self._job_kind
        self._job = None
        self._job_kind = None
        try:
            return kind, job.result(), None
        except Exception as exc:
            self.logger.error(f'STATE: {kind} job failed: {exc}')
            return kind, None, exc

    def _prepare_countdown(self):
        try:
            self.camera.focus()
        except Exception as exc:
            self.logger.warning(f'CAM: Focus request failed: {exc}')
        return self.camera.preview()

    def _process_picture(self):
        raw_dir = os.path.normpath(os.path.join(self.path_to_pics, 'raw'))
        complete_dir = os.path.normpath(os.path.join(self.path_to_pics, 'complete'))
        raw_picture = self.camera.copy_picture(raw_dir, self.last_pic)
        if not raw_picture:
            return ''
        return process_pic(complete_dir, raw_picture,
                           self.logger, self.pic_nr, self.config)

    def _cleanup_startup(self):
        return cleanup_old_uploads(
            self.config['ftp_server'], self.config['ftp_user'], self.config['ftp_pwd'],
            uploadpath=self.config.get('ftp_upload_path', ''),
            max_age_days=self.config.get('ftp_retention_days', 30),
            timeout=self.config.get('ftp_timeout', 30), logger=self.logger)

    def _get_ftp_info(self):
        return ftp_server_info(
            self.config['ftp_server'], self.config['ftp_user'], self.config['ftp_pwd'],
            uploadpath=self.config.get('ftp_upload_path', ''),
            timeout=self.config.get('ftp_timeout', 30), logger=self.logger)

    def _delete_all_server_images(self):
        return delete_all_images(
            self.config['ftp_server'], self.config['ftp_user'], self.config['ftp_pwd'],
            uploadpath=self.config.get('ftp_upload_path', ''),
            timeout=self.config.get('ftp_timeout', 30), logger=self.logger)

    def _draw_settings(self):
        self.show.screen(self.screen, 'settings', self.ftp_info,
                         self.settings_status,
                         self._job_kind in _SETTINGS_FTP_JOB_KINDS)
        self._settings_dirty = False

    def _draw_main(self, usb_present):
        self._main_usb_present = usb_present
        if usb_present:
            self.show.screen(self.screen, 'main', '')
        else:
            self.show.screen(self.screen, 'main', '', 'onlyqr')
        self._main_usb_check_next = time.monotonic() + 0.5

    def redraw_current(self):
        """Redraw the current state without starting or restarting jobs."""
        state = self.active_state
        if state == 'main':
            self._draw_main(bool(path_to_usb_drive()))
        elif state == 'show_pic':
            self.show.screen(self.screen, 'show', self.last_pic, self.pic_nr)
        elif state == 'settings':
            self._draw_settings()
        elif state == 'processing':
            self.show.screen(self.screen, 'processing', self.pic_nr)
        elif state in ('usb_check', 'startup', 'init', 'take_photo', 'countdown',
                       'upload', 'qr_download', 'error', 'quit', 'shutdown'):
            self.show.screen(self.screen, state)

    def _request_ftp_info(self):
        if self.config.get('demo_mode'):
            self.settings_status = 'FTP ist im Demo-Modus deaktiviert.'
            self._settings_dirty = True
            return False
        if not self.config.get('ftp_server'):
            self.settings_status = 'Kein FTP-Server konfiguriert.'
            self._settings_dirty = True
            return False
        if self._job is not None:
            self.settings_status = 'Bitte warten, bis der laufende FTP-Job beendet ist.'
            self._settings_dirty = True
            return False
        self.settings_status = 'FTP-Informationen werden geladen ...'
        self._settings_dirty = True
        if not self._start_job('ftp_info', self._get_ftp_info):
            self.settings_status = 'FTP-Information konnte nicht gestartet werden.'
            return False
        return True

    def _start_delete_all(self):
        if self.config.get('demo_mode'):
            self.settings_status = 'Server-Löschung ist im Demo-Modus deaktiviert.'
            self._settings_dirty = True
            return False
        if not self.config.get('ftp_server'):
            self.settings_status = 'Kein FTP-Server konfiguriert.'
            self._settings_dirty = True
            return False
        if self._job is not None:
            self.settings_status = 'Bitte warten, bis der laufende FTP-Job beendet ist.'
            self._settings_dirty = True
            return False
        if not self._start_job('delete_all', self._delete_all_server_images):
            self.settings_status = 'Server-Löschung konnte nicht gestartet werden.'
            self._settings_dirty = True
            return False
        self.settings_status = 'Server-Bilder werden gelöscht ...'
        self._settings_dirty = True
        return True

    def _handle_settings_job_result(self, kind, result, error):
        self._settings_dirty = True
        if error:
            self.settings_status = f'FTP-Fehler: {error}'
            return
        if kind == 'ftp_info':
            self.ftp_info = result or {}
            if self.ftp_info.get('error'):
                self.settings_status = 'FTP-Server konnte nicht abgefragt werden.'
            else:
                self.settings_status = 'FTP-Informationen aktualisiert.'
            return
        if kind == 'delete_all':
            summary = result or {}
            if summary.get('error'):
                self.settings_status = 'Server-Löschung fehlgeschlagen: ' + summary['error']
                return
            deleted = len(summary.get('deleted', []))
            failed = len(summary.get('errors', []))
            self.settings_status = f'{deleted} Server-Bilder gelöscht.'
            if failed:
                self.settings_status += f' {failed} Fehler.'
            self.ftp_info = None
            if self.active_state == 'settings':
                self._request_ftp_info()

    def _poll_settings_job(self):
        if self._job_kind not in _SETTINGS_FTP_JOB_KINDS:
            return
        result = self._poll_job()
        if result is not None:
            self._handle_settings_job_result(*result)

    def handle_event(self, event):
        if self.active_state != 'settings' or self.settings_view is None:
            return False
        action = self.settings_view.handle_event(event)
        if not action:
            return False
        self._settings_dirty = True
        if action == 'back':
            self.activate('main')
        elif action == 'refresh':
            self._request_ftp_info()
        elif action == 'delete_all':
            self._start_delete_all()
        return True

    def _upload_picture(self):
        if not self.config.get('qr_download_enabled', True):
            self.logger.info('UPLOAD: disabled via qr_download_enabled')
            return False
        if self.config.get('demo_mode'):
            self.logger.warning('UPLOAD: disabled in demo mode')
            return False
        hashed_filename = gen_hash_filename(self.last_pic)
        upload_path = os.path.join(os.getcwd(), hashed_filename)
        ftp_path = self.config.get('ftp_upload_path', '')
        try:
            try:
                track_upload(hashed_filename, ftp_path, status='pending',
                             serveraddress=self.config['ftp_server'])
            except Exception as exc:
                self.logger.error(f'UPLOAD: Could not register upload: {exc}')
                return False

            self.logger.debug('UPLOAD: generating hash')
            write_exif(self.last_pic, self.pic_nr, hashed_filename, self.logger)
            self.logger.debug('UPLOAD: adding exif')
            shutil.copyfile(self.last_pic, upload_path)
            self.logger.debug('UPLOAD: copy filename to hashed upload name')
            download_base = self.config.get('ftp_download_base_url',
                                            'www.prinsenhof.de/~fotobox/')
            if not download_base.endswith('/'):
                download_base += '/'
            clean_ftp_path = ftp_path.strip('/')
            if clean_ftp_path:
                download_base += clean_ftp_path + '/'
            generate_qr_code(download_base + hashed_filename,
                             os.path.join(os.getcwd(), 'link.png'))
            self.logger.debug('UPLOAD: generating qr-code')
            uploaded = ftp_upload(upload_path, ftp_path, self.config['ftp_server'],
                                  self.config['ftp_user'], self.config['ftp_pwd'],
                                  timeout=self.config.get('ftp_timeout', 30))
            if uploaded:
                try:
                    track_upload(hashed_filename, ftp_path, status='uploaded',
                             serveraddress=self.config['ftp_server'])
                except Exception as exc:
                    self.logger.error(f'UPLOAD: Could not update upload registry: {exc}')
            return uploaded
        finally:
            if os.path.exists(upload_path):
                os.remove(upload_path)

    def is_busy(self):
        return self._job is not None or self.active_state in {
            'usb_check', 'startup', 'countdown', 'take_photo', 'processing', 'upload'
        }

    def activate(self, state):
        '''Do what should happen when a state is activated.'''
        self.logger.info(f'STATE: Switching to {state}')
        if state == 'settings' and self.is_busy():
            self.logger.warning('STATE: Settings ignored while a job is active')
            return self.active_state
        if state == 'usb_check':
            if self._usb_present():
                self.activate('startup')
                return self.active_state
            self.active_state = 'usb_check'
            self._usb_check_next = time.monotonic() + 0.5
            self._usb_check_not_before = time.monotonic() + 2.0
            self.show.screen(self.screen, 'usb_check')

        elif state == 'startup':
            self.active_state = 'startup'
            self._startup_finished = False
            self._startup_notice_until = time.monotonic() + 3
            if self.config.get('demo_mode') or not self.config.get('ftp_retention_enabled', True):
                self.activate('init')
            else:
                self.show.screen(self.screen, 'startup')
                if not self._start_job('startup_cleanup', self._cleanup_startup):
                    self.activate('init')

        elif state == 'init':
            self.active_state = 'init'
            self.show.screen(self.screen, 'init')

        elif state == 'main':
            pygame.event.set_allowed(pygame.USEREVENT)
            self.active_state = 'main'
            self._draw_main(bool(path_to_usb_drive()))

        elif state == 'take_photo':
            self.active_state = 'take_photo'
            self.camera.stop_preview()
            if self.camera in self.objects:
                self.objects.remove(self.camera)
            self.show.screen(self.screen, 'take_photo')
            if not self._start_job('capture', self.camera.take_picture):
                self.activate('error')

        elif state == 'processing':
            self.active_state = 'processing'
            self.show.screen(self.screen, 'processing', self.pic_nr)
            if not self._start_job('processing', self._process_picture):
                self.activate('error')

        elif state == 'countdown':
            pygame.event.set_blocked(pygame.USEREVENT)
            self.active_state = 'countdown'
            self._countdown_started = False
            self.c_object = None
            self.camera.stop_preview()
            self.show.screen(self.screen, 'countdown')
            sw, sh = self.screen.get_size()
            style = self.config.get('countdown_style', 'clock')
            layout = countdown_layout(sw, sh, style)
            preview_rect = layout['preview_rect']
            focus_y = min(sh - 56, preview_rect.bottom + max(12, int(sh * 0.025)))
            focus_size = max(28, int(56 * self.show._scale_factor(sw, sh)))
            draw_text('Kamera fokussiert ...', 'Amatic-Bold.ttf', focus_size,
                      (255, 255, 255), 'center', focus_y, self.screen)
            if not self._start_job('prepare_countdown', self._prepare_countdown):
                self.activate('error')

        elif state == 'upload':
            if not self.config.get('qr_download_enabled', True):
                self.logger.info('UPLOAD: skipped (QR-Code Download disabled)')
                return self.activate('main')
            self.active_state = 'upload'
            self.show.screen(self.screen, 'upload')
            if not self._start_job('upload', self._upload_picture):
                self.activate('main')

        elif state == 'qr_download':
            self.active_state = 'qr_download'
            self.show.screen(self.screen, 'qr_download')

        elif state == 'show_pic':
            self.active_state = 'show_pic'
            try:
                self.show.screen(self.screen, 'show', self.last_pic, self.pic_nr)
                self._show_net_connected = self.net.check_connection()
                self._show_net_check_next = time.monotonic() + 1.0
            except Exception as exc:
                self.logger.exception(f'SHOW: Could not display picture {self.last_pic}: {exc}')
                return self.activate('error')
            pygame.event.set_allowed(pygame.USEREVENT)

        elif state == 'settings':
            self.active_state = 'settings'
            if self.settings_view is not None:
                self.settings_view.reset()
            try:
                pygame.mouse.set_visible(True)
            except Exception:
                pass
            self._settings_dirty = True
            self._request_ftp_info()
            self._draw_settings()

        elif state == 'error':
            self.active_state = 'error'
            self.show.screen(self.screen, 'error')
            self._error_until = time.monotonic() + 4
            self.logger.error('ERROR: showing error screen')

        elif state == 'quit':
            self.active_state = 'quit'
            self.camera.stop_preview()
            self.show.screen(self.screen, 'quit')

        elif state == 'shutdown':
            self.active_state = 'shutdown'
            self.camera.stop_preview()
            self.show.screen(self.screen, 'shutdown')

        return self.active_state

    def _finish_startup_job(self):
        if not self._startup_finished:
            result = self._poll_job()
            if result is None:
                return False
            _, summary, error = result
            self._startup_finished = True
            if error:
                self.logger.error(f'STARTUP: Retention cleanup failed: {error}')
            else:
                self.logger.info(f'STARTUP: Retention cleanup finished: {summary}')
        if time.monotonic() < self._startup_notice_until:
            return False
        self.activate('init')
        return True

    def _finish_countdown_job(self):
        result = self._poll_job()
        if result is None:
            return False
        _, preview_active, error = result
        if error:
            self.logger.warning('COUNTDOWN: Could not prepare camera; continuing without preview')
        self.show.screen(self.screen, 'countdown')
        if preview_active:
            self.objects.append(self.camera)
        sw, sh = self.screen.get_size()
        style = self.config.get('countdown_style', 'clock')
        preview_rect = countdown_layout(sw, sh, style)['preview_rect']
        self.c_object = Countdown(self.config['wait_seconds_before_capture'],
                                  500, 710, 350, 1, self.screen,
                                  preview_rect=preview_rect, style=style)
        self.objects.append(self.c_object)
        self._countdown_started = True
        return True

    def _finish_capture_job(self):
        result = self._poll_job()
        if result is None:
            return False
        _, picture, error = result
        if error or not picture:
            self.activate('error')
            return True
        self.last_pic = picture
        counter = read_config('counter.json')
        if not isinstance(counter, dict) or 'counter' not in counter:
            counter = {'counter': 0}
        try:
            self.pic_nr = int(counter['counter']) + 1
        except (TypeError, ValueError):
            self.pic_nr = 1
        write_config('counter.json', {'counter': self.pic_nr})
        self.activate('processing')
        return True

    def _finish_processing_job(self):
        result = self._poll_job()
        if result is None:
            return False
        _, picture, error = result
        if error or not picture:
            self.activate('error')
            return True
        self.last_pic = picture
        self.activate('show_pic')
        return True

    def _finish_upload_job(self):
        result = self._poll_job()
        if result is None:
            return False
        _, uploaded, error = result
        if error:
            self.logger.error(f'UPLOAD: {error}')
        self.activate('qr_download' if uploaded else 'main')
        return True

    def update(self):
        '''Poll jobs and redraw only when displayed information changes.'''
        self._collect_abandoned_ftp_jobs()
        if self._job_kind in _SETTINGS_FTP_JOB_KINDS:
            self._poll_settings_job()
        if self.active_state == 'usb_check':
            self._update_usb_check()
        elif self.active_state == 'startup':
            self._finish_startup_job()
        elif self.active_state == 'main':
            if time.monotonic() >= self._main_usb_check_next:
                self._main_usb_check_next = time.monotonic() + 0.5
                usb_present = bool(path_to_usb_drive())
                if usb_present != self._main_usb_present:
                    self._draw_main(usb_present)
        elif self.active_state == 'show_pic':
            if time.monotonic() >= self._show_net_check_next:
                self._show_net_check_next = time.monotonic() + 1.0
                connected = self.net.check_connection()
                if connected != self._show_net_connected:
                    self._show_net_connected = connected
                    self.show.screen(self.screen, 'show', self.last_pic, self.pic_nr)
        elif self.active_state == 'upload':
            self._finish_upload_job()
        elif self.active_state == 'countdown':
            if not self._countdown_started:
                self._finish_countdown_job()
            elif self.c_object not in self.objects:
                self.activate('take_photo')
        elif self.active_state == 'take_photo':
            self._finish_capture_job()
        elif self.active_state == 'processing':
            self._finish_processing_job()
        elif self.active_state == 'settings':
            if self._settings_dirty:
                self._draw_settings()
        elif self.active_state == 'error':
            if time.monotonic() >= self._error_until:
                self.activate('main')

    def close(self):
        self.camera.stop_preview()
        self.ftp_worker.shutdown(wait=False, cancel_futures=True)
        if self._owns_worker:
            self.worker.shutdown(wait=False)
