# ⠀⠀⠀⠀⣀⡀
# ⢠⣤⡀⣾⣿⣿⠀⣤⣤⡄
# ⢿⣿⡇⠘⠛⠁⢸⣿⣿⠃
# ⠈⣉⣤⣾⣿⣿⡆⠉⣴⣶⣶
# ⣾⣿⣿⣿⣿⣿⣿⡀⠻⠟⠃
# ⠙⠛⠻⢿⣿⣿⣿⡇
# ⠀⠀⠀⠀⠈⠙⠋⠁
from pathlib import Path

from toro import urls, db_tools

PLATFORMS_THAT_NEED_A_VIDEO_LENGTH_CHECK = [
    "youtube",
    "bilibili",
    "twitter"
]

DESCRIPTION_TAGS = {
    "instagram": "description",
    "tiktok": "desc",
    "reddit": "selftext",
    "twitter": "content",
    "bluesky": "text",
    "pinterest": "description"
}

TEMP_DIR = Path("media-downloads")


class Paw:
    def __init__(self, url: str):
        self.url: str = url
        self.platform: str = urls.get_platform(self.url)
        self.platform_id: str = urls.get_platform_video_id(self.url)
        self.num_of_media_in_db: int = db_tools.get_number_of_media_by_platform_id(self.platform_id)
        self.needs_video_length_check: bool = self.platform in PLATFORMS_THAT_NEED_A_VIDEO_LENGTH_CHECK
        self.has_description: bool = db_tools.get_number_of_descriptions_by_platform_id(self.platform_id) > 0
        self.description_tag: str | None = DESCRIPTION_TAGS.get(self.platform)
        self.download_path: Path = TEMP_DIR / self.platform / self.platform_id

    def update_db_data(self) -> None:
        self.num_of_media_in_db: int = db_tools.get_number_of_media_by_platform_id(self.platform_id)
        self.has_description: bool = db_tools.get_number_of_descriptions_by_platform_id(self.platform_id) > 0

    def __str__(self) -> str:
        return (
            f"Paw(url={self.url!r}, platform={self.platform!r}, "
            f"platform_id={self.platform_id!r}, "
            f"num_of_media_in_db={self.num_of_media_in_db}, "
            f"needs_video_length_check={self.needs_video_length_check}, "
            f"has_description={self.has_description}, "
            f"description_tag={self.description_tag!r}, "
            f"download_path={str(self.download_path)!r})"
        )
