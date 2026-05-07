"""Import a Telegram Desktop tdata folder (or zip-archive of one) into a Telethon string session.

Uses opentele.TDesktop with `UseCurrentSession` so the original DC and auth_key are
preserved one-to-one — no network call to CreateNewSession, no risk of invalidating
the existing tdata.
"""

from __future__ import annotations

import logging
import shutil
import tempfile
import zipfile
from pathlib import Path

from opentele.api import UseCurrentSession
from opentele.td import TDesktop
from telethon.sessions import StringSession

logger = logging.getLogger(__name__)


def _find_tdata_root(root: Path) -> Path:
    """Locate the actual tdata directory inside an arbitrary upload tree."""
    if (root / "key_datas").exists() or (root / "key_data").exists():
        return root
    for candidate in root.rglob("key_datas"):
        return candidate.parent
    for candidate in root.rglob("key_data"):
        return candidate.parent
    raise ValueError("tdata layout not recognised: no key_data(s) file found")


async def tdata_zip_to_string_session(zip_bytes: bytes) -> str:
    """Extract zip → locate tdata folder → produce a Telethon StringSession string."""
    workdir = Path(tempfile.mkdtemp(prefix="tdata_import_"))
    try:
        archive_path = workdir / "upload.zip"
        archive_path.write_bytes(zip_bytes)
        with zipfile.ZipFile(archive_path) as zf:
            zf.extractall(workdir)
        tdata_root = _find_tdata_root(workdir)
        logger.info("tdata located at %s", tdata_root)

        tdesk = TDesktop(str(tdata_root))
        if not tdesk.isLoaded():
            raise ValueError("opentele could not load tdata (corrupted or wrong key)")

        client = await tdesk.ToTelethon(
            session=StringSession(), flag=UseCurrentSession
        )
        try:
            session_str = StringSession.save(client.session)
        finally:
            try:
                await client.disconnect()
            except Exception:
                pass
        if not session_str:
            raise ValueError("Empty session string after conversion")
        return session_str
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
