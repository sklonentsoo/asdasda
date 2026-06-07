import aiohttp
import phonenumbers
from phonenumbers import carrier, geocoder, timezone

async def search_phone(phone: str) -> dict:
    result = {
        "valid": False,
        "country": None,
        "carrier": None,
        "timezone": None,
        "formatted": None,
        "is_possible_scam": False
    }
    
    try:
        parsed = phonenumbers.parse(phone, None)
        
        if phonenumbers.is_valid_number(parsed):
            result["valid"] = True
            result["country"] = geocoder.description_for_number(parsed, "ru")
            result["carrier"] = carrier.name_for_number(parsed, "ru")
            tzones = timezone.time_zones_for_number(parsed)
            result["timezone"] = ", ".join(tzones) if tzones else None
            result["formatted"] = phonenumbers.format_number(parsed, 
                                phonenumbers.PhoneNumberFormat.INTERNATIONAL)
    except:
        pass
    
    return result