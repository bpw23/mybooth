"""Persistent FTP upload tracking and server-side retention cleanup."""

import datetime
import json
import logging
import os
from ftplib import FTP, error_perm


REGISTRY_FILENAME = 'uploaded_files.json'
UTC = datetime.timezone.utc


def _registry_path(path=None):
    return path or os.path.join(os.getcwd(), REGISTRY_FILENAME)


def _iso(value):
    return value.astimezone(UTC).isoformat()


def _entry_key(serveraddress, uploadpath, filename):
    return json.dumps([serveraddress or '', uploadpath or '', filename],
                      ensure_ascii=False, separators=(',', ':'))


def read_upload_registry(path=None):
    """Read the registry; a missing file is empty, a damaged file is an error."""
    try:
        with open(_registry_path(path), 'r', encoding='utf-8') as registry_file:
            data = json.load(registry_file)
    except FileNotFoundError:
        return {}
    except (IOError, ValueError, UnicodeError) as exc:
        raise ValueError('Upload registry is unreadable') from exc
    if not isinstance(data, dict) or not isinstance(data.get('uploads'), dict):
        raise ValueError('Upload registry has an invalid format')
    return data['uploads']


def write_upload_registry(uploads, path=None):
    path = _registry_path(path)
    temporary_path = path + '.tmp'
    with open(temporary_path, 'w', encoding='utf-8') as registry_file:
        json.dump({'version': 2, 'uploads': uploads}, registry_file,
                  ensure_ascii=False, indent=2)
    os.replace(temporary_path, path)


def track_upload(filename, uploadpath='', status='pending', registry_path=None,
                 uploaded_at=None, serveraddress=''):
    """Register an upload before transfer and update it after a successful transfer."""
    uploads = read_upload_registry(registry_path)
    name = os.path.basename(filename)
    serveraddress = serveraddress or ''
    uploadpath = uploadpath or ''
    key = _entry_key(serveraddress, uploadpath, name)
    entry = uploads.get(key, {})
    if not isinstance(entry, dict):
        entry = {}
    now = datetime.datetime.now(UTC)
    entry['filename'] = name
    entry['server'] = serveraddress
    entry['path'] = uploadpath
    entry['status'] = status
    entry['recorded_at'] = _iso(now)
    if status == 'pending':
        entry['uploaded_at'] = None
    else:
        entry['uploaded_at'] = _iso(uploaded_at or now)
    uploads[key] = entry
    write_upload_registry(uploads, registry_path)


def untrack_upload(filename, registry_path=None, uploadpath='', serveraddress=''):
    uploads = read_upload_registry(registry_path)
    key = _entry_key(serveraddress, uploadpath, os.path.basename(filename))
    if key in uploads:
        del uploads[key]
        write_upload_registry(uploads, registry_path)


def _ftp_mtime(ftp, filename):
    response = ftp.sendcmd('MDTM ' + filename)
    parts = response.split()
    if len(parts) < 2 or parts[0] != '213':
        raise ValueError('Invalid MDTM response: ' + response)
    timestamp = parts[1].split('.')[0]
    return datetime.datetime.strptime(timestamp, '%Y%m%d%H%M%S').replace(tzinfo=UTC)


def _is_missing(error):
    if not isinstance(error, error_perm):
        return False
    message = str(error).lower()
    return message.startswith('550') and any(
        text in message for text in ('not found', 'no such', 'does not exist', 'missing'))


def _remove_entry(uploads, key, registry_path):
    uploads.pop(key, None)
    write_upload_registry(uploads, registry_path)


def _empty_summary():
    return {'checked': 0, 'deleted': 0, 'missing': 0, 'errors': 0, 'kept': 0, 'skipped': 0}


def _process_group(ftp, entries, uploads, registry_path, cutoff, summary, logger):
    for key, entry in entries:
        summary['checked'] += 1
        try:
            if not isinstance(entry, dict):
                summary['errors'] += 1
                continue
            name = entry['filename']
            try:
                server_time = _ftp_mtime(ftp, name)
            except Exception as exc:
                if _is_missing(exc):
                    _remove_entry(uploads, key, registry_path)
                    summary['missing'] += 1
                else:
                    # Without a server timestamp, deletion is not safe.
                    summary['errors'] += 1
                    summary['kept'] += 1
                    logger.warning(f'RETENTION: MDTM failed for {name}; keeping registry entry: {exc}')
                continue

            if entry.get('status') == 'pending':
                entry['status'] = 'uploaded'
                entry['uploaded_at'] = _iso(server_time)
                uploads[key] = entry
                write_upload_registry(uploads, registry_path)

            if server_time >= cutoff:
                summary['kept'] += 1
                continue

            try:
                ftp.delete(name)
            except Exception as exc:
                if _is_missing(exc):
                    _remove_entry(uploads, key, registry_path)
                    summary['missing'] += 1
                else:
                    summary['errors'] += 1
                    logger.error(f'RETENTION: Could not delete {name}: {exc}')
                continue

            _remove_entry(uploads, key, registry_path)
            summary['deleted'] += 1
            logger.info(f'RETENTION: Deleted old server file {name}')
        except Exception as exc:
            summary['errors'] += 1
            logger.error(f'RETENTION: Could not process {name}: {exc}')


def cleanup_old_uploads(serveraddress, user, pwd, uploadpath='',
                        max_age_days=30, registry_path=None, timeout=30,
                        logger=None, ftp_client=None):
    """Delete registered server files older than max_age_days.

    Every entry is bound to its server and upload path. Entries for another
    server are left untouched; paths on the current server are checked separately.
    A file is deleted only after a successful MDTM response proves its age.
    """
    logger = logger or logging.getLogger('mybooth')
    summary = _empty_summary()
    try:
        uploads = read_upload_registry(registry_path)
    except Exception as exc:
        summary['errors'] += 1
        logger.error(f'RETENTION: Could not read upload registry: {exc}')
        return summary
    if not uploads:
        return summary

    try:
        days = max(0, float(max_age_days))
    except (TypeError, ValueError):
        days = 30
    cutoff = datetime.datetime.now(UTC) - datetime.timedelta(days=days)

    groups = {}
    for key, entry in uploads.items():
        if not isinstance(entry, dict):
            summary['errors'] += 1
            continue
        if (not entry.get('filename') or not entry.get('server') or
                'path' not in entry):
            # Legacy or incomplete entries are never assigned to a new target.
            summary['skipped'] += 1
            continue
        entry_server = entry['server']
        entry_path = entry['path'] or ''
        if entry_server != serveraddress:
            summary['skipped'] += 1
            continue
        groups.setdefault(entry_path, []).append((key, entry))

    for path, entries in groups.items():
        ftp = ftp_client
        owns_ftp = ftp is None
        try:
            if owns_ftp:
                ftp = FTP()
                ftp.connect(serveraddress, 21, timeout=timeout)
                ftp.login(user, pwd)
            if getattr(ftp, 'sock', None) is not None:
                ftp.sock.settimeout(timeout)
            if path:
                ftp.cwd(path)
        except Exception as exc:
            summary['errors'] += 1
            logger.error(f'RETENTION: FTP connection failed for {path or "/"}: {exc}')
            if owns_ftp and ftp is not None:
                try:
                    ftp.close()
                except Exception:
                    pass
            continue

        try:
            _process_group(ftp, entries, uploads, registry_path, cutoff, summary, logger)
        finally:
            if owns_ftp:
                try:
                    ftp.close()
                except Exception:
                    pass

    return summary
