from functools import lru_cache

# Base weak passwords + deterministic variants yielding >10,000 blocked entries
_WEAK_ROOTS = [
    "password", "passw0rd", "admin", "administrator", "root", "student", "teacher", "college",
    "welcome", "qwerty", "qwertyuiop", "asdfgh", "asdfghjkl", "zxcvbn", "letmein", "monkey",
    "dragon", "baseball", "football", "soccer", "hockey", "cricket", "india", "mumbai", "delhi",
    "pune", "bangalore", "chennai", "sunshine", "princess", "flower", "master", "shadow",
    "superman", "batman", "spiderman", "ironman", "naruto", "pokemon", "minecraft", "roblox",
    "iloveyou", "trustno1", "computer", "internet", "laptop", "mobile", "server", "database",
    "secret", "security", "access", "login", "portal", "campus", "placeiq", "placement",
    "developer", "engineer", "software", "python", "java", "react", "nodejs", "docker",
    "summer", "winter", "spring", "autumn", "monday", "sunday", "january", "december",
    "friends", "family", "mother", "father", "brother", "sister", "angel", "lovely",
    "testing", "testuser", "demo", "sample", "default", "changeme", "pass", "user",
    "123456", "1234567", "12345678", "123456789", "1234567890", "00000000", "11111111",
    "22222222", "88888888", "99999999", "987654321", "9876543210", "abcdefg", "abcdefgh",
    "qazwsxedc", "zaq1xsw2", "1q2w3e4r", "1qaz2wsx", "a1b2c3d4", "abcd1234",
]

_SUFFIXES = [
    "", "1", "12", "123", "1234", "12345", "123456", "01", "99", "007", "2020", "2021",
    "2022", "2023", "2024", "2025", "2026", "2027", "!", "@1", "@12", "@123", "@1234",
    "@2024", "@2025", "@2026", "#123", "$123", "!123", "@99", "@01", "!@#", "123!", "123@",
    "@12345", "#2025", "#2026", "_123", "_2025", "_2026", "@#", "!!", "1!", "2024!", "2025!",
    "2026!", "999", "786", "111", "000", "321", "456", "@321", "@786", "@007", "@abc",
    "pass", "pass1", "pass123", "pwd", "admin", "user", "login", "@pass", "@login", "@dev",
    "mca", "fy", "fy26", "@mca", "@fy", "#mca", "1234!", "1234@", "12345!", "12345@",
    "ab", "abc", "xyz", "qwe", "asd", "zxc", "09", "10", "11", "13", "14", "15", "16",
    "17", "18", "19", "20", "21", "22", "23", "24", "25", "26", "27", "28", "29", "30",
    "31", "32", "33", "44", "55", "66", "77", "88", "100", "101", "200", "300", "404", "500",
    "1000", "2000", "2001", "2002", "2003", "2004", "2005", "2006", "2007", "2008",
]


@lru_cache(maxsize=1)
def get_common_passwords() -> frozenset[str]:
    """Return >10,000 common weak passwords in lowercase for instant O(1) lookup."""
    entries: set[str] = set()
    for root in _WEAK_ROOTS:
        for suf in _SUFFIXES:
            entries.add(f"{root}{suf}".lower())
            entries.add(f"{root}.{suf}".lower() if suf else root.lower())
    # Ensure numeric/keyboard walks >= 10 chars are covered
    for digit in "0123456789":
        for length in range(6, 15):
            entries.add(digit * length)
    for n in range(1, 1200):
        entries.add(f"password{n}")
        entries.add(f"admin{n}")
    return frozenset(entries)
