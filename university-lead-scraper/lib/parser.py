"""Extracts contact leads (names, titles, emails, phones, roles) from HTML."""
from __future__ import annotations

import re
from bs4 import BeautifulSoup

from .models import Contact
from .config import Config

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+(?:\s*\[?at\]?\s*|@)[a-zA-Z0-9.\-]+\.(?:edu\.tr|edu|com|org|net|gov\.tr)", re.I)
# Turkish phone formats: 0XXX XXX XX XX, +90 XXX ..., (0XXX) XXX XX XX, extensions "dahili 1234"
PHONE_RE = re.compile(
    r"(?:\+90|0)?\s?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}(?:\s?/\s?\d{2,4})?"
)
TURK_UPPER = "A-ZÇĞİÖŞÜ"
TURK_LOWER = "a-zçğıöşü"
NAME_TOKEN = rf"[{TURK_UPPER}][{TURK_LOWER}]+(?:[-'][{TURK_UPPER}][{TURK_LOWER}]+)?"
NAME_RE = rf"(?:{NAME_TOKEN}\s+){{1,3}}{NAME_TOKEN}"


def _clean_email(raw: str) -> str:
    e = raw.strip().lower()
    if "@" not in e:
        # Only de-obfuscate "name [at] domain" style text; a plain \bat\b
        # (word-boundary) match avoids corrupting substrings like "fatma".
        e = re.sub(r"\[?\bat\b\]?", "@", e, flags=re.I)
    e = re.sub(r"\s+", "", e)
    return e


class ContactParser:
    def __init__(self, config: Config):
        self.config = config
        title_alts = "|".join(re.escape(t) for t in config.titles)
        # "<Title> <Name>" e.g. "Prof. Dr. Ayşe Yılmaz"
        self.title_name_re = re.compile(rf"({title_alts})\s+({NAME_RE})")

    def _detect_role(self, context_text: str) -> str:
        low = context_text.lower()
        for role, kws in self.config.priority_roles.items():
            for kw in kws:
                if kw.lower() in low:
                    return role
        return "Academic Staff"

    def _find_faculty_department(self, soup: BeautifulSoup, url: str, university: str) -> tuple[str, str]:
        faculty = ""
        department = ""
        title_tag = soup.find(["h1", "h2", "title"])
        heading = title_tag.get_text(" ", strip=True) if title_tag else ""
        # Strip a trailing "- University Name" / "| University Name" suffix
        # commonly appended to <title> tags.
        heading = re.sub(rf"\s*[-|]\s*{re.escape(university)}\s*$", "", heading, flags=re.I).strip()
        low = heading.lower()
        if "fakült" in low or "faculty" in low:
            faculty = heading
        if "bölüm" in low or "department" in low or "anabilim" in low:
            department = heading
        return faculty, department

    def parse(self, html: str, url: str, university: str) -> list[Contact]:
        soup = BeautifulSoup(html, "lxml")
        text = soup.get_text("\n", strip=True)
        faculty, department = self._find_faculty_department(soup, url, university)

        contacts: dict[str, Contact] = {}

        # Strategy 1: structured cards (common CMS pattern: a container with a
        # name, title and email close together, e.g. staff-directory listings).
        for card in soup.select(
            "div, li, article, tr, .person, .staff, .personel, .akademisyen"
        ):
            card_lines = [l for l in card.get_text("\n", strip=True).split("\n") if l]
            card_text = " ".join(card_lines)
            if len(card_text) > 600:
                continue  # too big to be a single-person card
            # Match title+name on a single line only, so a name doesn't
            # swallow the role/department text that follows it on the next
            # line (e.g. "Ayşe Kaya" + "Rektör Yardımcısı" as separate lines).
            m = None
            for cl in card_lines:
                m = self.title_name_re.search(cl)
                if m:
                    break
            email_m = EMAIL_RE.search(card_text)
            if not m and not email_m:
                continue
            phone_m = PHONE_RE.search(card_text)
            title = m.group(1) if m else ""
            name = m.group(2).strip() if m else ""
            email = _clean_email(email_m.group(0)) if email_m else ""
            phone = phone_m.group(0).strip() if phone_m else ""
            if not name and not email:
                continue
            role = self._detect_role(card_text)
            c = Contact(
                university=university, faculty=faculty, department=department,
                title=title, full_name=name, email=email, phone=phone,
                role=role, source_url=url,
            )
            key = c.dedup_key()
            if key and key not in contacts:
                contacts[key] = c

        # Strategy 2: fallback - scan raw text for Title+Name pairs near an
        # email/phone within a small window, for pages without clean markup.
        lines = text.splitlines()
        for i, line in enumerate(lines):
            m = self.title_name_re.search(line)
            if not m:
                continue
            window = " ".join(lines[max(0, i - 1): i + 3])
            email_m = EMAIL_RE.search(window)
            phone_m = PHONE_RE.search(window)
            title = m.group(1)
            name = m.group(2).strip()
            email = _clean_email(email_m.group(0)) if email_m else ""
            phone = phone_m.group(0).strip() if phone_m else ""
            role = self._detect_role(window)
            c = Contact(
                university=university, faculty=faculty, department=department,
                title=title, full_name=name, email=email, phone=phone,
                role=role, source_url=url,
            )
            key = c.dedup_key()
            if key and key not in contacts:
                contacts[key] = c

        # Strategy 3: bare emails with no detected name (still a usable lead,
        # e.g. a generic "dekanlik@..." or "kutuphane@..." office address).
        for email_m in EMAIL_RE.finditer(text):
            email = _clean_email(email_m.group(0))
            if any(c.email == email for c in contacts.values()):
                continue
            start = max(0, email_m.start() - 120)
            context = text[start: email_m.end() + 60]
            role = self._detect_role(context)
            c = Contact(
                university=university, faculty=faculty, department=department,
                title="", full_name="", email=email, phone="",
                role=role, source_url=url,
            )
            contacts[c.dedup_key()] = c

        return list(contacts.values())
