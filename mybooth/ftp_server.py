"""FTP server information and image deletion helpers."""

import logging
from ftplib import FTP, error_perm

from mybooth.upload_retention import untrack_upload


IMAGE_EXTENSIONS = frozenset({
    '.bmp', '.gif', '.heic', '.jpeg', '.jpg', '.png', '.tif', '.tiff', '.webp',
})


def _basename(name):
    return str(name).replace('\\', '/').rsplit('/', 1)[-1]


def _is_image(name):
    return _basename(name).lower().endswith(tuple(IMAGE_EXTENSIONS))


def _open_ftp(serveraddress, user, pwd, uploadpath, timeout, ftp_client):
    ftp = ftp_client if ftp_client is not None else FTP()
    owns_ftp = ftp_client is None
    try:
        if owns_ftp:
            ftp.connect(serveraddress, 21, timeout=timeout)
            ftp.login(user, pwd)
        if getattr(ftp, 'sock', None) is not None:
            ftp.sock.settimeout(timeout)
        if uploadpath:
            ftp.cwd(uploadpath)
        return ftp, owns_ftp
    except Exception:
        if owns_ftp:
            try:
                ftp.close()
            except Exception:
                pass
        raise


def _close_ftp(ftp, owns_ftp):
    if owns_ftp and ftp is not None:
        try:
            ftp.close()
        except Exception:
            pass


def _list_files(ftp):
    """Return direct directory entries with names and, when available, sizes."""
    mlsd = getattr(ftp, 'mlsd', None)
    if mlsd is not None:
        try:
            files = []
            for name, facts in mlsd():
                facts = facts or {}
                if name in ('.', '..') or facts.get('type') == 'dir':
                    continue
                size = facts.get('size')
                try:
                    size = int(size) if size is not None else None
                except (TypeError, ValueError):
                    size = None
                files.append({'name': name, 'size': size})
            return files
        except Exception:
            # Older FTP servers do not implement MLSD; use NLST and SIZE instead.
            pass

    files = []
    for name in ftp.nlst():
        if not name or str(name).endswith('/'):
            continue
        try:
            size = ftp.size(name)
            size = int(size) if size is not None else None
        except Exception:
            size = None
        files.append({'name': name, 'size': size})
    return files


def _is_missing(error):
    if not isinstance(error, error_perm):
        return False
    message = str(error).lower()
    return message.startswith('550') and any(
        text in message for text in ('not found', 'no such', 'does not exist', 'missing'))


def ftp_server_info(serveraddress, user, pwd, uploadpath='', timeout=30,
                    logger=None, ftp_client=None):
    """Return file count and the sum of file sizes in the FTP upload directory."""
    logger = logger or logging.getLogger('mybooth')
    result = {
        'file_count': 0,
        'image_count': 0,
        'used_bytes': 0,
        'size_complete': True,
        'error': '',
    }
    ftp = None
    owns_ftp = False
    try:
        ftp, owns_ftp = _open_ftp(
            serveraddress, user, pwd, uploadpath, timeout, ftp_client)
        files = _list_files(ftp)
        result['file_count'] = len(files)
        result['image_count'] = sum(1 for item in files if _is_image(item['name']))
        for item in files:
            size = item.get('size')
            if isinstance(size, (int, float)) and size >= 0:
                result['used_bytes'] += int(size)
            else:
                result['size_complete'] = False
        if files and not result['size_complete'] and result['used_bytes'] == 0:
            result['used_bytes'] = None
    except Exception as exc:
        result['error'] = str(exc)
        logger.error(f'FTP: Could not read server information: {exc}')
    finally:
        _close_ftp(ftp, owns_ftp)
    return result


def delete_all_images(serveraddress, user, pwd, uploadpath='', timeout=30,
                      registry_path=None, logger=None, ftp_client=None):
    """Delete all image files in the configured FTP directory, regardless of age."""
    logger = logger or logging.getLogger('mybooth')
    result = {'deleted': [], 'missing': [], 'errors': [], 'error': ''}
    ftp = None
    owns_ftp = False
    try:
        ftp, owns_ftp = _open_ftp(
            serveraddress, user, pwd, uploadpath, timeout, ftp_client)
        image_files = [item for item in _list_files(ftp) if _is_image(item['name'])]
        for item in image_files:
            name = item['name']
            try:
                ftp.delete(name)
            except Exception as exc:
                if _is_missing(exc):
                    result['missing'].append(name)
                else:
                    result['errors'].append(f'{name}: {exc}')
                    logger.error(f'FTP: Could not delete {name}: {exc}')
            else:
                result['deleted'].append(name)
                logger.info(f'FTP: Deleted server image {name}')
    except Exception as exc:
        result['error'] = str(exc)
        logger.error(f'FTP: Could not delete server images: {exc}')
    finally:
        _close_ftp(ftp, owns_ftp)

    # Keep the retention registry in sync without touching other targets.
    for name in result['deleted'] + result['missing']:
        try:
            untrack_upload(name, registry_path=registry_path,
                           uploadpath=uploadpath, serveraddress=serveraddress)
        except Exception as exc:
            logger.error(f'FTP: Could not update upload registry for {name}: {exc}')
    return result
