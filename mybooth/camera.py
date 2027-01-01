import datetime
import io
import os
import time
import pygame
from PIL import Image

from mybooth.display import countdown_layout
from mybooth.worker import CameraWorker

try:
    import gphoto2 as gp
except Exception as exc:
    gp = None
    _gphoto2_import_error = exc


class cam_ctl(object):
    '''Initialize gphoto2 and serialize all camera operations.'''

    IMAGE_EFFECTS = [u'none',
                     u'blur',
                     u'contour',
                     u'detail',
                     u'edge_enhance',
                     u'edge_enhance_more',
                     u'emboss',
                     u'find_edges',
                     u'smooth',
                     u'smooth_more',
                     u'sharpen']

    def __init__(self, logger, config=None):
        if gp is None:
            raise RuntimeError('gphoto2 Python bindings are not installed') from _gphoto2_import_error

        self.logger = logger
        self.config = config or {}
        self._preview_compatible = None
        self._preview_active = False
        self._preview_future = None
        self._preview_data = None
        self._preview_viewfinder_set = False
        self._last_preview_request = 0.0
        try:
            self._preview_interval = 1.0 / max(1, float(self.config.get('preview_fps', 5)))
        except (TypeError, ValueError):
            self._preview_interval = 0.2
        self.image = None
        self.rect = None
        self.storage_info = None
        # A single worker prevents preview, AF and capture from using USB concurrently.
        self.executor = CameraWorker(thread_name_prefix='camera')

        try:
            gp.check_result(gp.use_python_logging())
            self.slr_camera = gp.Camera()
            self.slr_camera.init()
        except Exception as exc:
            self.executor.shutdown(wait=False)
            self.logger.error(f'CAM: Camera initialization failed: {exc}')
            raise RuntimeError(f'Camera could not be initialized: {exc}') from exc

        try:
            if hasattr(gp, 'gp_camera_autodetect'):
                cameras = gp.check_result(gp.gp_camera_autodetect())
            else:
                port_info_list = gp.PortInfoList()
                port_info_list.load()
                abilities_list = gp.CameraAbilitiesList()
                abilities_list.load()
                cameras = abilities_list.detect(port_info_list)
            for number, (name, value) in enumerate(cameras, start=1):
                self.logger.info(f'CAM: Camera {number}: {name} ({value})')
        except Exception as exc:
            self.logger.warning(f'CAM: Could not enumerate cameras: {exc}')

        try:
            self.get_config_value('actions', 'viewfinder')
            self._preview_compatible = True
            self.logger.info('CAM: preview compatible')
        except (ValueError, AttributeError):
            self._preview_compatible = False
            self.logger.warning('The connected DSLR camera is not compatible with preview')
        except Exception as exc:
            self._preview_compatible = False
            self.logger.warning(f'CAM: Preview detection failed: {exc}')

    def cam_connected_check(self):
        try:
            self.slr_camera.init()
            return True
        except Exception as exc:
            self.logger.error(f'CAM: Camera connection check failed: {exc}')
            return False

    def storage(self):
        storage_info = self.slr_camera.get_storageinfo()
        if not storage_info:
            raise ValueError('Camera returned no storage information')
        info = storage_info[0]
        self.storage_info = (info.freekbytes / 1024, info.capacitykbytes / 1024)
        return self.storage_info

    @staticmethod
    def _widget_path(path):
        return [part for part in str(path).split('/') if part]

    def _find_widget(self, config, path):
        current = config
        for part in self._widget_path(path):
            if current is None or not hasattr(current, 'get_child_by_name'):
                return None
            try:
                current = current.get_child_by_name(part)
            except Exception:
                return None
        return current

    def _set_widget_value(self, paths, value):
        if isinstance(paths, str):
            paths = (paths,)
        try:
            config = self.slr_camera.get_config()
        except Exception as exc:
            self.logger.warning(f'CAM: Could not read camera configuration: {exc}')
            return False

        for path in paths:
            child = self._find_widget(config, path)
            if child is None:
                continue
            try:
                current_value = child.get_value()
                if isinstance(current_value, bool):
                    new_value = bool(value)
                elif isinstance(current_value, int):
                    new_value = int(value)
                elif isinstance(current_value, float):
                    new_value = float(value)
                elif isinstance(current_value, str):
                    new_value = str(value)
                else:
                    new_value = value

                choices = None
                if child.get_type() == gp.GP_WIDGET_RADIO:
                    choices = list(child.get_choices())
                if choices and new_value not in choices:
                    match = next((choice for choice in choices
                                  if str(choice).lower() == str(value).lower()), None)
                    if match is not None:
                        new_value = match
                child.set_value(new_value)
                self.slr_camera.set_config(config)
                return True
            except Exception as exc:
                self.logger.warning(f'CAM: Could not set {path}: {exc}')
        return False

    def focus(self):
        '''Trigger autofocus when the camera driver exposes a focus widget.'''
        if not self.config.get('focus_enabled', True):
            return False
        self.logger.info('CAM: Requesting autofocus before countdown')
        # Some drivers require live view to be active for AF.
        self._preview_viewfinder_set = False
        if self.set_config_value('actions', 'viewfinder', 1):
            self._preview_viewfinder_set = True
        paths = self.config.get('focus_widgets')
        if isinstance(paths, str):
            paths = [paths]
        if not paths:
            paths = ['main/actions/autofocusdrive',
                     'actions/autofocusdrive',
                     'autofocusdrive']
        # Some drivers keep autofocusdrive at 1 after the first AF and ignore
        # repeated writes of the same value. Reset it before every request.
        self._set_widget_value(paths, 0)
        if self._set_widget_value(paths, self.config.get('focus_value', 1)):
            self.logger.info('CAM: Autofocus triggered')
            return True
        self.logger.info('CAM: No supported autofocus widget; using camera default focus')
        return False

    def take_picture(self):
        '''Take a photo and return its path on the camera.'''
        self.stop_preview()
        if self._preview_compatible:
            # Resetting live view is required by some Canon drivers for AF at capture.
            self.set_config_value('actions', 'viewfinder', 0)
            self._preview_viewfinder_set = False
            self._set_widget_value(('main/settings/output', 'settings/output'), 'Off')

        self.logger.info('CAM: Capturing image')
        try:
            file_path = self.slr_camera.capture(gp.GP_CAPTURE_IMAGE)
            self.logger.debug(f'CAM: Camera file path: {file_path.folder}/{file_path.name}')
        except Exception as exc:
            self.logger.error(f'CAM: Take photo error: {exc}')
            if str(exc).startswith('[-110]'):
                self.logger.error('CAM: Got no camera focus')
            return ''

        try:
            self.storage()
        except Exception as exc:
            self.logger.warning(f'CAM: Could not read storage information: {exc}')
        return file_path

    def copy_picture(self, store_to, file_path):
        '''Copy a picture from the camera and return the local path.'''
        target = ''
        try:
            self.logger.debug(f'pic path on camera {file_path}')
            pic_time = datetime.datetime.now()
            date_folder = os.path.join(store_to, pic_time.strftime('%d.%m.%y'))
            os.makedirs(date_folder, exist_ok=True)
            target = os.path.join(date_folder, pic_time.strftime('%H-%M-%S') + '.jpg')
            camera_file = self.slr_camera.file_get(
                file_path.folder, file_path.name, gp.GP_FILE_TYPE_NORMAL)
            camera_file.save(target)
        except Exception as exc:
            self.logger.error(f'CAM: Copy error: {exc}')
            target = ''
        return target

    def _get_preview_data(self):
        if not self._preview_compatible or not self._preview_active:
            return None
        if not self._preview_viewfinder_set:
            self._preview_viewfinder_set = self.set_config_value('actions', 'viewfinder', 1)
        cam_file = self.slr_camera.capture_preview()
        image = Image.open(io.BytesIO(cam_file.get_data_and_size()))
        img_w, img_h = image.size
        image = image.resize((max(1, int(img_w / 1.3)), max(1, int(img_h / 1.3))))
        try:
            flip = Image.Transpose.FLIP_LEFT_RIGHT
        except AttributeError:
            flip = Image.FLIP_LEFT_RIGHT
        image = image.transpose(flip)
        return image.tobytes(), image.size, image.mode

    def _get_preview_image(self):
        data = self._get_preview_data()
        if data is None:
            return None
        return pygame.image.fromstring(*data)

    def preview(self):
        '''Enable preview; the actual USB requests run in the camera worker.'''
        if not self._preview_compatible:
            return False
        self._preview_active = True
        self._preview_data = None
        self._last_preview_request = 0.0
        return True

    def stop_preview(self):
        self._preview_active = False
        self._preview_data = None
        if self._preview_future is not None:
            self._preview_future.cancel()
            self._preview_future = None

    def update(self, time_passed, screen):
        '''Draw the newest preview frame without waiting for USB I/O.'''
        if not self._preview_active:
            return

        if self._preview_future is not None and self._preview_future.done():
            try:
                self._preview_data = self._preview_future.result()
            except Exception as exc:
                self.logger.warning(f'CAM: Preview error: {exc}')
                self._preview_data = None
            self._preview_future = None

        if self._preview_data is not None:
            try:
                self.image = pygame.image.fromstring(*self._preview_data)
                img_width, img_height = self.image.get_size()
                screen_width, screen_height = screen.get_size()
                style = self.config.get('countdown_style', 'clock') if isinstance(self.config, dict) else 'clock'
                preview_rect = countdown_layout(screen_width, screen_height, style)['preview_rect']
                if img_width > 0 and img_height > 0:
                    fit_scale = min(preview_rect.width / img_width,
                                    preview_rect.height / img_height)
                    draw_w = max(1, int(img_width * fit_scale))
                    draw_h = max(1, int(img_height * fit_scale))
                    if (draw_w, draw_h) != (img_width, img_height):
                        self.image = pygame.transform.scale(self.image, (draw_w, draw_h))
                else:
                    draw_w, draw_h = img_width, img_height
                self.rect = pygame.Rect(
                    (preview_rect.x + (preview_rect.width - draw_w) // 2,
                     preview_rect.y + (preview_rect.height - draw_h) // 2),
                    (draw_w, draw_h))
                screen.blit(self.image, self.rect)
            except Exception as exc:
                self.logger.warning(f'CAM: Could not display preview: {exc}')
                self._preview_data = None

        now = time.monotonic()
        if (self._preview_active and self._preview_future is None and
                now - self._last_preview_request >= self._preview_interval):
            self._last_preview_request = now
            self._preview_future = self.executor.submit(self._get_preview_data)

    def set_config_value(self, section, option, value):
        return self._set_widget_value(f'{section}/{option}', value)

    def get_config_value(self, section, option):
        try:
            config = self.slr_camera.get_config()
            child = self._find_widget(config, f'{section}/{option}')
            if child is None:
                raise ValueError(f'Unknown option {section}/{option}')
            return child.get_value()
        except gp.GPhoto2Error as exc:
            raise ValueError(f'Unknown option {section}/{option}') from exc

    def close(self):
        self.stop_preview()
        self.executor.shutdown(wait=False, cancel_futures=True)
