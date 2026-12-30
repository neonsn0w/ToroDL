from unittest import TestCase
from toro.urls import validate_url, get_platform, get_platform_emoji, get_platform_video_id, get_filename


class Test(TestCase):
    TEST_URLS = {
        "https://www.youtube.com/watch?v=R4q-bxbxfXc&list=RDMM&start_radio=1": "R4q-bxbxfXc",
        "https://x.com/lyanmyan/status/2008657476544327848?s=20": "2008657476544327848",
        "https://vm.tiktok.com/ZNTqk1FHe": "ZNTqk1FHe",
        "https://danbooru.donmai.us/posts/11319200": "11319200",
        "https://danbooru.donmai.us/posts/11307155?q=video+haru_urara_(umamusume)+": "11307155",
        "https://safebooru.org/index.php?page=post&s=view&id=6734655": "6734655",
        "https://safebooru.donmai.us/posts/11255569": "11255569",
        "https://www.twitch.tv/perozofficialtv/clip/HonestPlacidMarrowKevinTurtle?range=all": "HonestPlacidMarrowKevinTurtle",
        "https://www.bilibili.com/video/BV1fsY267ExU/?trackid=web_pegasus_0.router-web-pegasus-2479516-gfll4.1790632878432.526&spm_id_from=333.1007.tianma.11-3-41.click": "BV1fsY267ExU",
        "https://b23.tv/BV1pvaz6eE4P": "BV1pvaz6eE4P",
        "https://www.instagram.com/share/BAWmc8_lGG": "BAWmc8_lGG",
        "https://www.instagram.com/share/FMtcxHKxD": "FMtcxHKxD",
        "https://bsky.app/profile/meow/post/321abc123xyz": "321abc123xyz",
        "https://it.pinterest.com/pin/956874252103446352/": "956874252103446352",
        "https://pin.it/3XctA5INr": "3XctA5INr"
    }

    def test_validate_url(self):
        self.assertEqual(validate_url('http://google.com'), False)

        for item in self.TEST_URLS:
            self.assertEqual(validate_url(item), True)

    def test_get_platform_video_id(self):
        for item in self.TEST_URLS:
            self.assertEqual(get_platform_video_id(item), self.TEST_URLS[item])
