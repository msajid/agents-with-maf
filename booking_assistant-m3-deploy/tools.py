from agent_framework import tool

# Hardcoded so this demo has zero external state -- no data files, no patient
# records -- and is quick to deploy as a Foundry hosted agent and try out.
DENTISTS = [
    {
        "id": 1,
        "name": "Dr. Jane Smith",
        "gender": "female",
        "specialty": "General Dentistry & Preventive Care",
        "years_of_experience": 12,
        "branch": "Downtown Dental Clinic",
        "languages": ["English", "Arabic"],
    },
    {
        "id": 2,
        "name": "Dr. Michael Johnson",
        "gender": "male",
        "specialty": "Orthodontics",
        "years_of_experience": 18,
        "branch": "Marina Dental Clinic",
        "languages": ["English"],
    },
    {
        "id": 3,
        "name": "Dr. Sara Ahmed",
        "gender": "female",
        "specialty": "Cosmetic Dentistry",
        "years_of_experience": 10,
        "branch": "Downtown Dental Clinic",
        "languages": ["English", "Arabic", "Urdu"],
    },
    {
        "id": 4,
        "name": "Dr. Amina Hassan",
        "gender": "female",
        "specialty": "Pediatric Dentistry",
        "years_of_experience": 14,
        "branch": "Khalifa City Dental Clinic",
        "languages": ["English", "Arabic", "French"],
    },
    {
        "id": 5,
        "name": "Dr. Rajesh Menon",
        "gender": "male",
        "specialty": "Oral Surgery & Implant Dentistry",
        "years_of_experience": 20,
        "branch": "Al Reem Dental Clinic",
        "languages": ["English", "Hindi", "Malayalam"],
    },
]


@tool()
def get_all_dentists() -> list[dict]:
    """Return all dentists at the clinic."""
    return DENTISTS
