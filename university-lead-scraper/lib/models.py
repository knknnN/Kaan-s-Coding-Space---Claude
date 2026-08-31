"""Data structures shared across the scraper."""
from dataclasses import dataclass, field
from datetime import date


@dataclass
class Contact:
    university: str
    faculty: str = ""
    department: str = ""
    title: str = ""
    full_name: str = ""
    email: str = ""
    phone: str = ""
    role: str = ""  # e.g. "Dekan", "Bölüm Başkanı", "Academic Staff"
    source_url: str = ""
    scrape_date: str = field(default_factory=lambda: date.today().isoformat())

    def is_priority(self) -> bool:
        return self.role not in ("", "Academic Staff")

    def dedup_key(self) -> str:
        # Email is the strongest identity signal; fall back to name+phone.
        if self.email:
            return self.email.lower().strip()
        return f"{self.full_name.lower().strip()}|{self.phone.strip()}"

    def as_row(self) -> list:
        return [
            self.university,
            self.faculty,
            self.department,
            self.title,
            self.full_name,
            self.email,
            self.phone,
            self.role,
            self.source_url,
            self.scrape_date,
        ]


ROW_HEADERS = [
    "University", "Faculty", "Department", "Title", "Full Name",
    "Email", "Phone", "Role", "Source URL", "Scrape Date",
]
