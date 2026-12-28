"""
ChiSurf Update Mechanism
========================

This module provides functionality to update ChiSurf.
It supports updating on Windows, macOS, and Linux, and handles elevated
privileges when needed.

Usage:
------
To check for updates:
```python
from chisurf.plugins.updater import check_for_updates
update_available, latest_version, error = check_for_updates()
```

To perform an update:
```python
from chisurf.plugins.updater import update_chisurf
success, error = update_chisurf(callback=lambda msg: print(msg))
```

The update mechanism works by:
1. Checking for updates from a specified URL
2. Downloading and installing updates using the package manager
3. Handling platform-specific update logic (Windows, macOS, Linux)
4. Handling elevated privileges when needed
5. Informing the user to restart the application manually after updating

The update process will close all ChiSurf windows and continue in a separate window.
After the update completes, the user will need to restart ChiSurf manually.
"""

from __future__ import annotations

import json
import logging
import os
import pathlib
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any

from chisurf.core import info
from chisurf.core.settings.path_utils import get_path

#: The first lines of every batch file written here. ``cmd`` reads the file in the code page of the
#: console, so the paths in it ("C:\\Users\\Müller") are right only after it was told that the file is
#: UTF-8.
BATCH_HEAD = "@echo off\nchcp 65001 >nul\n"


class ChiSurfUpdater:
    """
    A class to handle the updating of ChiSurf.

    This updater can:
    1. Check for updates from a specified URL
    2. Download and install updates using the package manager
    3. Handle platform-specific update logic (Windows, macOS, Linux)
    4. Restart the application after updating

    Note: For broader package management (listing/searching/installing arbitrary
    packages, managing environments and channels), see the `PackageManager` class defined
    in this module. The updater will instantiate and share configuration with it.
    """

    def __init__(self, update_url: str | None = None, channel: str = "main"):
        """
        Initialize the updater.

        Args:
            update_url: This parameter is ignored. The updater always uses the hardcoded URL
                        "https://www.peulen.xyz/downloads/chisurf/"
            channel: Update channel to use
        """
        # Initialize system attribute first
        self.system = platform.system().lower()

        # Define the hardcoded URL - this is the only URL that will be used
        url = "https://www.peulen.xyz/downloads/chisurf/"

        # Check if the URL is a local folder using the improved logic
        is_local_folder = False
        if url:
            # Check if it's a URL (starts with http://, https://, ftp://, etc.)
            if re.match(r"^(https?|ftp)://", url):
                is_local_folder = False
            else:
                # Try to convert to a Path object and check if it exists
                try:
                    path = pathlib.Path(url)
                    # If the path exists and is a directory, it's a local folder
                    if path.exists() and path.is_dir():
                        is_local_folder = True
                    else:
                        # If it doesn't exist yet, check if it looks like a local path
                        if self.system == "windows":
                            # Windows path patterns: drive letter, UNC path, or absolute path
                            is_local_folder = bool(
                                re.match(r"^[a-zA-Z]:\\", url)  # Drive letter
                                or re.match(r"^\\\\", url)  # UNC path
                                or os.path.isabs(url)
                            )  # Absolute path
                        else:
                            # Unix path pattern: starts with / or ~
                            is_local_folder = url.startswith("/") or url.startswith("~")
                except Exception:
                    # If there's an error, assume it's not a local folder
                    is_local_folder = False

        # If it's not a local folder and doesn't already end with '/conda', append '/conda'
        if not is_local_folder and not url.endswith("/conda"):
            # Remove trailing slash if present
            if url.endswith("/"):
                url = url[:-1]
            # Append '/conda' (kept for server directory structure compatibility)
            url += "/conda"

        logging.info(f"Update URL: {url}")
        self.update_url = url
        self.channel = channel
        self.current_version = info.__version__
        self.settings_path = get_path("settings")
        # Expose a shared PackageManager for general package management
        self.pkg_manager: PackageManager | None
        try:
            self.pkg_manager = PackageManager(self)
        except Exception:
            self.pkg_manager = None

    def check_for_updates(self) -> tuple[bool, str | None, str | None]:
        """
        Check if updates are available.

        Returns:
            Tuple containing:
            - Boolean indicating if an update is available
            - Latest version string if update is available, None otherwise
            - Error message if an error occurred, None otherwise
        """
        logging.info(f"Checking for updates (current version: {self.current_version})")

        def _parse_version(v: str) -> tuple:
            """Parse version string into a tuple for robust comparison.
            Supports semantic versions like '1.10.2', date-like '25.08.14', and dev versions like '26.dev123'.
            Falls back to extracting integers; non-numeric parts are ignored.
            """
            try:
                # Handle dev versions like '26.dev123' - treat as lower than any release
                dev_match = re.match(r"^(\d+)\.dev(\d+)$", v)
                if dev_match:
                    year = int(dev_match.group(1))
                    dev_num = int(dev_match.group(2))
                    # Return as (year, 0, dev_num, 0) so it sorts below releases
                    return (year, 0, dev_num, 0)

                # Normalize separators to dots and split for regular versions
                parts = re.split(r"[^0-9]+", v)
                nums = [int(p) for p in parts if p != ""]
                # Pad to 3 for common semver comparisons
                while len(nums) < 3:
                    nums.append(0)
                return tuple(nums[:4])
            except Exception:
                return (0,)

        try:
            logging.debug("Getting update information")
            update_info = self._get_update_info()

            if not update_info:
                logging.info("No update information available")
                return False, None, None

            latest_version = update_info["latest_version"]
            logging.info(f"Latest version available: {latest_version}")

            if _parse_version(latest_version) > _parse_version(self.current_version):
                logging.info(f"Update available: {self.current_version} -> {latest_version}")
                return True, latest_version, None

            logging.info(f"Already up to date (version {self.current_version})")
            return False, None, None

        except Exception as e:
            error_msg = f"Error checking for updates: {str(e)}"
            logging.error(error_msg)
            return False, None, error_msg

    def update_to_version(
        self, file_path: str, callback=None, auto_restart=True
    ) -> tuple[bool, str | None]:
        """
        Update ChiSurf to a specific version using the provided file.

        Args:
            file_path: Path to the update file
            callback: Optional callback function to report progress
            auto_restart: This parameter is ignored. The user must restart manually after the update.

        Returns:
            Tuple containing:
            - Boolean indicating if the update was successful
            - Error message if an error occurred, None otherwise

        Note:
            The update process will close all ChiSurf windows and continue in a separate window.
            After the update completes, the user will need to restart ChiSurf manually.
        """
        logging.info(f"Starting update to version from file: {file_path}")
        try:
            # Report progress
            message = f"Preparing to update from file: {file_path}"
            logging.info(message)
            if callback:
                callback(message)

            # Check if it's a remote URL
            is_remote_url = bool(re.match(r"^(https?|ftp)://", file_path))
            local_file_path = file_path

            # If it's a remote URL, download it to a temporary file first
            if is_remote_url:
                message = f"Downloading update file from: {file_path}"
                logging.info(message)
                if callback:
                    callback(message)

                try:
                    # Create a temporary directory to store the downloaded file
                    temp_dir = tempfile.mkdtemp(prefix="chisurf_update_")
                    logging.debug(f"Created temporary directory: {temp_dir}")

                    # Extract the filename from the URL
                    file_name = os.path.basename(file_path)
                    if not file_name:
                        file_name = "chisurf_update.tar.bz2"
                    logging.debug(f"Using filename: {file_name}")

                    # Create the local file path
                    local_file_path = os.path.join(temp_dir, file_name)
                    logging.debug(f"Local file path: {local_file_path}")

                    # Define a download progress hook that logs and calls the callback
                    def download_progress_hook(count, block_size, total_size):
                        if total_size > 0:
                            downloaded = count * block_size
                            percent = 100.0 * downloaded / total_size
                            mb_downloaded = downloaded / (1024 * 1024)
                            mb_total = total_size / (1024 * 1024)

                            progress_msg = f"Downloading: {mb_downloaded:.1f} MB of {mb_total:.1f} MB ({percent:.1f}%)"
                            logging.debug(progress_msg)

                            if callback:
                                callback(progress_msg)

                    # Download the file
                    logging.debug(f"Starting download from {file_path} to {local_file_path}")
                    urllib.request.urlretrieve(
                        file_path, local_file_path, reporthook=download_progress_hook
                    )

                    message = f"Download complete. Saved to: {local_file_path}"
                    logging.info(message)
                    if callback:
                        callback(message)
                except Exception as e:
                    error_msg = f"Failed to download update file: {str(e)}"
                    logging.error(error_msg)
                    return False, error_msg

            # Check if the file exists
            if not os.path.exists(local_file_path):
                error_msg = f"Update file not found: {local_file_path}"
                logging.error(error_msg)
                return False, error_msg

            # Determine if we need elevated privileges
            needs_elevation = self._needs_elevation()
            logging.debug(f"Needs elevation: {needs_elevation}")

            # Prepare the update command based on the file type
            file_ext = os.path.splitext(local_file_path)[1].lower()
            logging.debug(f"File extension: {file_ext}")

            if file_ext == ".exe":
                # For Windows installers
                cmd = [local_file_path, "/S"]  # Silent install
                logging.info("Using Windows installer (.exe)")
            elif file_ext in [".msi", ".msix"]:
                # For Windows MSI packages
                cmd = ["msiexec", "/i", local_file_path, "/quiet", "/norestart"]
                logging.info("Using Windows MSI package")
            elif file_ext in [".tar.bz2", ".tar.gz", ".bz2", ".gz", ".conda"]:
                # For environment packages
                pkg_exe = self._get_pkg_executable()
                logging.info(f"Using update package with executable: {pkg_exe}")

                # Get the environment path (where chisurf is installed)
                env_path = sys.prefix
                logging.debug(f"Environment path: {env_path}")

                # Use install command with --update-deps to handle dependencies automatically
                cmd = [
                    pkg_exe,
                    "install",
                    "--yes",
                    "--update-deps",
                    "--force-reinstall",
                    "--prefix",
                    env_path,
                    local_file_path,
                ]
                logging.info("Using package manager install with --update-deps")
            else:
                # Unknown file type
                error_msg = f"Unsupported update file type: {file_ext}"
                logging.error(error_msg)
                return False, error_msg

            # Create a string representation of the command for display
            cmd_str = " ".join(cmd)
            logging.info(f"Update command: {cmd_str}")

            # Show the command to the user
            if callback:
                callback(f"Command: {cmd_str}")

            # Display a warning that all ChiSurf windows will be closed
            warning_msg = "WARNING: All ChiSurf windows will be closed before starting the update."
            logging.warning(warning_msg)
            if callback:
                callback(warning_msg)
                callback("The update will continue in a separate window.")

            # Run the update in a separate process
            logging.info("Starting update in separate process")
            return self._run_update_in_separate_process(cmd, callback)

        except Exception as e:
            error_msg = f"Error during update: {str(e)}"
            logging.error(error_msg)
            return False, error_msg

    def update(self, callback=None, auto_restart=True) -> tuple[bool, str | None]:
        """
        Update ChiSurf to the latest version.

        Args:
            callback: Optional callback function to report progress
            auto_restart: This parameter is ignored. The user must restart manually after the update.

        Returns:
            Tuple containing:
            - Boolean indicating if the update was successful
            - Error message if an error occurred, None otherwise

        Note:
            The update process will close all ChiSurf windows and continue in a separate window.
            After the update completes, the user will need to restart ChiSurf manually.
        """
        logging.info("Starting update to latest version")
        try:
            # Check if an update is available
            logging.debug("Checking if an update is available")
            update_available, latest_version, error = self.check_for_updates()

            if error:
                logging.error(f"Error checking for updates: {error}")
                return False, error

            if not update_available:
                message = "Already up to date"
                logging.info(message)
                return True, message

            # Get update information
            logging.debug("Getting update information")
            update_info = self._get_update_info()
            if not update_info:
                error_msg = "Update information not available"
                logging.error(error_msg)
                return False, error_msg

            # Report progress
            message = "Preparing to update..."
            logging.info(message)
            if callback:
                callback(message)

            # If the update URL is a local folder and we have available versions,
            # use the first (latest) version
            if (
                self._is_local_folder()
                and "available_versions" in update_info
                and update_info["available_versions"]
            ):
                latest_version_info = update_info["available_versions"][0]
                logging.info(
                    f"Using local version: {latest_version_info['version']} from {latest_version_info['file_path']}"
                )
                return self.update_to_version(latest_version_info["file_path"], callback)

            # Otherwise, use the standard update mechanism
            logging.info("Using standard update mechanism")

            # Determine if we need elevated privileges
            needs_elevation = self._needs_elevation()
            logging.debug(f"Needs elevation: {needs_elevation}")

            # Prepare the update command
            logging.debug("Preparing update command")
            cmd, cmd_str = self._prepare_update_command(update_info)
            logging.info(f"Update command: {cmd_str}")

            # Show the command to the user
            if callback:
                callback(f"Command: {cmd_str}")

            # Display a warning that all ChiSurf windows will be closed
            warning_msg = "WARNING: All ChiSurf windows will be closed before starting the update."
            logging.warning(warning_msg)
            if callback:
                callback(warning_msg)
                callback("The update will continue in a separate window.")

            # Run the update in a separate process
            logging.info("Starting update in separate process")
            return self._run_update_in_separate_process(cmd, callback)

        except Exception as e:
            error_msg = f"Error during update: {str(e)}"
            logging.error(error_msg)
            return False, error_msg

    def _is_local_folder(self) -> bool:
        """
        Check if the update URL is a local folder.

        Returns:
            Boolean indicating if the update URL is a local folder
        """
        # Check if it's a URL (starts with http://, https://, ftp://, etc.)
        if re.match(r"^(https?|ftp)://", self.update_url):
            return False

        # Try to convert to a Path object and check if it exists
        try:
            path = pathlib.Path(self.update_url)
            # If the path exists and is a directory, it's a local folder
            if path.exists() and path.is_dir():
                return True
            else:
                # If it doesn't exist yet, check if it looks like a local path
                if self.system == "windows":
                    # Windows path patterns: drive letter, UNC path, or absolute path
                    return bool(
                        re.match(r"^[a-zA-Z]:\\", self.update_url)  # Drive letter
                        or re.match(r"^\\\\", self.update_url)  # UNC path
                        or os.path.isabs(self.update_url)
                    )  # Absolute path
                else:
                    # Unix path pattern: starts with / or ~
                    return self.update_url.startswith("/") or self.update_url.startswith("~")
        except Exception:
            # If there's an error, assume it's not a local folder
            return False

    def _process_update_file(self, file: pathlib.Path) -> list[dict[str, Any]]:
        """
        Process an update file to extract version information.

        Args:
            file: Path to the update file

        Returns:
            List of dictionaries containing version information
        """
        file_name = file.name.lower()

        version_match = re.search(r"(\d+\.\d+\.\d+)", file_name)
        if not version_match:
            version_match = re.search(r"(\d{2}\.\d{2}\.\d{2})", file_name)
        if not version_match:
            version_match = re.search(r"(\d+\.dev\d+)", file_name)
        if not version_match:
            version_match = re.search(r"(\d+)", file_name)
        if not version_match:
            return []

        version = version_match.group(1)
        return [
            {
                "version": version,
                "file_path": str(file),
                "file_name": file.name,
            }
        ]

    def _list_available_versions(self) -> list[dict[str, Any]]:
        """
        List available versions from the update folder.

        Returns:
            List of dictionaries containing version information
        """
        if not self._is_local_folder():
            return []

        def _parse_version(v: str) -> tuple:
            try:
                dev_match = re.match(r"^(\d+)\.dev(\d+)$", v)
                if dev_match:
                    return (int(dev_match.group(1)), 0, int(dev_match.group(2)), 0)
                parts = re.split(r"[^0-9]+", v)
                nums = [int(p) for p in parts if p != ""]
                while len(nums) < 3:
                    nums.append(0)
                return tuple(nums[:4])
            except Exception:
                return (0,)

        try:
            update_path = pathlib.Path(self.update_url)
            if not update_path.exists() or not update_path.is_dir():
                return []

            current_os = self.system
            os_names = {
                "windows": ["win", "windows"],
                "darwin": ["mac", "macos", "darwin"],
                "linux": ["linux"],
            }
            os_specific_names = os_names.get(current_os, [current_os])

            versions = []
            os_subdirs = []
            for subdir in update_path.glob("*"):
                if subdir.is_dir():
                    subdir_name = subdir.name.lower()
                    if any(os_name in subdir_name for os_name in os_specific_names):
                        os_subdirs.append(subdir)

            if os_subdirs:
                for subdir in os_subdirs:
                    for file in subdir.glob("*"):
                        if file.is_file():
                            file_name = file.name.lower()
                            if "chisurf" not in file_name:
                                continue
                            versions.extend(self._process_update_file(file))

            for file in update_path.glob("*"):
                if file.is_dir():
                    continue
                file_name = file.name.lower()
                if not any(os_name in file_name for os_name in os_specific_names):
                    continue
                if "chisurf" not in file_name:
                    continue
                versions.extend(self._process_update_file(file))

            versions.sort(key=lambda x: _parse_version(x["version"]), reverse=True)
            return versions
        except Exception as e:
            logging.error(f"Error listing available versions: {str(e)}")
            return []

    def _list_remote_versions(self) -> list[dict[str, Any]]:
        """
        List available versions from a remote HTTP source.

        Returns:
            List of dictionaries containing version information
        """
        if self._is_local_folder():
            return []

        def _parse_version(v: str) -> tuple:
            try:
                dev_match = re.match(r"^(\d+)\.dev(\d+)$", v)
                if dev_match:
                    return (int(dev_match.group(1)), 0, int(dev_match.group(2)), 0)
                parts = re.split(r"[^0-9]+", v)
                nums = [int(p) for p in parts if p != ""]
                while len(nums) < 3:
                    nums.append(0)
                return tuple(nums[:4])
            except Exception:
                return (0,)

        try:
            current_os = self.system
            os_names = {
                "windows": ["win", "windows"],
                "darwin": ["mac", "macos", "darwin"],
                "linux": ["linux"],
            }
            os_specific_names = os_names.get(current_os, [current_os])

            url = self.update_url
            if not url.endswith("/"):
                url += "/"

            def extract_version(filename):
                version_match = re.search(r"(\d+\.\d+\.\d+)", filename)
                if not version_match:
                    version_match = re.search(r"(\d{2}\.\d{2}\.\d{2})", filename)
                if not version_match:
                    version_match = re.search(r"(\d+\.dev\d+)", filename)
                if not version_match:
                    version_match = re.search(r"(\d+)", filename)
                if not version_match:
                    return None
                return version_match.group(1)

            def process_file_link(link, base_url, skip_os_check=False):
                if link.endswith("/"):
                    return None
                link_lower = link.lower()
                if not skip_os_check and not any(
                    os_name in link_lower for os_name in os_specific_names
                ):
                    return None
                if "chisurf" not in link_lower:
                    return None
                version = extract_version(link_lower)
                if not version:
                    return None
                return {
                    "version": version,
                    "file_path": base_url + link,
                    "file_name": link,
                }

            def fetch_and_parse_html(fetch_url):
                try:
                    with urllib.request.urlopen(fetch_url) as response:
                        html = response.read().decode("utf-8")
                    return re.findall(r"href=[\'\"]?([^\'\" >]+)", html)
                except urllib.error.URLError as e:
                    logging.error(f"Error fetching directory listing from {fetch_url}: {e}")
                    return []

            versions = []
            main_links = fetch_and_parse_html(url)

            os_subdirs = []
            for link in main_links:
                if link.endswith("/") and not link.startswith(".."):
                    link_lower = link.lower()
                    if any(os_name in link_lower for os_name in os_specific_names):
                        os_subdirs.append(link)

            for link in main_links:
                version_info = process_file_link(link, url)
                if version_info:
                    versions.append(version_info)

            for subdir in os_subdirs:
                subdir_url = url + subdir
                subdir_links = fetch_and_parse_html(subdir_url)
                for link in subdir_links:
                    version_info = process_file_link(link, subdir_url, skip_os_check=True)
                    if version_info:
                        versions.append(version_info)

            versions.sort(key=lambda x: _parse_version(x["version"]), reverse=True)
            return versions
        except Exception as e:
            logging.error(f"Error listing remote versions: {str(e)}")
            return []

    def _get_update_info(self) -> dict[str, Any] | None:
        """
        Get update information from the remote server.

        Returns:
            Dictionary containing update information, or None if not available
        """
        # Check if the update URL is a local folder
        if self._is_local_folder():
            # Get available versions from the folder
            versions = self._list_available_versions()

            if not versions:
                return None

            # Use the newest version
            latest_version = versions[0]

            # Create update info
            update_info = {
                "latest_version": latest_version["version"],
                "package_url": latest_version["file_path"],
                "release_notes": f"Version {latest_version['version']} from local folder",
                "channels": ["conda-forge", "defaults"],
                "available_versions": versions,
                "changelog": self._build_changelog(self.current_version, latest_version["version"]),
            }

            return update_info
        else:
            # For remote URLs, try to fetch available versions
            versions = self._list_remote_versions()

            if versions:
                # Use the newest version
                latest_version = versions[0]

                # Create update info
                update_info = {
                    "latest_version": latest_version["version"],
                    "package_url": latest_version["file_path"],
                    "release_notes": f"Version {latest_version['version']} from remote server",
                    "channels": ["conda-forge", "defaults"],
                    "available_versions": versions,
                    "changelog": self._build_changelog(
                        self.current_version, latest_version["version"]
                    ),
                }

                return update_info

            # If we couldn't get versions from the remote URL, return None
            logging.warning("No versions found at the update URL")
            return None

    def _parse_version_date(self, v: str) -> datetime | None:
        """Parse version strings like 'yy.mm.dd' or 'yyyy.mm.dd' to a UTC datetime at start of day."""
        try:
            parts = re.split(r"[^0-9]+", v)
            nums = [int(p) for p in parts if p != ""]
            if len(nums) >= 3:
                y, m, d = nums[0], nums[1], nums[2]
                if y < 100:
                    y += 2000
                return datetime(y, m, d, tzinfo=timezone.utc)
        except Exception:
            pass
        return None

    def _extract_repo_slug(self) -> tuple[str, str] | None:
        """Extract (owner, repo) from info.update_url or help_url if possible."""
        url = (
            getattr(info, "update_url", "")
            or getattr(info, "__url__", "")
            or getattr(info, "help_url", "")
        )
        if not url:
            return None
        try:
            m = re.search(r"github\.com/([^/]+)/([^/]+)", url)
            if m:
                owner = m.group(1)
                repo = m.group(2)
                # Strip trailing anchors like 'releases' from repo if present
                repo = repo.replace(".git", "")
                if repo.endswith("?"):
                    repo = repo.split("?")[0]
                return owner, repo
        except Exception:
            return None
        return None

    def _build_changelog(self, from_version: str, to_version: str, limit: int = 50) -> str:
        """Build a simple changelog by querying GitHub commits between version dates.
        Falls back to a helpful message if not available.
        """
        try:
            owner_repo = self._extract_repo_slug()
            since_dt = self._parse_version_date(from_version) if from_version else None
            until_dt = self._parse_version_date(to_version) if to_version else None

            if not owner_repo or not until_dt:
                return (
                    f"Changes since {from_version} -> {to_version} could not be determined automatically.\n"
                    f"Visit the repository for details: https://github.com/Fluorescence-Tools/chisurf"
                )

            owner, repo = owner_repo

            # If since date missing or invalid, assume 14 days prior to 'until'
            if not since_dt:
                since_dt = until_dt - timedelta(days=14)

            # Ensure since < until; if equal or after, step back a day
            if since_dt >= until_dt:
                since_dt = until_dt - timedelta(days=1)

            # Use end-of-day for until by adding one day
            until_plus = until_dt + timedelta(days=1)

            # Determine branch to query (default to development)
            branch = getattr(self, "channel", None)
            if isinstance(branch, str) and branch:
                bl = branch.lower()
                if bl.startswith("dev"):
                    branch = "development"
                elif bl in ("main", "master"):
                    branch = bl
                else:
                    branch = branch
            else:
                branch = "development"

            branch_q = urllib.parse.quote(str(branch))

            api_url = (
                f"https://api.github.com/repos/{owner}/{repo}/commits?"
                f"since={since_dt.isoformat()}&until={until_plus.isoformat()}&per_page=100&sha={branch_q}"
            )

            headers = {"User-Agent": "ChiSurf-Updater", "Accept": "application/vnd.github+json"}

            req = urllib.request.Request(api_url, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = resp.read().decode("utf-8")
            commits = json.loads(data)
            if not isinstance(commits, list):
                commits = []

            lines = []
            for c in commits[:limit]:
                try:
                    commit = c.get("commit", {})
                    msg = commit.get("message", "").split("\n")[0].strip()
                    if msg.lower().startswith("merge"):
                        continue
                    author = (
                        commit.get("author", {}).get("name")
                        or c.get("author", {}).get("login")
                        or "unknown"
                    )
                    date_str = commit.get("author", {}).get("date", "")
                    # Normalize date short
                    date_short = date_str[:10] if date_str else ""
                    if msg:
                        lines.append(f"- {date_short} {msg} (by {author})")
                except Exception:
                    continue

            compare_hint = f"https://github.com/{owner}/{repo}/commits"

            if not lines:
                return (
                    f"Changes between {from_version} and {to_version} on branch '{branch}':\n"
                    f"(No commits found in the requested date range.)\n\n"
                    f"See commit history: {compare_hint}"
                )

            if len(commits) > limit:
                lines.append(f"... and {len(commits) - limit} more commits")

            header = f"Changes between {from_version} and {to_version}:\n"
            footer = f"\nMore details: {compare_hint}"
            return header + "\n".join(lines) + footer
        except Exception as e:
            # Fallback message on any failure
            return (
                f"Changes since {from_version} -> {to_version} could not be retrieved ({e}).\n"
                f"Visit: https://github.com/Fluorescence-Tools/chisurf/commits"
            )

    def _needs_elevation(self) -> bool:
        """
        Determine if elevated privileges are needed for the update.

        Returns:
            Boolean indicating if elevated privileges are needed
        """
        if self.system == "windows":
            # Check if the installation directory is in Program Files
            chisurf_path = get_path("chisurf")
            program_files = os.environ.get("ProgramFiles", "C:\\Program Files")
            program_files_x86 = os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")

            return str(chisurf_path).startswith(program_files) or str(chisurf_path).startswith(
                program_files_x86
            )

        # On Unix-like systems, check if the environment is in a system directory
        pkg_prefix = os.environ.get("CONDA_PREFIX", "")
        return pkg_prefix.startswith("/usr") and not pkg_prefix.startswith("/usr/local")

    def _check_missing_dependencies(self) -> list[str]:
        """
        This method is kept for backward compatibility but now returns an empty list.
        Dependency resolution is handled automatically when installing or updating packages.

        Returns:
            Empty list (no missing dependencies to manually install)
        """
        logging.info("Dependency checking is handled by the package manager automatically")
        return []

    def _prepare_update_command(self, update_info: dict[str, Any]) -> tuple[list[str], str]:
        """
        Prepare the command to update ChiSurf.

        Args:
            update_info: Dictionary containing update information

        Returns:
            Tuple containing:
            - List of command arguments
            - String representation of the command for display
        """
        # Get the package manager executable
        pkg_exe = self._get_pkg_executable()

        # Prepare channels
        channels = update_info.get("channels", ["conda-forge", "defaults"])
        channel_args = []
        for channel in channels:
            channel_args.extend(["-c", channel])

        # Get the environment path (where chisurf is installed)
        env_path = sys.prefix

        # Use install command with --update-deps to ensure all dependencies are installed/updated
        cmd = [
            pkg_exe,
            "install",
            "-y",
            "--update-deps",
            "--prefix",
            env_path,
            "chisurf",
            *channel_args,
        ]
        logging.info("Using package manager install with --update-deps")

        # Create a string representation for display
        cmd_str = " ".join(cmd)

        return cmd, cmd_str

    def _get_pkg_executable(self) -> str:
        """
        Get the path to the package manager executable.

        Returns:
            Path to the executable
        """
        # Try to get from package manager class
        if self.pkg_manager:
            return self.pkg_manager.pkg_exe()

        pm = PackageManager(self)
        return pm.pkg_exe()

    def _run_command(self, cmd: list[str]) -> tuple[bool, str | None]:
        """
        Run a command and return the result.

        Args:
            cmd: Command to run as a list of arguments

        Returns:
            Tuple containing:
            - Boolean indicating if the command was successful
            - Error message if the command failed, None otherwise
        """
        try:
            # Log the command being executed
            logging.debug(f"Executing command: {' '.join(cmd)}")

            popen_cmd = cmd
            use_shell = False

            # On Windows, calling a .bat/.cmd directly without shell may fail.
            if self.system == "windows":
                exe = (cmd[0] if cmd else "").lower()
                if exe.endswith(".bat") or exe.endswith(".cmd"):
                    # Wrap with cmd.exe /C
                    popen_cmd = ["cmd.exe", "/C", *cmd]
                    logging.debug("Wrapping batch file execution with cmd.exe /C for Windows")

            process = subprocess.Popen(
                popen_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                errors="replace",
                shell=use_shell,
            )
            stdout, stderr = process.communicate()

            # Log command output at debug level instead of displaying it
            if stdout:
                logging.debug(f"Command stdout:\n{stdout}")
            if stderr:
                logging.debug(f"Command stderr:\n{stderr}")

            if process.returncode != 0:
                error_msg = f"Command failed with exit code {process.returncode}: {stderr}"
                logging.error(error_msg)
                return False, error_msg

            return True, None
        except Exception as e:
            error_msg = f"Exception while executing command: {str(e)}"
            logging.error(error_msg)
            return False, error_msg

    def _run_with_elevation(self, cmd: list[str]) -> tuple[bool, str | None]:
        """
        Run a command with elevated privileges on Windows.

        Args:
            cmd: Command to run as a list of arguments

        Returns:
            Tuple containing:
            - Boolean indicating if the command was successful
            - Error message if the command failed, None otherwise
        """
        if self.system != "windows":
            return self._run_command(cmd)

        try:
            # Create a temporary batch file to run the command with logging
            temp_dir = tempfile.mkdtemp(prefix="chisurf_elev_")
            log_file = os.path.join(temp_dir, "elevated_command.log")

            # Properly quote arguments that contain spaces
            quoted_cmd = [
                f'"{arg}"' if " " in str(arg) and not str(arg).startswith('"') else str(arg)
                for arg in cmd
            ]
            win_cmd_str = " ".join(quoted_cmd)

            batch_file = os.path.join(temp_dir, "run_elevated.bat")
            with open(batch_file, "w", encoding="utf-8") as f:
                f.write(BATCH_HEAD)
                f.write(f'echo Running elevated command at %DATE% %TIME% > "{log_file}"\n')
                f.write(f'echo Command: {win_cmd_str} >> "{log_file}"\n')
                # Execute the command and capture all output to the log
                f.write(f'{win_cmd_str} >> "{log_file}" 2>&1\n')
                f.write("set EXITCODE=%ERRORLEVEL%\n")
                f.write('echo. >> "' + log_file + '"\n')
                f.write('echo Exit code: %EXITCODE% >> "' + log_file + '"\n')
                f.write("if %EXITCODE% NEQ 0 (\n")
                f.write(
                    '  echo Elevated command failed with error code %EXITCODE% >> "'
                    + log_file
                    + '"\n'
                )
                f.write("  exit /b %EXITCODE%\n")
                f.write(")\n")
                f.write('echo Elevated command completed successfully >> "' + log_file + '"\n')
                f.write("exit /b 0\n")

            # Run the batch file with elevated privileges using PowerShell and wait for completion
            powershell_cmd = [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                f"$p = Start-Process -FilePath '{batch_file}' -Verb RunAs -Wait -PassThru; exit $p.ExitCode",
            ]

            logging.debug(f"Running elevated batch: {batch_file}")
            logging.debug(f"Elevated log will be written to: {log_file}")

            process = subprocess.Popen(
                powershell_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                errors="replace",
            )
            stdout, stderr = process.communicate()

            if stdout:
                logging.debug(f"Elevation launcher stdout:\n{stdout}")
            if stderr:
                logging.debug(f"Elevation launcher stderr:\n{stderr}")

            # Read last lines of the elevated log if present for quick context
            tail_hint = ""
            try:
                if os.path.exists(log_file):
                    with open(log_file, encoding="utf-8", errors="ignore") as lf:
                        lines = lf.readlines()
                        tail = "".join(lines[-25:]) if lines else ""
                        tail_hint = tail.strip()
            except Exception:
                pass

            if process.returncode != 0:
                err_msg = (
                    f"Elevation failed with exit code {process.returncode}. See log: {log_file}"
                )
                if tail_hint:
                    err_msg += f"\n--- Log tail ---\n{tail_hint}"
                return False, err_msg

            # The batch itself exits with the wrapped command's exit code; inspect the log tail for visibility
            logging.info(f"Elevated command finished. Log: {log_file}")
            if tail_hint:
                logging.debug(f"Elevated command log tail:\n{tail_hint}")

            return True, None
        except Exception as e:
            return False, str(e)

    def _run_update_in_separate_process(
        self, cmd: list[str], callback=None
    ) -> tuple[bool, str | None]:
        """
        Run the update in a separate process after closing ChiSurf.

        Args:
            cmd: Command to run as a list of arguments
            callback: Optional callback function to report progress

        Returns:
            Tuple containing:
            - Boolean indicating if the update was started successfully
            - Error message if an error occurred, None otherwise
        """
        logging.info("Preparing to run update in a separate process")
        try:
            # Report progress
            message = "Preparing to run update in a separate process..."
            logging.info(message)
            if callback:
                callback(message)
                callback("WARNING: All ChiSurf windows will be closed before starting the update.")

            # Check if we need elevated privileges
            needs_elevation = self._needs_elevation()
            logging.debug(f"Needs elevation: {needs_elevation}")
            if needs_elevation:
                message = "Administrator privileges will be required for this update."
                logging.info(message)
                if callback:
                    callback(message)

            # Create a temporary directory to store the update script
            temp_dir = tempfile.mkdtemp(prefix="chisurf_update_")
            logging.debug(f"Created temporary directory: {temp_dir}")

            # Create a string representation of the command for display
            cmd_str = " ".join(cmd)
            logging.debug(f"Command string: {cmd_str}")

            # Create the update script
            if self.system == "windows":
                logging.info("Creating Windows update scripts")
                # Create a properly quoted command string for Windows batch file execution
                # This ensures paths with spaces are handled correctly
                win_cmd_str = " ".join([f'"{arg}"' if " " in arg else arg for arg in cmd])
                logging.debug(f"Windows command string: {win_cmd_str}")

                # On Windows, use a batch file
                update_script_path = os.path.join(temp_dir, "update_chisurf.bat")
                logging.debug(f"Update script path: {update_script_path}")

                # Create the update script with logging redirected to a file
                log_file = os.path.join(temp_dir, "update_log.txt")
                logging.debug(f"Log file path: {log_file}")

                with open(update_script_path, "w", encoding="utf-8") as f:
                    f.write(BATCH_HEAD)
                    f.write("title ChiSurf Update\n")
                    f.write('echo ChiSurf Update Process > "' + log_file + '"\n')
                    f.write('echo ===================== >> "' + log_file + '"\n')
                    f.write('echo. >> "' + log_file + '"\n')
                    f.write('echo Starting update process... >> "' + log_file + '"\n')
                    f.write("echo Script: " + update_script_path + ' >> "' + log_file + '"\n')
                    f.write("echo Command: " + cmd_str + ' >> "' + log_file + '"\n')
                    f.write('echo. >> "' + log_file + '"\n')
                    f.write("echo Update in progress. Please wait...\n")
                    f.write('echo Update in progress. Please wait... >> "' + log_file + '"\n')
                    f.write('echo. >> "' + log_file + '"\n')

                    # Execute the command and redirect output to log file
                    f.write(win_cmd_str + ' >> "' + log_file + '" 2>&1\n')

                    # Dependencies are handled automatically by the package manager

                    f.write("if %ERRORLEVEL% NEQ 0 (\n")
                    f.write('  echo. >> "' + log_file + '"\n')
                    f.write(
                        '  echo Update failed with error code %ERRORLEVEL% >> "' + log_file + '"\n'
                    )
                    f.write("  echo.\n")
                    f.write("  echo Update failed with error code %ERRORLEVEL%\n")
                    f.write("  echo See log file for details: " + log_file + "\n")
                    f.write("  echo.\n")
                    f.write("  echo Press any key to close this window...\n")
                    f.write("  pause > nul\n")
                    f.write("  exit /b %ERRORLEVEL%\n")
                    f.write(")\n")
                    f.write('echo. >> "' + log_file + '"\n')
                    f.write('echo Update successful! >> "' + log_file + '"\n')
                    f.write("echo.\n")
                    f.write("echo Update successful!\n")
                    f.write("echo.\n")
                    f.write("echo Please restart ChiSurf manually to complete the update.\n")
                    f.write(
                        'echo Please restart ChiSurf manually to complete the update. >> "'
                        + log_file
                        + '"\n'
                    )
                    f.write("echo.\n")
                    f.write("echo Log file: " + log_file + "\n")
                    f.write("echo.\n")
                    f.write("echo Press any key to close this window...\n")
                    f.write("pause > nul\n")

                # Create a launcher script that will be executed to start the update process
                launcher_script_path = os.path.join(temp_dir, "start_update.bat")
                logging.debug(f"Launcher script path: {launcher_script_path}")

                with open(launcher_script_path, "w", encoding="utf-8") as f:
                    f.write(BATCH_HEAD)
                    f.write(
                        "timeout /t 1 /nobreak >nul\n"
                    )  # Wait a bit for the current process to exit

                    # If we need elevated privileges, use PowerShell to run the script as administrator
                    if needs_elevation:
                        f.write("echo Administrator privileges are required for this update.\n")
                        f.write("echo The User Account Control (UAC) dialog may appear.\n")
                        f.write('echo Please click "Yes" to allow the update to proceed.\n')
                        f.write("echo.\n")
                        f.write(
                            'powershell.exe -Command "Start-Process -FilePath \\"'
                            + update_script_path
                            + '\\" -Verb RunAs"\n'
                        )
                    else:
                        f.write(f'start "" "{update_script_path}"\n')

                # Make the script executable
                os.chmod(update_script_path, 0o755)
                os.chmod(launcher_script_path, 0o755)
                logging.debug("Made scripts executable")

                # Run the launcher script
                logging.info("Starting launcher script")
                subprocess.Popen(["cmd", "/c", launcher_script_path], shell=True)
            else:
                logging.info("Creating Unix update scripts")
                # On Unix-like systems, use a shell script
                update_script_path = os.path.join(temp_dir, "update_chisurf.sh")
                logging.debug(f"Update script path: {update_script_path}")

                # Create a properly quoted command string for shell script execution
                # This ensures paths with spaces are handled correctly
                shell_cmd_str = " ".join([f"'{arg}'" if " " in arg else arg for arg in cmd])
                logging.debug(f"Shell command string: {shell_cmd_str}")

                # Create the update script with logging redirected to a file
                log_file = os.path.join(temp_dir, "update_log.txt")
                logging.debug(f"Log file path: {log_file}")

                with open(update_script_path, "w", encoding="utf-8") as f:
                    f.write("#!/bin/sh\n")
                    f.write('echo "ChiSurf Update Process" > "' + log_file + '"\n')
                    f.write('echo "=====================" >> "' + log_file + '"\n')
                    f.write('echo >> "' + log_file + '"\n')
                    f.write('echo "Starting update process..." >> "' + log_file + '"\n')
                    f.write('echo "Script: ' + update_script_path + '" >> "' + log_file + '"\n')
                    f.write('echo "Command: ' + cmd_str + '" >> "' + log_file + '"\n')
                    f.write('echo >> "' + log_file + '"\n')
                    f.write('echo "Update in progress. Please wait..."\n')
                    f.write('echo "Update in progress. Please wait..." >> "' + log_file + '"\n')
                    f.write('echo >> "' + log_file + '"\n')

                    # Execute the command and redirect output to log file
                    f.write(shell_cmd_str + ' >> "' + log_file + '" 2>&1\n')

                    # Store the exit code
                    f.write("UPDATE_EXIT_CODE=$?\n")

                    # Dependencies are handled automatically by the package manager

                    f.write("if [ $UPDATE_EXIT_CODE -ne 0 ]; then\n")
                    f.write('  echo >> "' + log_file + '"\n')
                    f.write('  echo "Update failed with error code $?" >> "' + log_file + '"\n')
                    f.write("  echo\n")
                    f.write('  echo "Update failed with error code $?"\n')
                    f.write('  echo "See log file for details: ' + log_file + '"\n')
                    f.write("  echo\n")
                    f.write('  echo "Press Enter to close this window..."\n')
                    f.write("  read\n")
                    f.write("  exit $?\n")
                    f.write("fi\n")
                    f.write('echo >> "' + log_file + '"\n')
                    f.write('echo "Update successful!" >> "' + log_file + '"\n')
                    f.write("echo\n")
                    f.write('echo "Update successful!"\n')
                    f.write("echo\n")
                    f.write('echo "Please restart ChiSurf manually to complete the update."\n')
                    f.write(
                        'echo "Please restart ChiSurf manually to complete the update." >> "'
                        + log_file
                        + '"\n'
                    )
                    f.write("echo\n")
                    f.write('echo "Log file: ' + log_file + '"\n')
                    f.write("echo\n")
                    f.write('echo "Press Enter to close this window..."\n')
                    f.write("read\n")

                # Create a launcher script that will be executed to start the update process
                launcher_script_path = os.path.join(temp_dir, "start_update.sh")
                logging.debug(f"Launcher script path: {launcher_script_path}")

                with open(launcher_script_path, "w", encoding="utf-8") as f:
                    f.write("#!/bin/sh\n")
                    f.write("sleep 1\n")  # Wait a bit for the current process to exit

                    # If we need elevated privileges, use sudo or pkexec to run the script as administrator
                    if needs_elevation:
                        f.write('echo "Administrator privileges are required for this update."\n')
                        f.write('echo "You may be prompted for your password."\n')
                        f.write("echo\n")

                        # Try pkexec first (for desktop environments), then sudo
                        f.write("if command -v pkexec >/dev/null 2>&1; then\n")
                        f.write(f'  xterm -e "pkexec {update_script_path}" &\n')
                        f.write("elif command -v sudo >/dev/null 2>&1; then\n")
                        f.write(f'  xterm -e "sudo {update_script_path}" &\n')
                        f.write("else\n")
                        f.write(
                            '  echo "Error: Neither pkexec nor sudo is available. Cannot elevate privileges."\n'
                        )
                        f.write('  xterm -e "{update_script_path}" &\n')
                        f.write("fi\n")
                    else:
                        f.write(f'xterm -e "{update_script_path}" &\n')

                # Make the scripts executable
                os.chmod(update_script_path, 0o755)
                os.chmod(launcher_script_path, 0o755)
                logging.debug("Made scripts executable")

                # Run the launcher script
                logging.info("Starting launcher script")
                subprocess.Popen(["/bin/sh", launcher_script_path])

            # Report progress
            message = "Update process started in a separate window."
            logging.info(message)
            if callback:
                callback(message)
                callback("ChiSurf will now close.")

            # Log that we're exiting
            logging.info("Exiting ChiSurf to complete the update")

            # Exit the current process
            sys.exit(0)

            return True, None
        except Exception as e:
            error_msg = f"Error starting update process: {str(e)}"
            logging.error(error_msg)
            return False, error_msg

    def _schedule_restart(self) -> None:
        """
        Schedule the application to restart after the update.
        """
        # Get the current executable
        executable = sys.executable

        # Get the script that was run
        script = sys.argv[0]

        # Get the arguments
        args = sys.argv[1:]

        # Prepare the restart command
        if self.system == "windows":
            # On Windows, use a batch file to restart
            with tempfile.NamedTemporaryFile(
                encoding="utf-8", suffix=".bat", delete=False, mode="w"
            ) as f:
                f.write(BATCH_HEAD)
                f.write(
                    "timeout /t 1 /nobreak >nul\n"
                )  # Wait a bit for the current process to exit
                f.write(f'start "" "{executable}" "{script}" {" ".join(args)}\n')
                restart_script = f.name

            # Run the restart script
            subprocess.Popen(["cmd", "/c", restart_script], shell=True)
        else:
            # On Unix-like systems, use a shell script
            with tempfile.NamedTemporaryFile(
                encoding="utf-8", suffix=".sh", delete=False, mode="w"
            ) as f:
                f.write("#!/bin/sh\n")
                f.write("sleep 1\n")  # Wait a bit for the current process to exit
                f.write(f'"{executable}" "{script}" {" ".join(args)} &\n')
                restart_script = f.name

            # Make the script executable
            os.chmod(restart_script, 0o755)

            # Run the restart script
            subprocess.Popen(["/bin/sh", restart_script])

        # Exit the current process
        sys.exit(0)


def check_for_updates() -> tuple[bool, str | None, str | None]:
    """
    Check if updates are available for ChiSurf.

    Returns:
        Tuple containing:
        - Boolean indicating if an update is available
        - Latest version string if update is available, None otherwise
        - Error message if an error occurred, None otherwise
    """
    updater = ChiSurfUpdater()
    return updater.check_for_updates()


def update_chisurf(callback=None, auto_restart=True) -> tuple[bool, str | None]:
    """
    Update ChiSurf to the latest version.

    Args:
        callback: Optional callback function to report progress
        auto_restart: This parameter is ignored. The user must restart manually after the update.

    Returns:
        Tuple containing:
        - Boolean indicating if the update was successful
        - Error message if an error occurred, None otherwise

    Note:
        The update process will close all ChiSurf windows and continue in a separate window.
        After the update completes, the user will need to restart ChiSurf manually.
    """
    updater = ChiSurfUpdater()
    return updater.update(callback, auto_restart)


_SUBDIRS = (
    "noarch",
    "osx-64",
    "osx-arm64",
    "linux-64",
    "linux-aarch64",
    "linux-ppc64le",
    "win-64",
    "win-arm64",
)


def _channel_name(channel: Any) -> str:
    """The channel a search record came from, as a short name: ``https://host/conda-forge/osx-arm64`` -> ``conda-forge``."""
    text = str(channel or "")
    if "://" not in text:
        return text
    parts = [p for p in text.split("://", 1)[1].split("/")[1:] if p]
    if parts and parts[-1] in _SUBDIRS:
        parts = parts[:-1]
    return "/".join(parts) if parts else text


def normalize_search_results(data: Any) -> list[dict[str, str]]:
    """Flatten what ``search --json`` prints into ``[{"name", "version", "channel"}, ...]``.

    conda prints ``{name: [build records]}``, micromamba ``{"result": {"pkgs": [records]}}``; a plain list of records is
    accepted as it is. One entry per (name, version, channel), newest version first within a name; builds are dropped.
    """
    if isinstance(data, dict):
        if isinstance(data.get("result"), dict) and isinstance(data["result"].get("pkgs"), list):
            records = data["result"]["pkgs"]
        elif isinstance(data.get("pkgs"), list):
            records = data["pkgs"]
        else:
            records = [r for value in data.values() if isinstance(value, list) for r in value]
    elif isinstance(data, list):
        records = data
    else:
        records = []
    seen: dict[tuple, dict[str, str]] = {}
    for rec in records:
        if not isinstance(rec, dict) or not rec.get("name"):
            continue
        key = (str(rec["name"]), str(rec.get("version", "")), _channel_name(rec.get("channel")))
        seen.setdefault(key, {"name": key[0], "version": key[1], "channel": key[2]})

    def version_key(version: str) -> tuple:
        return tuple(
            int(p) if p.isdigit() else -1 for p in re.split(r"[^0-9A-Za-z]+", version) if p
        )

    return sorted(
        seen.values(),
        key=lambda r: (r["name"].lower(), tuple(-v for v in version_key(r["version"]))),
    )


def normalize_list_results(data: Any) -> list[dict[str, Any]]:
    """Normalize the JSON output of `list --json` from micromamba or conda.

    micromamba returns `{"packages": [...], "log_history": [...]}`.
    conda returns a list `[...]`.
    """
    if isinstance(data, dict):
        if "packages" in data and isinstance(data["packages"], list):
            records = data["packages"]
        elif "result" in data and isinstance(data["result"], list):
            records = data["result"]
        elif "pkgs" in data and isinstance(data["pkgs"], list):
            records = data["pkgs"]
        else:
            records = [r for v in data.values() if isinstance(v, list) for r in v]
    elif isinstance(data, list):
        records = data
    else:
        records = []

    clean: list[dict[str, Any]] = []
    for rec in records:
        if isinstance(rec, dict) and rec.get("name"):
            clean.append(
                {
                    "name": str(rec.get("name", "")),
                    "version": str(rec.get("version", "")),
                    "channel": _channel_name(rec.get("channel", "")),
                    "build": str(rec.get("build_string") or rec.get("build") or ""),
                }
            )
    return clean


class PackageManager:
    """
    Lightweight package/environment/channels manager used by ChiSurf.

    It prefers an existing micromamba/mamba in the current environment, and falls back to
    system PATH. Most commands support JSON output for structured results.
    """

    def __init__(self, updater: ChiSurfUpdater | None = None):
        self.updater = updater
        self.system = updater.system if updater else platform.system().lower()
        self._pkg_exe_cache: str | None = None
        self._preferred: list[str] = []  # execution preference order
        # Prefer micromamba/mamba when found
        # We'll detect lazily.

    # ---------- Detection ----------
    def pkg_exe(self) -> str:
        if self._pkg_exe_cache:
            if os.path.isabs(self._pkg_exe_cache):
                if os.path.isfile(self._pkg_exe_cache) and (
                    self.system == "windows" or os.access(self._pkg_exe_cache, os.X_OK)
                ):
                    return self._pkg_exe_cache
            elif shutil.which(self._pkg_exe_cache):
                return self._pkg_exe_cache

        solvers = ["micromamba", "mamba", "conda"]
        ext = ".exe" if self.system == "windows" else ""
        # conda-forge puts micromamba into Library/bin on Windows
        bin_dirs = ["Scripts", os.path.join("Library", "bin")] if ext else ["bin"]

        sys_prefix = sys.prefix
        pkg_prefix = os.environ.get("CONDA_PREFIX", "")
        app_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

        # Prefix roots to search:
        search_roots = [sys_prefix, pkg_prefix, app_dir]
        for prefix in (sys_prefix, pkg_prefix):
            if prefix and "envs" in prefix:
                base = prefix.split("envs")[0].rstrip("/\\")
                if base and base not in search_roots:
                    search_roots.append(base)

        home = os.path.expanduser("~")
        search_dirs = [
            os.path.join(home, ".local", "bin"),
            os.path.join(home, ".micromamba"),
            os.path.join(home, "micromamba"),
            os.path.join(home, "bin"),
            "/opt/homebrew/bin",
            "/usr/local/bin",
        ]

        found: dict[str, str] = {}
        for s in solvers:
            exe_name = s + ext
            # 1. Search root prefixes (in bin_dirs, condabin, or root directory directly)
            for r in search_roots:
                if not r or not os.path.isdir(r):
                    continue
                for sub in [*bin_dirs, "condabin", ""]:
                    candidate = os.path.join(r, sub, exe_name) if sub else os.path.join(r, exe_name)
                    if os.path.isfile(candidate) and (
                        self.system == "windows" or os.access(candidate, os.X_OK)
                    ):
                        found[s] = candidate
                        break
                if s in found:
                    break

            # 2. Search PATH
            if s not in found:
                which = shutil.which(exe_name) or shutil.which(s)
                if which and os.path.isfile(which):
                    found[s] = which

            # 3. Search common user/system dirs
            if s not in found:
                for d in search_dirs:
                    candidate = os.path.join(d, exe_name)
                    if os.path.isfile(candidate) and (
                        self.system == "windows" or os.access(candidate, os.X_OK)
                    ):
                        found[s] = candidate
                        break

        # Pick the preferred solver in order
        for s in solvers:
            if s in found:
                self._pkg_exe_cache = found[s]
                if s == "micromamba":
                    self._preferred = ["micromamba", "mamba", "conda"]
                elif s == "mamba":
                    self._preferred = ["mamba", "conda"]
                else:
                    self._preferred = ["conda"]
                return self._pkg_exe_cache

        # If none found on disk or PATH, fallback to default solver name
        self._pkg_exe_cache = "micromamba"
        return self._pkg_exe_cache

    def preferred_solver(self) -> str:
        """Return the name of the preferred solver (micromamba, mamba, or conda)."""
        try:
            if self._preferred:
                return self._preferred[0]
            # Fallback: determine from cached executable
            if self._pkg_exe_cache:
                name = os.path.basename(self._pkg_exe_cache).lower()
                if "micro" in name:
                    return "micromamba"
                elif "mamba" in name:
                    return "mamba"
            return "micromamba"
        except Exception:
            return "micromamba"

    # ---------- Running helpers ----------
    def _popen(self, cmd: list[str]) -> tuple[bool, str, str, int]:
        try:
            popen_cmd = cmd
            if self.system == "windows":
                exe = (cmd[0] if cmd else "").lower()
                if exe.endswith(".bat") or exe.endswith(".cmd"):
                    popen_cmd = ["cmd.exe", "/C", *cmd]
            logging.debug(f"PackageManager executing: {' '.join(popen_cmd)}")
            p = subprocess.Popen(
                popen_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                errors="replace",
            )
            out, err = p.communicate()
            if out:
                logging.debug(f"stdout:\n{out}")
            if err:
                logging.debug(f"stderr:\n{err}")
            return (p.returncode == 0), out, err, p.returncode
        except Exception as e:
            return False, "", str(e), -1

    def _with_prefix(self, args: list[str], prefix: str | None) -> list[str]:
        if not prefix:
            prefix = sys.prefix
        return args + ["-p", prefix]

    def _channels_args(self, channels: list[str] | None) -> list[str]:
        ch: list[str] = []
        if channels:
            for c in channels:
                ch += ["-c", c]
        return ch

    # ---------- Public operations ----------
    def info(self) -> tuple[bool, Any, str]:
        cmd = [self.pkg_exe(), "info", "--json"]
        ok, out, err, _ = self._popen(cmd)
        data = None
        if ok:
            try:
                data = json.loads(out)
            except Exception:
                ok = False
                err = err or "Failed to parse info JSON"
        return ok, data, err

    def list_installed(self, prefix: str | None = None) -> tuple[bool, Any, str]:
        cmd = self._with_prefix([self.pkg_exe(), "list", "--json"], prefix)
        ok, out, err, _ = self._popen(cmd)
        data = None
        if ok:
            try:
                data = normalize_list_results(json.loads(out))
            except Exception:
                ok = False
                err = err or "Failed to parse list JSON"
        return ok, data, err

    def search(self, query: str, channels: list[str] | None = None) -> tuple[bool, Any, str]:
        cmd = [self.pkg_exe(), "search", query, "--json"] + self._channels_args(channels)
        ok, out, err, _ = self._popen(cmd)
        data = None
        if ok:
            try:
                data = normalize_search_results(json.loads(out))
            except Exception:
                ok = False
                err = err or "Failed to parse search JSON"
        return ok, data, err

    def install(
        self,
        packages: list[str],
        prefix: str | None = None,
        channels: list[str] | None = None,
        update_deps: bool = True,
    ) -> tuple[bool, str]:
        args = [self.pkg_exe(), "install", "-y"]
        if update_deps:
            args += ["--update-deps"]
        args = self._with_prefix(args, prefix) + packages + self._channels_args(channels)
        ok, out, err, _ = self._popen(args)
        return ok, (out if ok else err)

    def remove(self, packages: list[str], prefix: str | None = None) -> tuple[bool, str]:
        args = self._with_prefix([self.pkg_exe(), "remove", "-y"], prefix) + packages
        ok, out, err, _ = self._popen(args)
        return ok, (out if ok else err)

    def update(
        self, packages: list[str] | None = None, prefix: str | None = None
    ) -> tuple[bool, str]:
        args = self._with_prefix([self.pkg_exe(), "update", "-y"], prefix)
        if packages and len(packages) > 0:
            args += packages
        else:
            args += ["--all"]
        ok, out, err, _ = self._popen(args)
        return ok, (out if ok else err)

    def dry_run_update_all(self, prefix: str | None = None) -> tuple[bool, Any, str]:
        args = self._with_prefix([self.pkg_exe(), "update", "--dry-run", "--json", "--all"], prefix)
        ok, out, err, _ = self._popen(args)
        data = None
        if ok:
            try:
                data = json.loads(out)
            except Exception:
                ok = False
                err = err or "Failed to parse dry-run update JSON"
        return ok, data, err

    def clean_all(self) -> tuple[bool, str]:
        args = [self.pkg_exe(), "clean", "-y", "--all"]
        ok, out, err, _ = self._popen(args)
        return ok, (out if ok else err)

    # ----- Environments -----
    def list_envs(self) -> tuple[bool, list[str], str]:
        args = [self.pkg_exe(), "env", "list", "--json"]
        ok, out, err, _ = self._popen(args)
        envs: list[str] = []
        if ok:
            try:
                data = json.loads(out)
                envs = data.get("envs", [])
            except Exception:
                ok = False
                err = err or "Failed to parse env list JSON"
        return ok, envs, err

    def current_prefix(self) -> str:
        return sys.prefix

    def create_env(
        self,
        name: str | None = None,
        prefix: str | None = None,
        python: str | None = None,
        packages: list[str] | None = None,
    ) -> tuple[bool, str]:
        args = [self.pkg_exe(), "create", "-y"]
        if prefix and not name:
            args += ["-p", prefix]
        elif name and not prefix:
            args += ["-n", name]
        else:
            if not name:
                name = "chisurf-env"
            args += ["-n", name]
        if python:
            args += [f"python={python}"]
        if packages:
            args += packages
        ok, out, err, _ = self._popen(args)
        return ok, (out if ok else err)

    def remove_env(self, name: str | None = None, prefix: str | None = None) -> tuple[bool, str]:
        args = [self.pkg_exe(), "env", "remove", "-y"]
        if prefix and not name:
            args += ["-p", prefix]
        elif name and not prefix:
            args += ["-n", name]
        else:
            return False, "Specify either name or prefix"
        ok, out, err, _ = self._popen(args)
        return ok, (out if ok else err)

    def clone_env(
        self,
        name_src: str | None = None,
        prefix_src: str | None = None,
        name_dst: str | None = None,
        prefix_dst: str | None = None,
    ) -> tuple[bool, str]:
        args = [self.pkg_exe(), "create", "-y"]
        if name_dst and not prefix_dst:
            args += ["-n", name_dst]
        elif prefix_dst and not name_dst:
            args += ["-p", prefix_dst]
        else:
            return False, "Specify destination name or prefix"
        if name_src and not prefix_src:
            args += ["--clone", name_src]
        elif prefix_src and not name_src:
            args += ["--clone", prefix_src]
        else:
            return False, "Specify source name or prefix"
        ok, out, err, _ = self._popen(args)
        return ok, (out if ok else err)

    def export_env(self, prefix: str | None = None) -> tuple[bool, str]:
        args = [self.pkg_exe(), "env", "export"]
        if prefix:
            args += ["-p", prefix]
        else:
            args += ["-p", sys.prefix]
        ok, out, err, _ = self._popen(args)
        return ok, (out if ok else err)

    def import_env(self, file_path: str, name: str | None = None) -> tuple[bool, str]:
        args = [self.pkg_exe(), "env", "create", "-f", file_path]
        if name:
            args += ["-n", name]
        ok, out, err, _ = self._popen(args)
        return ok, (out if ok else err)

    # ----- Channels -----
    def get_channels(self) -> tuple[bool, list[str], str]:
        args = [self.pkg_exe(), "config", "--show", "--json"]
        ok, out, err, _ = self._popen(args)
        channels: list[str] = []
        if ok:
            try:
                data = json.loads(out)
                channels = data.get("channels", []) or data.get("channel_aliases", [])
            except Exception:
                ok = False
                err = err or "Failed to parse config JSON"
        if not ok or not channels:
            # Fallback for micromamba 2.x which uses config list --json
            args_list = [self.pkg_exe(), "config", "list", "--json"]
            ok2, out2, err2, _ = self._popen(args_list)
            if ok2:
                try:
                    data2 = json.loads(out2)
                    channels2 = data2.get("channels", [])
                    if channels2:
                        return True, channels2, ""
                except Exception:
                    pass
        return ok, channels, err

    def ensure_micromamba(self, prefix: str | None = None) -> tuple[bool, str]:
        """Ensure micromamba is present in the target environment prefix.

        If missing, attempts installation into prefix via existing conda or mamba.
        """
        target = prefix or sys.prefix
        ext = ".exe" if self.system == "windows" else ""
        sub = "Scripts" if self.system == "windows" else "bin"
        local_binary = os.path.join(target, sub, f"micromamba{ext}")
        if os.path.isfile(local_binary):
            self._pkg_exe_cache = local_binary
            return True, f"Micromamba is present at {local_binary}"

        solver = shutil.which("mamba") or shutil.which("conda")
        if not solver and self._pkg_exe_cache and os.path.isabs(self._pkg_exe_cache):
            solver = self._pkg_exe_cache
        if (
            not solver
            or not os.path.isfile(solver)
            or "micromamba" in os.path.basename(solver).lower()
        ):
            return False, "No conda/mamba solver available to bootstrap micromamba"

        ok, out, err, _ = self._popen(
            [solver, "install", "-y", "-p", target, "-c", "conda-forge", "micromamba"]
        )
        if ok:
            self._pkg_exe_cache = None
            exe = self.pkg_exe()
            return True, f"Successfully installed micromamba: {exe}"
        return False, err or out

    def add_channel(self, channel: str) -> tuple[bool, str]:
        args = [self.pkg_exe(), "config", "--add", "channels", channel]
        ok, out, err, _ = self._popen(args)
        return ok, (out if ok else err)

    def remove_channel(self, channel: str) -> tuple[bool, str]:
        args = [self.pkg_exe(), "config", "--remove", "channels", channel]
        ok, out, err, _ = self._popen(args)
        return ok, (out if ok else err)

    def set_channels(self, channels: list[str]) -> tuple[bool, str]:
        ok, out = self._popen([self.pkg_exe(), "config", "--remove-key", "channels"])[:2]
        last_msg = ""
        for ch in channels:
            ok2, msg = self.add_channel(ch)
            last_msg = msg
            if not ok2:
                return False, msg
        return True, (last_msg or "Channels updated")


def build_installed_vs_latest_changelog(
    latest_version: str, max_chars: int = 1500, limit: int = 50
):
    """
    Build changelog text comparing the installed version vs the provided latest version.

    This helper is used by the startup prompt. It should be quiet on errors
    (no raw HTTP errors in the popup) and mirror the updater window's defaults
    (development branch).

    Args:
        latest_version: The latest version string to compare against the installed version.
        max_chars: Optional maximum number of characters to return; truncates with hint if exceeded.
        limit: Maximum number of commit entries to include when querying GitHub.

    Returns:
        Tuple: (installed_version, changelog_text)
    """
    try:
        from chisurf.core import info as _info

        installed = getattr(_info, "__version__", "")
    except Exception:
        installed = ""

    try:
        up = ChiSurfUpdater()
        # Use the same default branch as the updater window (development)
        try:
            up.channel = "development"
        except Exception:
            pass
        changelog = up._build_changelog(installed, str(latest_version), limit=limit)
        # Suppress fallback error texts in startup popup
        if isinstance(changelog, str):
            cl_lower = changelog.lower()
            if ("could not be retrieved" in cl_lower) or ("could not be determined" in cl_lower):
                changelog = ""
            elif max_chars and len(changelog) > max_chars:
                changelog = changelog[:max_chars] + "\n...\n(Open Updater to see full changes)"
        return installed, changelog
    except Exception:
        return installed, ""
