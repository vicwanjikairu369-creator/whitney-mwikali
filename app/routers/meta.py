from fastapi import APIRouter
from ..config import settings

router = APIRouter(prefix="/api/meta", tags=["meta"])

@router.get("")
def public_config():
    return {
        "name": settings.owner_name,
        "title": "Software Engineer",
        "tagline": "Software Engineer · Storyteller · Influencer",
        "email": settings.owner_email,
        "phone_local": settings.owner_phone_local,
        "phone_intl": settings.owner_phone_intl,
        "location": settings.owner_location,
        "dob": settings.owner_dob,
        "google_client_id": settings.google_client_id,
        "instagram_url": settings.instagram_url,
        "linkedin_url": settings.linkedin_url,
        "twitter_url": settings.twitter_url,
        "tiktok_url": settings.tiktok_url,
        "github_url": settings.github_url,
        "whatsapp_msg": "Hi Whitney! 💜 I just came from your website.",
    }