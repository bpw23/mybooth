import copy
import logging
import time
import os
import json
import shutil
import subprocess
from threading import Event, Thread
from urllib.request import Request, urlopen
import urllib.error


DEFAULT_CONFIG = {
    "debug_mode": True,
    "start_fullscreen": False,
    "wait_seconds_before_capture": 5,
    "countdown_style": "clock",
    "focus_enabled": True,
    "preview_fps": 5,
    "focus_timeout": 5,
    "camera_width": 3076,
    "camera_height": 2314,
    "job_timeout": 20,
    "upload_timeout": 12,
    "pic_save_filename_as_nr": False,
    "show_picture_index": False,
    "path_to_pics": "/Pictures/fotobox/",
    "net_check_url": "http://www.google.com",
    "net_check_timeout": 3,
    "qr_download_enabled": True,
    "ftp_server": "",
    "ftp_user": "",
    "ftp_pwd": "",
    "ftp_retention_enabled": True,
    "ftp_retention_days": 30,
    "ftp_timeout": 10,
    "startup_cleanup_timeout": 200,
    "ftp_upload_path": "",
    "ftp_download_base_url": "",
    "image_logo": "logo.jpg",
    "image_logo_x": 2000,
    "image_logo_y": 1960,
    "image_text": "Hier Text eingeben",
    "image_text_font": "DancingScript-Bold.ttf",
    "image_text_font_size": 100,
    "image_text_color": [179, 161, 85, 255],
    "image_text_x": 800,
    "image_text_y": 2050,
}


def ensure_config(path_to_config="config.json"):
    """Load config.json, creating it with DEFAULT_CONFIG if it does not exist."""
    if os.path.exists(path_to_config):
        return read_config(path_to_config)
    config = copy.deepcopy(DEFAULT_CONFIG)
    if write_config(path_to_config, config):
        return config
    return ""


def read_config(path_to_config="config.json"):
    try:
        with open(path_to_config, 'r', encoding='utf-8') as f:
            config = json.load(f)
    except (IOError, json.JSONDecodeError, UnicodeError):
        config = ""
    return config


def write_config(path_to_config, value):
    try:
        with open(path_to_config, 'w', encoding='utf-8') as fp:
            json.dump(value, fp, indent=4,)
    except IOError:
        return False
    return True
    

def _is_writable_dir(path):
    if not os.path.isdir(path):
        return False
    if hasattr(os, 'statvfs') and hasattr(os, 'ST_RDONLY'):
        try:
            if os.statvfs(path).f_flag & os.ST_RDONLY:
                return False
        except OSError:
            return False
    return os.access(path, os.W_OK | os.X_OK)


def path_to_usb_drive():
    user = os.environ.get('USER') or os.environ.get('LOGNAME') or 'pi'
    usb_paths = (f'/media/{user}/', '/media/pi/', f'/run/media/{user}/')
    for usb_path in usb_paths:
        if not os.path.isdir(usb_path):
            continue
        try:
            dirs = [name for name in os.listdir(usb_path)
                    if os.path.isdir(os.path.join(usb_path, name))]
        except OSError:
            continue
        for name in sorted(dirs):
            candidate = os.path.join(usb_path, name)
            if _is_writable_dir(candidate):
                return candidate + "/"
    return ""


IMAGE_EXTENSIONS = frozenset({'.jpg', '.jpeg', '.png', '.bmp', '.webp', '.gif', '.tif', '.tiff'})


def get_usb_drive_info():
    """Return connection, image/file count, and storage usage for the active USB drive."""
    usb_path = path_to_usb_drive()
    info = {
        'connected': False,
        'path': usb_path,
        'name': '',
        'file_count': 0,
        'image_count': 0,
        'total_bytes': None,
        'used_bytes': None,
        'free_bytes': None,
        'error': '',
    }
    if not usb_path:
        return info

    clean_path = os.path.normpath(usb_path)
    info['connected'] = True
    info['path'] = clean_path
    info['name'] = os.path.basename(clean_path) or clean_path

    try:
        usage = shutil.disk_usage(clean_path)
        info['total_bytes'] = int(usage.total)
        info['used_bytes'] = int(usage.used)
        info['free_bytes'] = int(usage.free)
    except OSError as exc:
        info['error'] = str(exc)

    try:
        file_count = 0
        image_count = 0
        for _, _, filenames in os.walk(clean_path):
            file_count += len(filenames)
            for fname in filenames:
                if os.path.splitext(fname)[1].lower() in IMAGE_EXTENSIONS:
                    image_count += 1
        info['file_count'] = file_count
        info['image_count'] = image_count
    except OSError as exc:
        if not info['error']:
            info['error'] = str(exc)
    return info
        

def get_wifi_ssid():
    """Return the active wireless SSID, or an empty string if unavailable."""
    commands = (
        ['iwgetid', '-r'],
        ['nmcli', '-t', '-f', 'ACTIVE,SSID', 'dev', 'wifi'],
    )
    for index, command in enumerate(commands):
        try:
            result = subprocess.run(command, capture_output=True, text=True,
                                    timeout=1, check=False)
        except (OSError, subprocess.SubprocessError, UnicodeError):
            continue
        if result.returncode != 0:
            continue
        if index == 0:
            ssid = result.stdout.strip()
            if ssid:
                return ssid
        else:
            for line in result.stdout.splitlines():
                if line.startswith('yes:'):
                    ssid = line.split(':', 1)[1].strip()
                    if ssid:
                        return ssid
    return ''


def log_setup(log_level=logging.DEBUG):
    logger = logging.getLogger('mybooth')
    logger.setLevel(log_level)
    formatter = logging.Formatter('%(asctime)s [%(threadName)-12.12s] - %(name)s - %(levelname)s - %(message)s')
    
    # setting up file logging    
    if not logger.handlers:
        fileHandler = logging.FileHandler('mybooth.log')
        fileHandler.setFormatter(formatter)
        logger.addHandler(fileHandler)

        # setting up console output
        consoleHandler = logging.StreamHandler()
        consoleHandler.setFormatter(formatter)
        logger.addHandler(consoleHandler)
    return logger
    

class net_ctl(object):
    '''
    Class for checking network states
    '''
    def __init__(self, logger, url, timeout):
        self.logger = logger
        self.old_status = False
        self.run = True
        self.connected = False
        self.stop_event = Event()
        self.net_thread = Thread(target=self.thread_check_connection, args=(url, timeout, 10),
                                 daemon=True)
        self.logger.info("Starting external thread for network is connected check...")
        self.net_thread.start()
  
        
    def check_connection(self):
        return self.connected
   
    
    def quit(self):
        self.logger.info("Quit signal send to external thread -check network connection-")
        self.run = False
        self.stop_event.set()
        self.net_thread.join(timeout=1)

    def thread_check_connection(self, url, max_time, wait_time):
        '''
        Function as external thread to check if raspi has connection to url 
        '''
        if self.run:
            self.logger.debug(f"External Thread for network check started under PID {os.getpid()}")
        while self.run:
            try:
                req = Request(url)
                with urlopen(req, timeout=max_time):
                    self.connected = True
            except urllib.error.HTTPError as e:
                #print(e.__dict__)
                self.connected = False
            except urllib.error.URLError as e:
                #print(e.__dict__)
                self.connected = False
            except TimeoutError as e:
                #print(e.__dict__)
                self.connected = False
            except Exception as e:
                self.logger.error(f"NET: Exception: {e}")
            self.stop_event.wait(wait_time)
        else:
            self.logger.info("Ending thread -check network connection-")
