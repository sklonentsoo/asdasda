import aiohttp
import hashlib

async def search_email(email: str) -> dict:
    result = {
        "breaches": [],
        "gravatar_exists": False,
        "gravatar_url": None
    }
    
    email_hash = hashlib.md5(email.lower().strip().encode()).hexdigest()
    gravatar_url = f"https://www.gravatar.com/avatar/{email_hash}?d=404&s=80"
    
    async with aiohttp.ClientSession() as session:
        async with session.get(gravatar_url) as resp:
            if resp.status == 200:
                result["gravatar_exists"] = True
                result["gravatar_url"] = f"https://www.gravatar.com/avatar/{email_hash}?s=200"
    
    monitor_url = f"https://monitor.firefox.com/api/v1/breach-stats/{email}"
    try:
        async with session.get(monitor_url) as resp:
            if resp.status == 200:
                data = await resp.json()
                result["breaches"] = data.get("breaches", [])
    except:
        pass
    
    return result