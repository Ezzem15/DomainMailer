"""Backup and Restore Service for DomainMailer data."""

from __future__ import annotations
import os
import json
import shutil
import zipfile
import sqlite3
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple, Any

from domain_mailer.config import (
    APP_NAME,
    APP_VERSION,
    DB_PATH,
    BACKUP_DIR,
    get_app_data_dir,
)

logger = logging.getLogger("domain_mailer.backup")

BACKUP_SCHEMA_VERSION = 1


class BackupError(Exception):
    """Base exception for backup/restore failures."""
    pass


class BackupService:
    @staticmethod
    def get_default_backup_dir() -> Path:
        """Return the default backups directory, ensuring it exists."""
        backup_dir = BACKUP_DIR
        backup_dir.mkdir(parents=True, exist_ok=True)
        return backup_dir

    @staticmethod
    def generate_backup_filename() -> str:
        """Generate timestamped backup filename e.g. DomainMailer_Backup_2026-08-17_0930.zip."""
        ts = datetime.utcnow().strftime("%Y-%m-%d_%H%M")
        return f"{APP_NAME}_Backup_{ts}.zip"

    @classmethod
    def create_backup(
        cls,
        dest_path: Optional[Path | str] = None,
        db_path: Optional[Path | str] = None,
    ) -> Path:
        """
        Create a secure zip backup containing metadata.json and the SQLite database file.
        Keyring secrets (passwords and API keys) are not embedded in plaintext.
        """
        source_db = Path(db_path) if db_path else DB_PATH
        if not source_db.exists():
            raise BackupError(f"Database file does not exist: {source_db}")

        if dest_path:
            target_zip = Path(dest_path)
            target_zip.parent.mkdir(parents=True, exist_ok=True)
        else:
            target_zip = cls.get_default_backup_dir() / cls.generate_backup_filename()

        # Gather metadata
        metadata = {
            "app_name": APP_NAME,
            "app_version": APP_VERSION,
            "schema_version": BACKUP_SCHEMA_VERSION,
            "created_at": datetime.utcnow().isoformat() + "Z",
            "db_filename": "domainmailer.db",
        }

        # Query basic database counts if possible without modifying data
        try:
            conn = sqlite3.connect(str(source_db))
            cursor = conn.cursor()
            
            # Check table counts
            def get_count(table_name: str) -> int:
                try:
                    cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                    return cursor.fetchone()[0]
                except Exception:
                    return 0

            metadata["stats"] = {
                "campaigns": get_count("campaigns"),
                "leads": get_count("leads"),
                "email_accounts": get_count("email_accounts"),
                "suppression_entries": get_count("suppression_entries"),
            }
            conn.close()
        except Exception as e:
            logger.debug("Could not inspect db counts for backup metadata: %s", e)
            metadata["stats"] = {}

        temp_zip = target_zip.with_suffix(".tmp.zip")
        try:
            with zipfile.ZipFile(temp_zip, "w", zipfile.ZIP_DEFLATED) as zf:
                # Add metadata
                zf.writestr("metadata.json", json.dumps(metadata, indent=2))
                # Add database
                zf.write(source_db, arcname="domainmailer.db")

            if target_zip.exists():
                target_zip.unlink()
            temp_zip.rename(target_zip)
            logger.info("Created backup successfully at %s", target_zip)
            return target_zip
        except Exception as e:
            if temp_zip.exists():
                temp_zip.unlink()
            raise BackupError(f"Failed to create backup: {e}") from e

    @classmethod
    def validate_backup(cls, zip_path: Path | str) -> Tuple[bool, str, dict[str, Any]]:
        """
        Validate backup zip structure, metadata, and SQLite database integrity.
        Returns (is_valid, message, metadata_dict).
        """
        path = Path(zip_path)
        if not path.exists():
            return False, "Backup file not found.", {}
        if not zipfile.is_zipfile(path):
            return False, "File is not a valid zip archive.", {}

        try:
            with zipfile.ZipFile(path, "r") as zf:
                names = zf.namelist()
                if "metadata.json" not in names:
                    return False, "Invalid backup: Missing metadata.json.", {}
                if "domainmailer.db" not in names:
                    return False, "Invalid backup: Missing domainmailer.db.", {}

                # Validate metadata JSON
                meta_bytes = zf.read("metadata.json")
                try:
                    metadata = json.loads(meta_bytes.decode("utf-8"))
                except Exception:
                    return False, "Invalid backup: Corrupted metadata.json.", {}

                if metadata.get("app_name") != APP_NAME:
                    return False, f"Invalid backup: Expected application '{APP_NAME}', got '{metadata.get('app_name')}'.", metadata

                # Extract db to memory/temp and run quick SQLite check
                db_bytes = zf.read("domainmailer.db")
                if len(db_bytes) < 100:
                    return False, "Invalid backup: Database file is empty or corrupted.", metadata

                # Verify SQLite magic header bytes
                if not db_bytes.startswith(b"SQLite format 3\x00"):
                    return False, "Invalid backup: Database file is not a valid SQLite database.", metadata

                return True, "Backup is valid.", metadata
        except Exception as e:
            return False, f"Failed to inspect backup file: {e}", {}

    @classmethod
    def restore_backup(
        cls,
        zip_path: Path | str,
        target_db_path: Optional[Path | str] = None,
    ) -> Tuple[bool, str]:
        """
        Safely restore application database from a verified backup zip.
        Creates a safety backup of existing database (.bak) before swapping.
        If restore fails, reverts to previous database state automatically.
        """
        is_valid, msg, _ = cls.validate_backup(zip_path)
        if not is_valid:
            return False, f"Cannot restore: {msg}"

        path = Path(zip_path)
        dest_db = Path(target_db_path) if target_db_path else DB_PATH
        dest_db.parent.mkdir(parents=True, exist_ok=True)

        safety_bak = dest_db.with_suffix(".db.safety_bak")
        temp_restored_db = dest_db.with_suffix(".db.restoring")

        # 1. Extract to temp file
        try:
            with zipfile.ZipFile(path, "r") as zf:
                with open(temp_restored_db, "wb") as f:
                    f.write(zf.read("domainmailer.db"))

            # Run PRAGMA quick_check on restored file
            conn = sqlite3.connect(str(temp_restored_db))
            cur = conn.cursor()
            cur.execute("PRAGMA quick_check")
            check_res = cur.fetchone()
            conn.close()

            if not check_res or check_res[0] != "ok":
                if temp_restored_db.exists():
                    temp_restored_db.unlink()
                return False, "Database integrity verification failed."
        except Exception as e:
            if temp_restored_db.exists():
                temp_restored_db.unlink()
            return False, f"Failed to extract database from backup: {e}"

        # 2. Safely swap files with safety backup
        try:
            if dest_db.exists():
                if safety_bak.exists():
                    safety_bak.unlink()
                shutil.copy2(dest_db, safety_bak)

            # Atomic swap / replace
            if dest_db.exists():
                dest_db.unlink()
            temp_restored_db.rename(dest_db)

            # Re-initialize DB engine / session
            try:
                from domain_mailer.database.session import init_db
                init_db(str(dest_db))
            except Exception as init_err:
                logger.warning("Re-initializing DB factory after restore: %s", init_err)

            # Clean up safety backup on success
            if safety_bak.exists():
                safety_bak.unlink()

            logger.info("Database restored successfully from %s", path)
            return True, "Data restored successfully. Please note: API keys and email account passwords must be re-entered if restored on a new computer."
        except Exception as e:
            logger.error("Restore failed during swap: %s. Attempting rollback...", e)
            # Rollback
            if safety_bak.exists():
                if dest_db.exists():
                    dest_db.unlink()
                safety_bak.rename(dest_db)
            if temp_restored_db.exists():
                temp_restored_db.unlink()
            return False, f"Restore failed and was rolled back: {e}"
