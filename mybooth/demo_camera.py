"""Camera stand-in for development systems without Raspberry Pi hardware."""

import datetime
import os

from PIL import Image, ImageDraw

from mybooth.worker import CameraWorker


class DemoCamera:
    """Provide the camera interface without accessing USB or gphoto2."""

    def __init__(self, logger, config=None):
        self.logger = logger
        self.config = config or {}
        self.executor = CameraWorker(thread_name_prefix='demo-camera')
        self.storage_info = (0, 0)
        self.image = None
        self.rect = None
        self._preview_active = False
        self.logger.warning('CAM: Demo mode active; no physical camera is used')

    def cam_connected_check(self):
        return True

    def storage(self):
        return self.storage_info

    def focus(self):
        return True

    def preview(self):
        return False

    def stop_preview(self):
        self._preview_active = False

    def update(self, time_passed, screen):
        return None

    def take_picture(self):
        return 'demo.jpg'

    def copy_picture(self, store_to, file_path):
        try:
            now = datetime.datetime.now()
            date_folder = os.path.normpath(os.path.join(store_to, now.strftime('%d.%m.%y')))
            os.makedirs(date_folder, exist_ok=True)
            target = os.path.normpath(os.path.join(date_folder, now.strftime('%H-%M-%S') + '.jpg'))
            try:
                cam_w = max(320, int(self.config.get('camera_width', 3076)))
            except (TypeError, ValueError):
                cam_w = 3076
            try:
                cam_h = max(240, int(self.config.get('camera_height', 2314)))
            except (TypeError, ValueError):
                cam_h = 2314
            image = Image.new('RGB', (cam_w, cam_h), (45, 85, 150))
            draw = ImageDraw.Draw(image)
            draw.rectangle([(16, 16), (cam_w - 17, cam_h - 17)], outline=(120, 160, 220), width=4)
            draw.text((50, 50), f'mybooth DEMO ({cam_w}x{cam_h})', fill=(255, 255, 255))
            image.save(target, 'JPEG')
            return target
        except Exception as exc:
            self.logger.error(f'CAM: Could not create demo picture: {exc}')
            return ''

    def close(self):
        self.executor.shutdown(wait=False, cancel_futures=True)
