import aiohttp
import asyncio

PLATFORMS = [
    {"name": "GitHub", "url": "https://github.com/{}"},
    {"name": "Twitter", "url": "https://twitter.com/{}"},
    {"name": "Reddit", "url": "https://www.reddit.com/user/{}"},
    {"name": "Instagram", "url": "https://www.instagram.com/{}/"},
    {"name": "Telegram", "url": "https://t.me/{}"},
    {"name": "YouTube", "url": "https://www.youtube.com/@{}"},
    {"name": "Pinterest", "url": "https://www.pinterest.com/{}/"},
    {"name": "TikTok", "url": "https://www.tiktok.com/@{}"},
    {"name": "Twitch", "url": "https://www.twitch.tv/{}"},
    {"name": "Medium", "url": "https://medium.com/@{}"},
    {"name": "Dev.to", "url": "https://dev.to/{}"},
    {"name": "Spotify", "url": "https://open.spotify.com/user/{}"},
]

async def check_platform(session, platform, username):
    url = platform["url"].format(username)
    try:
        async with session.get(url, timeout=5, allow_redirects=True) as response:
            if response.status == 200:
                text = await response.text()
                if "not found" in text.lower() or "doesn't exist" in text.lower():
                    return None
                return {"name": platform["name"], "url": url}
    except:
        pass
    return None

async def search_username(username: str) -> list:
    found_profiles = []
    timeout = aiohttp.ClientTimeout(total=30)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        tasks = [check_platform(session, platform, username) for platform in PLATFORMS]
        results = await asyncio.gather(*tasks)
        for result in results:
            if result:
                found_profiles.append(result)
    return found_profiles