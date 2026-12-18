
import os
import re
import socket
import ipaddress

from urllib.parse import urlparse
import yt_dlp


DOWNLOAD_FOLDER = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "downloads")
)

ALLOWED_DOMAINS = (
    "youtube.com",
    "youtu.be",
    "youtube-nocookie.com",
    "vimeo.com",
    "dailymotion.com",
    "soundcloud.com"
)


def validate_url(url):

    if not url:
        raise ValueError("Please enter a media URL.")

    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https"):
        raise ValueError("Only HTTP and HTTPS URLs are supported.")

    hostname = parsed.hostname

    if not hostname:
        raise ValueError("Invalid URL.")

    if not any(
        hostname == domain or hostname.endswith("." + domain)
        for domain in ALLOWED_DOMAINS
    ):
        raise ValueError("This website is not supported.")

    try:
        addresses = socket.getaddrinfo(hostname, None)

        for address in addresses:
            ip = ipaddress.ip_address(address[4][0])

            if not ip.is_global:
                raise ValueError("Private network addresses are blocked.")

    except socket.gaierror:
        raise ValueError("Unable to resolve website address.")

    return True


def get_media_info(url):

    validate_url(url)

    options = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "skip_download": True
    }

    try:
        with yt_dlp.YoutubeDL(options) as ydl:

            info = ydl.extract_info(url, download=False)

            formats = []

            for fmt in info.get("formats", []):

                if fmt.get("has_drm"):
                    continue

                if fmt.get("vcodec") == "none":
                    continue

                if not fmt.get("format_id"):
                    continue

                formats.append({
                    "format_id": fmt.get("format_id"),
                    "ext": fmt.get("ext"),
                    "resolution": fmt.get("height") or "Unknown",
                    "filesize": fmt.get("filesize"),
                    "has_audio": fmt.get("acodec") != "none"
                })

            formats.sort(
                key=lambda item: (
                    int(item["resolution"])
                    if str(item["resolution"]).isdigit()
                    else 0
                ),
                reverse=True
            )

            return {
                "title": info.get("title", "Unknown"),
                "thumbnail": info.get("thumbnail"),
                "duration": info.get("duration"),
                "uploader": info.get("uploader"),
                "formats": formats[:30]
            }

    except Exception as error:
        raise RuntimeError(
            f"Unable to retrieve media information: {error}"
        )


def download_media(url, format_id, progress_callback):

    validate_url(url)

    if not re.fullmatch(r"[A-Za-z0-9_-]+", format_id):
        raise ValueError("Invalid format selection.")

    os.makedirs(DOWNLOAD_FOLDER, exist_ok=True)

    def progress_hook(data):

        if data["status"] == "downloading":

            total = (
                data.get("total_bytes")
                or data.get("total_bytes_estimate")
            )

            downloaded = data.get("downloaded_bytes", 0)

            if total:
                percentage = int(downloaded / total * 100)

                progress_callback({
                    "status": "downloading",
                    "progress": percentage
                })

        elif data["status"] == "finished":

            progress_callback({
                "status": "processing",
                "progress": 99
            })

    options = {
        "format": f"{format_id}+bestaudio/{format_id}",
        "outtmpl": os.path.join(
            DOWNLOAD_FOLDER,
            "%(title).80s-%(id)s.%(ext)s"
        ),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "restrictfilenames": True,
        "progress_hooks": [progress_hook]
    }

    try:
        with yt_dlp.YoutubeDL(options) as ydl:

            info = ydl.extract_info(url, download=True)

            filepath = info.get("requested_downloads", [{}])[0].get("filepath")

            if not filepath or not os.path.isfile(filepath):
                filepath = ydl.prepare_filename(info)

            if not os.path.isfile(filepath):
                raise RuntimeError("Downloaded file could not be located.")

            return filepath

    except Exception as error:
        raise RuntimeError(f"Download failed: {error}")
