from .search_tools import search_listings
from .details_tools import get_listing_details, suggest_similar_listings, compare_listings
from .booking_tools import book_appointment
from .faq_tools import search_project_faq

def get_tools_list():
    """Return list of all available tools"""
    return [
        search_listings,
        get_listing_details,
        suggest_similar_listings,
        compare_listings,
        book_appointment,
        search_project_faq,
    ]
